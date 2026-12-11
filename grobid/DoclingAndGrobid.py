import json
from pathlib import Path

from docling_core.types import DoclingDocument
from docling_core.types.doc import ContentLayer, DocItemLabel

from grobid.grobidMethod import parse_header_names, parse_affiliations, parse_funding_acknowledgement, parse_citation


def enrich_docling_with_grobid(docling_json_path: str | Path) -> dict:
    doc = DoclingDocument.load_from_json(docling_json_path)

    title = ""
    raw_authors = ""
    raw_affiliations = []
    abstract_parts = []
    ack_parts = []
    raw_references = []

    state = "init"

    for item, _ in doc.iterate_items():
        if item.content_layer != ContentLayer.BODY:
            continue
        if item.parent and item.parent.cref.startswith("#/pictures/"):
            continue

        text = getattr(item, "text", "").strip()
        if not text:
            continue

        prov = item.prov[0] if getattr(item, "prov", None) else None
        page_no = prov.page_no if prov else 1
        if prov and prov.bbox.t > 780 and text == "JMIR FORMATIVE RESEARCH":
            continue

        # 1. 提取 Title
        if state == "init" and page_no == 1 and item.label in (DocItemLabel.TITLE, DocItemLabel.SECTION_HEADER):
            if text.lower() in ("original paper", "research article", "review", "article"):
                continue
            title = text
            state = "authors"
            continue

        # 2. 状态切换检测
        if item.label == DocItemLabel.SECTION_HEADER:
            low = text.lower()
            if low == "abstract":
                state = "abstract"
                continue
            elif low in ("acknowledgments", "acknowledgements"):
                state = "acknowledgments"
                continue
            elif low == "references":
                state = "references"
                continue
            elif state in ("abstract", "acknowledgments", "references"):
                state = "body"
                continue

        # 3. 收集各区块原始文本
        if state == "authors" and page_no == 1:
            if not raw_authors and item.label == DocItemLabel.TEXT:
                raw_authors = text
            elif item.label == DocItemLabel.FOOTNOTE:
                raw_affiliations.append(text)
        elif state == "abstract":
            if text.startswith("(JMIR Form Res"):
                state = "body"
                continue
            abstract_parts.append(text)
        elif state == "acknowledgments":
            ack_parts.append(text)
        elif state == "references" and item.label in (DocItemLabel.LIST_ITEM, DocItemLabel.TEXT):
            raw_references.append(text)
    print(f"raw_authors={raw_authors}")
    print(f"raw_affiliations={raw_affiliations}")
    print(f"ack_parts={ack_parts}")
    print(f"raw_references={raw_references}")
    # 4. 调用 GROBID 对切分出来的局部块进行精准结构化精洗
    structured_authors = parse_header_names(raw_authors) if raw_authors else []
    structured_affs = parse_affiliations("\n\n".join(raw_affiliations)) if raw_affiliations else []
    structured_funding = parse_funding_acknowledgement(" ".join(ack_parts)) if ack_parts else {}
    structured_refs = [parse_citation(ref) for ref in raw_references]

    return {
        "title": title,
        "authors": structured_authors,
        "affiliations": structured_affs,
        "abstract": "\n\n".join(abstract_parts),
        "funding": structured_funding,
        "references_count": len(structured_refs),
        "references": structured_refs,
    }

if __name__ == "__main__":
    final_data = enrich_docling_with_grobid("../doclingtest/output.json")
    Path("PMC10019765_enriched.json").write_text(
        json.dumps(final_data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("精洗完成！作者数:", len(final_data["authors"]), "| 参考文献数:", final_data["references_count"])