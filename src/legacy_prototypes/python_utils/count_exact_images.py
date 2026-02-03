import gzip
import csv
import sys
import os

# Paths
TAXA_FILE = "raw_data/taxa.csv.gz"
OBS_FILE = "raw_data/observations.csv.gz"
PHOTOS_FILE = "raw_data/photos.csv.gz"

# Constants
ANGIOSPERM_NAME = "Angiospermae"
TARGET_QUALITY = "research"

csv.field_size_limit(sys.maxsize)

def main():
    print("=== Stage 1: Identifying Angiosperm Taxa IDs ===")
    angiosperm_ids = set()
    angiosperm_root_id = None
    
    # 1. Find Root ID and Build Ancestry
    try:
        with gzip.open(TAXA_FILE, 'rt') as f:
            reader = csv.DictReader(f, delimiter='\t')
            for row in reader:
                if row['name'] == ANGIOSPERM_NAME and row['rank'] in ['phylum', 'subphylum', 'class', 'clade']: 
                     angiosperm_root_id = row['taxon_id']
                     print(f"Found {ANGIOSPERM_NAME} ID: {angiosperm_root_id} Rank: {row['rank']}")
                     break
    except Exception as e:
        print(f"Error reading root ID: {e}")
        return

    if not angiosperm_root_id:
        print(f"CRITICAL: Could not find {ANGIOSPERM_NAME} in taxa file.")
        return
    
    # Second pass: Collect all descendants
    print("Collecting descendants...")
    with gzip.open(TAXA_FILE, 'rt') as f:
        reader = csv.DictReader(f, delimiter='\t')
        count = 0
        for row in reader:
            # Check ancestry field (format: "48460/47126/211194")
            if angiosperm_root_id and (f"/{angiosperm_root_id}/" in row['ancestry'] or row['taxon_id'] == angiosperm_root_id):
                angiosperm_ids.add(row['taxon_id'])
            
            count += 1
            if count % 200000 == 0:
                print(f"Scanned {count} taxa...", flush=True)

    print(f"Total Angiosperm Taxa Found: {len(angiosperm_ids)}")

    print("\n=== Stage 2: Collecting Valid Observation UUIDs ===")
    valid_obs_uuids = set()
    try:
        with gzip.open(OBS_FILE, 'rt') as f:
            reader = csv.DictReader(f, delimiter='\t')
            count = 0
            for row in reader:
                if row['quality_grade'] == TARGET_QUALITY:
                    if row['taxon_id'] in angiosperm_ids:
                        valid_obs_uuids.add(row['observation_uuid'])
                count += 1
                if count % 1000000 == 0:
                    print(f"Scanned {count} obs. Valid found: {len(valid_obs_uuids)}", flush=True)
    except Exception as e:
        print(f"Error reading observations: {e}")
        return

    print(f"Total Research Grade Angiosperm Observations: {len(valid_obs_uuids)}")

    print("\n=== Stage 3: Counting Exact Images ===")
    image_count = 0
    try:
        with gzip.open(PHOTOS_FILE, 'rt') as f:
            reader = csv.DictReader(f, delimiter='\t')
            count = 0
            for row in reader:
                if row['observation_uuid'] in valid_obs_uuids:
                    image_count += 1
                count += 1
                if count % 1000000 == 0:
                    print(f"Scanned {count} photos. Matches: {image_count}", flush=True)
    except Exception as e:
        print(f"Error reading photos: {e}")
        return

    print(f"\n****** FINAL COUNT ******")
    print(f"Total Images: {image_count}")
    
    # Save result to file
    with open("final_image_count.txt", "w") as out:
        out.write(str(image_count))

if __name__ == "__main__":
    main()
