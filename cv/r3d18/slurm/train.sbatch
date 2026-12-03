#!/bin/bash
#SBATCH --job-name=r3d18_finetune
#SBATCH --partition=<PARTITION>
#SBATCH --account=<ACCOUNT>
#SBATCH --gres=gpu:<GPU_TYPE>:1
#SBATCH --cpus-per-task=<CPUS>
#SBATCH --mem=<MEM>G
#SBATCH --time=<DD-HH:MM:SS>
#SBATCH --output=<CV_WORK_DIR>/slurm/%x_%j.out
#SBATCH --error=<CV_WORK_DIR>/slurm/%x_%j.err

set -euo pipefail

source <PATH_TO_VENV>/bin/activate
export CV_DATA_ROOT=<CV_DATA_ROOT>
export CV_WORK_DIR=<CV_WORK_DIR>

cd "${SLURM_SUBMIT_DIR}"
python -m r3d18.train --config config.yaml
