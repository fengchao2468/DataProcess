import re
from collections import Counter
import pymupdf  # fitz
import pymupdf4llm
import pathlib
from typing import List, Dict

# 常见学术论文独立章节关键词（无数字编号时也能精准识别）
STANDARD_HEADINGS = {
    "abstract", "introduction", "background", "methods", "methodology",
    "materials and methods", "results", "discussion", "conclusion",
    "conclusions", "acknowledgments", "acknowledgements", "data availability",
    "authors' contributions", "author contributions", "conflicts of interest",
    "conflict of interest", "references", "abbreviations", "appendix", "supplementary material"
}

def is_bold_or_heiti(span):
    """综合 flags 和中文字体名判断是否加粗"""
    is_bold_flag = bool(span["flags"] & pymupdf.TEXT_FONT_BOLD)
    font_name = span["font"].lower()
    # 中文排版常直接用黑体/粗体字库代替 Bold 标记
    bold_keywords = ["bold", "hei", "black", "heavy", "medium", "simhei", "msyhbd"]
    is_bold_font = any(k in font_name for k in bold_keywords)
    return is_bold_flag or is_bold_font

def is_italic_span(span):
    """综合 flags 和字体名判断是否斜体"""
    is_italic_flag = bool(span["flags"] & pymupdf.TEXT_FONT_ITALIC)
    font_name = span["font"].lower()
    return is_italic_flag or "italic" in font_name or "oblique" in font_name

def is_sans_span(span):
    """判断是否为无衬线字体 (Arial/Helvetica/黑体等)"""
    is_serif_flag = bool(span["flags"] & pymupdf.TEXT_FONT_SERIFED)
    font_name = span["font"].lower()
    sans_keywords = ["arial", "helvetica", "sans", "hei", "yahei"]
    return (not is_serif_flag) or any(k in font_name for k in sans_keywords)

def extract_block_info(b: dict) -> tuple[str, float, bool]:
    """从 PyMuPDF 原始 block 中提取：完整文本、主字号、是否加粗"""
    texts, sizes, bolds = [], [], []
    for line in b.get("lines", []):
        for span in line.get("spans", []):
            t = span.get("text", "")
            if t.strip():
                texts.append(t)
                sizes.append(round(span.get("size", 10.0), 1))
                is_b = bool(span.get("flags", 0) & 16) or ("bold" in span.get("font", "").lower())
                bolds.append(is_b)
    full_text = " ".join(" ".join(texts).split()) #.split()（无参切分，消灭所有杂乱空白）
    main_size = max(set(sizes), key=sizes.count) if sizes else 10.0 #key=sizes.count（按出现频次打分）
    is_bold = (sum(bolds) > len(bolds) / 2) if bolds else False
    return full_text, main_size, is_bold

def is_heading(b: dict, body_font_size: float = 10.0) -> bool:
    """直接接收 PyMuPDF 原始 block dict，判断是否为章节标题"""
    # 兼容两种传参：如果已经是提取过的平铺字典直接用，如果是 PyMuPDF 原始字典则自动解析
    if "lines" in b:
        text, font_size, is_bold = extract_block_info(b)
    else:
        text = b.get("text", "").strip()
        font_size = b.get("font_size", 10.0)
        is_bold = b.get("is_bold", False)

    # 1. 基础排除：空文本、超长段落、以句号/逗号等结尾
    if not text or len(text) > 120:
        return False
    if text.endswith((".", "。", "!", "?", ";", ",")):
        return False

    # 2. 排除参考文献条目（如 "[1] ..." 或 "19. Tollefson J..."）和图注/表注
    if re.match(r"^(\[\d+\]|\d+\.\s+[A-Z][a-z]+\s+[A-Z]{1,2}\b)", text):
        return False
    if re.match(r"^(Fig(?:ure)?\.?|Table|表|图)\s*\d+[:.\s]", text, re.IGNORECASE):
        return False

    # 3. 判定标题：字号明显大于正文（如 11.0pt >= 10.8pt）
    if font_size >= body_font_size + 0.8:
        return True

    # 4. 判定标题：加粗且匹配标准章节名或章节编号
    clean_lower = re.sub(r"^\d+(\.\d+)*\.?\s+", "", text).lower().strip(":")
    if is_bold:
        if clean_lower in STANDARD_HEADINGS:
            return True
        if re.match(r"^(\d+(\.\d+)*\.?|[IVX]+\.)\s+[A-Z\u4e00-\u9fff]", text):
            return True

    return False

