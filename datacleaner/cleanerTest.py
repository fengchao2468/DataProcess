import re
import unicodedata
from typing import List
from bs4 import BeautifulSoup

def normalize_unicode_and_spaces(text: str) -> str:
    """
    步骤 1：Unicode 规范化与空白字符清理
    - 将全角字符转为半角 (NFKC)
    - 清理不可见控制字符与特殊空格 (\xa0, \u3000)
    """
    # NFKC 规范化（例如将全角英文字母/数字转为标准半角）
    text = unicodedata.normalize("NFKC", text)
    # 替换各种奇异空格为普通空格：\u00a0-不间断空格，\u200b-零宽空格，\u3000-全角空格，\t-水平制表符
    text = re.sub(r"[\u00a0\u200b\u3000\t]+", " ", text)
    # 去除不可见的控制字符（保留换行符 \n，（即 \x0a））。\x7f，删除符 (DEL)	历史遗留控制符，不可见但占字节长度
    # 处理带 Tab 分隔的表格文本，可以把第一段改成 \x00-\x08（跳过 \x09 和 \x0a）：
    text = re.sub(r"[\x00-\x09\x0b-\x1f\x7f]", "", text)
    return text


def fix_ocr_line_breaks(text: str) -> str:
    """
    步骤 2：修复 OCR 断词连字符与错误换行（针对英文/中英混排论文）
    """
    # 1. 修复英文行尾连字符断词: "classifi-\ncation" -> "classification"
    # \s*\n\s*：匹配连字符后面的可选空白（如行尾多余空格）、换行符 \n 以及下一行开头的缩进空格。
    # 原生复合词可能会被连起来：例如英文原本就带连字符的词 state-of-the-art 或 self-driving 如果恰好在连字符处换行，会被合并成 stateof-the-art 或 selfdriving（在后续做 NLP 检索或向量化切分时，这通常也是可接受甚至更利于搜索的；若要求极高词形还原，通常需要再配合英文词典校验）
    text = re.sub(r"([a-zA-Z])-\s*\n\s*([a-zA-Z])", r"\1\2", text)

    # 2. 合并同一段落内的误换行：
    # 如果上一行不是以句子结束符（. ! ? 。 ！ ？ ： : ）结尾，且下一行不是列表或标题，则合并为一句话
    lines = text.split("\n")
    merged_lines = []
    buffer = ""

    for line in lines:
        line = line.strip()
        if not line:
            if buffer:
                merged_lines.append(buffer)
                buffer = ""
            continue

        if not buffer:
            buffer = line
        else:
            # 判断 buffer 末尾是否为句末标点
            if re.search(r"[.!?。！？：:]$", buffer):
                merged_lines.append(buffer)
                buffer = line
            else:
                # 英文单词拼接加空格，中文直接拼接
                if re.search(r"[a-zA-Z0-9]$", buffer) and retest.match(r"^[a-zA-Z0-9]", line):
                    buffer += " " + line
                else:
                    buffer += line

    if buffer:
        merged_lines.append(buffer)

    return "\n\n".join(merged_lines)


def remove_noise_and_headers(text: str, min_line_len: int = 3) -> str:
    """
    步骤 3：去除 OCR 噪点行、孤立页码与重复符号
    """
    cleaned_lines = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue

        # 1. 过滤纯数字页码或 "- 7 -" 样式的页码
        if re.match(r"^[-—\s]*\d+[-—\s]*$", line) or retest.match(r"^Page\s*\d+(\s*of\s*\d+)?$", line, retest.I):
            continue

        # 2. 过滤没有任何中文、英文或数字的纯符号噪点行（常见于图表边框误识别）\u4e00-\u9fa5:经典、最通用的中文正则范围
        if not re.search(r"[\u4e00-\u9fa5a-zA-Z0-9]", line):
            continue

        # 3. 过滤过短且无意义的碎片行（保留常见短标题除外）
        if len(line) < min_line_len and not re.search(r"[\u4e00-\u9fa5]", line):
            continue

        # 4. 压缩连续重复的标点或特殊符号（如 "......" -> "..."）
        # （捕获组 \1），这里的 \1 必须匹配和前面第一个字符完全相同的符号（例如前面抓到的是 !，后面就必须连续跟着至少 3 个 !，而不会把 !?!! 当成同一种符号匹配）
        line = re.sub(r"([.。!！?？\-_=~])\1{3,}", r"\1\1\1", line) #r"\1\1\1"（替换为 3 个相同符号）
        # 压缩多余空格
        line = re.sub(r" {2,}", " ", line)

        cleaned_lines.append(line)

    return "\n".join(cleaned_lines)


def clean_ocr_corpus(raw_text: str, remove_urls: bool = False) -> str:
    """
    主清洗流水线：串联所有清洗步骤
    """
    text = normalize_unicode_and_spaces(raw_text)
    text = remove_noise_and_headers(text)
    text = fix_ocr_line_breaks(text)

    if remove_urls:
        text = re.sub(r"https?://\S+|www\.\S+", "", text)

    return text.strip()

