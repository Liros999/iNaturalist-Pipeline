package main

import (
	"context"
	"fmt"
	"io"
	"net"
	"net/http"
	"time"
)

// Debug Script to Isolate Network Timeouts
// Targets: iNaturalist S3 Bucket

const targetURL = "https://inaturalist-open-data.s3.amazonaws.com/photos/21832/medium.jpg"

func main() {
	fmt.Println("=== NETWORK DEBUGGER ===")
	fmt.Printf("Target: %s\n", targetURL)

	runTest("A: Standard Client (Baseline)", standardClient())
	runTest("B: HTTP/2 Forced", http2Client())
	runTest("C: Custom DialContext (System DNS)", customDialClient())
	runConcurrentTest("D: Concurrent Load (50 goroutines)", customDialClient())
}

func runTest(name string, client *http.Client) {
	fmt.Printf("\n--- Test %s ---\n", name)
	start := time.Now()
	resp, err := client.Get(targetURL)
	if err != nil {
		fmt.Printf("FAIL: %v\n", err)
		return
	}
	defer resp.Body.Close()
	
	n, err := io.Copy(io.Discard, resp.Body)
	duration := time.Since(start)
	
	if err != nil {
		fmt.Printf("FAIL: Read Error %v\n", err)
	} else if resp.StatusCode != 200 {
		fmt.Printf("FAIL: Status %d\n", resp.StatusCode)
	} else {
		fmt.Printf("SUCCESS: Read %d bytes in %v\n", n, duration)
		fmt.Printf("Proto: %s\n", resp.Proto)
	}
}

func runConcurrentTest(name string, client *http.Client) {
	fmt.Printf("\n--- Test %s ---\n", name)
	count := 50 // Simulate worker load
	ch := make(chan string, count)
	
	start := time.Now()
	for i := 0; i < count; i++ {
		go func(id int) {
			resp, err := client.Get(targetURL)
			if err != nil {
				ch <- fmt.Sprintf("FAIL: %v", err)
				return
			}
			defer resp.Body.Close()
			_, _ = io.Copy(io.Discard, resp.Body)
			ch <- "OK"
		}(i)
	}

	success := 0
	fail := 0
	for i := 0; i < count; i++ {
		res := <-ch
		if res == "OK" {
			success++
		} else {
			fail++
			if fail <= 5 {
				fmt.Println(res)
			}
		}
	}
	
	fmt.Printf("Results: %d Success, %d Fail in %v\n", success, fail, time.Since(start))
}

// A: Zero config
func standardClient() *http.Client {
	return &http.Client{Timeout: 10 * time.Second}
}

// B: Force HTTP/2
func http2Client() *http.Client {
	t := &http.Transport{
		ForceAttemptHTTP2: true,
	}
	return &http.Client{Transport: t, Timeout: 10 * time.Second}
}

// C: Custom Dial (Simulating transport.go without caching)
func customDialClient() *http.Client {
	dialer := &net.Dialer{
		Timeout:   5 * time.Second,
		KeepAlive: 30 * time.Second,
	}
	t := &http.Transport{
		DialContext: func(ctx context.Context, network, addr string) (net.Conn, error) {
			// Resolve IP
			host, port, _ := net.SplitHostPort(addr)
			// Use Default Resolver
			ips, err := net.LookupHost(host)
			if err != nil {
				return nil, err
			}
			if len(ips) == 0 {
				return nil, fmt.Errorf("no IPs")
			}
			// Dial First IP
			target := net.JoinHostPort(ips[0], port)
			// fmt.Printf("   [Debug] Resolving %s -> %s -> Dialing %s\n", host, ips[0], target) // Commented out to reduce spam in concurrent
			return dialer.DialContext(ctx, network, target)
		},
		ForceAttemptHTTP2: true,
		MaxIdleConns: 100,
		MaxIdleConnsPerHost: 100,
	}
	return &http.Client{Transport: t, Timeout: 15 * time.Second}
}
