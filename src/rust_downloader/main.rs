use std::env;
use std::fs;
use std::io::{self, BufRead};
use std::path::Path;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::Instant;
use tokio::sync::Semaphore;

static SUCCESS_COUNT: AtomicUsize = AtomicUsize::new(0);
static FAIL_COUNT: AtomicUsize = AtomicUsize::new(0);

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = env::args().collect();
    if args.len() < 4 {
        eprintln!("Usage: rust_bench <csv_file> <out_dir> <concurrency>");
        std::process::exit(1);
    }

    let csv_path = &args[1];
    let out_dir = &args[2];
    let concurrency: usize = args[3].parse().unwrap();
    let limit = if args.len() > 4 { args[4].parse().unwrap_or(10000) } else { 10000 };

    fs::create_dir_all(out_dir)?;

    let file = fs::File::open(csv_path)?;
    let reader = io::BufReader::new(file);
    let mut jobs = Vec::new();

    for (i, line) in reader.lines().enumerate() {
        if i >= limit { break; }
        if let Ok(l) = line {
            let parts: Vec<&str> = l.split(',').collect();
            if parts.len() >= 2 {
                jobs.push((parts[0].to_string(), parts[1].to_string()));
            }
        }
    }

    println!("Starting Rust Benchmark with {} workers...", concurrency);
    let client = reqwest::Client::builder()
        .pool_max_idle_per_host(concurrency)
        .timeout(std::time::Duration::from_secs(30))
        .build()?;

    let semaphore = Arc::new(Semaphore::new(concurrency));
    let start = Instant::now();
    let mut tasks = Vec::new();

    for (photo_id, ext) in jobs {
        let client = client.clone();
        let out_dir = out_dir.to_string();
        let permit = semaphore.clone().acquire_owned().await.unwrap();
        
        tasks.push(tokio::spawn(async move {
            let _permit = permit;
            let url = format!("https://inaturalist-open-data.s3.amazonaws.com/photos/{}/medium.{}", photo_id, ext);
            let path = format!("{}/{}.{}", out_dir, photo_id, ext);
            
            if Path::new(&path).exists() {
                return;
            }

            match client.get(&url).send().await {
                Ok(resp) => {
                    if resp.status().is_success() {
                        if let Ok(bytes) = resp.bytes().await {
                            if fs::write(path, bytes).is_ok() {
                                SUCCESS_COUNT.fetch_add(1, Ordering::Relaxed);
                                return;
                            }
                        }
                    }
                    FAIL_COUNT.fetch_add(1, Ordering::Relaxed);
                }
                Err(_) => {
                    FAIL_COUNT.fetch_add(1, Ordering::Relaxed);
                }
            }
        }));
    }

    for task in tasks {
        let _ = task.await;
    }

    let duration = start.elapsed().as_secs_f64();
    let success = SUCCESS_COUNT.load(Ordering::Relaxed);
    let fail = FAIL_COUNT.load(Ordering::Relaxed);
    let rate = success as f64 / duration;

    println!("\n=== RUST RESULTS ===");
    println!("Time: {:.2}s", duration);
    println!("Downloaded: {}", success);
    println!("Failed: {}", fail);
    println!("Rate: {:.2} img/s", rate);

    Ok(())
}
