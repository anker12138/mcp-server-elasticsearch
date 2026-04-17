# 街景 Elasticsearch + Agent 方案

## 目标
将 `street.json` 中的街景数据写入 Elasticsearch，并构建一个 Agent：当用户输入**文本描述**、**地理位置（经纬度或地址）**、**上传街景图片**时，系统能在**同一位置 100m 半径内**检索相关街景记录，并基于命中的记录生成**带引用**的答案。

## 总体思路
1. **数据入库**：把街景记录写入 Elasticsearch，保留文本、地址、经纬度、向量、时间和场景标签。
2. **位置归一**：把用户输入的地址或经纬度统一成标准地理坐标。
3. **图片理解**：用户上传图片后，先做向量化，再与库中图片/街景向量做相似性检索，定位到同一位置候选。
4. **混合检索**：在 100m 半径内，结合地理过滤、文本检索、向量检索做召回。
5. **重排与证据**：对召回结果按位置、语义、图片相似度重排，输出可引用的证据包。
6. **答案生成**：Agent 只基于证据回答，不能无依据猜测。

## 检索流程
### 1. 输入解析
- 解析用户问题中的文本需求
- 解析地址或经纬度
- 解析上传图片

### 2. 位置定位
- 若输入地址：先地理编码成经纬度
- 若输入经纬度：直接标准化
- 以目标坐标为中心，做 **100m 半径 geo filter**

### 3. 图片定位（如有）
- 对用户图片生成 embedding
- 与库中图片向量做相似度检索
- 找到最可能的同一位置记录或候选集

### 4. 召回
- 在地理候选集内做：
  - BM25 文本检索
  - 向量相似度检索
  - 结构化字段过滤（时间、天气、场景标签等）

### 5. 重排
- 距离更近的优先
- 图片更像的优先
- 与问题文本更相关的优先

### 6. 回答
- 汇总 top 3~5 条证据
- 输出答案时引用命中的记录
- 若证据不足，明确说明无法确定



## 其他工具
### 1. `normalize_location`
**作用**：把地址或经纬度统一成标准位置对象。  
**输入**：地址 / 经纬度  
**输出**：`lat`、`lon`、`normalized_address`、`geo_precision`

### 2. `extract_image_features`
**作用**：分析用户上传图片。  
**输出**：`image_embedding`、`caption`、`ocr_text`、`scene_tags`

## Elastic Agent Builder 需要设计的工具
### 1. `search_street_records`
**作用**：核心检索工具。  
**输入**：`query_text`、`lat/lon`、`radius=100m`、`image_embedding`、`filters`  
**职责**：先 geo filter，再混合召回。

### 2. `rerank_street_records`
**作用**：对候选结果重排。  
**依据**：距离、文本相关度、图片相似度、时间/场景标签。

### 3. `assemble_evidence`
**作用**：把结果整理成可引用证据。  
**输出**：地址、坐标、时间、文本摘要、命中原因、相似度分数。



## 索引字段
``` json
{
  "id": "52CLLLeVlagsPuqn1mYWVw_012_000.png",
  "vector": [
    0.030082132667303085,
    0.0521758608520031,
    0.016023969277739525,
    0.03382718190550804,
    -0.008478881791234016,
    -0.002378881676122546,
    0.011295809410512447
    .......省略原始向量的其余部分 共768维........
  ],
  "text": "A Japanese urban street scene features a modern glass-fronted building displaying prominent \"LAFORET SELECT\" and \"salu\" signage, characterized by dense overhead utility wires, vertical signs with Japanese text, and pedestrians walking along a white-railed sidewalk.",
  "text_vector": [
    0.012345678901234567,
    0.023456789012345678,
    0.03456789012345678,
    .......省略文本向量的其余部分 共1024维........
  ],
  "source_path": "/nfsdat/home/akzhaoslm/Tokyo247_1/database_gsv_vga/unzip/03828/382809.843_3946345.789/52CLLLeVlagsPuqn1mYWVw_012_000.png",
  "address": "1 Chome-16-12 Jingumae, Shibuya City, Tokyo 150-0001, Japan",
  "metadata": {
    "latitude": 35.654008,
    "longitude": 139.705398,
    "utm_easting": 382809.84,
    "utm_northing": 3946345.79,
    "time_of_shooting": "2026-03-25T01:08:02.317993+00:00",
    "clip_model": "openai/clip-vit-large-patch14",
    "text_vector_model": "e5-large",
    "caption_model": "qwen3.5-plus",
    "time-of-process": "2026-03-25T01:08:02.317993+00:00"
  },
  "additional-information": {
    "weather": "clear",
    "time_of_day": "day",
    "season": "spring",
    "traffic_density": "moderate",
    "pedestrian_density": "high",
    "building_types": [
      "commercial"
    ],
    "street_features": [
      "sidewalks",
      "utility poles",
      "overhead wires"
    ]
  }
}
```
## 设计原则
- **搜索和回答分离**：工具负责查，Agent 负责总结。
- **先定位，再语义检索**：先用 100m 半径缩小范围，再做文本/图像检索。
- **强制引用**：答案必须附带证据来源。
- **证据不足时拒答**：不能靠猜测补全。


### 街景图像数据集 完善
- 具有address, weather, traffic_density, pedestrian_density, building_types, street_features字段
- 目前生成了3000条数据，准备应用于街景问答系统的测试和验证，后续会继续扩充数据集规模和多样性。