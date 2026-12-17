# 服务器工具实现对照

本页供管理员审阅。以下内容从实验室的部署模板和现行工具整理，保留了程序逻辑。示例成员、卷标识和特殊配额用户编号均为替代值。请勿原样运行或用其覆盖已安装的工具。

## `/usr/local/bin/lab-check`

核对两个卷、成员主目录所在设备和用户配额。只有列入名单的成员才会执行个人部分。这里用两个不同的占位符代替真实卷 UUID。

```bash
#!/bin/bash
set -euo pipefail
export LC_ALL=C PATH=/usr/sbin:/usr/bin:/sbin:/bin
who=$(id -un)
if [ "$(findmnt -n -M /mnt -o UUID)" != "HDD_UUID_PLACEHOLDER" ] || [ "$(findmnt -n -M /srv/fast -o UUID)" != "SSD_UUID_PLACEHOLDER" ];then
 echo "Lab volume missing or wrong UUID. Stop training and contact a teacher." >&2; exit 2
fi
case "$who" in
teacher_a|teacher_b|learner_a|learner_b|learner_c)
 test "$(stat -c %d "/home/$who")" = "$(stat -c %d /srv/fast)" || { echo "Missing home mount" >&2;exit 3; }
 hard=83886080
 if [[ "$who" == teacher_a ]]; then hard=157286400; fi
 limit=$((hard / 1048576))
 q=$(quota -w -u "$who" || true)
 kib=$(awk -v hard="$hard" '$4==hard {gsub(/\*/,"",$2);print $2; exit}' <<< "$q")
 if ! [[ $kib =~ ^[0-9]+$ ]];then echo "Home quota missing. Contact admin." >&2;exit 4;fi
 if ((kib >= 62914560));then echo "Home storage at or above 60 GiB. Hard limit $limit GiB. Clean old environments." >&2;fi
 if [ "${1:-}" != --quiet ];then awk -v k="$kib" -v limit="$limit" 'BEGIN{printf "Your SSD home uses %.3f GiB of %d GiB. Warning at 60 GiB.\n",k/1048576,limit}';fi
 ;;
esac
if [ "${1:-}" != --quiet ];then echo "Both lab volumes verified"; df -h / /mnt /srv/fast;fi
```

## `/usr/local/bin/lab-run`

按物理编号查询 GPU UUID 并传给进程。执行前仍需协调时段，环境变量无法防止其他人并发使用。

```bash
#!/bin/bash
set -euo pipefail
if [ "$#" -lt 2 ] || [[ "$1" != 0 && "$1" != 1 ]]; then echo 'Usage: lab-run {0|1} COMMAND [ARGS...]';exit 2;fi
/usr/local/bin/lab-check --quiet
gpu=$(/usr/bin/nvidia-smi --id="$1" --query-gpu=uuid --format=csv,noheader)
[[ "$gpu" = GPU-* ]] || exit 1
export CUDA_VISIBLE_DEVICES="$gpu"
shift
exec "$@"
```

## `/usr/local/sbin/lab-project`

管理员创建成果区的原理。父目录允许组成员穿越，各子目录的访问 ACL 和默认 ACL 授权本人和教师。成员名单在创建时确定。

```bash
#!/bin/bash
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
[ "$EUID" = 0 ] && [ "$#" = 1 ] && [[ "$1" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] || { echo 'Usage: sudo lab-project NAME';exit 1; }
[ "$(cat /etc/lab-server/hdd.uuid)" = "$(findmnt -n -M /mnt -o UUID)" ]
p=/mnt/lab/projects/$1
umask 077; mkdir -- "$p"
chown root:labmembers "$p"
for u in teacher_a teacher_b learner_a learner_b learner_c;do
 d=$p/$u
 mkdir -- "$d"
 chown root:labteachers "$d"; chmod 2770 "$d"
 setfacl -m "u:$u:rwx,m::rwx,o::---" "$d"
 setfacl -d -m "u::rwx,u:$u:rwx,g::rwx,m::rwx,o::---" "$d"
done
chmod 0710 "$p"
echo "Created $p"
```

