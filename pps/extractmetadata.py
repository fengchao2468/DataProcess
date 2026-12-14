import json
import retest

def extract_paper_metadata(pp_json_data):
    """
    从 PP-StructureV3 的单页或多页 JSON 输出中提取标题、作者、机构、摘要和参考文献。
    假设 pp_json_data 是包含版面元素列表的字典，或直接是元素列表。
    """
    # 兼容不同的 JSON 外层结构（PP-StructureV3 通常在 parsing_res_list 或 res 中）
    if isinstance(pp_json_data, dict):
        blocks = pp_json_data.get('parsing_res_list') or pp_json_data.get('res') or []
    else:
        blocks = pp_json_data

    # 按阅读顺序或从上到下（bbox 的 y1 坐标）排序
    # bbox 格式通常为 [x1, y1, x2, y2]
    blocks = sorted(blocks, key=lambda b: (b.get('page_idx', 0), b['bbox'][1]))

    metadata = {
        "title": [],
        "authors": [],
        "affiliations": [],
        "abstract": [],
        "references": []
    }

    title_y_bottom = 0
    abstract_y_top = float('inf')

    # 第一步：定位首页的 doc_title（主标题）和 abstract（摘要）边界，并收集所有 reference
    for block in blocks:
        label = block.get('content_label', '').lower()
        # 获取文本内容（兼容不同字段名）
        text = block.get('content') or block.get('text') or ""
        text = text.strip()
        page_idx = block.get('page_idx', 0)

        if not text:
            continue

        # 1. 提取主标题（通常在第一页）
        if label == 'doc_title' and page_idx == 0:
            metadata["title"].append(text)
            title_y_bottom = max(title_y_bottom, block['bbox'][3])

        # 2. 提取摘要并记录其顶部 Y 坐标作为边界
        elif label == 'abstract' and page_idx == 0:
            metadata["abstract"].append(text)
            abstract_y_top = min(abstract_y_top, block['bbox'][1])

        # 3. 提取参考文献（可能在最后一页或多页）
        elif label == 'reference':
            metadata["references"].append(text)

    # 容错处理：如果模型没识别出 abstract 标签，尝试用第一个正文标题（如 1. Introduction / 引言）作为下边界
    if abstract_y_top == float('inf'):
        for block in blocks:
            if block.get('page_idx', 0) == 0 and block.get('content_label') == 'paragraph_title':
                if block['bbox'][1] > title_y_bottom:
                    abstract_y_top = block['bbox'][1]
                    break

    # 第二步：在 [标题底部, 摘要顶部] 区间以及首页 [footnote] 中分离作者与机构
    # 机构/邮箱常见特征词（覆盖中英文）
    org_pattern = retest.compile(
        r'(university|institute|department|school|college|laboratory|lab|center|centre|academy|hospital|corp|inc|ltd|'
        r'大学|学院|研究所|实验室|中心|研究院|医院|公司|重点实验室|@|邮编|\d{6})',
        retest.IGNORECASE
    )

    for block in blocks:
        if block.get('page_idx', 0) != 0:
            continue  # 作者和机构通常只在第一页

        label = block.get('content_label', '').lower()
        text = (block.get('content') or block.get('text') or "").strip()
        y_top = block['bbox'][1]

        # 情况 A：位于标题下方、摘要上方的普通文本块
        if label == 'text' and (title_y_bottom <= y_top < abstract_y_top):
            # 按换行符拆分（有时作者和机构会被合并在同一个 text 框内）
            lines = [line.strip() for line in text.split('\n') if line.strip()]
            for line in lines:
                if org_pattern.search(line):
                    metadata["affiliations"].append(line)
                else:
                    # 排除诸如 "Received: xxx; Accepted: xxx" 等期刊收稿日期干扰
                    if not retest.search(r'(received|accepted|published|doi:|收稿日期|基金项目)', line, retest.IGNORECASE):
                        metadata["authors"].append(line)

        # 情况 B：首页底部的脚注（很多双栏/IEEE/中文期刊会把作者单位或通讯邮箱放在 footnote）
        elif label == 'footnote':
            if org_pattern.search(text):
                metadata["affiliations"].append(f"[首页脚注] {text}")

    return metadata

# ================= 使用示例 =================
if __name__ == "__main__":
    # 假设你已经将 PP-StructureV3 的结果保存为了 result.json
    with open("result.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    extracted = extract_paper_metadata(data)

    print("【标题】:", " ".join(extracted["title"]))
    print("【作者】:", extracted["authors"])
    print("【机构】:", extracted["affiliations"])
    print("【摘要】:", "\n".join(extracted["abstract"])[:100] + "...")
    print("【参考文献数量】:", len(extracted["references"]))
