#!/usr/bin/env python3
"""Load GBIF URLs into Redis queue."""
import redis
import csv
import json
import os

# Connect to Redis (assuming localhost:6379 as per plan)
r = redis.Redis(host='localhost', port=6379, decode_responses=True)

# Clear existing queue
r.delete('angiospermae:pending')

INPUT_FILE = 'gbif_angiospermae.csv'

# Validation: Check if input file exists
if not os.path.exists(INPUT_FILE):
    print(f"ERROR: {INPUT_FILE} not found. Please ensure the dataset is present.")
    exit(1)

# Load from your GBIF CSV
with open(INPUT_FILE, 'r') as f:
    reader = csv.DictReader(f)
    batch = []
    count = 0
    
    for row in reader:
        # Create job with ALL required fields
        job = {
            'url': row.get('image_url', ''), # Use .get to be safe, but goal implies strict schema
            'gbif_id': row.get('gbif_id', ''),
            'family': row.get('family', ''),
            'genus': row.get('genus', ''),
            'species': row.get('species', ''),
            'lat': row.get('latitude', ''),
            'lon': row.get('longitude', ''),
            'date': row.get('event_date', ''),
            'photographer': row.get('recorded_by', ''),
            'license': row.get('license', '')
        }
        
        # Validation: Skip empty URLs
        if not job['url']:
            continue

        batch.append(json.dumps(job))
        count += 1
        
        # Push in batches of 10000
        if len(batch) >= 10000:
            r.rpush('angiospermae:pending', *batch)
            batch = []
            print(f"Loaded {count:,} jobs")
    
    # Push remaining
    if batch:
        r.rpush('angiospermae:pending', *batch)
    
    print(f"Total loaded: {count:,}")
    print(f"Queue length: {r.llen('angiospermae:pending'):,}")