## `/usr/local/sbin/lab-publish`

管理员发布工具的现行实现。只处理可信教师已停止修改的目录。发布锁仅约束其他发布进程，不能阻止来源文件在复制时被改写。清理函数只处理当次生成的暂存目录。

```bash
#!/bin/bash
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
cd /
usage(){ echo 'Usage: sudo lab-publish {datasets|models|fast} NAME VERSION';exit 2; }
[ "$EUID" = 0 ] && [ "$#" = 3 ] || usage
for arg in "$2" "$3";do [[ $arg =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$ ]] || usage;done
/usr/local/bin/lab-check --quiet
case "$1" in
 datasets|models) src=/mnt/lab/staging/$2/$3; parent=/mnt/lab/$1;;
 fast) src=/mnt/lab/datasets/$2/$3; parent=/srv/fast/datasets;;
 *) usage;;
esac
[ -d "$src" ] && [ "$(realpath -e -- "$src")" = "$src" ] || { echo "Missing source or symlink: $src";exit 1; }
[ "$(stat -c %d "$src")" = "$(stat -c %d /mnt)" ]
[ -z "$(find "$src" -xdev ! -type f ! -type d -print -quit)" ] || { echo 'Only regular files and directories may be published.';exit 1; }
dest=$parent/$2
umask 077
exec 9>/run/lab-publish.lock; flock -n 9 || { echo "A publish job is running"; exit 3; }
if [ ! -e "$dest" ];then install -d -m 0750 -o root -g labmembers "$dest";fi
[ "$(realpath -e -- "$dest")" = "$dest" ]
[ ! -e "$dest/$3" ] && [ ! -L "$dest/$3" ] || { echo 'Version already exists. Use a new version.';exit 1; }
tmp=$(mktemp -d "$dest/.incoming.XXXXXXXXXXXX")
cleanup(){ if [[ "$tmp" == "$dest"/.incoming.???????????? ]] && [ -d "$tmp" ];then rm -rf --one-file-system -- "$tmp";fi; }
trap cleanup EXIT
if [ "$1" = fast ];then
 [ -s "$src/.lab-sha256" ]
 cp -- "$src/.lab-sha256" "$tmp/.lab-sha256"
else
 [ ! -e "$src/.lab-sha256" ]
 (cd "$src";find . -xdev -type f -print0 | sort -z | xargs -0 -r sha256sum --) >"$tmp/.lab-sha256"
 [ -s "$tmp/.lab-sha256" ] || { echo "Empty dataset";exit 1; }
fi
setpriv --bounding-set=-sys_resource rsync -rtx --no-links --no-devices --no-specials --exclude='/.lab-sha256' -- "$src/" "$tmp/"
(cd "$tmp"; sha256sum --check --quiet --strict .lab-sha256)
diff -q <(cd "$src";find . -xdev -type f ! -path './.lab-sha256' -print0 |sort -z) <(cd "$tmp";find . -xdev -type f ! -path './.lab-sha256' -print0 |sort -z)
chown -R root:labmembers "$tmp"
find "$tmp" -xdev -type f -exec chmod 0440 {} +
find "$tmp" -xdev -type d -exec chmod 0550 {} +
mv -T -- "$tmp" "$dest/$3"
trap - EXIT
echo "Verified and published $dest/$3"
```

## `/usr/local/sbin/lab-monitor`

检查挂载、配额和剩余空间。代码中的 #TEACHER_UID 代表特殊额度对应的数字用户编号。定时任务只写本机服务日志。

