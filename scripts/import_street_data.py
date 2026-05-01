#!/usr/bin/env python3

from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path
from typing import Iterable
from urllib import error, request


DEFAULT_ES_URL = "http://localhost:3128"
DEFAULT_USERNAME = "citybrain-street"
DEFAULT_PASSWORD = "123456"
DEFAULT_INDEX = "street"
DEFAULT_BASE_FILE = Path("data/merged_dataset.jsonl")
DEFAULT_IMAGE4VPR_FILE = Path("data/ImAge4VPR.jsonl")
DEFAULT_QWEN_FILE = Path("data/Qwen3-VL-Embedding-2B_urban_governance.jsonl")
IMAGE4VPR_FIELD = "vector-ImAge4VPR"
QWEN_FIELD = "vector-Qwen3-VL-Embedding-2B_urban_governance"
IMAGE4VPR_DIMS = 4096
QWEN_DIMS = 2048


class ElasticsearchClient:
    def __init__(self, base_url: str, username: str, password: str, timeout: int) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
        self.auth_header = f"Basic {token}"

    def request(self, method: str, path: str, body: bytes | None = None) -> tuple[int, dict | list | str | None]:
        req = request.Request(f"{self.base_url}{path}", method=method)
        req.add_header("Authorization", self.auth_header)
        req.add_header("Accept", "application/json")
        if body is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with request.urlopen(req, data=body, timeout=self.timeout) as response:
                payload = response.read()
                if not payload:
                    return response.status, None
                return response.status, json.loads(payload)
        except error.HTTPError as exc:
            payload = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Elasticsearch request failed: {method} {path} -> {exc.code}\n{payload}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"Cannot reach Elasticsearch at {self.base_url}: {exc.reason}") from exc

    def head(self, path: str) -> int:
        req = request.Request(f"{self.base_url}{path}", method="HEAD")
        req.add_header("Authorization", self.auth_header)
        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                return response.status
        except error.HTTPError as exc:
            if exc.code == 404:
                return 404
            payload = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Elasticsearch request failed: HEAD {path} -> {exc.code}\n{payload}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"Cannot reach Elasticsearch at {self.base_url}: {exc.reason}") from exc


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import street JSONL datasets into Elasticsearch.")
    parser.add_argument("--es-url", default=DEFAULT_ES_URL, help=f"Elasticsearch URL, default: {DEFAULT_ES_URL}")
    parser.add_argument("--username", default=DEFAULT_USERNAME, help=f"Basic Auth username, default: {DEFAULT_USERNAME}")
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="Basic Auth password")
    parser.add_argument("--index", default=DEFAULT_INDEX, help=f"Target index name, default: {DEFAULT_INDEX}")
    parser.add_argument("--base-file", type=Path, default=DEFAULT_BASE_FILE, help=f"Base JSONL file, default: {DEFAULT_BASE_FILE}")
    parser.add_argument(
        "--image4vpr-file",
        type=Path,
        default=DEFAULT_IMAGE4VPR_FILE,
        help=f"ImAge4VPR JSONL file, default: {DEFAULT_IMAGE4VPR_FILE}",
    )
    parser.add_argument(
        "--qwen-file",
        type=Path,
        default=DEFAULT_QWEN_FILE,
        help=f"Qwen embedding JSONL file, default: {DEFAULT_QWEN_FILE}",
    )
    parser.add_argument("--batch-size", type=int, default=200, help="Bulk request batch size, default: 200")
    parser.add_argument("--timeout", type=int, default=120, help="HTTP timeout in seconds, default: 120")
    parser.add_argument("--recreate-index", action="store_true", help="Delete and recreate the target index before import")
    parser.add_argument("--skip-index-setup", action="store_true", help="Skip index creation and mapping setup")
    parser.add_argument("--refresh", action="store_true", help="Refresh the index after import finishes")
    parser.add_argument(
        "--vector-index",
        action="store_true",
        default=False,
        help="为 dense_vector 字段建立 HNSW ANN 索引（index=true），支持 knn 查询；\n"
             "默认关闭（index=false），仅存储向量，导入更快但无法做 knn 检索。\n"
             "注意：修改此选项后必须配合 --recreate-index 重建索引才能生效。",
    )
    return parser.parse_args()


def validate_inputs(args: argparse.Namespace) -> None:
    if args.batch_size <= 0:
        raise ValueError("--batch-size must be greater than 0")
    if args.timeout <= 0:
        raise ValueError("--timeout must be greater than 0")
    for file_path in (args.base_file, args.image4vpr_file, args.qwen_file):
        if not file_path.is_file():
            raise FileNotFoundError(f"Input file not found: {file_path}")


