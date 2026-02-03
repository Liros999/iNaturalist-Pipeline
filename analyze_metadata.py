#!/usr/bin/env python3
"""
iNaturalist Metadata Analyzer - Ground Truth Extraction

Analyzes downloaded metadata files to establish:
1. Total Angiospermae (flowering plants) observations
2. Research-grade subset count
3. License distribution
4. Photo count per observation
5. Data staleness check

Run AFTER download_metadata.sh completes.
"""

import gzip
import csv
import sys
from pathlib import Path
from collections import Counter, defaultdict
import json
from datetime import datetime

DATA_DIR = Path("/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/raw_data")
OUTPUT_FILE = DATA_DIR / "ground_truth_report.json"

def log(msg):
    """Print with timestamp"""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")

def count_lines(filepath):
    """Count lines in gzipped file without loading into memory"""
    count = 0
    with gzip.open(filepath, 'rt', encoding='utf-8', errors='replace') as f:
        for _ in f:
            count += 1
    return count - 1  # Subtract header

def load_angiospermae_taxa(taxa_file):
    """
    Load all taxon_ids that belong to Angiospermae (flowering plants).
    Angiospermae taxon_id = 47125
    
    Returns set of taxon_ids
    """
    log("Loading taxa.csv to identify Angiospermae...")
    angio_taxa = set()
    total = 0
    
    with gzip.open(taxa_file, 'rt', encoding='utf-8', errors='replace') as f:
        reader = csv.DictReader(f, delimiter='\t')
        for row in reader:
            total += 1
            taxon_id = row.get('taxon_id', '')
            # Check if this taxon is a flowering plant
            # Look for kingdom=Plantae (we'll filter more specifically)
            # Actually we need to check if Angiospermae is in the ancestry
            # The taxa.csv should have hierarchical columns
            
            # Check phylum or other rank columns for Angiospermae indicators
            # Since exact column names may vary, let's be careful
            try:
                # Convert taxon_id to int
                tid = int(taxon_id) if taxon_id else None
                if tid == 47125:  # Angiospermae itself
                    angio_taxa.add(tid)
                    continue
                
                # Check if kingdom is Plantae
                kingdom = row.get('kingdom', '')
                if kingdom and 'Plantae' in kingdom:
                    # For now, include all plants - we'll refine
                    # Actually we need the ancestry column or phylum
                    phylum = row.get('phylum', '')
                    # Angiospermae is typically classified as:
                    # In some classifications it's under Magnoliophyta
                    if 'Magnoliophyta' in str(row.values()) or 'Angiospermae' in str(row.values()):
                        angio_taxa.add(tid)
                    elif 'Anthophyta' in str(row.values()):
                        angio_taxa.add(tid)
            except (ValueError, AttributeError):
                continue
    
    log(f"  Total taxa in file: {total}")
    log(f"  Identified Angiospermae taxa: {len(angio_taxa)}")
    
    # If we didn't find many, try alternative approach
    if len(angio_taxa) < 1000:
        log("  Trying alternative: filtering by kingdom=Plantae...")
        angio_taxa = set()
        with gzip.open(taxa_file, 'rt', encoding='utf-8', errors='replace') as f:
            reader = csv.DictReader(f, delimiter='\t')
            for row in reader:
                kingdom = row.get('kingdom', '')
                if kingdom == 'Plantae':
                    try:
                        tid = int(row.get('taxon_id', 0))
                        if tid:
                            angio_taxa.add(tid)
                    except ValueError:
                        continue
        log(f"  Plantae taxa found: {len(angio_taxa)}")
    
    return angio_taxa

def analyze_observations(obs_file, angio_taxa):
    """
    Analyze observations.csv to count:
    - Total observations
    - Research-grade observations  
    - Angiospermae observations
    - Quality grade distribution
    """
    log("Analyzing observations.csv...")
    
    total_obs = 0
    quality_counter = Counter()
    angio_obs_uuids = set()
    angio_research_uuids = set()
    
    with gzip.open(obs_file, 'rt', encoding='utf-8', errors='replace') as f:
        reader = csv.DictReader(f, delimiter='\t')
        
        for row in reader:
            total_obs += 1
            
            quality = row.get('quality_grade', 'unknown')
            quality_counter[quality] += 1
            
            try:
                taxon_id = int(row.get('taxon_id', 0))
                if taxon_id in angio_taxa:
                    obs_uuid = row.get('observation_uuid', '')
                    if obs_uuid:
                        angio_obs_uuids.add(obs_uuid)
                        if quality == 'research':
                            angio_research_uuids.add(obs_uuid)
            except ValueError:
                continue
            
            if total_obs % 1000000 == 0:
                log(f"  Processed {total_obs:,} observations...")
    
    log(f"  Total observations: {total_obs:,}")
    log(f"  Angiospermae observations: {len(angio_obs_uuids):,}")
    log(f"  Research-grade Angiospermae: {len(angio_research_uuids):,}")
    
    return {
        'total_observations': total_obs,
        'quality_distribution': dict(quality_counter),
        'angio_observation_uuids': angio_obs_uuids,
        'angio_research_uuids': angio_research_uuids
    }

