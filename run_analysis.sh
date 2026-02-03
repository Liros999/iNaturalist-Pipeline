#!/bin/bash
#SBATCH --job-name=inat_analyze
#SBATCH --output=/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs/analyze_%j.log
#SBATCH --error=/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs/analyze_%j.err
#SBATCH --time=04:00:00
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4
#SBATCH --partition=itaym-pool

# Run metadata analysis after download completes
# Requires more memory due to large CSV joins

cd /groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale

# Activate Python environment if needed
source /groups/itay_mayrose/alongonda/.bashrc
conda activate sam2

echo "Starting metadata analysis at $(date)"
python analyze_metadata.py
echo "Completed at $(date)"