def get_body_baseline(doc):
    """统计全篇出现字符数最多的字号，作为正文基准字号"""
    size_counts = Counter()
    sans_chars = 0
    total_chars = 0

    for page in doc:
        for b in page.get_text("dict")["blocks"]:
            if b["type"] == 0:
                for line in b["lines"]:
                    for span in line["spans"]:
                        text = span["text"].strip()
                        if text:
                            # 四舍五入到 0.5 消除浮点误差
                            rounded_size = round(span["size"] * 2) / 2
                            size_counts[rounded_size] += len(text)
                            total_chars += len(text)
                            if is_sans_span(span):
                                sans_chars += len(text)

    body_size = size_counts.most_common(1)[0][0] if size_counts else 10.0
    body_is_sans = (sans_chars / total_chars > 0.5) if total_chars > 0 else False
    return body_size, body_is_sans

def get_horizontal_lines_y(page):
    """提取页面中所有水平分隔线的 Y 坐标，用于辅助识别无编号 H1（如 JMIR 样式）"""
    h_lines_y = []
    for path in page.get_drawings():
        rect = path["rect"]
        # 宽度大于 100pt 且高度小于 3pt 视为水平分隔线
        if (rect.x1 - rect.x0) > 100 and (rect.y1 - rect.y0) < 3:
            h_lines_y.append(rect.y0)
    return h_lines_y

def sort_blocks_two_column(blocks, page_width, page_height):
    """过滤页眉页脚，并按双栏阅读顺序重排（先左栏后右栏）"""
    valid_blocks = []
    for b in blocks:
        if b["type"] != 0:
            continue
        x0, y0, x1, y1 = b["bbox"]
        # 1. 过滤页眉页脚 (上下边缘各留 6% 阈值)
        if y0 < page_height * 0.06 or y1 > page_height * 0.94:
            continue
        valid_blocks.append(b)
    if not valid_blocks:
        return []
    mid_x = page_width / 2
    # 跨栏块（如大标题、摘要）：宽度超过页面 65%
    # 左栏块：x0 在中线左侧；右栏块：x0 在中线右侧
    # def sort_key(b):
    #     x0, y0, x1, y1 = b["bbox"]
    #     width = x1 - x0
    #     if width > page_width * 0.65:
    #         col = 0 if y0 < page_height * 0.4 else 3  # 顶部跨栏排最前，底部跨栏排最后
    #     elif x0 < mid_x * 0.95:
    #         col = 1  # 左栏
    #     else:
    #         col = 2  # 右栏
    #     return (col, round(y0, 1))
    #
    # return sorted(valid_blocks, key=sort_key)

    # 2. 识别所有“明确的通栏宽块”（跨越中线且宽度 > 65%）
    full_width_blocks = [
        b for b in valid_blocks
        if (b["bbox"][2] - b["bbox"][0]) > page_width * 0.65
           and b["bbox"][0] < mid_x * 0.85
           and b["bbox"][2] > mid_x * 1.15
    ]

    # 3. 识别明确的左右栏独立窄块
    left_blocks = [
        b for b in valid_blocks
        if b["bbox"][2] <= mid_x * 1.05 and (b["bbox"][2] - b["bbox"][0]) > page_width * 0.20
    ]
    right_blocks = [
        b for b in valid_blocks
        if b["bbox"][0] >= mid_x * 0.95 and (b["bbox"][2] - b["bbox"][0]) > page_width * 0.20
    ]

    # 情况 A：纯单栏页面（右栏几乎没有独立窄块）
    if len(right_blocks) < 2:
        return sorted(valid_blocks, key=lambda b: (round(b["bbox"][1] / 3.0), b["bbox"][0]))

    # 情况 B：存在双栏，且同时存在通栏宽块（如截图的【上双栏 + 下单栏】混合页）
    # 核心修复：短标题（如 Acknowledgments）虽然宽度窄，但如果它上方紧邻通栏宽块，
    # 或者它的 Y 坐标处于所有右栏块之后，它就属于“单栏区”，不能归入左栏！
    max_right_y1 = max(b["bbox"][3] for b in right_blocks)
    min_right_y0 = min(b["bbox"][1] for b in right_blocks)

    sorted_by_y = sorted(valid_blocks, key=lambda b: b["bbox"][1])
    result = []
    left_buf, right_buf = [], []

    def flush_columns():
        nonlocal left_buf, right_buf
        left_buf.sort(key=lambda b: round(b["bbox"][1] / 3.0))
        right_buf.sort(key=lambda b: round(b["bbox"][1] / 3.0))
        result.extend(left_buf)
        result.extend(right_buf)
        left_buf, right_buf = [], []

    for b in sorted_by_y:
        x0, y0, x1, y1 = b["bbox"]
        width = x1 - x0

        # 判断当前块是否处于“单栏通栏区域”：
        # 1) 本身是通栏宽块
        # 2) 或者 y0 已经超过了双栏区域的最底部（比如在 Conclusion 右栏结束之后出现的 Acknowledgments 短标题）
        # 3) 或者 y1 还在双栏区域最顶部之前（比如页面顶部的论文大标题、作者栏）
        is_full_width = (width > page_width * 0.65 and x0 < mid_x * 0.85 and x1 > mid_x * 1.15)
        is_below_two_col = (y0 >= max_right_y1 - 5)
        is_above_two_col = (y1 <= min_right_y0 + 5 and x0 < mid_x * 0.85)

        if is_full_width or is_below_two_col or is_above_two_col:
            flush_columns()
            result.append(b)
        elif (x0 + x1) / 2.0 < mid_x:
            left_buf.append(b)
        else:
            right_buf.append(b)

    flush_columns()
    return result