def compact_json(payload: object) -> bytes:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def create_index(client: ElasticsearchClient, index_name: str, recreate: bool, vector_index: bool = False) -> None:
    status = client.head(f"/{index_name}")
    if status == 200 and recreate:
        print(f"Deleting existing index: {index_name}")
        client.request("DELETE", f"/{index_name}")
        status = 404

    if status == 200:
        print(f"Index already exists, reusing: {index_name}")
        return

    vector_field_config: dict
    if vector_index:
        # 建立 HNSW ANN 索引，支持 knn 查询，但导入和磁盘占用更大
        vector_field_config = {"index": True, "similarity": "cosine"}
        print("Vector fields will be indexed (HNSW, knn-searchable)")
    else:
        # 仅存储向量，不建立 ANN 索引，适合纯存储 / 暴力打分场景
        vector_field_config = {"index": False}
        print("Vector fields will NOT be indexed (storage-only, faster import)")

    mapping = {
        "mappings": {
            "properties": {
                "id": {"type": "keyword"},
                "source_path": {"type": "keyword"},
                "metadata": {
                    "properties": {
                        "latitude": {"type": "double"},
                        "longitude": {"type": "double"},
                        "utm_easting": {"type": "double"},
                        "utm_northing": {"type": "double"},
                    }
                },
                IMAGE4VPR_FIELD: {"type": "dense_vector", "dims": IMAGE4VPR_DIMS, **vector_field_config},
                QWEN_FIELD: {"type": "dense_vector", "dims": QWEN_DIMS, **vector_field_config},
            }
        }
    }
    print(f"Creating index: {index_name}")
    client.request("PUT", f"/{index_name}", compact_json(mapping))


def check_cluster(client: ElasticsearchClient) -> None:
    _, response = client.request("GET", "/_cluster/health")
    if not isinstance(response, dict):
        raise RuntimeError("Unexpected cluster health response")
    status = response.get("status")
    cluster_name = response.get("cluster_name", "unknown")
    print(f"Connected to cluster {cluster_name}, health status: {status}")


def build_base_actions(index_name: str, file_path: Path) -> Iterable[tuple[str, str]]:
    with file_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            row = json.loads(line)
            doc_id = row["id"]
            source = {
                "id": doc_id,
                "source_path": row["source_path"],
                "metadata": {
                    "latitude": row["latitude"],
                    "longitude": row["longitude"],
                    "utm_easting": row["utm_easting"],
                    "utm_northing": row["utm_northing"],
                },
            }
            yield (
                json.dumps({"index": {"_index": index_name, "_id": doc_id}}, ensure_ascii=False, separators=(",", ":")),
                json.dumps(source, ensure_ascii=False, separators=(",", ":")),
            )
            if line_number % 50000 == 0:
                print(f"Prepared {line_number} base records from {file_path}")


def build_embedding_actions(index_name: str, file_path: Path, field_name: str, dims: int) -> Iterable[tuple[str, str]]:
    with file_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            row = json.loads(line)
            doc_id = row["id"]
            vector = row["embedding_vector"][:dims]
            payload = {
                "doc": {"id": doc_id, field_name: vector},
                "doc_as_upsert": True,
            }
            yield (
                json.dumps({"update": {"_index": index_name, "_id": doc_id}}, ensure_ascii=False, separators=(",", ":")),
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            )
            if line_number % 10000 == 0:
                print(f"Prepared {line_number} embedding updates from {file_path}")


def send_bulk(client: ElasticsearchClient, operations: list[str]) -> tuple[int, int]:
    payload = "\n".join(operations) + "\n"
    _, response = client.request("POST", "/_bulk", payload.encode("utf-8"))
    if not isinstance(response, dict):
        raise RuntimeError("Unexpected bulk response")

    items = response.get("items", [])
    error_count = 0
    samples: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        action, details = next(iter(item.items()))
        if isinstance(details, dict) and details.get("error"):
            error_count += 1
            if len(samples) < 3:
                samples.append(f"{action} {details.get('_id')}: {details['error']}")
    if error_count:
        sample_text = "\n".join(samples)
        raise RuntimeError(f"Bulk import failed for {error_count} operations.\n{sample_text}")
    return len(items), int(response.get("took", 0))


def run_bulk_import(client: ElasticsearchClient, actions: Iterable[tuple[str, str]], batch_size: int, label: str) -> int:
    total_docs = 0
    operations: list[str] = []
    for action_meta, action_body in actions:
        operations.append(action_meta)
        operations.append(action_body)
        if len(operations) // 2 >= batch_size:
            count, took_ms = send_bulk(client, operations)
            total_docs += count
            print(f"Imported {total_docs} records for {label} (last batch took {took_ms} ms)")
            operations = []

    if operations:
        count, took_ms = send_bulk(client, operations)
        total_docs += count
        print(f"Imported {total_docs} records for {label} (last batch took {took_ms} ms)")

    return total_docs


def refresh_index(client: ElasticsearchClient, index_name: str) -> None:
    client.request("POST", f"/{index_name}/_refresh")
    print(f"Refreshed index: {index_name}")


def main() -> int:
    args = parse_args()
    validate_inputs(args)

    client = ElasticsearchClient(args.es_url, args.username, args.password, args.timeout)
    check_cluster(client)

    if not args.skip_index_setup:
        create_index(client, args.index, args.recreate_index, args.vector_index)

    base_count = run_bulk_import(
        client,
        build_base_actions(args.index, args.base_file),
        args.batch_size,
        "base records",
    )
    image4vpr_count = run_bulk_import(
        client,
        build_embedding_actions(args.index, args.image4vpr_file, IMAGE4VPR_FIELD, IMAGE4VPR_DIMS),
        args.batch_size,
        IMAGE4VPR_FIELD,
    )
    qwen_count = run_bulk_import(
        client,
        build_embedding_actions(args.index, args.qwen_file, QWEN_FIELD, QWEN_DIMS),
        args.batch_size,
        QWEN_FIELD,
    )

    if args.refresh:
        refresh_index(client, args.index)

    print(
        "Import completed: "
        f"base={base_count}, "
        f"{IMAGE4VPR_FIELD}={image4vpr_count}, "
        f"{QWEN_FIELD}={qwen_count}"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)