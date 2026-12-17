#!/usr/bin/env bash
# Intended to run on the lab server via check.py, with no sudo and no file writes.
set -eo pipefail
export LC_ALL=C
expected=${1:--}
project=${2:--}
user=$(id -un)
printf 'SSH OK  user=%s  home=%s\n' "$user" "$HOME"
if [[ $expected != - && $user != "$expected" ]]; then
    echo 'STOP  unexpected login account' >&2
    exit 10
fi
if [[ $user == root || $HOME != "/home/$user" ]]; then
    echo 'STOP  use your own lab account' >&2
    exit 10
fi
if ! command -v lab-check >/dev/null || ! lab-check --quiet; then
    echo 'STOP  storage identity or quota check failed, do not write' >&2
    exit 11
fi
if [[ ! -w $HOME || ! -d /mnt/lab/users/$user/cache || ! -w /mnt/lab/users/$user/cache ]]; then
    echo 'STOP  home or personal cache is unavailable' >&2
    exit 11
fi
echo 'STORAGE OK  lab-check, home and private cache'
if [[ $project != - ]]; then
    if [[ ! $project =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$ ]]; then exit 12; fi
    dest="/mnt/lab/projects/$project/$user"
    if [[ ! -d $dest || ! -w $dest || ! -x $dest || $(realpath -e -- "$dest") != "$dest" ]]; then
        echo 'STOP  project path missing, redirected or not writable' >&2
        exit 12
    fi
    printf 'PROJECT OK  %s\n' "$dest"
fi
if ! command -v lab-run >/dev/null ||
   ! source /opt/miniforge3/etc/profile.d/lab-conda.sh ||
   [[ $CONDA_ENVS_PATH != "$HOME/.conda/envs" || $CONDA_PKGS_DIRS != "$HOME/.conda/pkgs" ]] ||
   ! version=$(conda --version); then
    echo 'STOP  lab-run or private Conda configuration unavailable' >&2
    exit 13
fi
printf 'CONDA OK  %s\n' "$version"
if ! devices=$(nvidia-smi --query-gpu=index,name,driver_version,memory.total,memory.used,utilization.gpu --format=csv); then
    printf '%s\n' "$devices" >&2
    echo 'STOP  GPU query failed. SSH and storage checks already passed.' >&2
    exit 14
fi
printf '%s\n' "$devices"
count=$(awk -F, '$1 ~ /^[0-9]+$/ {n++} END {print n+0}' <<< "$devices")
if [[ $count != 2 ]]; then
    echo 'STOP  expected two visible GPUs, ask the administrator to verify' >&2
    exit 14
fi
echo 'READY  checks passed. No GPU has been reserved and no job has started.'
