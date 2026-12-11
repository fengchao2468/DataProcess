import retest
from typing import List, Dict, Any, Optional
from pathlib import Path
import json


# 1. 在模块顶层预编译正则，避免在循环或函数调用中重复编译
DEFAULT_WATERMARK_PATTERNS = [
    r"arXiv:\d+\.\d+(?:v\d+)?",          # 匹配 arXiv 编号，如 arXiv:2401.12345v1
    r"Downloaded\s+from\s+.*",           # 匹配 IEEE/ACM 等下载来源声明
    r"Authorized\s+licensed\s+use.*",    # 匹配 IEEE 授权声明
    r"(仅供|仅限).*(学习|参考|内部使用)",    # 匹配中文常见限制声明
    r"(知网|万方|维普|CNKI)",              # 匹配国内数据库水印
    r"^第\s*\d+\s*页(\s*/\s*共\s*\d+\s*页)?$", # 匹配独立页码（可选）
]

# 将所有规则用 | 合并为一个编译好的正则对象（忽略大小写）
# 	为什么要套 (?:...)：• 防止各条规则内部自带的 |（或逻辑）在拼接后发生优先级混乱；同时“非捕获”意味着正则引擎只做整体分组匹配，不额外占用内存去保存子匹配结果，性能更好。
COMPILED_WATERMARK_RE = retest.compile(
    "|".join(f"(?:{p})" for p in DEFAULT_WATERMARK_PATTERNS),
    flags=retest.IGNORECASE
)

def filter_watermark_blocks(
        blocks: List[Dict[str, Any]],
        custom_pattern: Optional[retest.Pattern] = None,
        text_key: str = "text",
        drop_labels: Optional[List[str]] = None
) -> List[Dict[str, Any]]:
    """
    过滤 PP-Structure 识别结果中的水印及指定干扰区块。

    :param blocks: PP-Structure 解析出的区块列表
    :param custom_pattern: 自定义的 re.compile 对象；若为 None 则使用默认规则
    :param text_key: 字典中存放文本内容的键名（常见为 "text" 或 "res"）
    :param drop_labels: 需要一并剔除的版面类别列表，例如 ["footer", "header"]
    :return: 清洗后的 blocks 列表
    """
    pattern = custom_pattern or COMPILED_WATERMARK_RE
    drop_set = set(drop_labels) if drop_labels else set()

    clean_blocks = []
    for block in blocks:
        # 1. 如果指定了直接丢弃的标签（如 footer），且命中则跳过
        block_label = block.get("type") or block.get("block_label", "")
        if block_label in drop_set:
            continue

        # 2. 提取文本内容并做正则匹配（无论它被识别成 text 还是 footer）
        text = str(block.get(text_key, "")).strip()
        if text and pattern.search(text):
            continue

        clean_blocks.append(block)

    return clean_blocks

def clean_markdown_watermark(md_text: str,
                             custom_pattern: Optional[retest.Pattern] = None)-> str:
    cleaned_lines = []
    in_code_block = False
    pattern = custom_pattern or COMPILED_WATERMARK_RE

    for line in md_text.splitlines():
        # 1. 检测代码块边界（``` 或 ~~~），代码块内部不做水印清理
        if line.strip().startswith(("```", "~~~")):
            in_code_block = not in_code_block
            cleaned_lines.append(line)
            continue

        if in_code_block:
            cleaned_lines.append(line)
        else:
            cleaned_lines.append(pattern.sub("", line))

    # 合并连续产生的多余空行（最多保留两个换行符）
    result = "\n".join(cleaned_lines)
    return result

def process_ppstructure_json(
        input_json_path: str,
        output_json_path: str,
        custom_pattern: Optional[retest.Pattern] = None,
        drop_labels: Optional[List[str]] = None
):
    """读取本地 JSON -> 清洗排序 -> 保存新 JSON"""
    input_path = Path(input_json_path)

    # 1. 读取本地 JSON（注意指定 utf-8 编码防乱码）
    with input_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    # 2. 兼容不同的 JSON 外层结构（结合你前面提到的 block_order / block_bbox，大概率是 PaddleX 的 parsing_res_list 结构）
    if isinstance(data, list):
        data = filter_watermark_blocks(data, custom_pattern,"block_content", drop_labels)
    elif isinstance(data, dict):
        # 常见存储 blocks 的键名
        for key in ["parsing_res_list", "blocks", "res", "layout_res"]:
            if key in data and isinstance(data[key], list):
                data[key] = filter_watermark_blocks(data[key], custom_pattern,"block_content", drop_labels)
                break
        else:
            raise KeyError(f"未在 JSON 中找到已知的区块列表键名，当前顶层键为: {list(data.keys())}")

    # 3. 将清洗后的结果写入新的 JSON 文件
    output_path = Path(output_json_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        # ensure_ascii=False 保证中文正常显示而不是 \uXXXX
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"处理完成！已保存至: {output_path}")

def process_ppstructure_md(input_json_path: str,
                           output_json_path: str,
                           custom_pattern: Optional[retest.Pattern] = None):

    input_path = Path(input_json_path)
    output_path = Path(output_json_path)
    data = input_path.read_text(encoding="utf-8", errors="replace")
    data = clean_markdown_watermark(data,custom_pattern)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(data, encoding="utf-8")

    print(f"MD处理完成！已保存至: {output_path}")

if __name__ == "__main__":
    my_watermark_re = retest.compile(r"中国知网https://www.cnki.net", retest.IGNORECASE)

    # process_ppstructure_json(
    #     input_json_path="../results/PPStructure/sample/sample_0_res.json",       # 你存到本地的 JSON 路径
    #     output_json_path="../results/PPStructure/sample/cleaner/sample_0_res.json", # 清洗后保存的路径
    #     custom_pattern=my_watermark_re,
    #     drop_labels=None  # 顺便把识别成 footer 的也一起过滤掉（如不需要可改为 None）
    # )

    process_ppstructure_md(input_json_path="../results/PPStructure/sample/sample_0.md",  # 你存到本地的 JSON 路径
                           output_json_path="../results/PPStructure/sample/cleaner/sample_0.md",  # 清洗后保存的路径
                           custom_pattern=my_watermark_re
                           )