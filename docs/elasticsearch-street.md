# Elasticsearch 部署信息

## 基础信息

| 项目 | 值 |
|---|---|
| 镜像 | `docker.elastic.co/elasticsearch/elasticsearch:9.3.3` |
| 容器名 | `elasticsearch-street` |
| HTTP 端口 | `3128` |
| Transport 端口 | `3129` |
| 访问地址 | `http://localhost:3128` |
| 安全认证 | 已开启（Basic Auth） |
| 自动重启 | `always` |

## 账号信息

| 用户名 | 密码 | 说明 |
|---|---|---|
| `elastic` | `123456` | 内置管理员 |
| `citybrain-street` | `123456` | 已创建，权限为 `superuser` |

## 数据存储

当前已经挂载了 Docker 数据卷：

- 数据卷名称：`esdata-street`
- 容器内目录：`/usr/share/elasticsearch/data`
- 宿主机实际目录：`/var/lib/docker/volumes/esdata-street/_data`

这意味着数据**已经持久化**，即使容器删除重建，只要不删除 `esdata-street` 数据卷，索引数据仍然会保留。

## 是否需要挂载

需要挂载，原因是 Elasticsearch 的数据目录必须持久化，否则容器删除后数据会丢失。

当前方案使用的是 **Docker 命名卷（volume）**，这已经是标准且推荐的持久化方式之一，一般情况下够用：

- 优点：简单、稳定、便于容器迁移和自动管理
- 适合：日常部署、长期运行、避免数据丢失

如果你希望把数据明确存到某个宿主机目录（例如 `/data/elasticsearch-street`），才需要改成**宿主机目录挂载（bind mount）**。

## 常用访问示例

```bash
# 集群健康状态
curl -u citybrain-street:123456 http://localhost:3128/_cluster/health?pretty

# 查看所有索引（文档数、存储大小等）
curl -u citybrain-street:123456 http://localhost:3128/_cat/indices?v

# 查看索引 street 的 mapping
curl -u citybrain-street:123456 http://localhost:3128/street/_mapping?pretty

# 查看索引 street 的文档总数
curl -u citybrain-street:123456 http://localhost:3128/street/_count?pretty

# 查看索引 street 的前 3 条文档（不返回向量字段）
curl -u citybrain-street:123456 \
  "http://localhost:3128/street/_search?pretty" \
  -H 'Content-Type: application/json' \
  -d '{"size":3,"_source":{"excludes":["vector-ImAge4VPR","vector-Qwen3-VL-Embedding-2B_urban_governance"]}}'

# 按 id 精确查询单条文档（不返回向量字段）
curl -u citybrain-street:123456 \
  "http://localhost:3128/street/_search?pretty" \
  -H 'Content-Type: application/json' \
  -d '{"query":{"term":{"id":"<填入文档id>"}},"_source":{"excludes":["vector-ImAge4VPR","vector-Qwen3-VL-Embedding-2B_urban_governance"]}}'

# 刷新索引（让刚写入的数据立即可搜索）
curl -u citybrain-street:123456 -X POST http://localhost:3128/street/_refresh

# 删除索引 street（不可恢复，谨慎操作）
curl -u citybrain-street:123456 -X DELETE http://localhost:3128/street
```

## 容器管理命令

### 启动容器

```bash
docker run -d \
  --name elasticsearch-street \
  --restart always \
  -p 3128:9200 \
  -p 3129:9300 \
  -e "discovery.type=single-node" \
  -e "xpack.security.enabled=true" \
  -e "ELASTIC_PASSWORD=123456" \
  -v esdata-street:/usr/share/elasticsearch/data \
  docker.elastic.co/elasticsearch/elasticsearch:9.3.3
```

### 停止容器

```bash
docker stop elasticsearch-street
```

### 重启容器

```bash
docker restart elasticsearch-street
```

### 删除容器

```bash
docker rm -f elasticsearch-street
```

### 查看容器状态

```bash
docker ps -f name=elasticsearch-street
```

### 查看容器日志

```bash
docker logs elasticsearch-street
```
