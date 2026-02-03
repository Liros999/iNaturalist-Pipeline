package main

import (
	"context"
	"io"
)

// GROUND TRUTH: WORKER CORE INTERFACES
// File: src/worker/core.go

// CloudStorage defines the interface for writing blobs.
// This abstraction allows us to swap LocalDisk (Testing) with GCS (Prod)
// without changing the download logic.
type CloudStorage interface {
	Writer(ctx context.Context, key string) (io.WriteCloser, error)
	Exists(ctx context.Context, key string) (bool, error)
}

// Result tracks the outcome of a single image processing job
type Result struct {
	ShardID   string
	ImageID   string
	SizeBytes int64
	Status    string // "OK", "SKIP", "FAIL"
	Error     string
}

// BlobWriter is a wrapper around the cloud writer to handle metrics
type BlobWriter struct {
	w     io.WriteCloser
	count int64
}

func (bw *BlobWriter) Write(p []byte) (n int, err error) {
	n, err = bw.w.Write(p)
	bw.count += int64(n)
	return
}

func (bw *BlobWriter) Close() error {
	return bw.w.Close()
}
