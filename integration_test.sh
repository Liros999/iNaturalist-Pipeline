#!/bin/bash
# INTEGRATION TEST: Remote Queue Architecture
# Tests: Redis -> Coordinator -> Worker Flow

ROOT_DIR="/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale"
REDIS_BIN="$ROOT_DIR/bin/redis-server"
REDIS_CONF="$ROOT_DIR/config/redis.conf"
GO_BIN="$ROOT_DIR/go_env/bin/go"

echo "=== [TEST] Starting Infrastructure Integration Test ==="

# 1. Wait for Redis Compilation
echo "[TEST] Checking Redis binary..."
while [ ! -f "$REDIS_BIN" ]; do
    # Check if compilation finished in source
    if [ -f "$ROOT_DIR/src/infrastructure/redis/redis-stable/src/redis-server" ]; then
        echo "[TEST] Installing Redis to bin/..."
        cp "$ROOT_DIR/src/infrastructure/redis/redis-stable/src/redis-server" "$ROOT_DIR/bin/"
        # Try to copy cli, but don't fail if missing
        if [ -f "$ROOT_DIR/src/infrastructure/redis/redis-stable/src/redis-cli" ]; then
            cp "$ROOT_DIR/src/infrastructure/redis/redis-stable/src/redis-cli" "$ROOT_DIR/bin/"
            chmod +x "$ROOT_DIR/bin/redis-cli"
        fi
        chmod +x "$ROOT_DIR/bin/redis-server"
        break
    fi
    echo "       Waiting for compilation..."
    sleep 5
done

# 2. Start Redis
echo "[TEST] Starting Redis..."
$REDIS_BIN $REDIS_CONF &
REDIS_PID=$!
sleep 2

# 3. Build Binaries
echo "[TEST] Building Microservices..."
# cd "$ROOT_DIR/src/coordinator" && $GO_BIN build -o "$ROOT_DIR/bin/coordinator"
# cd "$ROOT_DIR/src/worker" && $GO_BIN build -o "$ROOT_DIR/bin/worker"

# 4. Run Coordinator (Producer)
echo "[TEST] Running Coordinator (Producer)..."
"$ROOT_DIR/bin/coordinator"

# 5. Run Worker (Consumer)
echo "[TEST] Running Worker (Consumer)..."
# Run for 5 seconds then kill
timeout 300s "$ROOT_DIR/bin/worker"

# 6. Cleanup
echo "[TEST] Cleaning up..."
kill $REDIS_PID
echo "[TEST] DONE."
