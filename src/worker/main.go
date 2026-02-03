package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"sync"
	"sync/atomic"
	"time"

	"github.com/go-redis/redis/v8"
)

// GROUND TRUTH: WORKER (Production Mode)
// Role: High-Throughput Downloader + GCS Streamer (Simulated)

var ctx = context.Background()

type Shard struct {
	ID        string   `json:"id"`
	CleanURLs []string `json:"urls"`
}

var totalDownloaded int64
var totalBytes int64

func main() {
	redisAddr := "127.0.0.1:6379"
	workerID := os.Getenv("WORKER_ID")
	if workerID == "" {
		workerID = "worker_1"
	}

	// 1. High-Perf HTTP Client
	// 1. High-Perf HTTP Client (Optimized with Custom DNS + Transport)
	dns := NewCachedResolver()
	client := NewOptimizedClient(dns)

	// 2. Connect Redis
	rdb := redis.NewClient(&redis.Options{Addr: redisAddr})

	fmt.Printf("[%s] Ready. Polling...\n", workerID)

	// Status Printer
	go func() {
		for {
			time.Sleep(2 * time.Second) // Less frequent printing
			dl := atomic.LoadInt64(&totalDownloaded)
			bytes := atomic.LoadInt64(&totalBytes)
			mb := float64(bytes) / 1024 / 1024
			fmt.Printf("[%s] Status: %d imgs | %.2f MB processed\n", workerID, dl, mb)
		}
	}()

	// 3. Loop
	for {
		res, err := rdb.BLPop(ctx, 1*time.Second, "download_queue").Result()
		if err != nil {
			continue 
		}

		payload := res[1]
		var s Shard // Changed variable name from 'shard' to 's'
		err = json.Unmarshal([]byte(payload), &s) // Assigned error to 'err' and used 's'
		if err != nil {
			log.Printf("[%s] JSON Unmarshal Error: %v. Raw length: %d", workerID, err, len(payload)) // Added error check and log
			continue
		}

		processShard(client, s) // Used 's'
	}
}

func processShard(client *http.Client, s Shard) {
	fmt.Printf("[DEBUG] Processing shard %s with %d URLs\n", s.ID, len(s.CleanURLs))
	var wg sync.WaitGroup
	// Concurrency Limit per Shard
	// Concurrency Limit per Shard
	sem := make(chan struct{}, 1000) // Increase to 1000 for high throughput 

	for _, url := range s.CleanURLs {
		wg.Add(1)
		sem <- struct{}{} 
		go func(u string) {
			defer wg.Done()
			defer func() { <-sem }() 

			downloadAndStream(client, u)
		}(url)
	}
	wg.Wait()
}

func downloadAndStream(client *http.Client, url string) {
	resp, err := client.Get(url)
	if err != nil {
		fmt.Printf("[ERR] %v\n", err)
		return
	}
	defer resp.Body.Close()

	// Zero-Retention: Stream to Discard (Simulation of GCS Write)
	n, _ := io.Copy(io.Discard, resp.Body)
	
	atomic.AddInt64(&totalDownloaded, 1)
	atomic.AddInt64(&totalBytes, n)
}
