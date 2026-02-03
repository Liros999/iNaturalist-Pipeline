import asyncio
import aiohttp
import aiofiles
import pandas as pd
import logging
import time
import sys
import uvloop
from pathlib import Path

# INSTALL UVLOOP
asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())

# OPTIMIZED CONFIGURATION
CONCURRENCY = 100  # SAFE parallel connections (was 500)
LIMIT_PER_HOST = 100
TIMEOUT_TOTAL = 60
TIMEOUT_SOCK_CONNECT = 10
TIMEOUT_SOCK_READ = 30
LOG_FILE = "/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs/optimized_download.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout)
    ]
)

class OptimizedFetcher:
    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.session = None
        self.success = 0
        self.failed = 0
        self.start_time = 0

    async def init_session(self):
        # Aggressive TCP Connector
        connector = aiohttp.TCPConnector(
            limit=CONCURRENCY, 
            limit_per_host=LIMIT_PER_HOST,
            ttl_dns_cache=3600,  # Cache DNS for 1 hour
            keepalive_timeout=30
        )
        timeout = aiohttp.ClientTimeout(
            total=TIMEOUT_TOTAL, 
            sock_connect=TIMEOUT_SOCK_CONNECT, 
            sock_read=TIMEOUT_SOCK_READ
        )
        # Skip cookie jar for speed (stateless)
        self.session = aiohttp.ClientSession(
            connector=connector, 
            timeout=timeout, 
            trust_env=True,
            cookie_jar=aiohttp.DummyCookieJar() 
        )

    async def close_session(self):
        if self.session:
            await self.session.close()

    async def download_file(self, pid, ext):
        url = f"https://inaturalist-open-data.s3.amazonaws.com/photos/{pid}/original.{ext}"
        dest = self.output_dir / f"{pid}.{ext}"
        
        try:
            async with self.session.get(url) as response:
                if response.status == 200:
                    # Optimized writer (chunked)
                    async with aiofiles.open(dest, 'wb') as f:
                        async for chunk in response.content.iter_chunked(65536): # 64KB chunks
                            await f.write(chunk)
                    self.success += 1
                else:
                    self.failed += 1
        except Exception:
            self.failed += 1

    async def run_batch(self, items):
        self.start_time = time.time()
        await self.init_session()
        
        # Massive Gather
        tasks = [self.download_file(pid, ext) for pid, ext in items]
        await asyncio.gather(*tasks)
        
        await self.close_session()
        
        duration = time.time() - self.start_time
        rate = self.success / duration if duration > 0 else 0
        logging.info(f"OPTIMIZED BATCH: Success={self.success} Failed={self.failed} in {duration:.2f}s ({rate:.1f} img/s)")

def run_downloader(input_csv: str, output_dir: str, limit: int = None):
    try:
        df = pd.read_csv(input_csv, header=None, names=['photo_id', 'extension'], nrows=limit)
        items = list(zip(df['photo_id'].astype(str), df['extension']))
        
        fetcher = OptimizedFetcher(Path(output_dir))
        asyncio.run(fetcher.run_batch(items))
        
    except Exception as e:
        logging.error(f"Fatal error: {str(e)}")

if __name__ == "__main__":
    run_downloader(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv)>3 else None)
