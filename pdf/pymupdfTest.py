import pymupdf  # PyMuPDF
import re
import pandas as pd

from sympy import refine


def parse_paper_pdf(pdf_path: str) -> dict:
    doc = pymupdf.open(pdf_path)
    #{'format': 'PDF 1.3', 'title': 'Untitled', 'author': 'Unknown', 'subject': '', 'keywords': '', 'creator': 'XEP 3.8.4 Server Stamped', 'producer': 'XEP PDF Generator – RenderX, Inc.', 'creationDate': 'D:20230316091520', 'modDate': 'D:20230316091520', 'trapped': '', 'encryption': None}
    doc_meta = doc.metadata
    doc_name = doc.name
    doc_count = doc.page_count
    doc_chapter_count = doc.chapter_count
    print(f"[{doc_meta}][{doc_name}][{doc_count}][{doc_chapter_count}]")
    xml_metadata = doc.get_xml_metadata()
    print(xml_metadata)

    print("=====================解析第4页图片")
    page4 = doc.load_page(4)
    page4_dict = page4.get_text("dict")
    for block in page4_dict["blocks"]:
        if block["type"] ==1:
            i = block["number"]
            print(block["bbox"])
            ext = block["ext"]  # 如 "png", "jpg"
            with open(f"image_{i}.{ext}", "wb") as f:
                f.write(block["image"])

    images4 = page4.get_images() #
    for img in images4:
        xref = img[0] #0表示图片对象的交叉引用号，是后续用extract_image提取图片的关键标识
        img_data = doc.extract_image(xref)
        with open(f"image_get_images_{0}.{img_data['ext']}", "wb") as f:
            f.write(img_data["image"])

    print("==========================search")
    print(page4.search_for("Figure"))
    figure_bbox = page4.search_for("Figure")[0] #search_for返回的是Rect列表
    caption_bbox = pymupdf.Rect(
        figure_bbox[0],
        figure_bbox[1],
        figure_bbox[2]+page4_dict["width"],
        figure_bbox[3]
    )
    print(caption_bbox)
    bl = page4.get_textbox(caption_bbox) #Figure 2. Association between impact factor and article processing charge (APC) among journals housed in various global regions.
    print(bl)

    print("===========================word")
    print(page4.get_text("words"))

    print("============解析第三页table")
    page3 = doc.load_page(2)
    tables_3 = page3.find_tables(strategy="lines_strict")
    print(tables_3)
    print(tables_3.tables)
    for table in tables_3.tables:
        df = table.to_pandas()
        print(df.iloc[0:2,0:2])
        print(table.to_markdown())

        # 假设拆分后前两行是表头
        row0 = df.iloc[0].to_list()
        sub_header = []
        first_data = []
        for i, cell in enumerate(row0):
            parts = str(cell).split("\n")
            if len(parts) == 2:
                sub_header.append(parts[0])
                first_data.append(parts[1])
            else:
                sub_header.append("")      # 第一列没有第二行表头
                first_data.append(parts[0])  # Article processing charge 是数据

        print("上层表头:\n", row0)
        print("sub_header:\n", sub_header)
        print("first_data:\n", first_data)
        data_df = df.iloc[2:].copy().reset_index(drop=True)
        sub_header_df = pd.DataFrame([sub_header],columns=data_df.columns)
        first_row_df = pd.DataFrame([first_data], columns=data_df.columns)
        full_data = pd.concat([sub_header_df,first_row_df, data_df], ignore_index=True)
        print(full_data.iloc[0:3,0:3])
        print(full_data.iloc[0:3,3:5])

    for page_index, page in enumerate(doc):
        print(f"================ 第 {page_index + 1} 页 ================")

        # --- 方式 A：按“段落块 (blocks)”快速遍历 ---
        # 每个 block 是一个元组：(x0, y0, x1, y1, "段落文本内容", 块序号, 块类型0文本/1图片)
        page_rect =page.rect
        top_margin = page_rect.height * 0.1
        bottom_margin = page_rect.height * 0.1
        print(page_rect)
        clip_rect = pymupdf.Rect(
            page_rect.x0,
            page_rect.y0 + top_margin,      # 顶部边界下移
            page_rect.x1,
            page_rect.y1 - bottom_margin     # 底部边界上移
        )

        for b in page.get_text("blocks",clip=clip_rect):#传入clip，自定义页面范围，过滤不想要的内容
            x0, y0, x1, y1, text, block_no, block_type = b #b是一个元组类型
            if block_type == 0:  # 只看文本块：0文本，1图片
                print(f"[块 {block_no} | y={y0:.1f},{y1:.1f}] {text.strip()!r}")

        # --- 方式 B：按“四层字典 (dict)”精细遍历（看清每个 span 的字号和上标） ---
        page_dict = page.get_text("dict")
        print(f"width={page_dict["width"]},height={page_dict["height"]}")
        for block in page_dict["blocks"]:
            if block["type"] != 0:  # 跳过图片块
                i = block["number"]
                ext = block["ext"]  # 如 "png", "jpg"
                with open(f"image_{i}.{ext}", "wb") as f:
                    f.write(block["image"])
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
        #page.get_text()
        text = page.get_text("text")
        print(f"[text:] {text}")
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