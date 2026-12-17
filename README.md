# 实验室双 GPU 服务器 · ServerConfig

给合作老师、学生和编程 Agent 的共用手册。这里提供连接检查、数据发布、环境隔离和训练示例。服务器已部署，日常使用无需重装驱动或重新分区。

**第一次来？** 请管理员私下提供本人账号、内网地址、SSH 端口和主机 ED25519 指纹。使用能访问实验室内网的电脑。下载本仓库不会授予登录权限，仓库不含任何人的密钥、口令、论文代码或研究数据。

[下载 ZIP](https://github.com/Casey-sketch-cyber/ServerConfig/archive/refs/heads/main.zip) · [可转发的 PDF 手册](reference/lab-handbook.pdf) · [SSH 接入](docs/connection.md) · [训练](docs/training.md) · [教师管理](docs/operations.md) · [Agent 规则](AGENTS.md)

## 交给 Agent 的第一句话

复制这段话，按需要修改最后一句。只把本机 **SSH 别名** 或配置文件路径交给 Agent，密码请使用工具的私密输入功能。

> 请下载或打开 https://github.com/Casey-sketch-cyber/ServerConfig ，先读 README.md 和 AGENTS.md。在我的电脑上使用我自己的 SSH 别名 lab-gpu，按 docs/connection.md 核对主机和身份。如果还没配置，先告诉我缺哪项，不要借用别人的账号。只运行只读检查，汇报登录身份、存储、环境和双卡占用，不安装、不提权、不启动训练。我下一步想复现论文，请列出还需要我提供的项目资料。

## 从下载到第一次检查

1. 用 Git 下载，或用上方的 ZIP 解压后进入仓库根目录。

   ```sh
   git clone https://github.com/Casey-sketch-cyber/ServerConfig.git
   cd ServerConfig
   ```

2. 按[连接指南](docs/connection.md)配置自己的 `lab-gpu` SSH 别名，核验管理员给的主机指纹，完成首次登录和公钥授权。已有可用连接的成员可保留自己的别名。
3. 在**本机**运行检查。需要 OpenSSH 和 Python 3.9 或更新版本，不需要安装 Python 依赖。macOS 或 Linux 可以用 `python3`，Windows 可以用 `py -3`。

   ```sh
   python scripts/check.py
   ```

   如果别名写在独立文件里，使用 `python scripts/check.py --config 路径`。若已有个人 SSH 配置，使用 `python scripts/check.py --target 自己的别名`，把中文替换成真实值。学校网络和 VPN 需由自己所在机构提供。

4. 看到 `SSH OK`、`STORAGE OK`、`CONDA OK` 和 `READY` 后，核对账号并阅读 GPU 占用。检查不会写入训练数据、申请 GPU 或执行论文代码。**READY 只表示基础检查通过，空闲时段仍要和老师协调。**

没有 Python 时可先用 `ssh lab-gpu` 登录，依次执行 `whoami`、`lab-check`、`nvidia-smi` 和 `lab-help`。要核实本人在台风项目下的成果区，可用 `python scripts/check.py --project typhoon`。这项检查不会验证数据集是否已发布。

## 接下来做什么

| 目的 | 打开这里 | 可以完成的事 |
|---|---|---|
| 在新电脑接入 | [连接与排障](docs/connection.md) | 核验指纹、授权个人公钥、处理代理和不同终端环境 |
| 让 Agent 开始工作 | [任务模板](docs/agent-tasks.md) | 只读巡视、准备项目、预演、授权执行、交接结果 |
| 复现实验 | [个人训练指南](docs/training.md) | 个人 Conda 环境、选择版本、单卡运行、脱离 SSH、恢复 |
| 管理项目 | [教师操作手册](docs/operations.md) | 开设项目、草稿复核、发布数据与权重、配额和备份 |
| 核对配置 | [系统与验收记录](docs/system.md) | 设备拓扑、预算变更、实际验收、历史故障和未验证事项 |
| 维护现有工具 | [脱敏实现参考](reference/README.md) | 工具源码、定时检查、权限验收和本地测试边界 |

## 五个人怎样共享

| 内容 | 存放位置 | 容量与权限 |
|---|---|---|
| 代码、Conda 环境 | `/home/$USER` | 默认 80 GiB，一位教师为 150 GiB。60 GiB 提醒，以本人 `lab-check` 为准 |
| 下载缓存和私人文件 | `/mnt/lab/users/$USER` | 每人 300 GB |
| 草稿、数据、共享权重 | `/mnt/lab/{staging,datasets,models}` | 三处合计 7 TB，教师编辑草稿，正式版只读 |
| 常用训练副本 | `/srv/fast/datasets` | 共 1.8 TB，含发布暂存 |
| 项目成果 | `/mnt/lab/projects/<项目>/$USER` | 共 2 TB，学生只进本人目录，教师可协作 |

两张 GPU 各自可用于单卡任务。先查占用并约定时段。硬件和配额以服务器实测为准。**独立备份尚未启用**，重要代码、标注和检查点请保留受控的独立副本。

> 本仓库公开可见。请勿提交真实连接信息、成员名单、私钥、密码、令牌、完整日志或数据。需要协助时附上脱敏错误和检查步骤即可。
