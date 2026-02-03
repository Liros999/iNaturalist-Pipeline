package main

import (
	"context"
	"io"
	"os"
	"path/filepath"
)

// GROUND TRUTH: STORAGE ADAPTERS
// File: src/worker/storage.go
// Role: Abstract implementation details of where bytes go

// --- 1. Local Storage Adapter (For Testing) ---

type LocalStorage struct {
	RootPath string
}

func NewLocalStorage(root string) *LocalStorage {
	os.MkdirAll(root, 0755)
	return &LocalStorage{RootPath: root}
}

func (ls *LocalStorage) Writer(ctx context.Context, key string) (io.WriteCloser, error) {
	// Key might be "shard_001/image_123.jpg"
	// We need to ensure subdir exists
	fullPath := filepath.Join(ls.RootPath, key)
	dir := filepath.Dir(fullPath)
	if err := os.MkdirAll(dir, 0755); err != nil {
		return nil, err
	}
	return os.Create(fullPath)
}

func (ls *LocalStorage) Exists(ctx context.Context, key string) (bool, error) {
	fullPath := filepath.Join(ls.RootPath, key)
	_, err := os.Stat(fullPath)
	if os.IsNotExist(err) {
		return false, nil
	}
	return err == nil, err
}

// --- 2. GCS Adapter (Production Stub - Requires Google Module) ---
// Note: We use a placeholder here until we 'go get cloud.google.com/go/storage'
// The interface allows us to swap this in instantly.

type GCSStubStorage struct {
	Bucket string
}

func (g *GCSStubStorage) Writer(ctx context.Context, key string) (io.WriteCloser, error) {
	// In production: return bucket.Object(key).NewWriter(ctx)
	// For now, fail to prevent accidental usage in local test without auth
	return nil, os.ErrInvalid
}

func (g *GCSStubStorage) Exists(ctx context.Context, key string) (bool, error) {
	return false, nil
}
