#!/bin/bash
#SBATCH --job-name=exact_count
#SBATCH --output=logs/exact_count_%j.log
#SBATCH --error=logs/exact_count_%j.log
#SBATCH --time=12:00:00
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4
#SBATCH --partition=power-general-shared-pool
#SBATCH --qos=public

cd /groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale

echo "Starting Exact Count..."
/groups/itay_mayrose/alongonda/bin/python3 src/python_utils/count_exact_images.py
