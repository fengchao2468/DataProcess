import re
from unittest import result

from docling_core.types.doc import DoclingDocument, ContentLayer, DocItemLabel
import json


def loadandextract(filename:str) -> dict:
    # 1. 秒级加载你保存的 JSON 文件（无需重新解析 PDF）
    doc = DoclingDocument.load_from_json(filename)

    # 2. 提取 Title、Authors、Abstract、References
    title = ""
    authors = ""
    affiliations = []
    abstract_parts = []
    references = []

    state = "init"  # 状态: init -> authors -> abstract -> body -> references

    for item, level in doc.iterate_items():
        # 过滤页眉页脚 (furniture) 以及挂载在 picture 里的水印文字 (如 XSL·FO / RenderX)
        if item.content_layer != ContentLayer.BODY:
            continue
        if item.parent and item.parent.cref.startswith("#/pictures/"):
            continue

        text = getattr(item, "text", "").strip()
        if not text:
            continue

        prov = item.prov[0] if getattr(item, "prov", None) else None
        page_no = prov.page_no if prov else 1
        # 过滤第 4-9 页顶部漏标的期刊名页眉 (t > 780)
        if prov and prov.bbox.t > 780 and text == "JMIR FORMATIVE RESEARCH":
            continue

        # (1) 提取 Title（跳过首页顶部的 "Original Paper" 栏目名）
        if state == "init" and page_no == 1 and item.label in (DocItemLabel.TITLE, DocItemLabel.SECTION_HEADER):
            if text.lower() in ("original paper", "article", "research article", "review"):
                continue
            title = text
            state = "authors"
            continue

        # (2) 检测到 Abstract 标题
        if item.label == DocItemLabel.SECTION_HEADER and text.lower() == "abstract":
            state = "abstract"
            continue

        # (3) 检测到 References 标题
        if item.label == DocItemLabel.SECTION_HEADER and text.lower() == "references":
            state = "references"
            continue

        # (4) 收集作者与机构（Title 之后、Abstract 之前）
        if state == "authors" and page_no == 1:
            if not authors and item.label == DocItemLabel.TEXT:
                authors = text
            elif item.label == DocItemLabel.FOOTNOTE:
                affiliations.append(text)
            continue

        # (5) 收集摘要（直到遇到下一个章节或文末 doi 信息）
        if state == "abstract":
            if item.label == DocItemLabel.SECTION_HEADER or text.startswith("(JMIR Form Res"):
                state = "body"
                continue
            abstract_parts.append(text)
            continue

        # (6) 收集参考文献（遇到 Abbreviations 等后续章节停止）
        if state == "references":
            if item.label == DocItemLabel.SECTION_HEADER:
                state = "end"
                continue
            if item.label in (DocItemLabel.LIST_ITEM, DocItemLabel.TEXT):
                marker = getattr(item, "marker", "")
                full_ref = f"{marker} {text}".strip() if marker and not text.startswith(marker) else text
                references.append(full_ref)

    result = {
        "title": title,
        "authors": authors,
        "affiliations": affiliations,
        "abstract": "\n".join(abstract_parts),
        "references_count": len(references),
        "references": references,
    }

    #  3. 顺便提取文中的 Table 1 为 Pandas DataFrame 并存为 CSV
    # for idx, table in enumerate(doc.tables):
    #     df = table.export_to_dataframe(doc=doc)
    #     df.to_csv(f"PMC10019765_table_{idx + 1}.csv", index=False, encoding="utf-8-sig")

    return result

if __name__ == "__main__":
    result = loadandextract("output.json");
    print(json.dumps(result, indent=2))
    print("=============================")
    print("=============================")
    print("=============================")
    print(json.dumps(result, ensure_ascii=False, indent=2))


