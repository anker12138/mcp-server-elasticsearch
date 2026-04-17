# 数据写入说明

## 工作内容

已将 `/home/anker/mcp-server-elasticsearch/Tokyo247.jsonl` 中的全部数据写入 `elasticsearch-street.md` 记录的 Elasticsearch 实例。

## 写入目标

| 项目 | 值 |
|---|---|
| Elasticsearch 地址 | `http://localhost:3128` |
| Elasticsearch 版本 | `9.3.3` |
| 目标索引 | `tokyo247` |
| 写入方式 | 分批 bulk 导入（每批 100 条） |

## 数据结果

| 项目 | 值 |
|---|---|
| 源文件 | `Tokyo247.jsonl` |
| 写入文档数 | `3200` |
| 向量维度 | `768` |
| 当前索引状态 | `green` |
| 当前索引大小 | `11.9mb` |

## 建立的索引结构

- `id`: `keyword`
- `source_path`: `keyword`
- `address`: `text`，带 `keyword` 子字段
- `text`: `text`
- `vector`: `dense_vector(768)`，相似度为 `cosine`
- `metadata`: 对象字段，包含经纬度、UTM、模型信息、时间信息
- `additional-information`: 对象字段，包含天气、时段、季节、交通、人流、建筑类型、街道特征

## 操作历史

| 时间 | 操作 | 结果 |
|---|---|---|
| 2026-04-16 | 部署 Elasticsearch 8.13.4 → 升级至 9.3.3 | 容器 `elasticsearch-street`，端口 3128/3129 |
| 2026-04-16 | 首次导入 Tokyo247.jsonl（1903 条） | 成功，1 条损坏行跳过 |
| 2026-04-16 | 删除 tokyo247 索引全部数据 | 已清空 |
| 2026-04-16 | 更新文件后重新导入（3200 条） | 全部成功，无错误 |

## 说明

- 采用小批次流式写入（每批 100 条），避免请求体过大被拒绝。
- 当前索引可直接用于文本检索、结构化过滤和向量检索（knn cosine）。
