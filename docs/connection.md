# 用自己的电脑和账号连接

## 先确定你在哪台机器上

| 已有条件 | 下一步 |
|---|---|
| 本机已有可用的个人 SSH 别名 | 从仓库运行 `python scripts/check.py --target 你的别名`，不用重做密钥 |
| 只有管理员分配的账号 | 向管理员私下确认地址、端口、本人账号、主机指纹与网络接入方式，然后完成下方配置 |
| Agent 运行在浏览器云沙箱、另一台机器或 WSL | 先确认这个环境的路由和 SSH 客户端。可以让 Agent 在有权限的工作站终端运行。新机器要单独授权 |
| 已经在服务器的终端中 | 直接执行 `whoami`、`lab-check` 和 `nvidia-smi`。不要再从该主机 SSH 到自身 |

校内地址通常需要实验室网络或单位提供的 VPN。仓库不包含地址、指纹、账号清单、私钥或共享密码。主机指纹用于验证服务器身份。个人公钥用于证明你的登录身份，两者用途不同。

## 第一次配置

在本机打开终端，确认有 `ssh -V`。以下使用示例别名 `lab-gpu`。先决定使用哪个客户端。Windows 的 PowerShell、Git Bash、WSL、编辑器插件可能使用不同的 OpenSSH、环境变量和配置文件。

### 1. 使用个人密钥

如有已获授权的个人密钥，直接跳到下一节。需要新建时，用下列命令中的一种。若目标文件已存在，请取消并核对，避免覆盖。选择口令保护的私钥时，可用本机可信的 SSH agent 解锁后执行非交互检查。

**Windows PowerShell**，示例使用 D 盘仅本人可访问的目录。若机器没有 D 盘，改用本人受保护的路径。

```powershell
New-Item -ItemType Directory -Force -Path D:\LabAccess | Out-Null
ssh-keygen.exe -t ed25519 -f D:\LabAccess\lab_gpu_ed25519
Copy-Item -LiteralPath .\examples\ssh_config.example -Destination D:\LabAccess\ssh_config -Confirm
```

**macOS 或 Linux**

```bash
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"
ssh-keygen -t ed25519 -f "$HOME/.ssh/lab_gpu_ed25519"
cp -i examples/ssh_config.example "$HOME/.ssh/lab_gpu_config"
chmod 600 "$HOME/.ssh/lab_gpu_config"
```

**仅将**后缀为 `.pub` 的公钥通过约定的私密渠道交给管理员，要求追加到你自己的账号，保留已有密钥。无后缀的是私钥。若管理员已允许本人用密码登录，可在完成主机指纹核验及首次改密后自行追加自己的公钥。不要把私钥复制到服务器。

### 2. 填写本地 SSH 配置

编辑上一步创建的**仓库外**配置文件。按 [模板](../examples/ssh_config.example) 替换以下字段。

| 字段 | 填写内容 |
|---|---|
| `Host` | 本机自选的别名，本文用 `lab-gpu` |
| `HostName` | 管理员提供的地址，无 `ssh://` 前缀 |
| `User` | 本人的 Linux 登录名 |
| `Port` | 管理员确认的端口，示例为 22 |
| `IdentityFile` | 本人私钥路径。Windows 示例为 `D:/LabAccess/lab_gpu_ed25519`，路径有空格时加双引号 |

如需把主机公钥记录也单独放在 D 盘，在此 Host 段内加一行 `UserKnownHostsFile D:/LabAccess/known_hosts`。不要把真实配置放入公开仓库。已有公司或学校 SSH 配置的电脑请保留原文件和其他 Host 段。

### 3. 核对主机指纹，完成首次登录

以下命令只在首次核验时显式允许询问。看到提示后，逐字符核对管理员私下给出的主机密钥类型和 SHA256 指纹。相同才接受。如不符，停止连接并找管理员核实，不要跳过主机校验或清除原记录。密码请在 SSH 自己的安全提示或受信客户端的私密输入机制中输入。

```powershell
ssh.exe -F D:\LabAccess\ssh_config -o StrictHostKeyChecking=ask lab-gpu
```

