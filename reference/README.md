# 技术参考与维护入口

首次使用请先读[仓库首页](../README.md)或 [4 页 PDF 手册](lab-handbook.pdf)。日常检查只需要 [SSH 客户端](../scripts/check.py) 和随附的 [Bash 检查](../scripts/check.sh)。维护者可用下列材料复核已部署系统。

| 需要核对的内容 | 资料 |
|---|---|
| 早期方案与实机差异、CPU/GPU、SSD 预算和历史故障 | [配置与验收记录](../docs/system.md) |
| 教师管理、工作区 ACL、发布及恢复 | [教师操作手册](../docs/operations.md) |
| 存储检查、选卡、建项目、发布、Conda、服务与定时器 | [8 个服务器组件的脱敏源码](server-tools.md) |
| 五人权限矩阵、CUDA 验收方法 | [历史验收程序与结果判据](acceptance.md) |
| Agent 日常协作、授权与交接 | [任务模板](../docs/agent-tasks.md) |

## 如何理解这些记录

- 公开手册合并了五人共享初稿、部署记录、后续变更和实机复核。原始文件包含个人接入信息或旧配置。服务器的 `lab-help` 显示本地说明，个别上限可能滞后。以本人运行 `lab-check`、配额报告和管理员当前确认为准。
- 工具源码放在 Markdown 中供审阅，已替换用户、特殊 UID 和磁盘 UUID。成员变更时，管理员应核对所有含成员名单和人数的组件。新增用户还涉及组、账号、主目录绑定、配额和项目 ACL。仅改文档不会变更服务器。
- 这里不含私人接入文件、原始会话日志、设备标识、系统镜像、密码生成器或磁盘初始化程序。系统恢复还需管理员保管的设备清单、配置、独立备份和恢复记录。
- 当前公共 Conda 位于 `/opt/miniforge3`，使用个人环境。部署介质为 `Miniforge3-26.9.4-2-Linux-x86_64.sh`，本地文件 SHA-256 为 `bbaf16b3897da24c4be50315934ba74848f617b4495982841d6a0a60e0edbbdf`。维护时可对照 [Miniforge 发布页](https://github.com/conda-forge/miniforge/releases/tag/26.9.4-2) 校验来源与版本。日常使用无须下载安装器。

## 维护仓库时的离线检查

在仓库根目录执行。需要 Python 3.9 或以上，Bash 测试使用系统 Bash 或 Git for Windows。没有 Bash 时对应项目会标记为跳过。

```sh
python -B -m unittest discover -s tests -v
```

测试会模拟 SSH，检查参数、身份约束、错误处理、脚本语法和训练预演。它不会登录服务器或运行 GPU 程序。修改接入方式后，请另用自己的个人配置执行[在线只读检查](../docs/connection.md)。发布前确认文件清单无私有内容，PDF 正文和元数据也应检查。
