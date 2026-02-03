#!/bin/bash
#SBATCH --job-name=inat_gen_targets
#SBATCH --output=/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs/prep_%j.log
#SBATCH --error=/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs/prep_%j.err
#SBATCH --time=02:00:00
#SBATCH --mem=16G
#SBATCH --cpus-per-task=4
#SBATCH --partition=itaym-pool

# Exact replica of environment setup from run_analysis.sh (which is working)
cd /groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale

source /groups/itay_mayrose/alongonda/.bashrc
conda activate sam2

echo "Starting target generation at $(date)"
python generate_targets.py
echo "Completed at $(date)"
