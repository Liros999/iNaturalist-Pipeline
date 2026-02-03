#!/bin/bash
#SBATCH --job-name=inat_benchmark
#SBATCH --output=/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs/benchmark_%j.log
#SBATCH --error=/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs/benchmark_%j.err
#SBATCH --time=02:00:00
#SBATCH --mem=16G
#SBATCH --cpus-per-task=8
#SBATCH --partition=itaym-pool

# Run the rigorous download benchmark

cd /groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale

# Activate environment with boto3/aiohttp
# Use default python where we installed packages via pip --user
export PATH=$PATH:/groups/itay_mayrose/alongonda/bin
# No conda activate needed


# Ensure target list exists
if [ ! -f "benchmark_targets.csv" ]; then
    echo "Error: benchmark_targets.csv not found!"
    exit 1
fi

echo "Starting Benchmark at $(date)"
python benchmark_runner.py
echo "Benchmark Complete at $(date)"
