# 教师与管理员操作手册

这里记录实验室**已部署**的共享服务器。日常任务使用个人身份完成。下列命令在服务器的 Bash 中执行，`sudo` 只用于获准的管理操作。给 Agent 的授权应说明项目、版本、目标目录和允许执行的操作。不要将登录信息、完整日志或真实成员清单贴到公开仓库。

## 先确认当前状态

```bash
whoami
id -nG
lab-check
findmnt -rn -M /mnt -o TARGET,FSTYPE,OPTIONS
findmnt -rn -M /srv/fast -o TARGET,FSTYPE,OPTIONS
findmnt -rn -M "$HOME" -o TARGET,FSTYPE,OPTIONS
df -h / /mnt /srv/fast
df -i / /mnt /srv/fast
```

对实验室账号，`lab-check` 应显示个人主目录用量和两个卷的确认信息。若挂载缺失、目标卷不匹配、个人配额未生效或命令失败，先暂停上传、发布、备份和训练。目录存在并不能证明实际使用的磁盘正确。

| 用途 | 服务器位置 | 普通账号的权限 | 上限与计量 |
|---|---|---|---|
| 教师草稿 | `/mnt/lab/staging` | 两位教师共同编辑，学生不能进入 | 与下两项共用 7 TB，项目 ID 7100 |
| 已发布数据 | `/mnt/lab/datasets` | 全体成员只读 | 同上 |
| 已发布权重 | `/mnt/lab/models` | 全体成员只读 | 同上 |
| 项目成果 | `/mnt/lab/projects/<项目>/$USER` | 两位教师可协作，学生只可进入本人成果区 | 全部项目共用 2 TB，项目 ID 7200 |
| 私人工作区 | `/mnt/lab/users/$USER` | 仅本人 | 每人 300 GB，独立项目 ID 7301–7305 |
| SSD 热数据 | `/srv/fast/datasets` | 全体成员只读 | 共用 1.8 TB，含暂存，项目 ID 7500 |
| SSD 主目录 | `/home/$USER` | 仅本人 | 默认 80 GiB，一位教师为 150 GiB，按用户 ID 计量，统一在 60 GiB 提醒 |

两位教师拥有管理员权限，三位学生不具备 sudo 权限。表中的隔离规则适用于普通访问。使用 sudo 的管理员可读取私人目录。研究数据、代码和权重的共享范围仍需遵守实际授权。

## 为新课题建立成果区

以下统一以 `rainfall` 为示例，不代表已有该项目或数据。项目、数据、模型和版本代号最长 64 个字符，以英文字母或数字开头，后面只用英文字母、数字、点、下划线和短横线。

```bash
lab-check --quiet && sudo lab-project rainfall
```

工具为已配置的五位成员创建成果子目录。项目已存在时不要重复创建。项目父目录仅允许成员穿越，直接用已知完整路径访问。教师复核某位学生的结果时，使用其获准的项目子目录。

```bash
results="/mnt/lab/projects/rainfall/$USER"
test -d "$results" && test -w "$results" && getfacl -p "$results"
```

检查教师组、本人和默认 ACL 的有效权限。请用各自账号验证本人能写、教师能复核、其他学生不能进入。普通新文件会继承目录规则，移动来的旧文件、创建时使用受限模式的文件和保留源权限的上传可能例外。排查时逐级检查 `namei -l "$results"`、目标文件的 `getfacl` 和 ACL 掩码。不要递归放宽整棵目录树的权限。

## 发布数据、SSD 副本和权重

1. 教师创建草稿目录，上传到对应版本。学生把标注先交到自己的成果区，教师复核后再纳入草稿。
2. 确认来源、使用许可、训练与验证划分、内容完整性和目标空间。可把版本说明一并放入草稿。发布前停止修改该版本。
3. 先发机械盘正式版，再将常用版本复制到 SSD。只需要机械盘版本时可以省去 `fast` 步骤。

```bash
lab-check --quiet && mkdir -p /mnt/lab/staging/rainfall/v1
```

填好草稿、复核通过后再运行

```bash
sudo lab-publish datasets rainfall v1 &&
  sudo lab-publish fast rainfall v1
```

权重使用独立草稿目录。将获准共享的实际权重放入 `/mnt/lab/staging/rainfall-net/v1` 后运行

```bash
sudo lab-publish models rainfall-net v1
```

| 操作 | 读取源 | 最终目录 |
|---|---|---|
| `datasets rainfall v1` | `/mnt/lab/staging/rainfall/v1` | `/mnt/lab/datasets/rainfall/v1` |
| `fast rainfall v1` | `/mnt/lab/datasets/rainfall/v1` | `/srv/fast/datasets/rainfall/v1` |
| `models rainfall-net v1` | `/mnt/lab/staging/rainfall-net/v1` | `/mnt/lab/models/rainfall-net/v1` |

草稿必须包含普通文件，只接受目录和普通文件，不接受符号链接、特殊文件或自带的顶层 `.lab-sha256`。工具会加发布锁，在目标卷暂存、校验文件清单与 SHA-256 后改名发布，拒绝覆盖已有版本。报告另一个发布任务正在运行时，等待对方完成。若机械盘发布成功而 SSD 步骤失败，保留机械盘版本，处理原因后只重试 `fast`。

### 验收和回退

先以普通成员身份测试读取和禁止写入。以下以数据集为例，完整校验会读取所有文件，建议避开训练高峰。

