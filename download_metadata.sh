#!/bin/bash
#SBATCH --job-name=inat_metadata_download
#SBATCH --output=/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs/download_%j.log
#SBATCH --error=/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs/download_%j.err
#SBATCH --time=08:00:00
#SBATCH --mem=8G
#SBATCH --cpus-per-task=4
#SBATCH --partition=itaym-pool

# iNaturalist Metadata Download Script
# Downloads all metadata files needed for ground truth analysis
# 
# VERIFIED FILE SIZES (as of 2026-02-01):
#   photos.csv.gz:       16.7 GB
#   observations.csv.gz: 10.9 GB  
#   taxa.csv.gz:          39 MB
#   TOTAL:              ~27.6 GB

set -e  # Exit on error

DATA_DIR="/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/raw_data"
LOG_FILE="${DATA_DIR}/download_log.txt"

mkdir -p "${DATA_DIR}"
mkdir -p "/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs"

echo "=== iNaturalist Metadata Download ===" | tee "${LOG_FILE}"
echo "Start time: $(date)" | tee -a "${LOG_FILE}"
echo "Download directory: ${DATA_DIR}" | tee -a "${LOG_FILE}"
echo "Expected total size: ~27.6 GB" | tee -a "${LOG_FILE}"
echo "" | tee -a "${LOG_FILE}"

# S3 bucket base URL (files are at root, NOT in metadata/ folder)
BASE_URL="https://inaturalist-open-data.s3.amazonaws.com"

# Files to download with estimated sizes
declare -A FILES
FILES["photos.csv.gz"]="16.7G"
FILES["observations.csv.gz"]="10.9G"
FILES["taxa.csv.gz"]="39M"

# Download each file
for FILENAME in "${!FILES[@]}"; do
    EXPECTED_SIZE="${FILES[$FILENAME]}"
    URL="${BASE_URL}/${FILENAME}"
    FILEPATH="${DATA_DIR}/${FILENAME}"
    
    echo "Downloading: ${FILENAME} (expected: ${EXPECTED_SIZE})" | tee -a "${LOG_FILE}"
    echo "  URL: ${URL}" | tee -a "${LOG_FILE}"
    
    # Check if already exists with correct size
    if [ -f "${FILEPATH}" ] && [ $(stat -c%s "${FILEPATH}") -gt 1000000 ]; then
        SIZE=$(ls -lh "${FILEPATH}" | awk '{print $5}')
        echo "  Already exists with size: ${SIZE} - SKIPPING" | tee -a "${LOG_FILE}"
        echo "" | tee -a "${LOG_FILE}"
        continue
    fi
    
    # Measure download time
    START=$(date +%s)
    
    # Use wget with progress bar, retry, and continue
    wget --progress=dot:giga --tries=5 --timeout=120 --continue \
        -O "${FILEPATH}" \
        "${URL}" 2>&1 | tee -a "${LOG_FILE}"
    
    WGET_EXIT=$?
    END=$(date +%s)
    DURATION=$((END - START))
    
    if [ $WGET_EXIT -ne 0 ]; then
        echo "  ERROR: wget exited with code ${WGET_EXIT}" | tee -a "${LOG_FILE}"
    fi
    
    # Check file size
    if [ -f "${FILEPATH}" ]; then
        SIZE=$(ls -lh "${FILEPATH}" | awk '{print $5}')
        SIZE_BYTES=$(stat -c%s "${FILEPATH}")
        
        echo "  Size: ${SIZE} (${SIZE_BYTES} bytes)" | tee -a "${LOG_FILE}"
        echo "  Duration: ${DURATION} seconds" | tee -a "${LOG_FILE}"
        
        # Calculate speed
        if [ $DURATION -gt 0 ]; then
            SPEED_MB=$((SIZE_BYTES / DURATION / 1024 / 1024))
            echo "  Speed: ${SPEED_MB} MB/s" | tee -a "${LOG_FILE}"
        fi
    else
        echo "  ERROR: File not created!" | tee -a "${LOG_FILE}"
    fi
    
    echo "" | tee -a "${LOG_FILE}"
done

# Verify downloads
echo "=== Verifying Downloads ===" | tee -a "${LOG_FILE}"
ALL_OK=true

for FILENAME in "${!FILES[@]}"; do
    FILEPATH="${DATA_DIR}/${FILENAME}"
    
    if [ -f "${FILEPATH}" ]; then
        SIZE=$(stat -c%s "${FILEPATH}")
        
        # Check if file is too small (indicates failed download)
        if [ $SIZE -lt 1000000 ]; then
            echo "✗ ${FILENAME}: TOO SMALL (${SIZE} bytes) - likely failed!" | tee -a "${LOG_FILE}"
            ALL_OK=false
        else
            # Test gzip integrity
            if gzip -t "${FILEPATH}" 2>/dev/null; then
                SIZE_H=$(ls -lh "${FILEPATH}" | awk '{print $5}')
                echo "✓ ${FILENAME}: Valid gzip (${SIZE_H})" | tee -a "${LOG_FILE}"
            else
                echo "✗ ${FILENAME}: CORRUPT gzip!" | tee -a "${LOG_FILE}"
                ALL_OK=false
            fi
        fi
    else
        echo "✗ ${FILENAME}: MISSING!" | tee -a "${LOG_FILE}"
        ALL_OK=false
    fi
done

# Summary
echo "" | tee -a "${LOG_FILE}"
echo "=== Download Summary ===" | tee -a "${LOG_FILE}"
echo "End time: $(date)" | tee -a "${LOG_FILE}"
echo "" | tee -a "${LOG_FILE}"
echo "Files:" | tee -a "${LOG_FILE}"
ls -lh "${DATA_DIR}"/*.gz 2>/dev/null | tee -a "${LOG_FILE}"
echo "" | tee -a "${LOG_FILE}"
echo "Total size:" | tee -a "${LOG_FILE}"
du -sh "${DATA_DIR}" | tee -a "${LOG_FILE}"

if [ "$ALL_OK" = true ]; then
    echo "" | tee -a "${LOG_FILE}"
    echo "=== ALL DOWNLOADS SUCCESSFUL ===" | tee -a "${LOG_FILE}"
    exit 0
else
    echo "" | tee -a "${LOG_FILE}"
    echo "=== SOME DOWNLOADS FAILED - CHECK ABOVE ===" | tee -a "${LOG_FILE}"
    exit 1
fi
