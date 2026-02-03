
import redis
import json
import os

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
QUEUE_NAME = "download_queue"

def feed():
    r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT)
    pipe = r.pipeline()
    print(f"Feeding 10,000 tasks to {QUEUE_NAME}...")
    
    # We do 10k for the initial test to prove stability, 100k takes longer
    # Use picsum for real bandwidth testing
    for i in range(10000):
        task = {
            "url": f"https://picsum.photos/seed/{i}/200/300",
            "family": "TestFamily",
            "genus": "TestGenus",
            "species": "TestSpecies",
            "uuid": f"bench-{i}"
        }
        pipe.rpush(QUEUE_NAME, json.dumps(task))
        
        if i % 1000 == 0:
            pipe.execute()
            print(f"Pushed {i}...")
            
    pipe.execute()
    print("Done feeding.")

if __name__ == "__main__":
    feed()
