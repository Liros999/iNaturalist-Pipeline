package main

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"hash/fnv"
	"log"
	"os"

	"github.com/go-redis/redis/v8"
)

// GROUND TRUTH: COORDINATOR (Production Mode)
// Role: Reads CSV -> Bloom Filter -> Redis RPUSH

var ctx = context.Background()

type Shard struct {
	ID        string   `json:"id"`
	CleanURLs []string `json:"urls"`
}

// --- Bloom Filter Implementation (Simple BitSet) ---
type BloomFilter struct {
	bitset []bool
	size   uint32
}

func NewBloomFilter(size uint32) *BloomFilter {
	return &BloomFilter{
		bitset: make([]bool, size),
		size:   size,
	}
}

func (bf *BloomFilter) Add(item string) {
	idx1 := hash1(item) % bf.size
	idx2 := hash2(item) % bf.size
	bf.bitset[idx1] = true
	bf.bitset[idx2] = true
}

func (bf *BloomFilter) Contains(item string) bool {
	idx1 := hash1(item) % bf.size
	idx2 := hash2(item) % bf.size
	return bf.bitset[idx1] && bf.bitset[idx2]
}

func hash1(s string) uint32 {
	h := fnv.New32a()
	h.Write([]byte(s))
	return h.Sum32()
}

func hash2(s string) uint32 {
	h := fnv.New32()
	h.Write([]byte(s))
	return h.Sum32()
}

// ---------------------------------------------------

func main() {
	redisAddr := "127.0.0.1:6379"
	inputFile := "archive/benchmark_100k_real.csv" // Relative to Project Root

	fmt.Printf("[Coordinator] Starting Production Load (100k)...\n")

	// 1. Connect Redis
	rdb := redis.NewClient(&redis.Options{Addr: redisAddr})
	if _, err := rdb.Ping(ctx).Result(); err != nil {
		log.Fatalf("Redis failed: %v", err)
	}
	rdb.Del(ctx, "download_queue")

	// 2. Initialize Bloom Filter (Size 1M for 100k items)
	bf := NewBloomFilter(1000000)

	// 3. Read CSV
	file, err := os.Open(inputFile)
	if err != nil {
		log.Fatalf("Failed to open CSV: %v", err)
	}
	defer file.Close()

	var urls []string
	scanner := bufio.NewScanner(file)
	duplicates := 0

	for scanner.Scan() {
		text := scanner.Text()
		if text != "" {
			if bf.Contains(text) {
				duplicates++
				continue
			}
			bf.Add(text)
			urls = append(urls, text)
		}
	}
	fmt.Printf("[Coordinator] Loaded %d Unique URLs (Skipped %d Duplicates)\n", len(urls), duplicates)

	// 4. Create Shards & Pipeline Push
	batchSize := 100000 // Production Shard Size (restored)
	shardCount := 0
	
	pipe := rdb.Pipeline()
	fmt.Println("[DEBUG] entering loop...")
	
	for i := 0; i < len(urls); i += batchSize {
		end := i + batchSize
		if end > len(urls) {
			end = len(urls)
		}

		shard := Shard{
			ID:        fmt.Sprintf("shard_%04d", shardCount),
			CleanURLs: urls[i:end],
		}

		data, _ := json.Marshal(shard)
		pipe.RPush(ctx, "download_queue", data)
		shardCount++
		
		fmt.Printf("[DEBUG] Queued shard %d (size %d) to pipeline\n", shardCount, len(shard.CleanURLs))

		// Flush pipeline every 100 shards
		if shardCount % 100 == 0 {
			res, err := pipe.Exec(ctx)
			if err != nil {
				log.Printf("Pipeline Error: %v", err)
			}
			fmt.Printf("   -> Pushed %d shards... (Cmds: %d)\n", shardCount, len(res))
		}
	}
	fmt.Println("[DEBUG] loop finished. Executing final flush...")
	res, err := pipe.Exec(ctx) // Final flush
	if err != nil {
		log.Printf("Final Pipeline Error: %v", err)
	}
	fmt.Printf("[DEBUG] Final flush complete. Cmds executed: %d\n", len(res))

	fmt.Printf("\n[Coordinator] Done. Pushed %d shards to queue.\n", shardCount)
}
