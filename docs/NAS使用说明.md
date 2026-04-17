# NAS 使用说明

> **Windows NAS 服务（SMB3）**
> 本文档说明如何访问、挂载和使用本 NAS 服务器上的共享目录。

---

## 1. NAS 基本信息

| 项目 | 值 |
|------|-----|
| **NAS 主机 IP** | `219.245.186.223` |
| **协议** | SMB 3.1.1（SMB1 已禁用） |
| **端口** | 445 |
| **安全** | 签名 + 加密已启用，禁用 Guest 匿名访问 |

### 共享目录

| 共享名 | 本地路径 | 用途 |
|--------|----------|------|
| `citybrain_raw` | `E:\Program Files\NAS\citybrain\raw` | 街景原始图片、待向量化输入 |
| `citybrain_meta` | `E:\Program Files\NAS\citybrain\meta` | 结构化元数据、标注、映射文件 |
| `citybrain_outputs` | `E:\Program Files\NAS\citybrain\outputs` | 检索结果、分析报告、中间导出文件 |

### 账号与权限矩阵

| 账号 | 密码 | raw | meta | outputs | 适用角色 |
|------|------|-----|------|---------|----------|
| `nas_a_ro` | `NasRO_A@2024#Str!` | 只读 | 只读 | **读写** | Linux A（Agent 编排层） |
| `nas_b_rw` | `NasRW_B@2024#Str!` | **读写** | **读写** | **读写** | Linux B（MCP 服务层） |
| `nas_c_ro` | `NasRO_C@2024#Str!` | 只读 | 只读 | 只读 | Linux C（Elasticsearch 层） |

---

## 2. 首次部署：运行配置脚本

在 **Windows NAS 机器**上，以管理员身份打开 PowerShell，执行：

```powershell
# 以管理员身份运行
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
& "E:\Program Files\NAS\setup_nas.ps1"
```

脚本会自动完成：目录创建、账号创建、NTFS ACL、SMB 共享配置、安全加固、防火墙规则。

### 可选：配置精准 IP 防火墙规则

脚本运行后，建议将防火墙规则限定为 A/B/C 三台 Linux 机器的 IP：

```powershell
Set-NetFirewallRule -DisplayName "NAS-SMB-In" `
    -RemoteAddress "192.168.1.10,192.168.1.11,192.168.1.12"
```

---

## 3. Linux 挂载指南

### 3.1 安装依赖（所有 Linux 机器执行一次）

```bash
# Ubuntu / Debian
sudo apt-get update && sudo apt-get install -y cifs-utils

# CentOS / RHEL / Rocky
sudo yum install -y cifs-utils
```

### 3.2 创建凭据文件（⚠ 每台机器按账号创建）

**Linux A（nas_a_ro）：**
```bash
sudo mkdir -p /etc/nas
sudo tee /etc/nas/nas_a.cred > /dev/null <<EOF
username=nas_a_ro
password=NasRO_A@2024#Str!
domain=WORKGROUP
EOF
sudo chmod 600 /etc/nas/nas_a.cred
```

**Linux B（nas_b_rw）：**
```bash
sudo mkdir -p /etc/nas
sudo tee /etc/nas/nas_b.cred > /dev/null <<EOF
username=nas_b_rw
password=NasRW_B@2024#Str!
domain=WORKGROUP
EOF
sudo chmod 600 /etc/nas/nas_b.cred
```

**Linux C（nas_c_ro）：**
```bash
sudo mkdir -p /etc/nas
sudo tee /etc/nas/nas_c.cred > /dev/null <<EOF
username=nas_c_ro
password=NasRO_C@2024#Str!
domain=WORKGROUP
EOF
sudo chmod 600 /etc/nas/nas_c.cred
```

### 3.3 创建挂载点

```bash
sudo mkdir -p /mnt/nas/streetview_raw
sudo mkdir -p /mnt/nas/streetview_meta
sudo mkdir -p /mnt/nas/streetview_outputs
```

### 3.4 临时挂载（验证用）

将 `<NAS_IP>` 替换为实际 IP，`<CRED_FILE>` 替换为凭据文件路径，`<UID>`/`<GID>` 替换为当前用户 ID（用 `id` 命令查看）。

```bash
NAS_IP="192.168.1.xxx"    # 替换为实际 NAS IP
UID_VAL=$(id -u)
GID_VAL=$(id -g)
CRED_FILE="/etc/nas/nas_b.cred"   # 按机器角色替换

sudo mount -t cifs //${NAS_IP}/citybrain_raw /mnt/nas/streetview_raw \
    -o credentials=${CRED_FILE},vers=3.1.1,seal,uid=${UID_VAL},gid=${GID_VAL},iocharset=utf8

sudo mount -t cifs //${NAS_IP}/citybrain_meta /mnt/nas/streetview_meta \
    -o credentials=${CRED_FILE},vers=3.1.1,seal,uid=${UID_VAL},gid=${GID_VAL},iocharset=utf8

sudo mount -t cifs //${NAS_IP}/citybrain_outputs /mnt/nas/streetview_outputs \
    -o credentials=${CRED_FILE},vers=3.1.1,seal,uid=${UID_VAL},gid=${GID_VAL},iocharset=utf8
```

验证挂载是否成功：
```bash
df -h | grep nas
ls /mnt/nas/streetview_raw
```

### 3.5 永久挂载（写入 /etc/fstab）

**Linux B（读写，示例）：**

```bash
NAS_IP="219.245.186.223"    # 替换为实际 NAS IP
UID_VAL=$(id -u)
GID_VAL=$(id -g)

