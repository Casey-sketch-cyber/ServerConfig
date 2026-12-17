#!/usr/bin/env bash
# 本地可预演。--check 和 --run 在实验室服务器的项目代码目录中使用。
set -euo pipefail
usage() {
    printf '%s\n' '用法  bash train.sh [--check|--run] GPU PROJECT DATASET VERSION ENV SCRIPT' \
                  '示例  bash train.sh 0 typhoon typhoon v1 typhoon train.py'
}
fail() { printf '停止  %s\n' "$*" >&2; exit 1; }
mode=preview
case ${1:-} in
    -h|--help) usage; exit 0 ;;
    --check|--run) mode=$1; shift ;;
esac
[[ $# == 6 ]] || { usage >&2; exit 2; }
gpu=$1 project=$2 dataset=$3 version=$4 env_name=$5 script=$6
set --
[[ $gpu == 0 || $gpu == 1 ]] || fail '卡号只能是 0 或 1'
for name in "$project" "$dataset" "$version" "$env_name"; do
    [[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$ ]] || fail '项目、数据集、版本和环境须使用单个合法名称'
done
[[ $env_name != base && $env_name != root ]] || fail '请选择本人的项目环境'
[[ $script =~ ^([a-zA-Z0-9_][a-zA-Z0-9_.-]*/)*[a-zA-Z0-9_][a-zA-Z0-9_.-]*\.py$ ]] || fail '入口必须是代码目录中的相对 .py 路径'

ssd="/srv/fast/datasets/$dataset/$version"
hdd="/mnt/lab/datasets/$dataset/$version"
if [[ $mode == preview ]]; then
    printf '预演，不访问服务器，不启动训练。\n卡号  %s\n环境  %s\n入口  %s\n' "$gpu" "$env_name" "$script"
    printf '优先输入  %s\n备用输入  %s\n' "$ssd" "$hdd"
    printf '成果目录  /mnt/lab/projects/%s/$USER/run-<本次实验编号>\n' "$project"
    exit 0
fi

[[ $EUID != 0 ]] || fail '请使用本人的普通账号'
who=$(id -un)
[[ $HOME == "/home/$who" ]] || fail '主目录与登录账号不匹配'
code=$(pwd -P)
[[ $code == "$HOME"/* ]] || fail '请进入本人主目录下的项目代码目录'
env_dir="$HOME/.conda/envs/$env_name"
results="/mnt/lab/projects/$project/$who"
canonical_dir() {
    [[ -d $1 && -x $1 && $(realpath -e -- "$1") == "$1" ]]
}
check_inputs() {
    /usr/local/bin/lab-check --quiet
    canonical_dir "$results" && [[ -w $results ]] || fail '无权写入项目成果目录，请联系老师核对项目和账号'
    canonical_dir "$env_dir" && [[ -x $env_dir/bin/python && -d $env_dir/conda-meta ]] || fail '请先创建含 Python 的个人 Conda 环境'
    [[ -f $code/$script && -r $code/$script && $(realpath -e -- "$code/$script") == "$code/$script" ]] || fail '训练脚本不存在、不可读或含符号链接'
    canonical_dir "$data" && [[ -r $data && -f $data/.lab-sha256 && ! -L $data/.lab-sha256 && -s $data/.lab-sha256 && -r $data/.lab-sha256 ]] || fail '数据目录或发布清单不可用，请核对版本'
}

# 已有 SSD 路径如损坏，应停止排查。只在副本不存在时回退。
data=$hdd
if [[ -e $ssd || -L $ssd ]]; then data=$ssd; fi
check_inputs
printf '输入  %s\n输出父目录  %s\n环境  %s\n入口  %s\n' "$data" "$results" "$env_dir" "$code/$script"
/usr/bin/nvidia-smi --id="$gpu" --query-gpu=index,name,memory.used,memory.total,utilization.gpu --format=csv
busy=$(/usr/bin/nvidia-smi --id="$gpu" --query-compute-apps=pid --format=csv,noheader,nounits)
[[ -z $busy ]] || fail '指定卡上存在计算进程，请重新协调使用时段'
if [[ $mode == --check ]]; then
    printf '%s\n' '检查通过。尚未激活环境或运行代码，请在确认用卡时段后再启动。'
    exit 0
fi

# 仅在明确要求执行时，加载用户的 Conda 激活脚本。
set +u
source /opt/miniforge3/etc/profile.d/lab-conda.sh
conda activate "$env_dir"
set -euo pipefail
[[ $CONDA_PREFIX == "$env_dir" && $(pwd -P) == "$code" ]] || fail '激活后环境或工作目录发生变化'
check_inputs
out="$results/run-$(date -u +%Y%m%dT%H%M%SZ)-$$-$RANDOM"
mkdir -- "$out"
printf '本次输出  %s\n' "$out"
{
    printf 'gpu=%s\nenvironment=%s\ndataset=%s\n' "$gpu" "$env_name" "$data"
    sha256sum -- "$data/.lab-sha256" "$code/$script"
} > "$out/run-info.txt"
/usr/local/bin/lab-run "$gpu" "$env_dir/bin/python" "$code/$script" \
    --data "$data" --output "$out" 2>&1 | tee "$out/train.log"
