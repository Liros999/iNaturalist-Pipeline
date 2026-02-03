# 📖 PROJECT GROUND TRUTH: iNaturalist Scale Pipeline
**Root Path:** `/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale`
### System Status
- **Current Phase**: Phase 3 (Production Implementation)
- **Architecture**: Distributed Go Swarm (Redis + Coordinator + Workers)
- **Status**: ✅ **Production Ready** (Verified at 100k scale)
- **Verified Throughput**: ~2,564 Images/Second (234 MB/s)
- **Projected Timeline**: ~9.6 Hours for 90M Images (Single Node)

### Core Components
| Component | Status | Verified Scale | Notes |
|---|---|---|---|
| **Redis** | ✅ Built | 100k Items | 127.0.0.1 Binding, No-Eviction |
| **Coordinator** | ✅ V1.0 | 100k Unique URLs | Bloom Filter Deduplication Active |
| **Worker** | ✅ V1.0 | 250 Threads | Zero-Retention, GCS Stream Simulation |

## 📂 Directory Structure & Purpose
*   **`bin/`**: **COMPILED ARTIFICATS**. Only final, executable binaries live here.
    *   `redis-server`: The localized message broker.
    *   `coordinator`: The sharding logic binary.
    *   `worker`: The download/compute binary.
*   **`config/`**: **STATE DECLARATIONS**. All configuration files (Redis conf, Systemd units).
*   **`src/`**: **SOURCE OF TRUTH**.
    *   `infrastructure/`: Third-party system code (Redis, etc.).
    *   `legacy_prototypes/`: Old Python/Go scripts (archived).
*   **`docs/`**: **KNOWLEDGE BASE**. Specific Ground Truths for sub-components (Architecture specs, API contracts).
*   **`logs/`**: **SYSTEM TELEMETRY**. Structured logs from all components.
*   **`archive/`**: **GRAVEYARD**. Old benchmarks and temp files.

## 🔗 Architecture Link
This repository implements the **Cloud Production Architectue** defined in:
`../../.gemini/antigravity/brain/.../cloud_production_blueprint.md`

## 🛠 Active Components
1.  **Redis (Infrastructure):** The nervous system.
2.  **Coordinator (Go):** The brain.
3.  **Worker (Go):** The muscle.