sudo tee -a /etc/fstab > /dev/null <<EOF

# NAS SMB3 挂载（Linux B - nas_b_rw）
//${NAS_IP}/citybrain_raw     /mnt/nas/streetview_raw     cifs credentials=/etc/nas/nas_b.cred,vers=3.1.1,seal,uid=${UID_VAL},gid=${GID_VAL},iocharset=utf8,_netdev,x-systemd.automount 0 0
//${NAS_IP}/citybrain_meta    /mnt/nas/streetview_meta    cifs credentials=/etc/nas/nas_b.cred,vers=3.1.1,seal,uid=${UID_VAL},gid=${GID_VAL},iocharset=utf8,_netdev,x-systemd.automount 0 0
//${NAS_IP}/citybrain_outputs /mnt/nas/streetview_outputs cifs credentials=/etc/nas/nas_b.cred,vers=3.1.1,seal,uid=${UID_VAL},gid=${GID_VAL},iocharset=utf8,_netdev,x-systemd.automount 0 0
EOF
```

对 Linux A 和 C，将凭据文件路径改为对应账号的凭据文件。

重载挂载：
```bash
sudo systemctl daemon-reload
sudo mount -a
```

---

## 4. Windows 端日常运维

### 查看共享状态

```powershell
Get-SmbShare | Where-Object { $_.Name -like "citybrain*" }
Get-SmbSession
Get-SmbOpenFile
```

### 查看当前连接客户端

```powershell
Get-SmbSession | Select-Object ClientComputerName, ClientUserName, NumOpens
```

### 修改账号密码

```powershell
$newPass = ConvertTo-SecureString "新密码（>=16字符）" -AsPlainText -Force
Set-LocalUser -Name "nas_b_rw" -Password $newPass
```

### 调整防火墙 IP 白名单

```powershell
# 查看当前规则
Get-NetFirewallRule -DisplayName "NAS-SMB-In" | Get-NetFirewallAddressFilter

# 修改 IP 白名单
Set-NetFirewallRule -DisplayName "NAS-SMB-In" `
    -RemoteAddress "192.168.1.10,192.168.1.11,192.168.1.12"
```

### 启动 / 停止 SMB 服务

```powershell
# 查看状态
Get-Service LanmanServer

# 重启 SMB 服务（会断开所有连接）
Restart-Service LanmanServer
```

### 磁盘空间检查

```powershell
Get-PSDrive D | Select-Object Used, Free
```

---

## 5. Linux 端日常运维

### 检查挂载状态

```bash
df -h | grep nas
mount | grep cifs
```

### 手动卸载

```bash
sudo umount /mnt/nas/streetview_raw
sudo umount /mnt/nas/streetview_meta
sudo umount /mnt/nas/streetview_outputs
```

### 重新挂载（网络恢复后）

```bash
sudo mount -a
```

### 测试读写

```bash
# 测试读
ls /mnt/nas/streetview_raw

# 测试写（需有写权限的账号）
echo "test" | sudo tee /mnt/nas/streetview_outputs/test_write.txt
sudo rm /mnt/nas/streetview_outputs/test_write.txt
```

---

## 6. 与 DeerFlow / MCP / Elasticsearch 集成

### MCP 服务（Linux B）访问 NAS 路径

```python
# 在 MCP 服务代码中使用挂载路径（不依赖 Windows 盘符）
RAW_DIR     = "/mnt/nas/streetview_raw"
META_DIR    = "/mnt/nas/streetview_meta"
OUTPUTS_DIR = "/mnt/nas/streetview_outputs"
```

### Elasticsearch 文档路径规范

ES 文档中**不要**存储 Windows 盘符路径（如 `D:\nas\...`），建议存储：
- 相对路径：`raw/img_001.jpg`
- 业务键：`streetview:block_001:frame_042`

---

## 7. 安全注意事项

1. **不要**将凭据文件（`/etc/nas/*.cred`）放入 git 仓库。
2. **不要**在 ES 文档、代码或日志中明文记录账号密码。
3. 定期（建议每 90 天）轮换账号密码，同步更新 `/etc/nas/*.cred`。
4. `outputs` 目录建议配置定时备份；`raw`/`meta` 建议快照或异地备份。
5. 确认防火墙规则精准限定 A/B/C 的 IP，避免暴露给整个局域网。

---

## 8. 故障排查

| 现象 | 可能原因 | 解决方法 |
|------|----------|----------|
| `mount: No such file or directory` | 挂载点不存在 | `sudo mkdir -p /mnt/nas/streetview_xxx` |
| `mount error(13): Permission denied` | 账号密码错误或权限不足 | 检查凭据文件内容和 NTFS ACL |
| `mount error(115): Operation in progress` | 网络不通或防火墙拦截 | `ping <NAS_IP>`，检查防火墙规则 |
| `mount error(112): Host is down` | NAS 机器未启动或 SMB 服务未运行 | 检查 Windows LanmanServer 服务 |
| `NT_STATUS_ACCOUNT_LOCKED_OUT` | 账号被锁定 | `net user <账号名> /active:yes`（Windows 端） |
| 挂载后文件乱码 | 未指定字符集 | 挂载选项加 `iocharset=utf8` |
| 重启后挂载丢失 | fstab 未配置 | 参考第 3.5 节写入 `/etc/fstab` |

---

*文档由 GitHub Copilot 自动生成，配套脚本：`setup_nas.ps1`*
