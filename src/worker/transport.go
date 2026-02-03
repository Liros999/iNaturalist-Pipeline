package main

import (
	"context"
	"net"
	"net/http"
	"time"
)

// GROUND TRUTH: HTTP TRANSPORT
// File: src/worker/transport.go
// Role: Connection Pooling & Low-Latency Tuning

func NewOptimizedClient(dns *CachedResolver) *http.Client {
	// Custom DialContext using our CachedResolver
	dialer := &net.Dialer{
		Timeout:   5 * time.Second,
		KeepAlive: 30 * time.Second,
	}

	transport := &http.Transport{
		// 1. DNS Interception
		DialContext: func(ctx context.Context, network, addr string) (net.Conn, error) {
			host, port, _ := net.SplitHostPort(addr)
			
			// Resolve IP using our Cache
			ip, err := dns.Resolve(ctx, host)
			if err != nil {
				return nil, err
			}
			
			// Dial the IP directly
			target := net.JoinHostPort(ip, port)
			// fmt.Printf("[Transport] Dialing %s\n", target) // Commented to avoid log spam, uncomment if needed
			return dialer.DialContext(ctx, network, target)
		},

		// 2. Pooling Strategy (Aggressive)
		MaxIdleConns:        1024,
		MaxIdleConnsPerHost: 1024, // Allow 1000 workers to same S3 bucket
		IdleConnTimeout:     90 * time.Second,
		
		// 3. Performance
		DisableCompression: false, // We want GZIP if available
		ForceAttemptHTTP2:  true,  // Multiplexing is huge for small files
	}

	return &http.Client{
		Transport: transport,
		Timeout:   30 * time.Second, // Hard deadline per image
	}
}
