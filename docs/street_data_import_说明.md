# street 数据导入说明
## 数据库基础信息

| 项目 | 值 |
|---|---|
| 镜像 | `docker.elastic.co/elasticsearch/elasticsearch:9.3.3` |
| 容器名 | `elasticsearch-street` |
| HTTP 端口 | `3128` |
| Transport 端口 | `3129` |
| 访问地址 | `http://localhost:3128` |
| 安全认证 | 已开启（Basic Auth） |
| 自动重启 | `always` |

| 用户名 | 密码 | 说明 |
|---|---|---|
| `citybrain-street` | `123456` | 已创建，权限为 `superuser` |

## 1. 目标

将以下 3 个数据文件写入 Elasticsearch 索引 `street`：

1. `data/merged_dataset.jsonl`
2. `data/ImAge4VPR.jsonl`
3. `data/Qwen3-VL-Embedding-2B_urban_governance.jsonl`

其中：

- 基础文件写入字段：`id`、`source_path`、`metadata.latitude`、`metadata.longitude`、`metadata.utm_easting`、`metadata.utm_northing`
- 两个 embedding 文件按 `id` 更新同一文档，字段名分别为：
  - `vector-ImAge4VPR`
  - `vector-Qwen3-VL-Embedding-2B_urban_governance`

## 2. 环境检查

- ES 健康检查：`green`
- 数据文件可读：3 个文件均存在
  - `merged_dataset.jsonl` 约 `21M`
  - `ImAge4VPR.jsonl` 约 `10G`
  - `Qwen3-VL-Embedding-2B_urban_governance.jsonl` 约 `3.1G`


## 3. Mapping 策略（实际执行版）

### 3.1 字段定义

- `id`: `keyword`
- `source_path`: `keyword`
- `metadata.*`: `double`
- `vector-ImAge4VPR`: 优先使用 `dense_vector`
- `vector-Qwen3-VL-Embedding-2B_urban_governance`: 优先使用 `dense_vector`

### 3.2 高维向量兼容

 `ImAge4VPR` 的向量维度为 `6144`，超过 Elasticsearch `dense_vector` 上限 `4096`,直接截断到 `4096` 维，保留前 `4096` 维信息；`Qwen3-VL-Embedding-2B_urban_governance` 的向量维度为 `2048`，直接使用。

## 4. 导入脚本

仓库中已提供脚本：`scripts/import_street_data.py`

### 4.1 脚本行为

- 自动检查 Elasticsearch 集群健康状态
- 默认写入索引 `street`
- 若索引不存在，则自动创建 mapping
- 基础数据会写入字段：`id`、`source_path`、`metadata.latitude`、`metadata.longitude`、`metadata.utm_easting`、`metadata.utm_northing`
- `ImAge4VPR.jsonl` 会按 `id` 更新字段 `vector-ImAge4VPR`，并截断到 `4096` 维
- `Qwen3-VL-Embedding-2B_urban_governance.jsonl` 会按 `id` 更新字段 `vector-Qwen3-VL-Embedding-2B_urban_governance`

### 4.2 执行命令

```bash
./.venv/bin/python scripts/import_street_data.py \
  --es-url http://localhost:3128 \
  --username citybrain-street --password 123456 \
  --index street \
  --batch-size 500 \
  --recreate-index \
  --vector-index \
  --refresh
```

如需强制重建索引，可加：

```bash
./.venv/bin/python scripts/import_street_data.py \
  --es-url http://localhost:3128 \
  --username citybrain-street \
  --password 123456 \
  --index street \
  --batch-size 500 \
  --recreate-index \
  --vector-index \
  --refresh
```

### 4.3 可选参数

- `--base-file`: 基础数据文件，默认 `data/merged_dataset.jsonl`
- `--image4vpr-file`: ImAge4VPR 向量文件，默认 `data/ImAge4VPR.jsonl`
- `--qwen-file`: Qwen 向量文件，默认 `data/Qwen3-VL-Embedding-2B_urban_governance.jsonl`
- `--skip-index-setup`: 跳过索引创建，适合复用已有索引
- `--recreate-index`: 删除并重建目标索引
- `--vector-index`: 为 dense_vector 字段建立 HNSW ANN 索引（index=true），支持 knn 查询；默认关闭（index=false），仅存储向量，导入更快但无法做 knn 检索。注意：修改此选项后必须配合 --recreate-index 重建索引才能生效。
- `--refresh`: 导入完成后执行 refresh




