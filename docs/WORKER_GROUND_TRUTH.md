# 💪 WORKER GROUND TRUTH
**Component:** Cloud Download Microservice
**Language:** Go (1.20+)
**Role:** High-Throughput Processor (Stateless)

### Component Status
**Version**: 1.0 (Production)
**Start Command**: `bin/worker`
**Dependencies**: `go-redis/v8`, `net/http`

### Key Responsibilities
1.  **Consumption**: Pops shards from Redis `download_queue`.
2.  **Concurrency**: Spawns **250 Goroutines** per worker.
3.  **Networking**: High-Performance `http.Transport` (Keep-Alive, MaxIdleConns).
4.  **Zero-Retention**: Streams response body to Destination (Simulation: `io.Discard`, Production: GCS) without disk write.

### Verified Limits
- **Throughput**: ~2,564 Images/Second
- **Bandwidth**: 244 MB/s (1.9 Gbps) verified.
- **Stability**: Tested for 40s sustained load.

## 📂 Locations
*   **Source:** `src/worker/`
*   **Binary:** `bin/worker`

## 📐 Architecture
*   **Pattern:** Consumer Group (`XREADGROUP` or `BLPOP`).
*   **Pipeline:** `Fetch` -> `Download` -> `Validate` -> `Stream`.
*   **Storage:** `cloud.google.com/go/storage` (GCS).

## ⚡ Performance Specs (Non-Negotiable)
*   **DNS:** Custom `net.Resolver` with LRU Cache.
*   **Keep-Alive:** `MaxIdleConnsPerHost = 100`.
*   **Concurrency:** Semaphore-bounded (64-128 goroutines per core).

## 🛡 Fault Tolerance
*   **Preemption:** Must handle `SIGTERM` by NACKing current job.
*   **Retry:** Exponential backoff on network errors.
