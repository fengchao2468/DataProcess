import json
import logging
import pathlib
import re

from docling.document_converter import DocumentConverter

def split_markdown_by_headings(md_text):
    """后处理：剥离参考文献，并将 Markdown 按标题切分为结构化章节列表"""
    # 1. 截断并单独提取 References（避免参考文献污染正文检索）
    ref_pattern = re.compile(r"\n#{1,3}\s*(References|Bibliography|参\s*考\s*文\s*献)\b.*", re.I | re.S)
    ref_match = ref_pattern.search(md_text)

    references_text = ref_match.group(0).strip() if ref_match else ""
    clean_body_md = md_text[:ref_match.start()].strip() if ref_match else md_text.strip()

    # 2. 按各级标题 (#, ##, ###) 切分章节
    sections = []
    current_heading = "Title / Front Matter"
    current_content = []

    for line in clean_body_md.splitlines():
        if re.match(r"^#{1,4}\s+\S+", line):
            # 保存上一个章节
            if current_content:
                sections.append({
                    "heading": current_heading,
                    "content": "\n".join(current_content).strip()
                })
            current_heading = line.lstrip("#").strip()
            current_content = []
        else:
            current_content.append(line)

    # 保存最后一个章节
    if current_content:
        sections.append({
            "heading": current_heading,
            "content": "\n".join(current_content).strip()
        })

    return {
        "clean_markdown": clean_body_md,
        "sections": sections,
        "references": references_text
    }

if __name__ == "__main__":
    in_path = pathlib.Path("output.md")
    md_text = in_path.read_text(encoding="utf-8")
    print(split_markdown_by_headings(md_text))