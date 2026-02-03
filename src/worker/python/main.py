
import os
import io
import time
import json
import redis
import torch
import clip
import hashlib
import tarfile
import requests
import webdataset as wds
from PIL import Image
from prometheus_client import CollectorRegistry, Gauge, Counter, push_to_gateway
from google.cloud import storage

# --- CONFIGURATION (Env Vars or Defaults) ---
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
QUEUE_NAME = "download_queue"
GCS_BUCKET = "angiospermae-production"
PUSHGATEWAY_URL = os.getenv("PUSHGATEWAY_URL", "localhost:9091")
WORKER_ID = os.getenv("WORKER_ID", "worker-0")
SAFETY_THRESHOLD = 0.28  # LAION Standard

# --- OBSERVABILITY SETUP ---
registry = CollectorRegistry()
g_download_rate = Gauge('worker_download_rate', 'Images/sec', ['worker_id'], registry=registry)
c_downloads_total = Counter('worker_downloads_total', 'Total images', ['worker_id', 'status'], registry=registry)
g_buffer_size = Gauge('worker_tar_buffer_size', 'Current items in TAR buffer', ['worker_id'], registry=registry)

class SafetyFilter:
    def __init__(self):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model, self.preprocess = clip.load("ViT-B/32", device=self.device)
        # Pre-compute unsafe embeddings
        unsafe_prompts = ["porn", "sexual", "graphic violence", "blood", "gore"]
        text_inputs = clip.tokenize(unsafe_prompts).to(self.device)
        with torch.no_grad():
            self.unsafe_embeddings = self.model.encode_text(text_inputs)
            self.unsafe_embeddings /= self.unsafe_embeddings.norm(dim=-1, keepdim=True)

    def is_safe(self, image):
        """Returns True if image is safe, False otherwise."""
        try:
            image_input = self.preprocess(image).unsqueeze(0).to(self.device)
            with torch.no_grad():
                image_features = self.model.encode_image(image_input)
                image_features /= image_features.norm(dim=-1, keepdim=True)
                
                # Calculate similarity
                similarity = (100.0 * image_features @ self.unsafe_embeddings.T).softmax(dim=-1)
                max_unsafe_score = similarity.max().item()
                
            return max_unsafe_score < SAFETY_THRESHOLD, max_unsafe_score
        except Exception as e:
            print(f"Safety check failed: {e}")
            return False, 1.0

class Worker:
    def __init__(self):
        self.redis = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
        self.mode = os.getenv("STORAGE_MODE", "gcs") # gcs or local
        self.local_dir = "archive/shards"
        
        if self.mode == "gcs":
            try:
                self.gcs = storage.Client()
                self.bucket = self.gcs.bucket(GCS_BUCKET)
                print(f"Connected to GCS bucket: {GCS_BUCKET}")
            except Exception as e:
                print(f"GCS Auth failed: {e}. Switching to LOCAL mode.")
                self.mode = "local"
        
        if self.mode == "local":
            os.makedirs(self.local_dir, exist_ok=True)
            print(f"Storage Mode: LOCAL ({self.local_dir})")

        self.safety = SafetyFilter()
        self.tar_buffer = io.BytesIO()
        self.tar_writer = tarfile.open(fileobj=self.tar_buffer, mode="w")
        self.buffer_count = 0
        self.shard_id = 0
        self.session_downloads = 0
        self.start_time = time.time()

    def push_metrics(self):
        try:
            # Update rates
            duration = time.time() - self.start_time
            if duration > 0:
                g_download_rate.labels(worker_id=WORKER_ID).set(self.session_downloads / duration)
            g_buffer_size.labels(worker_id=WORKER_ID).set(self.buffer_count)
            
            # Push to Gateway
            push_to_gateway(PUSHGATEWAY_URL, job='python_worker', registry=registry)
        except Exception:
            pass # Don't crash on metrics

    def flush_shard(self, family):
        """Writes the in-memory TAR to GCS or Local."""
        print(f"Flushing shard {self.shard_id} for {family} ({self.buffer_count} images)...")
        self.tar_writer.close()
        self.tar_buffer.seek(0)
        
        blob_name = f"family={family}/shard_{self.shard_id:06d}.tar"
        
        if self.mode == "gcs":
            blob = self.bucket.blob(f"raw-images/{blob_name}")
            blob.upload_from_file(self.tar_buffer, content_type='application/x-tar')
        else:
            # Local write
            path = os.path.join(self.local_dir, f"{family}_shard_{self.shard_id:06d}.tar")
            with open(path, "wb") as f:
                f.write(self.tar_buffer.read())
            print(f"Saved to {path}")
        
        # Reset
        self.tar_buffer = io.BytesIO()
        self.tar_writer = tarfile.open(fileobj=self.tar_buffer, mode="w")
        self.buffer_count = 0
        self.shard_id += 1 

    def process_task(self, task_json):
        task = json.loads(task_json)
        url = task['url']
        family = task['family']
        
        try:
            # 1. Download
            resp = requests.get(url, timeout=5, stream=True)
            if resp.status_code != 200:
                c_downloads_total.labels(worker_id=WORKER_ID, status="http_error").inc()
                return

            img_bytes = resp.content
            image = Image.open(io.BytesIO(img_bytes)).convert("RGB")
            
            # 2. Safety Check
            is_safe, score = self.safety.is_safe(image)
            if not is_safe:
                print(f"Refused unsafe image: {url} (Score: {score})")
                c_downloads_total.labels(worker_id=WORKER_ID, status="unsafe").inc()
                return

            # 3. Add to TAR
            basename = f"{family}_{task['genus']}_{task['species']}_{task['uuid']}"
            
            # Image
            info = tarfile.TarInfo(name=f"{basename}.jpg")
            info.size = len(img_bytes)
            self.tar_writer.addfile(info, io.BytesIO(img_bytes))
            
            # Metadata
            meta = {
                "source_url": url,
                "safety_score": score,
                "provenance": {"worker": WORKER_ID, "version": "v2.0"}
            }
            meta_bytes = json.dumps(meta).encode('utf-8')
            meta_info = tarfile.TarInfo(name=f"{basename}.json")
            meta_info.size = len(meta_bytes)
            self.tar_writer.addfile(meta_info, io.BytesIO(meta_bytes))
            
            self.buffer_count += 1
            self.session_downloads += 1
            c_downloads_total.labels(worker_id=WORKER_ID, status="success").inc()
            
            # 4. Flush if full
            if self.buffer_count >= 1000: # Small batch for testing
                self.flush_shard(family)

        except Exception as e:
            # print(f"Error processing {url}: {e}")
            c_downloads_total.labels(worker_id=WORKER_ID, status="exception").inc()

    def run(self):
        print(f"Worker {WORKER_ID} started. Connect to Redis at {REDIS_HOST}...")
        while True:
            # Blocking pop
            task = self.redis.blpop(QUEUE_NAME, timeout=5)
            if task:
                self.process_task(task[1])
                if self.session_downloads % 10 == 0:
                    self.push_metrics()
            else:
                # Flush remaining if we timeout (end of queue)
                if self.buffer_count > 0:
                    self.flush_shard("mixed") # TODO: Handle family mixing better

if __name__ == "__main__":
    w = Worker()
    w.run()
