#!/bin/bash
#SBATCH --partition=norm
#SBATCH --nodes=1
#SBATCH --ntasks=2
#SBATCH --mem=4g
#SBATCH --time=96:00:00
#SBATCH --no-requeue

export PATH=/mnt/nasapps/development/python/3.7.1/bin:$PATH
snakemake --jobname 's.{jobid}.{rulename}' -k --stats snakemake.stats --rerun-incomplete --restart-times 4 -j 300 --stats pipeline_stats.json --cluster 'sbatch {params.batch}'  >&  snakemake.log