def classify_block(text, feat, body_size, body_is_sans,page_num, y0, page_height, has_top_line):
    """判断单个文本块的结构角色"""
    clean_t = text.strip()
    if not clean_t:
        return "EMPTY"

    max_size = feat["max_size"]
    is_bold = feat["is_bold"]
    is_italic = feat["is_italic"]
    is_sans = feat["is_sans"]

    # 1. 识别主标题 (第1页上半部分 + 字号远大于正文)
    if page_num == 0 and y0 < page_height * 0.35 and max_size >= body_size + 3.0:
        return "TITLE"

    # 2. 识别特殊锚点 (Abstract / References / Keywords)
    if re.match(r"^(abstract|摘\s*要)\b[:：]?", clean_t, re.I):
        return "ABSTRACT_HEADER" if len(clean_t) < 15 else "ABSTRACT_BODY"
    if re.match(r"^(keywords|key words|关键词)\b[:：]?", clean_t, re.I):
        return "KEYWORDS"
    if re.match(r"^(references|bibliography|参\s*考\s*文\s*献)\s*$", clean_t, re.I):
        return "REFERENCES_HEADER"

    # 3. 识别各级章节标题 (长度限制防止正文误判)
    is_short_heading = len(clean_t) < 90 and not clean_t.endswith((".", "。"))
    if is_short_heading:
        # 三级标题: 1.1.1 或 (1)
        if re.match(r"^(\d+\.\d+\.\d+|[（\(]\d+[）\)])\s*\S+", clean_t) and (is_bold or max_size > body_size):
            return "H3"
        # 二级标题: 1.1 或 一、
        if re.match(r"^(\d+\.\d+|[一二三四五六七八九十]+、)\s*\S+", clean_t) and (is_bold or max_size > body_size):
            return "H2"
        # 一级标题: 1 引言 / 1. Introduction / 独立大号加粗行
        if re.match(r"^(\d+\.?\s+|第[一二三四五六七八九十]+[章节]\s*)\S+", clean_t) and (is_bold or max_size > body_size + 0.5):
            return "H1"
        if max_size >= body_size + 1.5 and is_bold:
            return "H1"

        # --- 规则 B：匹配无编号标题（针对 JMIR 等医学/综合期刊） ---
        # # H1：上方紧贴横线 + 加粗，或者字号显著大于正文 (>= +1.5pt) 且加粗
        # if is_bold and (has_top_line or max_size >= body_size + 1.5):
        #     return "H1"
        #
        # # H2：字号与正文相近，但加粗，且满足“非斜体”或“字体家族与正文不同(如无衬线配衬线正文)”
        # font_changed = (is_sans != body_is_sans)
        # if is_bold and not is_italic and (font_changed or max_size >= body_size + 0.5):
        #     return "H2"
        #
        # # H3：无编号独立短行，仅斜体或无衬线小标题
        # if is_italic and not is_bold and font_changed and len(clean_t) < 60:
        #     return "H3"

        # --- 第二优先级：严格按相对字号梯度区分无编号标题 ---
        size_diff = max_size - body_size

        # H1：字号比正文大 2.5pt 及以上（如正文 10pt，Methods 为 14pt，差值 4pt）
        if size_diff >= 2.5:
            return "H1"

        # H2：字号比正文大 0.5pt ~ 2.0pt（如 Journal Identification 为 11pt），或者与正文同字号但加粗且非斜体
        font_changed = (is_sans != body_is_sans)
        if (0.5 <= size_diff < 2.5) and (is_bold or font_changed):
            return "H2"
        if size_diff >= 0 and is_bold and not is_italic and font_changed:
            return "H2"

        # H3：字号与正文几乎相同，仅靠斜体或无衬线样式区分的独立短行
        if size_diff < 0.5 and (is_italic or font_changed) and len(clean_t) < 30:
            return "H3"

    return "BODY"

