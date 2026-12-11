#!/bin/bash -l
# Run the three account versions used in the paper, then the figures.
#
#   sbatch hpc/run_accounts.sbatch          (submit from the repository root)
#
# Edit the partition, account and paths for your cluster. Set SEEA_BASE (and,
# if your folders differ from the default layout, LULC_DIR / BOUND_DIR /
# SEEA_OUT) before submitting, e.g.
#   export SEEA_BASE=/path/to/data
#SBATCH --job-name=seea_accounts
#SBATCH --time=08:00:00
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64gb
#SBATCH -o logs/seea_%j.out
#SBATCH -e logs/seea_%j.err
# logs/ must exist before submitting (SLURM opens these files first):
#   mkdir -p logs
# Add your cluster's partition if it has no default, e.g.  sbatch -p msismall ...
set -euo pipefail

cd "${SLURM_SUBMIT_DIR:-$(pwd)}"
mkdir -p logs

# conda environment: the one from environment.yml, or any existing one with
# the same packages, e.g.  sbatch --export=ALL,CONDA_ENV=myenv ...
set +u
module load conda 2>/dev/null || true
eval "$(conda shell.bash hook)"
conda activate "${CONDA_ENV:-senegal-seea}"
set -u
export PROJ_LIB=$(python -c "import pyproj; print(pyproj.datadir.get_data_dir())")
export GDAL_DATA=$CONDA_PREFIX/share/gdal

OUT=${SEEA_OUT:-${SEEA_BASE:-$(pwd)/data}/outputs}
mkdir -p "$OUT"

run () {
  local label=$1; shift
  echo "===== $label  $(date)"
  # each run writes to its own, emptied folder: no file from another run or
  # price mode can be left behind in it
  rm -rf "$OUT/seea_accounts_${label}"
  env SEEA_ACCOUNTS_DIR="$OUT/seea_accounts_${label}" "$@" \
      python -u scripts/seea_accounts_all_scales.py 2>&1 | tee "logs/seea_${label}.log"
}
run constant    PRICE_MODE=constant GRASS_AS_AG=1     # headline account
run current     PRICE_MODE=current  GRASS_AS_AG=1     # current prices (GDP deflator)
run grass_other PRICE_MODE=constant GRASS_AS_AG=0     # Section 4.4 sensitivity

echo "===== figures  $(date)"
ACC_DIR="$OUT/seea_accounts_constant" FIG_TITLES=0 \
  python -u scripts/figures.py 2>&1 | tee logs/figures.log
echo "===== comparison with the published tables  $(date)"
python -u tools/compare_results.py "$OUT" 2>&1 | tee logs/compare.log || true
echo "===== done  $(date)"