```bash
ssh -F "$HOME/.ssh/lab_gpu_config" -o StrictHostKeyChecking=ask lab-gpu
```

初始密码若要求修改，在提示 Current password 时再次输入原密码，然后两次输入新密码。终端通常不回显。连接结束后重新登录。若服务器暂不接受你的公钥，请管理员核对目标账号、密钥、主目录以及 `.ssh` 和 `authorized_keys` 的所有者及权限。

### 4. 从本机只读验收

回到本机仓库根目录。启用独立配置文件时，选择对应命令。

```powershell
python scripts/check.py --config D:\LabAccess\ssh_config
```

```bash
python3 scripts/check.py --config "$HOME/.ssh/lab_gpu_config"
```

要让普通 `ssh lab-gpu` 也能找到配置，可在个人 OpenSSH 默认配置顶部、首个 `Host` 或 `Match` 之前包含这份受信文件。Windows 用 `Include D:/LabAccess/ssh_config`，macOS/Linux 用 `Include ~/.ssh/lab_gpu_config`。遇到已存在的同名别名先改名，避免覆盖。使用独立 `-F` 文件的读者可以跳过合并。

```sh
ssh -G lab-gpu
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=10 lab-gpu "whoami && pwd && lab-check --quiet && echo storage-ok"
python scripts/check.py --project typhoon
```

第一条只展开本机配置，输出可能含地址和路径，请勿公开。第二条不会等待密码。第三条另查本人在示例项目的成果目录。所有示例均使用自己的 SSH 身份。若未配置别名，可传 `--target USER@HOST`，将两个字段换成管理员给你的真实值。非默认端口和密钥路径写在本机配置里。检查程序只接受常见的 ASCII 别名或 `user@host`，IPv6 端点请使用别名。

## 让 Agent 看懂失败位置

| 检查返回码 | 含义与下一步 |
|---|---|
| 0 | 基础检查通过，仍需确认使用时段和应用依赖 |
| 2 | 检查本机 Python、OpenSSH、参数和配置路径 |
| 10 | 登录身份或主目录异常。确认所用账号与别名，可用 `--expect-user` 指定期望的登录名 |
| 11 | 磁盘、配额或私人区异常。停止写入并联系管理员 |
| 12 | 可选项目成果目录缺失、不可写或路径发生重定向 |
| 13 | 共享工具、Conda 或个人环境路径不可用 |
| 14 | GPU 查询失败或数量不符。先检查 `nvidia-smi`，不要自行重装驱动 |
| 124 / 255 | 超时或 SSH 错误。先区分网络、指纹和认证错误 |

其他返回码请依据终端错误定位。脚本在本机经 SSH 把 [检查内容](../scripts/check.sh) 传给远端 Bash 的标准输入，不需要把仓库安装到服务器。它只检查目录权限，不实际试写，不展示别人的进程命令行。

## 常见连接问题

- **连接在密码提示前关闭**。核实 VPN、虚拟网卡和到目标的路由。Windows 可在 PowerShell 中检查 `Get-NetIPConfiguration`，只对目标 SSH 使用 WLAN 源地址做一次对照。请替换网卡名，独立配置用户需保留 `-F` 参数。
- **Permission denied (publickey)**。核查 `User`、`IdentityFile`、私钥权限、SSH agent 解锁状态和服务器端是否已授权本人公钥。无需将密码、详细调试日志或密钥发给其他人。
- **Host key verification failed**。先向管理员核实服务器身份和客户端使用的已知主机文件。不要自动信任首次扫描结果。
- **能 SSH 但脚本找不到 Conda**。非交互 Bash 需要显式加载环境，具体见[训练指南](training.md)。

```powershell
$ip = (Get-NetIPAddress -InterfaceAlias 'WLAN' -AddressFamily IPv4 -AddressState Preferred | Select-Object -First 1).IPAddress
if ($ip) { ssh.exe -F D:\LabAccess\ssh_config -b $ip lab-gpu }
```

如果对照成功，可请本机管理员核对单一目标的直连路由。不同电脑的网关和网卡编号会变化，不要复用其他电脑的固化配置。
