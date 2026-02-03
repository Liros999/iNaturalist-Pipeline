import boto3
import botocore
import sys
import os
import time
import pandas as pd
import logging
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from botocore.config import Config

# Configuration
CONCURRENCY = 50
BUCKET_NAME = "inaturalist-open-data"
LOG_FILE = "/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs/boto3_download.log"

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout)
    ]
)

class BotoFetcher:
    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Optimized S3 client
        # Optimized S3 client
        from botocore import UNSIGNED
        config = Config(
            max_pool_connections=CONCURRENCY,
            retries={'max_attempts': 3, 'mode': 'standard'},
            signature_version=UNSIGNED
        )
        # Random access (unsigned)
        self.s3 = boto3.client('s3', config=config, region_name='us-east-1')
        # self.s3.meta.events.register removed

        # Stats
        self.success = 0
        self.failed = 0
        self.skipped = 0
        self.missing = 0
        
    def fetch_one(self, args):
        pid, ext = args
        key = f"photos/{pid}/original.{ext}"
        dest_path = self.output_dir / f"{pid}.{ext}"
        
        if dest_path.exists() and dest_path.stat().st_size > 0:
            self.skipped += 1
            return
            
        try:
            self.s3.download_file(BUCKET_NAME, key, str(dest_path))
            self.success += 1
        except botocore.exceptions.ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == "404":
                self.missing += 1
            else:
                self.failed += 1
        except Exception as e:
            self.failed += 1

    def run(self, items):
        start_time = time.time()
        logging.info(f"Starting boto3 download for {len(items)} items using {CONCURRENCY} threads...")
        
        with ThreadPoolExecutor(max_workers=CONCURRENCY) as executor:
            # Submit all tasks
            # For progress, we could use as_completed but let's keep it simple for now or map
            results = list(executor.map(self.fetch_one, items))
            
        duration = time.time() - start_time
        rate = self.success / duration if duration > 0 else 0
        
        logging.info("="*40)
        logging.info(f"Boto3 Batch Complete in {duration:.2f}s")
        logging.info(f"Success: {self.success} ({rate:.1f} img/s)")
        logging.info(f"Missing (404): {self.missing}")
        logging.info(f"Failed: {self.failed}")
        logging.info(f"Skipped: {self.skipped}")
        logging.info("="*40)

def run_downloader(input_csv: str, output_dir: str, limit: int = None):
    try:
        df = pd.read_csv(input_csv, header=None, names=['photo_id', 'extension'], nrows=limit)
        items = list(zip(df['photo_id'].astype(str), df['extension']))
        
        fetcher = BotoFetcher(Path(output_dir))
        fetcher.run(items)
        
    except Exception as e:
        logging.error(f"Fatal error: {str(e)}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python boto3_fetcher.py <input_csv> <output_dir> [limit]")
        sys.exit(1)
        
    in_csv = sys.argv[1]
    out_dir = sys.argv[2]
    lim = int(sys.argv[3]) if len(sys.argv) > 3 else None
    
    run_downloader(in_csv, out_dir, lim)
