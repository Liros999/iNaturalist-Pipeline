package main

import (
	"encoding/csv"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"sync"
	"sync/atomic"
	"time"
)

type Job struct {
	PhotoID   string
	Extension string
}

var (
	successCount int64
	failCount    int64
)

func main() {
	if len(os.Args) < 4 {
		fmt.Println("Usage: downloader <input_csv> <output_dir> <concurrency> [limit]")
		os.Exit(1)
	}

	inputCSV := os.Args[1]
	outputDir := os.Args[2]
	concurrency, _ := strconv.Atoi(os.Args[3])
	limit := -1
	if len(os.Args) > 4 {
		limit, _ = strconv.Atoi(os.Args[4])
	}

	// Create output directory
	if err := os.MkdirAll(outputDir, 0755); err != nil {
		fmt.Printf("Error creating output dir: %v\n", err)
		os.Exit(1)
	}

	// Open CSV
	f, err := os.Open(inputCSV)
	if err != nil {
		fmt.Printf("Error opening CSV: %v\n", err)
		os.Exit(1)
	}
	defer f.Close()

	reader := csv.NewReader(f)
	// Handle headerless or headered? The input is headerless.

	jobs := make(chan Job, 1000)
	var wg sync.WaitGroup

	// Start workers
	fmt.Printf("Starting %d workers (Optimized Transport)...\n", concurrency)
	startTime := time.Now()

	client := &http.Client{
		Transport: &http.Transport{
			MaxIdleConns:        concurrency,
			MaxIdleConnsPerHost: concurrency,
			IdleConnTimeout:     30 * time.Second,
		},
		Timeout: 30 * time.Second,
	}

	for i := 0; i < concurrency; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for job := range jobs {
				err := downloadImage(client, job, outputDir)
				if err == nil {
					atomic.AddInt64(&successCount, 1)
				} else {
					atomic.AddInt64(&failCount, 1)
				}
			}
		}()
	}

	// Feed jobs
	count := 0
	for {
		record, err := reader.Read()
		if err == io.EOF {
			break
		}
		if err != nil {
			continue
		}
		
		if limit > 0 && count >= limit {
			break
		}

		// record[0] is PhotoID, record[1] is Extension
		if len(record) < 2 {
			continue
		}

		jobs <- Job{
			PhotoID:   record[0],
			Extension: record[1],
		}
		count++
	}
	close(jobs)
	wg.Wait()

	duration := time.Since(startTime).Seconds()
	total := atomic.LoadInt64(&successCount)
	rate := float64(total) / duration

	fmt.Printf("\n=== GO OPTIMIZED RESULTS ===\n")
	fmt.Printf("Time: %.2fs\n", duration)
	fmt.Printf("Downloaded: %d\n", total)
	fmt.Printf("Failed: %d\n", atomic.LoadInt64(&failCount))
	fmt.Printf("Rate: %.2f img/s\n", rate)
}

func downloadImage(client *http.Client, job Job, outDir string) error {
	url := fmt.Sprintf("https://inaturalist-open-data.s3.amazonaws.com/photos/%s/medium.%s", job.PhotoID, job.Extension)
	destPath := filepath.Join(outDir, fmt.Sprintf("%s.%s", job.PhotoID, job.Extension))

	// Check if exists
	if _, err := os.Stat(destPath); err == nil {
		return nil // Skip
	}

	resp, err := client.Get(url)
	if err != nil {
		return err
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		return fmt.Errorf("status %d", resp.StatusCode)
	}

	out, err := os.Create(destPath)
	if err != nil {
		return err
	}
	defer out.Close()

	_, err = io.Copy(out, resp.Body)
	return err
}
