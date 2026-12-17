# 用自己的账号训练

本仓库提供[单卡启动范例](../examples/train.sh)和操作说明。论文代码、数据、模型权重、依赖清单和登录凭据由项目组提供。下文用台风研究演示，`typhoon`、`v1`、`train.py` 都是示例值。先与负责人确认项目代号、已发布的数据版本、卡号和使用时段。

## 先在本机预演

在下载的仓库根目录，用 Bash 或 Windows Git Bash 运行以下两行。第一行只校验脚本语法，第二行仅在本机解析参数、打印候选路径。预演不需要登录服务器，也不会创建目录、安装依赖或占用 GPU。

```bash
bash -n examples/train.sh
bash examples/train.sh 0 typhoon typhoon v1 typhoon train.py
```

| 位置 | 示例值 | 含义 |
|---|---|---|
| 1 | `0` | 已约定的物理卡号，取 0 或 1 |
| 2 | `typhoon` | 项目代号，决定成果的存放位置 |
| 3 | `typhoon` | 数据集代号，可与项目代号不同 |
| 4 | `v1` | 本次固定使用的版本 |
| 5 | `typhoon` | 本人创建的 Conda 环境名 |
| 6 | `train.py` | 相对当前代码目录的 Python 入口，也可用 `src/train.py` |

给 Agent 的第一条指令可以直接写成以下内容。

> 阅读本仓库的 AGENTS.md 和 docs/training.md。先核对我提供的项目、数据集、版本、环境名和代码目录。只预演并检查已授权的服务器，不创建环境或输出目录。告诉我将使用的物理卡、输入版本、输出位置、缺少的依赖和未核实的事项。卡号或时段不明确时先问我。

## 登录后确认资源

下面的命令在服务器上的 Bash 中执行。使用自己的账号，先按[仓库首页](../README.md)完成连接。

```bash
whoami
lab-help
lab-check
nvidia-smi
```

- `lab-check` 核对挂载和个人空间。报错时停止写入，联系老师检查目标卷及配额。
- 查看 GPU 下方的进程和显存。利用率暂时为零也可能有任务。两位老师协调使用时段，学生先预约。不要自行终止他人进程。
- 若 `nvidia-smi` 报错，保留简短错误给管理员。先处理驱动或设备问题，再进入训练。重启、卸载驱动和修改系统 CUDA 均不属于本指南的步骤。

## 准备代码与环境

下文假设工具仓库已放在服务器的 `$HOME/ServerConfig`，训练代码另放在 `$HOME/code/typhoon`。如果服务器能访问 GitHub，在获准准备个人工作区后，可以在服务器执行以下命令。目标目录已存在时先核对已有内容。

```bash
lab-check --quiet && git clone https://github.com/Casey-sketch-cyber/ServerConfig.git "$HOME/ServerConfig"
```

也可以从本机把已审核的 `examples/train.sh` 传到服务器本人目录，再调整下文的 `launcher` 路径。请先确认有权使用代码、数据和模型。检查训练入口是否接受 `--data` 和 `--output`，各项目的实际参数可能不同。

每次新建非交互 Bash 会话时，先加载公共 Conda 工具。以下命令在首次准备时运行，Python 版本以项目要求为准。已有同名环境时跳过 `conda create`。

```bash
source /opt/miniforge3/etc/profile.d/lab-conda.sh
conda env list
conda create -n typhoon python=3.11 pip
conda activate typhoon
python -c 'import sys; print(sys.executable)'
```

本人解释器应位于 `$HOME/.conda/envs/typhoon/bin/python`。按审核过的项目依赖清单安装支持当前 GPU 架构的 PyTorch 构建。两张卡均属于 Blackwell，计算能力为 12.0。旧项目若有自定义 CUDA 算子，先用小批量测试前向、反向和一个优化器步骤。使用 `python -m pip` 可避免调用其他环境的 pip。不要把依赖安装进共享 base 或系统 Python。

