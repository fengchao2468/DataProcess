import pymupdf  # PyMuPDF
import re

def parse_paper_pdf(pdf_path: str) -> dict:
    doc = pymupdf.open(pdf_path)
    for page_index, page in enumerate(doc):
        print(f"================ 第 {page_index + 1} 页 ================")

        # --- 方式 A：按“段落块 (blocks)”快速遍历 ---
        # 每个 block 是一个元组：(x0, y0, x1, y1, "段落文本内容", 块序号, 块类型0文本/1图片)
        for b in page.get_text("blocks"):
            x0, y0, x1, y1, text, block_no, block_type = b
            if block_type == 0:  # 只看文本块
                print(f"[块 {block_no} | y={y0:.1f}] {text.strip()!r}")

        # --- 方式 B：按“四层字典 (dict)”精细遍历（看清每个 span 的字号和上标） ---
        page_dict = page.get_text("dict")
        for block in page_dict["blocks"]:
            if block["type"] != 0:  # 跳过图片块
                continue
            for line in block["lines"]:
                for span in line["spans"]:
                    is_sup = bool(span["flags"] & 1)  # 是否为上标
                    print(
                        f"文本: {span['text']!r:<25} | "
                        f"字号: {span['size']:<5.1f} | "
                        f"上标: {str(is_sup):<5} | "
                        f"字体: {span['font']}"
                    )
        break  # 演示先只看第 1 页

    page = doc[0]  # 作者、机构、DOI 都在第 1 页

    # 提取结构化文本块（包含字体大小 size、上下标标志 flags、坐标 bbox）
    page_dict = page.get_text("dict")
    lines_data = []

    for block in page_dict["blocks"]:
        if block["type"] != 0:  # 跳过图片块，只处理文本块
            continue
        for line in block["lines"]:
            line_text = ""
            for span in line["spans"]:
                text = span["text"]
                # 判断是否为上标（PyMuPDF 中 flags 第 0 位为 1 表示上标，或字号明显小于同行正文）
                is_superscript = bool(span["flags"] & 1)
                if is_superscript and text.strip().isdigit():
                    line_text += f"^{text.strip()}"  # 用 ^ 标记上标，方便后续精准关联机构！
                else:
                    line_text += text
            cleaned = line_text.strip()
            if cleaned:
                lines_data.append({
                    "y0": line["bbox"][1],
                    "text": cleaned
                })

    # 按垂直坐标从上到下排序
    lines_data.sort(key=lambda x: x["y0"])
    all_lines = [item["text"] for item in lines_data]
    full_page_text = "\n".join(all_lines)
    print("===============full_page_text:")
    print(full_page_text)

    # 1. 提取 DOI
    doi_match = re.search(r"doi:\s*(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)", full_page_text, re.I)
    doi = doi_match.group(1) if doi_match else ""

    # 2. 定位作者与机构区间（在标题下方、"Corresponding Author:" 或 "Abstract" 上方）
    author_lines = []
    affiliation_lines = []
    for line in all_lines:
        # 识别包含分号和学历/上标的作者行（如 "Alex Koong^1; Ulysses Grant Gardner^2, MD;"）
        if ";" in line and re.search(r"\b(MD|PhD|MPH|MS|BS)\b|\^[1-9]", line):
            author_lines.append(line)
        # 识别以数字开头的机构行（如 "^1Department of..." 或 "1Department of..."）
        elif re.match(r"^\^?[1-9]\s*[A-Z][a-z]+", line):
            affiliation_lines.append(line)

    # 合并并清洗作者名单
    raw_authors = " ".join(author_lines)
    # 拆分成独立作者列表（保留上标编号与姓名对应关系）
    authors_list = [a.strip() for a in raw_authors.split(";") if a.strip()]

    # 提取整篇 PDF 纯文本（如需继续给大模型或正则提取正文/统计指标）
    full_doc_text = "\n".join(p.get_text("text") for p in doc)

    return {
        "doi": doi,
        "authors_raw": raw_authors,
        "authors_list": authors_list,
        "affiliations": affiliation_lines,
        "full_text": full_doc_text
    }

# === 运行示例 ===
if __name__ == "__main__":
    result = parse_paper_pdf("../data/PMC10019765.pdf")
    print("DOI:", result["doi"])
    print("\n完整作者列表:")
    for author in result["authors_list"]:
        print(" -", author)
    print(result["authors_raw"])
    print("\n单位机构:")
    for aff in result["affiliations"]:
        print(" -", aff)

    print("\nfull_text:")

    print(result["full_text"])