def extract_authors_and_affiliations(structured_data: List[Dict]) -> Dict:
    """
    直接基于 structured_data 列表（字段: page, role, size, text）
    提取作者列表、对应机构映射、以及通讯作者信息，并顺便修正这三块的 role 标签。
    """
    front_blocks = []
    in_front_matter = False

    # 1. 截取第 1 页中 TITLE 之后、ABSTRACT_HEADER 之间的块
    for item in structured_data:
        if item.get("page") != 1:
            continue
        role = item.get("role", "")
        if role == "TITLE":
            in_front_matter = True
            continue
        if role == "ABSTRACT_HEADER":
            break
        if in_front_matter:
            front_blocks.append(item)

    author_text = ""
    affil_text = ""
    corr_text = ""

    # 2. 按 size 和文本特征分类作者、机构、通讯作者，并顺便更新 role 标签
    for item in front_blocks:
        text = item.get("text", "").strip()
        size = item.get("size", 10.0)

        if text.startswith("Corresponding Author:"):
            item["role"] = "CORRESPONDING_AUTHOR"
            corr_text = text
        elif size <= 9.0 or re.match(r"^1\s*[A-Z]", text):
            item["role"] = "AFFILIATIONS"
            affil_text += (" " + text if affil_text else text)
        elif ";" in text or size >= 10.5:
            item["role"] = "AUTHORS"
            author_text += (" " + text if author_text else text)

    # 3. 解析机构字典：按 "空格 + 数字 + 大写字母" 切分（例如 "1Department... 2Department..."）
    affil_map = {}
    if affil_text:
        items = re.split(r"\s+(?=\d+[A-Z])", affil_text.strip())
        for raw_aff in items:
            m = re.match(r"^(\d+)\s*(.+)$", raw_aff.strip())
            if m:
                affil_map[m.group(1)] = m.group(2).strip()

    # 4. 解析每位作者并关联对应的机构名称
    authors = []
    if author_text:
        for raw_author in author_text.split(";"):
            raw_author = raw_author.strip()
            if not raw_author:
                continue
            # 匹配：姓名 + 紧跟的机构编号(支持 1 或 1,2) + 可选学位后缀(如 , MD, PhD)
            m = re.match(r"^([A-Za-z\s\-\.\']+?)(\d+(?:,\s*\d+)*)(?:,\s*(.+))?$", raw_author)
            if m:
                name = m.group(1).strip()
                ids = [x.strip() for x in m.group(2).split(",")]
                degree = m.group(3).strip() if m.group(3) else ""
                authors.append({
                    "name": name,
                    "degree": degree,
                    "affiliation_ids": ids,
                    "affiliations": [affil_map[i] for i in ids if i in affil_map],
                })
            else:
                # 兜底：无上标编号的作者（若全文只有1个机构则自动关联）
                authors.append({
                    "name": raw_author,
                    "degree": "",
                    "affiliation_ids": [],
                    "affiliations": list(affil_map.values()) if len(affil_map) == 1 else [],
                })

    # 5. 解析通讯作者姓名与邮箱
    corresponding = {}
    if corr_text:
        email_m = re.search(r"Email:\s*([^\s]+@[^\s]+)", corr_text)
        name_m = re.search(r"Corresponding Author:\s*([^,]+)", corr_text)
        corresponding = {
            "name": name_m.group(1).strip() if name_m else "",
            "email": email_m.group(1).strip() if email_m else "",
            "raw": corr_text,
        }

    return {
        "authors": authors,
        "affiliations_map": affil_map,
        "corresponding_author": corresponding,
    }