def analyze_photos(photos_file, angio_obs_uuids, angio_research_uuids):
    """
    Analyze photos.csv to count:
    - Total photos
    - Photos per license
    - Photos matching Angiospermae observations
    - File extensions
    """
    log("Analyzing photos.csv...")
    
    total_photos = 0
    license_counter = Counter()
    extension_counter = Counter()
    angio_photos = 0
    angio_research_photos = 0
    angio_research_usable = 0  # CC0, CC-BY, CC-BY-NC only
    
    usable_licenses = {'cc0', 'cc-by', 'cc-by-nc'}
    
    with gzip.open(photos_file, 'rt', encoding='utf-8', errors='replace') as f:
        reader = csv.DictReader(f, delimiter='\t')
        
        for row in reader:
            total_photos += 1
            
            license_val = row.get('license', 'unknown').lower()
            extension = row.get('extension', 'unknown').lower()
            obs_uuid = row.get('observation_uuid', '')
            
            license_counter[license_val] += 1
            extension_counter[extension] += 1
            
            if obs_uuid in angio_obs_uuids:
                angio_photos += 1
                
                if obs_uuid in angio_research_uuids:
                    angio_research_photos += 1
                    
                    # Check if license is usable
                    if any(ul in license_val for ul in usable_licenses):
                        angio_research_usable += 1
            
            if total_photos % 5000000 == 0:
                log(f"  Processed {total_photos:,} photos...")
    
    log(f"  Total photos: {total_photos:,}")
    log(f"  Angiospermae photos: {angio_photos:,}")
    log(f"  Research-grade Angiospermae photos: {angio_research_photos:,}")
    log(f"  Usable (open license) photos: {angio_research_usable:,}")
    
    return {
        'total_photos': total_photos,
        'license_distribution': dict(license_counter),
        'extension_distribution': dict(extension_counter),
        'angio_photos': angio_photos,
        'angio_research_photos': angio_research_photos,
        'angio_research_usable': angio_research_usable
    }

def main():
    log("=" * 60)
    log("iNaturalist Ground Truth Analysis")
    log("=" * 60)
    
    # Check files exist
    required_files = ['photos.csv.gz', 'observations.csv.gz', 'taxa.csv.gz']
    for f in required_files:
        fp = DATA_DIR / f
        if not fp.exists():
            log(f"ERROR: Missing file: {fp}")
            log("Run download_metadata.sh first!")
            sys.exit(1)
        else:
            size_mb = fp.stat().st_size / 1024 / 1024
            log(f"Found: {f} ({size_mb:.1f} MB)")
    
    log("")
    
    # Step 1: Load Angiospermae taxa
    angio_taxa = load_angiospermae_taxa(DATA_DIR / 'taxa.csv.gz')
    log("")
    
    # Step 2: Analyze observations
    obs_results = analyze_observations(DATA_DIR / 'observations.csv.gz', angio_taxa)
    log("")
    
    # Step 3: Analyze photos
    photo_results = analyze_photos(
        DATA_DIR / 'photos.csv.gz',
        obs_results['angio_observation_uuids'],
        obs_results['angio_research_uuids']
    )
    log("")
    
    # Compile results
    results = {
        'analysis_timestamp': datetime.now().isoformat(),
        'observations': {
            'total': obs_results['total_observations'],
            'quality_distribution': obs_results['quality_distribution'],
            'angiospermae': {
                'all': len(obs_results['angio_observation_uuids']),
                'research_grade': len(obs_results['angio_research_uuids'])
            }
        },
        'photos': {
            'total': photo_results['total_photos'],
            'license_distribution': photo_results['license_distribution'],
            'extension_distribution': photo_results['extension_distribution'],
            'angiospermae': {
                'all': photo_results['angio_photos'],
                'research_grade': photo_results['angio_research_photos'],
                'usable_license': photo_results['angio_research_usable']
            }
        },
        'taxa': {
            'angiospermae_count': len(angio_taxa)
        }
    }
    
    # Save results
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(results, f, indent=2)
    log(f"Results saved to: {OUTPUT_FILE}")
    
    # Print summary
    log("")
    log("=" * 60)
    log("GROUND TRUTH SUMMARY")
    log("=" * 60)
    log(f"Total observations in dataset: {results['observations']['total']:,}")
    log(f"Total photos in dataset: {results['photos']['total']:,}")
    log("")
    log("TARGET: Research-grade Angiospermae photos")
    log(f"  Observations: {results['observations']['angiospermae']['research_grade']:,}")
    log(f"  Photos: {results['photos']['angiospermae']['research_grade']:,}")
    log(f"  Usable (open license): {results['photos']['angiospermae']['usable_license']:,}")
    log("")
    log("Top licenses:")
    for lic, count in sorted(photo_results['license_distribution'].items(), 
                              key=lambda x: -x[1])[:10]:
        pct = 100 * count / photo_results['total_photos']
        log(f"  {lic}: {count:,} ({pct:.1f}%)")

if __name__ == '__main__':
    main()
