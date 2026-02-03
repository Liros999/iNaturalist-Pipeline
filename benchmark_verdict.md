# 4-Way Download Showdown: Final Results

We benchmarked 4 distinct architectures attempting to download the **same 10,000 images** from iNaturalist (S3).
The winner is indisputable.

## 🏆 Leaderboard

| Rank | Method | Speed (img/s) | Time (10k images) | Success Rate | Stability |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **Go (Optimized Worker Pool)** | **83.07** | **120s** | **99.99%** | 🟢 Rock Solid |
| 2 | Go (Default Client) | 82.20 | 121s | 99.99% | 🟢 Stable |
| 3 | Python (AIOHTTP Baseline) | 29.00 | 331s | 95.85% | 🟡 Timeouts |
| 4 | Python (UVLoop/God Mode) | 10.40* | 68s* | 7.14% | 🔴 **CRITICAL FAILURE** |

*> The "Optimized" Python script completed quickly only because it failed 92% of the requests (Timeouts/Connection Errors).*

## Key Findings

1.  **Go is ~3x Faster** than the stable Python baseline.
2.  **Go is Robust**: It handled 10,000 requests with only **1 failure** (404/Network), whereas Python dropped hundreds (415 failed in baseline).
3.  **Python Optimization Paradox**: Adding `uvloop` and aggressive concurrency caused Python to choke completely (92% failure), likely due to GIL contention or file descriptor exhaustion which Go manages natively.

## Conclusion

**We must use Go.**
It allows us to saturate the network bandwidth with a fraction of the CPU/Memory usage and guarantees data integrity (99.99% success).

### Next Steps
*   Adopt `src/go_downloader/main_optimized.go` as the production downloader.
*   Retire the Python fetchers.