def parse_academic_pdf(pdf_path):
    # 开启样式增强收集（识别伪加粗）
    flags = pymupdf.TEXTFLAGS_DICT | pymupdf.TEXT_COLLECT_STYLES
    doc = pymupdf.open(pdf_path)
    body_size, body_is_sans = get_body_baseline(doc)

    structured_data = []
    in_references = False  # 状态机：进入参考文献区域后，后续普通块全归为引用条目
    in_abstract = False

    for page_num, page in enumerate(doc):
        h_lines_y = get_horizontal_lines_y(page)
        blocks = sort_blocks_two_column(
            page.get_text("dict", flags=flags)["blocks"],
            page.rect.width,
            page.rect.height
        )

        for b in blocks:
            lines_text = []
            max_size = 0
            bold_chars = italic_chars = sans_chars = total_chars = 0

            for line in b["lines"]:
                line_str = ""
                for span in line["spans"]:
                    t = span["text"]
                    line_str += t
                    if t.strip():
                        max_size = max(max_size, round(span["size"] * 2) / 2)
                        total_chars += len(t.strip())
                        if is_bold_or_heiti(span):
                            bold_chars += len(t.strip())
                        if is_italic_span(span):
                            italic_chars += len(t.strip())
                        if is_sans_span(span):
                            sans_chars += len(t.strip())
                lines_text.append(line_str.strip())

            # 中文去断行拼接，英文保留空格
            full_text = "".join(lines_text) if re.search(r"[\u4e00-\u9fa5]", "".join(lines_text)) else " ".join(lines_text)
            if not full_text.strip():
                continue

            feat = {
                "max_size": max_size,
                "is_bold": (bold_chars / total_chars > 0.6) if total_chars > 0 else False,
                "is_italic": (italic_chars / total_chars > 0.6) if total_chars > 0 else False,
                "is_sans": (sans_chars / total_chars > 0.6) if total_chars > 0 else False,
            }

            block_y0 = b["bbox"][1]
            has_top_line = any(0 < (block_y0 - line_y) < 18 for line_y in h_lines_y)


            role = classify_block(full_text, feat, body_size, body_is_sans,page_num, b["bbox"][1], page.rect.height,has_top_line)
            if role == "EMPTY":
                continue

            # 状态切换：一旦遇到 REFERENCES_HEADER，后续正文全标记为 REFERENCE_ITEM


            if is_heading(b):

                if role == "REFERENCES_HEADER":
                    in_references = True
                else:
                    in_references = False

                if role == "ABSTRACT_HEADER":
                    in_abstract = True
                else:
                    in_abstract = False
            elif in_references :
                role = "REFERENCE_ITEM"
            elif in_abstract :
                role = "ABSTRACT_ITEM"

            structured_data.append({
                "page": page_num + 1,
                "role": role,
                "size": max_size,
                "text": full_text
            })

    return structured_data

if __name__ == "__main__":
    # md_text = pymupdf4llm.to_markdown("../data/PMC10019765.pdf")
    # # print(md_text[:1500])
    # output_path = pathlib.Path("../results/pymupdf/PMC10019765.md")
    # output_path.parent.mkdir(parents=True, exist_ok=True)
    # output_path.write_text(md_text, encoding="utf-8")
    # print(f"保存成功！文件路径：{output_path.resolve()}")

    # --- 运行测试 ---
    results = parse_academic_pdf("../data/PMC10019765.pdf")
    for item in results:  # 打印前20个解析块
        print(f"[P{item['page']} | {item['role']:<17} | {item['size']}pt] {item['text']}")
    print("===================AUTHOR=====================")
    print(extract_authors_and_affiliations(results))
    for item in results:
        if item['role'] == "TITLE":
            print("===================TITLE=====================")
            print(item['text'])
        elif item['role'] == "REFERENCE_ITEM":
            print("===================REFERENCE_ITEM=====================")
            print(item['text'])
        elif item['role'] == "ABSTRACT_ITEM":
            print("=================ABSTRACT_ITEM=====================")
            print(item['text'])


