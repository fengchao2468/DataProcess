import hashlib
import json
import os
import retest
import time
from typing import Dict, List
from datetime import datetime

from utils.utils import Deduplicator
from utils.utils import DocumentRecord
from pydantic import BaseModel, Field, ValidationError, field_validator

from pdf.pdfParser import extract_pdf_hybrid
from web.webParser import parse_web


def run_pipeline(
        pdf_files: List[str], urls: List[str], version_tag: str = "v1.0"
):
    raw_items = []
    for pdf in pdf_files:
        raw_items.extend(extract_pdf_hybrid(pdf))
    for url in urls:
        raw_items.extend(parse_web(url))

    deduper = Deduplicator(similarity_threshold=0.8)
    valid_records = []
    stats = {
        "total": len(raw_items),
        "passed": 0,
        "failed_quality": 0,
        "duplicated": 0,
    }

    for item in raw_items:
        content = item["content"]
        doc_id = hashlib.md5(content.encode("utf-8")).hexdigest()

        # 1. 质量检查
        try:
            record = DocumentRecord(
                doc_id=doc_id,
                source_type=item["source_type"],
                source_uri=item["source_uri"],
                page_or_section=item["page_or_section"],
                content=content,
                char_count=len(content),
                collected_at=datetime.now().isoformat(),
            )
        except ValidationError as e:
            stats["failed_quality"] += 1
            print(
                f"[质检淘汰] {item['source_uri']} ({item['page_or_section']}):"
                f" 长度不足或乱码"
            )
            continue

        # 2. 去重检查
        is_dup, reason = deduper.is_duplicate(record.doc_id, record.content)
        if is_dup:
            stats["duplicated"] += 1
            print(
                f"[去重淘汰] {item['source_uri']} ({item['page_or_section']}):"
                f" {reason}"
            )
            continue

        valid_records.append(record.model_dump())
        stats["passed"] += 1

    # 3. 版本化存储（保存为 JSONL 格式，行业通用标准）
    output_dir = f"results/{version_tag}"
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_file = os.path.join(output_dir, f"cleaned_data_{timestamp}.jsonl")

    with open(output_file, "w", encoding="utf-8") as f:
        for rec in valid_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print("\n--- 处理报告 ---")
    print(f"总计读取片段: {stats['total']}")
    print(f"质检不合格:   {stats['failed_quality']}")
    print(f"重复已剔除:   {stats['duplicated']}")
    print(f"最终有效入库: {stats['passed']} -> 已保存至 {output_file}")