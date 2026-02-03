# 🧠 COORDINATOR GROUND TRUTH
**Component:** Sharding Engine
**Language:** Go (1.20+)
**Role:** Dataset State Manager & Queue Populator

### Component Status
**Version**: 1.0 (Production)
**Start Command**: `bin/coordinator`
**Dependencies**: `go-redis/v8`
**Input Source**: `archive/benchmark_100k_real.csv` (Target: `raw_data/photos.csv.gz`)

### Key Responsibilities
1.  **Ingestion**: Reads streaming lines from CSV/GZ.
2.  **Deduplication**: **Bloom Filter** (FNV Hash) to filter duplicates in 90M set.
3.  **Sharding**: Batches URLs into shards of 1000 items.
4.  **Distribution**: Pushes JSON payloads to Redis `download_queue`.

### Verified Limits
- **Max URLs Loaded**: 100,000 (Benchmark)
- **Processing Time**: < 10 seconds for 100k setup.

## ⚠️ Critical Constraints
*   **Idempotency:** Running the coordinator twice MUST NOT duplicate jobs in the queue.
*   **Format:** Queue payloads must match `Worker` contract (JSON).