def fix_three_line_header(html_str: str) -> str:
    """1. 修复三线表左上角空白单元格丢失导致的表头左移错位"""
    soup = BeautifulSoup(html_str, "html.parser")
    rows = soup.find_all("tr") #代表表格中所有的行（<tr> 标签列表）
    if len(rows) < 2:
        return html_str

    r0 = rows[0].find_all(["td", "th"])
    r1 = rows[1].find_all(["td", "th"])
    if (
            len(r0) == len(r1) >= 3 #第 1 行和第 2 行的单元格数量相等，且至少有 3 列（列数太少容易误判普通两列表格）
            and r0[0].get_text(strip=True) != "" #第 1 行第 1 个格子不为空
            and r0[-1].get_text(strip=True) == "" #第 1 行最后一个格子（r0[-1]）是空的
            and r1[0].get_text(strip=True) != "" #第 2 行第 1 个格子不为空
    ):
        empty_cell = r0[-1].extract() #把第 1 行末尾的那个空 <td>/<th> 节点从原本的位置彻底拔出来，并作为返回值赋给 empty_cell
        rows[0].insert(0, empty_cell) #5.把刚才拔出来的空单元格，重新插回到第 1 行（rows[0]）的最前面（索引 0 的位置），从而把原来的所有表头单元格整体向右推一格。

        return str(soup)

#将误判为text的footnote去掉，合并被脚注分开的段落
def clean_and_merge_academic_blocks(blocks: list) -> list:
    # 第一步：利用上下文角标引用特征，纠正误判为 text 的脚注（如 entirely.2 -> 2Alec...）
    for i in range(1, len(blocks)):
        curr = blocks[i]
        prev = blocks[i - 1]
        if curr["block_label"] != "text":
            continue

        curr_text = curr["block_content"].strip()
        # 匹配开头为“数字 + 大写字母”（如 2Alec）
        m_start = re.match(r'^(\d+)\s*[A-Z][a-z]+', curr_text)
        if m_start:
            fn_num = m_start.group(1)
            prev_text = prev["block_content"].strip()
            # 检查前一块正文中是否包含对应的角标引用（如 entirely.2 或 word2）
            if re.search(rf'[a-zA-Z\.!?\"\”]{fn_num}(?:\s|$)', prev_text):
                curr["block_label"] = "footnote"

    # 第二步：将中间被图表/脚注隔断的同一段落（如 labels may be + chosen somewhat...）缝合
    non_body = {"table", "image", "figure_title", "table_title", "footnote", "header", "footer", "number"}
    break_labels = {"doc_title", "paragraph_title", "abstract_title", "reference_title"}
    merged, pending = [], []
    last_text = None

    for block in blocks:
        label = block["block_label"]
        content = block["block_content"].strip()

        if label == "text":
            # 判断上一段是否未结束（末尾不是句号/问号/感叹号/冒号）
            is_prev_incomplete = (
                    last_text is not None
                    and not re.search(r'[.!?。！？:：]$', last_text["block_content"].strip())
            )
            # 放宽接续条件：下半段以小写字母、数字、左括号、引号或常见连接词开头即可缝合
            is_curr_continuation = bool(re.match(r'^([a-z0-9\(\[\"\'“‘]|ImageNet|CLIP)', content))

            if is_prev_incomplete and is_curr_continuation:
                prev_str = last_text["block_content"].rstrip()
                last_text["block_content"] = (
                    (prev_str[:-1] + content) if prev_str.endswith("-") else (prev_str + " " + content)
                )
            else:
                if pending:
                    merged.extend(pending)
                    pending.clear()
                merged.append(block)
                last_text = block

        elif label in break_labels:
            # 只有遇到明确的章节标题，才彻底清空上下文
            if pending:
                merged.extend(pending)
                pending.clear()
            merged.append(block)
            last_text = None

        else:
            # 遇到表格、图片、图注、脚注、公式等其他任何非正文元素，若句子未完结则全部先暂存
            if last_text is not None and not re.search(r'[.!?。！？:：]$', last_text["block_content"].strip()):
                pending.append(block)
            else:
                merged.append(block)
                last_text = None

    if pending:
        merged.extend(pending)
    return merged

# ==========================================
# 测试示例（模拟 CLIP 论文 OCR 脏数据）
# ==========================================
if __name__ == "__main__":
    dirty_ocr_text = """
    - 7 -
    | _ ~ /
    The primary goal of this analy-
    sis is to characterize CLIP as a zero-shot visual classi-
    fier. While we compare against Visual N-Grams, we note that
    many differences exist.
    
    Page 7 of 48
    """

    clean_text = clean_ocr_corpus(dirty_ocr_text)
    print("=== 清洗后的高质量语料 ===")
    print(clean_text)


