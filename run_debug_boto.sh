#!/bin/bash
#SBATCH --job-name=debug_boto
#SBATCH --output=/groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale/logs/debug_boto_%j.log
#SBATCH --time=00:10:00
#SBATCH --mem=4G
#SBATCH --partition=itaym-pool

cd /groups/itay_mayrose/leardistel/[Pipeline]iNaturalist_Scale
export PATH=$PATH:/groups/itay_mayrose/alongonda/bin

python debug_boto.py