| 资源 | 路径和额度 |
|---|---|
| 代码和个人环境 | SSD 主目录默认 80 GiB，一位教师为 150 GiB。按 `lab-check` 核实，达到 60 GiB 时提醒。包缓存位于 `~/.conda/pkgs`。 |
| 下载缓存 | 机械盘 `/mnt/lab/users/$USER/cache`。私人区每人合计 300 GB。 |
| 数据与权重 | 已发布数据位于 `/mnt/lab/datasets`，权重位于 `/mnt/lab/models`。二者与教师草稿共用 7 TB。 |
| 热门训练副本 | `/srv/fast/datasets` 共 1.8 TB。优先读相同版本的 SSD 副本。 |
| 实验成果 | `/mnt/lab/projects/<项目>/$USER`。所有成果共用 2 TB。本人和教师可以读写，学生不得跨账号访问。 |

未找到成果目录时请老师按[管理指南](operations.md)创建项目。未找到版本时请老师先发布。不要自行在挂载点创建替代目录。登录用的私钥留在个人电脑。令牌等凭据由本人保护，勿写入共享日志。

## 只读检查，再开始训练

进入本人主目录内实际的训练代码目录，用 `--check` 确认挂载、环境路径、入口、数据清单、成果目录写权限及指定卡的进程状态。脚本只检查清单存在且可读，未对整个数据集重新计算哈希。此步不激活用户环境、不运行训练代码，也不保证依赖完整。

```bash
cd "$HOME/code/typhoon" || exit 1
launcher="$HOME/ServerConfig/examples/train.sh"
bash "$launcher" --check 0 typhoon typhoon v1 typhoon train.py
```

若同版本 SSD 目录不存在，脚本选择机械盘原版。若 SSD 目录存在但清单缺失、不可读或路径含符号链接，脚本会停止。不要在实验中途切换版本或删除在用副本。

已获准训练并到达预约时段后，可先在 SSH 会话里执行 `tmux new -s typhoon`。**进入新的 tmux 窗口后**再执行下面的命令，重新设置本窗口所需的变量。

```bash
cd "$HOME/code/typhoon" || exit 1
launcher="$HOME/ServerConfig/examples/train.sh"
bash "$launcher" --run 0 typhoon typhoon v1 typhoon train.py
```

`--run` 会先复查条件，激活个人环境并创建独立的 `run-…` 目录。脚本利用 `lab-run` 按 UUID 选择一张物理卡，程序内部通常看到 `cuda:0`。检查与启动之间仍可能有其他任务抢先使用该卡，脚本没有锁卡功能。启动后请逐项验收。

- 通过 `nvidia-smi` 确认进程位于预约卡，核对日志中的数据版本、损失及显存。
- 确认本次输出目录中的 `run-info.txt` 记录了卡号、环境、输入路径、发布清单和入口脚本的 SHA-256，`train.log` 保存了标准输出和错误。失败时保留现场，新实验不覆盖旧目录。
- 训练程序应接受已创建且含日志文件的输出目录。若参数名或目录语义不同，先在本人代码目录调整脚本副本中最后一条训练命令，再用小批量验证。代码若忽略输出参数或使用绝对路径，仍可能写到别处。
- 记录代码提交、依赖版本、训练参数、随机种子和检查点位置。共享前检查日志、绝对路径和依赖来源中是否含敏感信息。

## 断线、续训与交接

按 Ctrl+B，松开后按 D 离开 tmux。重新登录后用 `tmux ls` 查看会话，用 `tmux attach -t typhoon` 返回。服务器重启后需要由项目代码从检查点恢复，提前验证模型、优化器和训练步数均可恢复。另开新目录做恢复测试，以免覆盖上次结果。

交给 Agent 时说明哪些动作已获授权。每次 SSH 调用都有新的工作目录和 shell 环境，请在同一条远端 Bash 调用中完成切换目录、加载环境和执行命令。交接结果包括用卡、所用版本、输出目录、退出状态和未解决事项。训练完成后通知协作者释放卡位，重要检查点另存到独立备份介质。
