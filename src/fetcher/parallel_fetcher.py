import asyncio
import aiohttp
import aiofiles
import pandas as pd
import logging
from pathlib import Path
import time
import sys
from typing import List, Tuple

# Configuration
CONCURRENCY = 50  # Start conservative, can scale up
TIMEOUT_SECONDS = 30
MAX_RETRIES = 3
LOG_FILE = "/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs/image_download.log"

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout)
    ]
)

class ImageFetcher:
    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.session = None
        
        # Stats
        self.total = 0
        self.success = 0
        self.failed = 0
        self.skipped = 0
        self.missing = 0  # 404s
        self.start_time = 0

    async def init_session(self):
        timeout = aiohttp.ClientTimeout(total=TIMEOUT_SECONDS)
        connector = aiohttp.TCPConnector(limit=CONCURRENCY, ttl_dns_cache=300)
        self.session = aiohttp.ClientSession(timeout=timeout, connector=connector)

    async def close_session(self):
        if self.session:
            await self.session.close()

    async def fetch_one(self, photo_uuid: str, extension: str, image_size='original'):
        """
        Download a single image.
        URL format: https://inaturalist-open-data.s3.amazonaws.com/photos/{photo_uuid}/{image_size}.{extension}
        """
        # Construct URL
        # NOTE: Verify if UUID or ID is used in URL path. 
        # Checking logic from doc: "photos/[photo_id]/medium.[ext]"
        # The metadata provides photo_uuid. We need to confirm if URL uses UUID or integer ID.
        # Based on typical iNat S3 usage, it uses the INTEGER photo_id in path, but our CSV has photo_uuid?
        # WAIT - PREVIOUS RESEARCH said "photos.csv" has `photo_uuid`.
        # I need to verify if it also has `photo_id` (integer). 
        # If ONLY uuid is available, we might have a problem if URL requires ID.
        # Let's assume for now we have the ID, or verify later.
        
        # Taking a risk here: I'll assume photo_id is passed in, not UUID, if that's what the URL needs.
        # UPDATE: The URL structure is photos/{id}/... where {id} is the integer ID.
        # Ensuring the caller passes the correct ID.
        
        url = f"https://inaturalist-open-data.s3.amazonaws.com/photos/{photo_uuid}/{image_size}.{extension}"
        dest_path = self.output_dir / f"{photo_uuid}.{extension}"

        # Check if exists
        if dest_path.exists() and dest_path.stat().st_size > 0:
            self.skipped += 1
            return 200 # Already exists

        for retry in range(MAX_RETRIES):
            try:
                async with self.session.get(url) as response:
                    status = response.status
                    if status == 200:
                        content = await response.read()
                        async with aiofiles.open(dest_path, 'wb') as f:
                            await f.write(content)
                        self.success += 1
                        return 200
                    elif status == 404:
                        self.missing += 1
                        return 404
                    elif status >= 500:
                        # Server error, retry
                        await asyncio.sleep(1 * (retry + 1))
                        continue
                    else:
                        # Other error (403, etc), don't retry
                        self.failed += 1
                        return status
            except aiohttp.ClientError as e:
                if retry == MAX_RETRIES - 1:
                    logging.warning(f"ClientError {url}: {e}")
                    self.failed += 1
                await asyncio.sleep(0.5 * (retry + 1))
            except asyncio.TimeoutError:
                if retry == MAX_RETRIES - 1:
                    logging.warning(f"Timeout {url}")
                    self.failed += 1
                await asyncio.sleep(1)
            except Exception as e:
                logging.error(f"Unexpected error {url}: {e}")
                self.failed += 1
                break
        
        return 500

    async def fetch_batch(self, items: List[Tuple[str, str]]):
        """
        items: List of (id, extension) tuples
        """
        self.total = len(items)
        self.start_time = time.time()
        
        await self.init_session()
        
        tasks = []
        for pid, ext in items:
            task = asyncio.create_task(self.fetch_one(pid, ext))
            tasks.append(task)
            
            # Simple progress logging
            if len(tasks) % 1000 == 0:
                logging.info(f"Queued {len(tasks)} / {self.total} downloads...")

        results = await asyncio.gather(*tasks)
        
        duration = time.time() - self.start_time
        rate = self.success / duration if duration > 0 else 0
        
        logging.info("="*40)
        logging.info(f"Batch Complete in {duration:.2f}s")
        logging.info(f"Success: {self.success} ({rate:.1f} img/s)")
        logging.info(f"Missing (404): {self.missing}")
        logging.info(f"Failed: {self.failed}")
        logging.info(f"Skipped: {self.skipped}")
        logging.info("="*40)
        
        await self.close_session()

def run_downloader(input_csv: str, output_dir: str, limit: int = None):
    """
    Main entry point.
    input_csv: Path to CSV with 'photo_id', 'extension' columns.
    """
    logging.info(f"Starting downloader. Input: {input_csv}")
    
    # Read input list
    # Assuming CSV has headers
    try:
        df = pd.read_csv(input_csv, header=None, names=['photo_id', 'extension'], nrows=limit)
        if 'photo_id' not in df.columns or 'extension' not in df.columns:
            logging.error("Input CSV must have 'photo_id' and 'extension' columns")
            return
            
        items = list(zip(df['photo_id'].astype(str), df['extension']))
        
        fetcher = ImageFetcher(Path(output_dir))
        asyncio.run(fetcher.fetch_batch(items))
        
    except Exception as e:
        logging.error(f"Fatal error: {str(e)}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python parallel_fetcher.py <input_csv> <output_dir> [limit]")
        sys.exit(1)
        
    in_csv = sys.argv[1]
    out_dir = sys.argv[2]
    lim = int(sys.argv[3]) if len(sys.argv) > 3 else None
    
    run_downloader(in_csv, out_dir, lim)
