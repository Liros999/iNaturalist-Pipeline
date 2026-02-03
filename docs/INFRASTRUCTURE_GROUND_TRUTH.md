# 🏗 INFRASTRUCTURE GROUND TRUTH
**Component:** Redis Message Broker
**Version:** Stable (Source)
**Role:** Distributed Queue & State Coordinator

## 📂 Locations
*   **Source:** `src/infrastructure/redis/redis-stable`
*   **Binary:** `bin/redis-server`
*   **CLI:** `bin/redis-cli`
*   **Config:** `config/redis.conf`

## ⚙️ Configuration Standards (Generic)
*   **Port:** Default+Offset (avoid collision).
*   **Persistence:** AOF (Append Only File) enabled for durability.
*   **Max Memory:** Configured to avoid OOM.
*   **Eviction:** `noeviction` (Critical for Job Queues - never drop a job).

## 🚀 Lifecycle
1.  **Build:** `cd src/infrastructure/redis/redis-stable && make`
2.  **Start:** `bin/redis-server config/redis.conf`
3.  **Test:** `bin/redis-cli ping`