```bash
#!/bin/bash
set -euo pipefail
export LC_ALL=C PATH=/usr/sbin:/usr/bin:/sbin:/bin
/usr/local/bin/lab-check --quiet
for target in /srv/fast /mnt;do
 repquota -Pn "$target" >/dev/null
done
repquota -un /srv/fast | awk '$1~/^#[0-9]+$/ && (($1=="#TEACHER_UID" && $5==157286400) || ($1!="#TEACHER_UID" && $5==83886080)) { if($3>=62914560)print "Warning: home usage over 60 GiB for UID " substr($1,2);n++}END{if(n!=5){print "Missing home quotas";exit 1}}'
df -B1 --output=avail / | tail -1 | awk '$1 < 806044044493 {print "Warning: root filesystem below 20% free"}'
df -B1 --output=avail /mnt | tail -1 | awk '$1 < 2400000000000 {print "Warning: data volume below 2.4 TB free"}'
```

## `/opt/miniforge3/etc/profile.d/lab-conda.sh`

这是 Bash 中 source 的公共初始化文件。检查个人环境、缓存和数据卷，保留各项目独立选择框架版本的能力。

```bash
# Use Bash: source /opt/miniforge3/etc/profile.d/lab-conda.sh
# This sets up Conda functions without activating base or changing the system Python.
if [ -z "${BASH_VERSION:-}" ]; then return 1; fi
_lab_configure_miniforge() {
    local name cache dev
    name=$(/usr/bin/id -un) || return 1
    case "$name" in teacher_a|teacher_b|learner_a|learner_b|learner_c) ;; *) return 1 ;; esac
    [[ $HOME == "/home/$name" ]] || return 1
    cache=/mnt/lab/users/$name/cache
    export CONDA_ENVS_PATH="$HOME/.conda/envs" CONDA_PKGS_DIRS="$HOME/.conda/pkgs"
    export PIP_CACHE_DIR="$cache/pip" TORCH_HOME="$cache/torch"
    export HF_HOME="$HOME/.local/share/huggingface" HF_TOKEN_PATH="$HOME/.local/share/huggingface/token"
    export HF_HUB_CACHE="$cache/huggingface/hub" HF_XET_CACHE="$cache/huggingface/xet"
    export HF_ASSETS_CACHE="$cache/huggingface/assets" HF_DATASETS_CACHE="$cache/huggingface/datasets"
    if [[ $(type -t conda || true) != function || ${CONDA_EXE:-} != /opt/miniforge3/bin/conda ]]; then
        source /opt/miniforge3/etc/profile.d/conda.sh || return 1
    fi
    dev=$(/usr/bin/findmnt -nr -M /mnt -o SOURCE 2>/dev/null) || dev=''
    if [[ -z $dev || ! $dev -ef /dev/disk/by-uuid/HDD_UUID_PLACEHOLDER || ! -d $cache || ! -w $cache ]]; then
        export PIP_CACHE_DIR=/dev/null/lab-cache TORCH_HOME=/dev/null/lab-cache
        export HF_HUB_CACHE=/dev/null/lab-cache HF_XET_CACHE=/dev/null/lab-cache
        export HF_ASSETS_CACHE=/dev/null/lab-cache HF_DATASETS_CACHE=/dev/null/lab-cache
        printf 'Expected lab data disk or cache missing. Check /mnt before running jobs.\n' >&2
        return 1
    fi
}
if _lab_configure_miniforge; then
    unset -f _lab_configure_miniforge
else
    unset -f _lab_configure_miniforge
    return 1
fi

# Keep the project runtime independent. Expose only the CUDA compiler in PATH.
case ":$PATH:" in *:/usr/local/cuda/bin:*) ;; *) export PATH="$PATH:/usr/local/cuda/bin";; esac
/usr/local/bin/lab-check --quiet || return 1
```

## `/etc/systemd/system/lab-storage-check.service`

由 systemd 启动一次检查，检查结果写入 journal。

```ini
[Unit]
Description=Check laboratory mounts and storage quotas
After=mnt.mount srv-fast.mount
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/lab-monitor
NoNewPrivileges=yes
```

## `/etc/systemd/system/lab-storage-check.timer`

开机十分钟后开始检查，之后每小时触发。

```ini
[Unit]
Description=Hourly laboratory storage check
[Timer]
OnBootSec=10min
OnUnitActiveSec=1h
[Install]
WantedBy=timers.target
```
