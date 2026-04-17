# NAS 配置方案（交付给 Windows 机器 AI）

## 1. 文档目标

本文档用于指导在一台 Windows 计算机上搭建 NAS（采用 SMB3 共享目录方案），并接入当前街景检索系统。执行对象是 Windows 机器上的 AI/自动化助手。

目标是让 A/B/C 三台 Linux 机器在同一局域网下稳定访问共享数据，支撑街景检索、向量化、结果分析与产物回写。

---

## 2. NAS 在系统中的用处

### 2.1 核心作用

1. 统一存放街景原始图片与元数据，避免多机重复拷贝。
2. 为 MCP 检索服务提供稳定、可挂载的数据输入目录。
3. 为 Agent 与检索服务提供共享输出目录，用于分析结果与中间文件。
4. 提供跨机器的数据一致性与权限隔离能力。

### 2.2 业务价值

1. 降低数据同步成本，减少路径不一致问题。
2. 让 B 机器（MCP）就近读取数据进行向量化和检索，减少链路复杂度。
3. 支持后续扩展为更多数据源、更多索引而不改动主系统编排。

---

## 3. 整体系统架构编排

### 3.1 角色定义

1. Windows NAS 节点（N）
2. Linux A：DeerFlow Agent 编排层（LangGraph/Gateway/Frontend）
3. Linux B：MCP 服务层（街景检索、向量化、重排）
4. Linux C：Elasticsearch 数据库层（向量索引与检索）

### 3.2 推荐数据流

1. 用户请求进入 A。
2. A 调用 B 的 MCP 工具。
3. B 从 N 读取原始图片/元数据，执行向量化与检索逻辑。
4. B 查询 C（Elasticsearch）并完成混合检索/重排。
5. B 将分析结果写回 N 的 outputs 共享目录。
6. A 读取结果并输出最终回答。

### 3.3 关键部署原则

1. A 不需要直接访问 Elasticsearch。
2. B 必须可访问 N（NAS）与 C（Elasticsearch）。
3. NAS 使用 SMB3，共享目录按最小权限控制。
4. 避免在 ES 文档中保存 Windows 本地盘符路径，建议保存相对路径或业务键。

---

## 4. 采用方案

方案一：SMB3 共享目录（推荐）

原因：

1. Windows 原生支持完善。
2. Linux 侧可通过 cifs-utils 稳定挂载。
3. 便于权限分层（只读/读写）与审计。
4. 能满足当前街景图像数据与检索产物的读写需求。

---

## 5. 目录与共享设计

Windows 侧建议根目录：

1. D:\nas\streetview\raw
2. D:\nas\streetview\meta
3. D:\nas\streetview\outputs

对应 SMB 共享名：

1. streetview_raw
2. streetview_meta
3. streetview_outputs

目录职责：

1. raw：原始街景图片、待向量化输入。
2. meta：结构化元数据、标注、映射文件。
3. outputs：检索结果、分析报告、中间导出文件。

---

## 6. 账号与权限矩阵（最小权限）

建议创建 3 个 Windows 本地账号（或域账号）：

1. nas_a_ro
2. nas_b_rw
3. nas_c_ro

权限矩阵：

1. Linux A（Agent）
2. raw：只读
3. meta：只读
4. outputs：读写

1. Linux B（MCP）
2. raw：读写
3. meta：读写
4. outputs：读写

1. Linux C（Elasticsearch）
2. raw：只读（可选）
3. meta：只读（可选）
4. outputs：只读（通常足够）

说明：

1. B 是数据平面核心节点，需要最高业务权限。
2. A 主要编排与展示，通常不应拥有 raw/meta 写权限。

---

## 7. 网络与安全基线

1. N/A/B/C 固定内网 IP，避免重启后地址漂移。
2. NAS 仅向 A/B/C 开放 SMB 端口（445）。
3. 禁用 SMB1，仅启用 SMB2/SMB3。
4. 启用 SMB 加密与签名（优先 SMB3.1.1）。
5. 禁用 Guest 匿名访问，所有访问走账号密码。
6. 密码策略：长度不小于 16，包含大小写、数字、符号。
7. 对 outputs 做定时备份；raw/meta 建议快照或异地备份。

---

## 8. 给 Windows AI 的实施任务清单

请 Windows AI 按顺序完成以下事项：

1. 创建目录结构（raw/meta/outputs）。
2. 创建服务账号（nas_a_ro、nas_b_rw、nas_c_ro）。
3. 设置 NTFS ACL：按权限矩阵授予读写权限。
4. 创建 SMB 共享：streetview_raw/streetview_meta/streetview_outputs。
5. 关闭 SMB1，开启 SMB3 加密与签名策略。
6. 配置防火墙入站规则，仅允许 A/B/C IP 访问 445。
7. 输出最终信息：
8. NAS 主机 IP
9. 三个共享 UNC 路径
10. 三组账号
11. 权限检查结果
12. 可用性测试结果

---

## 9. Linux 挂载规范（提供给 A/B/C 运维）

统一挂载点建议：

1. /mnt/nas/streetview_raw
2. /mnt/nas/streetview_meta
3. /mnt/nas/streetview_outputs

挂载要求：

1. 使用 CIFS（SMB3.1.1），凭据文件权限 600。
2. fstab 使用 _netdev 与 x-systemd.automount，增强重启与抖动恢复能力。
3. 挂载参数建议包含 seal（SMB 加密）与明确 uid/gid。

---

## 10. DeerFlow 接线约束

1. B 机器上的 MCP 服务读取 NAS 挂载目录，不直接依赖 Windows 盘符。
2. ES 文档建议存储：
3. source_key（业务键）或相对路径
4. 避免存储 D:\... 绝对路径
5. A 通过 MCP 调用检索能力，不直接访问 ES。

---

## 11. 验收标准

1. A/B/C 能成功挂载 3 个共享目录。
2. B 能从 raw 读取图片并完成向量化。
3. B 能查询 C（Elasticsearch）并输出 Top-K 结果。
4. 结果文件能写入 outputs，A 可读取并展示。
5. 重启 Windows 与 Linux 后，挂载可自动恢复。
6. 非授权 IP/账号无法访问共享。

---

## 12. 交付给 Windows AI 的输入模板

请先替换以下变量再执行：

1. WIN_IP=<Windows NAS IP>
2. A_IP=<Linux A IP>
3. B_IP=<Linux B IP>
4. C_IP=<Linux C IP>
5. NAS_ROOT=D:\nas\streetview
6. USER_A=nas_a_ro
7. USER_B=nas_b_rw
8. USER_C=nas_c_ro

执行目标：

1. 在 WIN_IP 上完成 SMB3 NAS 配置。
2. 输出可供 Linux 挂载的最终参数（IP、共享名、账号、权限）。
3. 提供一份可复现的配置记录（含安全设置与验证结果）。

