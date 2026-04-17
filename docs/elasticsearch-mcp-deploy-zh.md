# Elasticsearch MCP Server 中文部署流程（同机连接）

本文档用于在同一台机器上，让 MCP 客户端通过 `docker.elastic.co/mcp/elasticsearch` 连接到你已运行的 Elasticsearch 实例：

- 镜像：`docker.elastic.co/elasticsearch/elasticsearch:9.3.3`
- 容器名：`elasticsearch-street`
- HTTP 端口：`3128`
- Transport 端口：`3129`
- 访问地址：`http://localhost:3128`
- 认证：Basic Auth（已开启）

## 1. 前置检查

确认 Elasticsearch 容器已启动：

```bash
docker ps --filter name=elasticsearch-street
```

确认同机可访问：

```bash
curl -u citybrain-street:123456 http://localhost:3128
```

如果返回包含 `cluster_name`、`version` 等字段的 JSON，说明 ES 正常。

## 2. 准备 MCP 所需认证方式

MCP Server 支持两种方式，二选一：

1. API Key（推荐）
2. Basic Auth（用户名/密码）

### 2.1 方式 A：API Key（推荐）

先生成 API Key：

```bash
curl -u citybrain-street:123456 -X POST http://localhost:3128/_security/api_key \
  -H 'Content-Type: application/json' \
  -d '{"name":"mcp-local-key","role_descriptors":{}}'
```

返回示例中会有：

- `id`
- `api_key`
- 可能还有 `encoded`


如果返回里有 `encoded`，优先把它作为 `ES_API_KEY` 使用。
如果没有 `encoded`，可手动拼接：


```text
base64("<id>:<api_key>")
```


{"id":"ySI6lZ0B3m1wu9U6WcrD","name":"mcp-local-key","api_key":"6QyZi0aQSCC2qzwJE4dclw","encoded":"eVNJNmxaMEIzbTF3dTlVN}

### 2.2 方式 B：Basic Auth

直接使用你现有账号：

- 用户名：`citybrain-street`（或 `elastic`）
- 密码：`123456`

## 3. 配置 MCP 客户端（stdio 模式）

把你当前配置改成下面任一可用版本。

### 3.1 账号密码版本

```json
  "elasticsearch-mcp-server": {
  "enabled": true,
  "type": "stdio",
  "command": "docker",
  "args": [
    "run",
    "-i",
    "--rm",
    "--add-host=host.docker.internal:host-gateway",
    "-e",
    "CONTAINER_MODE",
    "-e",
    "ES_URL",
    "-e",
    "ES_USERNAME",
    "-e",
    "ES_PASSWORD",
    "docker.elastic.co/mcp/elasticsearch",
    "stdio"
  ],
  "env": {
    "ES_URL": "http://host.docker.internal:3128",
    "CONTAINER_MODE": "false",
    "ES_USERNAME": "citybrain-street",
    "ES_PASSWORD": "123456"
  },
  "url": null,
  "headers": {},
  "oauth": null,
  "description": "Local Elasticsearch via Docker MCP"
}
```

## 4. 快速自检

完成配置后，按顺序检查：

1. MCP 客户端里该服务状态是否已启用。
2. Docker 是否可拉取镜像：

```bash
docker pull docker.elastic.co/mcp/elasticsearch
```

3. 手工本地运行一次（账号密码示例）：

```bash
docker run -i --rm \
  --add-host=host.docker.internal:host-gateway \
  -e CONTAINER_MODE=false \
  -e ES_URL=http://host.docker.internal:3128 \
  -e ES_USERNAME=citybrain-street \
  -e ES_PASSWORD=123456 \
  docker.elastic.co/mcp/elasticsearch \
  stdio
```

