package main

import (
	"context"
	"fmt"
	"net"
	"sync"
	"sync/atomic"
	"time"
)

// GROUND TRUTH: DNS CACHE
// File: src/worker/dns.go
// Role: Bypass Google Cloud Metadata Server limits (1000 QPS)

type CachedResolver struct {
	resolver *net.Resolver
	cache    map[string][]string // Host -> []IP
	mu       sync.RWMutex
	expiry   time.Duration
	counter  uint64 // For Round-Robin
}

func NewCachedResolver() *CachedResolver {
	return &CachedResolver{
		resolver: &net.Resolver{
			PreferGo: true,
			// Use system resolver (safer for university networks)
		},
		cache:  make(map[string][]string),
		expiry: 1 * time.Hour, // IPs rarely change in S3/GCS
	}
}

// Resolve performs the lookup with caching
func (r *CachedResolver) Resolve(ctx context.Context, host string) (string, error) {
	// 1. Fast Path: Read Lock
	r.mu.RLock()
	ips, ok := r.cache[host]
	r.mu.RUnlock()

	if ok && len(ips) > 0 {
		// Round-Robin Selection
		count := atomic.AddUint64(&r.counter, 1)
		return ips[count%uint64(len(ips))], nil
	}

	// 2. Slow Path: Real Lookup
	// Note: We don't use singleflight here for simplicity, but in prod we might
	addrs, err := r.resolver.LookupHost(ctx, host)
	if err != nil {
		return "", err
	}

	if len(addrs) == 0 {
		return "", fmt.Errorf("no addresses found for %s", host)
	}

	// 3. Write Cache
	r.mu.Lock()
	r.cache[host] = addrs
	r.mu.Unlock()

	fmt.Printf("[DNS] Resolved %s -> %v\n", host, addrs)
	// Return random first match or round robin
	return addrs[0], nil
}
