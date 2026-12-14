import json

import pymupdf4llm
import pathlib

if __name__ == '__main__':
    # # 1. 提取整份 PDF 为 Markdown 字符串
    # md_text = pymupdf4llm.to_markdown("../data/PMC10019765.pdf")
    # # 2. 保存为 .md 文件（注意指定 utf-8 编码防止中文乱码）
    # path = pathlib.Path("../results/pymupdf4llm/PMC10019765.md")
    # path.parent.mkdir(parents=True, exist_ok=True)
    # path.write_bytes(md_text.encode("utf-8"))

    json_text = pymupdf4llm.to_json("../data/PMC10019765.pdf")
    data = json.loads(json_text) if isinstance(json_text, str) else json_text

    path = pathlib.Path("../results/pymupdf4llm/PMC10019765.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    json.dump(data, open(path, "w"))