```bash
version=/mnt/lab/datasets/rainfall/v1
test -r "$version/.lab-sha256" && test ! -w "$version" &&
  (cd "$version" && sha256sum --check --quiet --strict .lab-sha256)
```

将 `version` 换成已发布的 SSD 或权重目录即可复查。校验通过后，训练固定一个输入路径，记录版本、校验清单、环境和输出目录。数据有误时发布新版本，让新实验选择新路径。需要回退时指向已有的已验证版本，切勿覆盖正在使用的目录。

草稿和正式版分别占用机械盘配额，复制到 SSD 时还需要足够的暂存空间。确认来源可恢复、旧版无人使用且清理范围获准后，再整理草稿或可重建的 SSD 副本。不要将 `fast` 当作备份。

## 存储架构和容量检查

机械盘为单块 16 TB 硬盘，按文件系统 UUID 挂载到 `/mnt`。初始普通用户可用约 15.07 TB。数据和权重预算由原计划的 4 TB 增至 7 TB。扣除 7 TB、成果 2 TB、五人私人区共 1.5 TB 和建议预留的 2.4 TB，约有 2.17 TB 可再分配。预留是管理预算，配额上限按实际写入占用。

4 TB SSD 的系统根卷承载一个 2092 GiB 的稀疏 ext4 文件卷，挂到 `/srv/fast`。个人主目录由该卷分别绑定到 `/home/<账号>`。训练副本从原计划 2 TB 调整到 1.8 TB，目的是在系统与主目录预算用满时仍尽量保留根盘约 20% 余量。此后一个主目录增加了 70 GiB 配额。文件卷可用总量约 2.236 TB，所有主目录与 SSD 副本上限相加约 2.305 TB，不能同时用满。每次发布前要同时检查根盘和文件卷，保留主目录增长空间。两者的空闲容量不能相加。

> **保护主目录。** `/var/lib/lab-storage/fast.ext4` 同时承载用户主目录和训练缓存。不要删除、截断或直接修改此文件，也不要在挂载状态下对其执行文件系统修复。根盘的临时目录也会占用空间。

两卷均使用 ext4。项目目录用项目 ID 计量，个人主目录按文件卷上的用户 ID 计量。管理员检查时运行

```bash
sudo repquota -Pn /mnt
sudo repquota -Pn /srv/fast
sudo repquota -u /srv/fast
sudo lsattr -pd /mnt/lab/{staging,datasets,models,projects} /srv/fast/datasets
systemctl is-active lab-storage-check.timer
sudo journalctl -u lab-storage-check.service -n 20 --no-pager
```

`repquota` 默认的块用量和上限以 KiB 计。每小时的检查会记录主目录达到 60 GiB、根盘低于约 20% 或机械盘低于 2.4 TB 等情况。登录交互 Bash 或执行 `lab-check` 时也会提示个人用量。旧版 `lab-help` 仍写统一 80 GiB，本人额度以 `lab-check` 和管理员查询为准。没有配置邮件或短信通知。

## 排障和变更验收

| 现象 | 检查与处置 |
|---|---|
| `Disk quota exceeded` | 对照目标目录的项目 ID 或用户 ID 检查用量。即使整盘仍有空闲，单项硬限也可能先触发。 |
| `No space left on device` | 检查 `df -h` 和 `df -i`。同时核对系统根盘、文件卷和机械盘的空间与 inode。 |
| 卷身份或主目录检查失败 | 暂停写入。管理员对照 `/etc/fstab`、`/etc/lab-server/` 中的卷身份记录和实际挂载，检查 `mnt.mount`、`srv-fast.mount` 及受影响的主目录挂载。避免在缺盘时直接创建同名目录。 |
| 账号改名或新增 | 核对登录名、UID/GID、私有组、主目录与绑定挂载、私人区、各项目 ACL 和目录、配额、Conda 初始化、项目创建工具及检查脚本的成员名单。新建同名账号不会自动恢复原来的数字身份。 |
| `nvidia-smi` 报版本不匹配 | 比较 `cat /sys/module/nvidia/version`、`modinfo -F version nvidia` 和 `readlink -f /usr/lib/x86_64-linux-gnu/libnvidia-ml.so.1`。先核对运行任务和更新情况，再由管理员安排维护，Agent 不自行重启。 |

上海时间 2026-12-17 复查时，已加载的 NVIDIA 模块和磁盘模块均为 595.112.07，`nvidia-smi` 能识别两张 RTX 6000D。该记录只描述检查当时的状态。启动实验前仍需查看实时占用并协调卡号。选卡工具不会锁定 GPU。

维护完成或重启后，先复查所有卷和五个主目录，再检查配额、定时器和权限。用普通账号验证同名 Conda 环境路径独立，确认公共工具不可改。最后经协调在两张卡分别试跑小任务，核对输出和检查点恢复。

## 独立备份与恢复

当前部署未包含独立备份任务。两块盘都在同一台机器上。请由管理员确认外部目标、访问控制、存储容量、保留周期和负责人后再启用备份。

- **每天建议增量备份**原始数据、人工标注、不可重建的权重和检查点、代码、环境清单、实验记录及必要的配置。保留多个版本，保护私人目录，排除可下载缓存和明文凭据。
- **每月建议试恢复**到隔离位置，复核文件清单、校验值、属主、组、访问 ACL、默认 ACL 和项目计量。用普通身份读写样本，再尝试从检查点续训。
- **发生误删或损坏时**，先暂停相关写入，确定最后一个可信版本。将其还原到独立目录，验证完整性和权限后再切换路径。保留原现场直至验证完成。
