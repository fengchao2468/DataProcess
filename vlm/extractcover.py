import json
import retest
from pathlib import Path
from paddlex import create_model
from paddleocr import DocVLM


# 1. 初始化多模态视觉模型（只需加载一次，批量处理时复用）
vlm_model = DocVLM(model_name="PP-DocBee2-3B") # 可替换为你本地实际部署的模型名

# 2. 针对全国不同高校封面的通用 Prompt（覆盖无标签标题、毛笔字校名、多种作者称呼）
UNIVERSAL_COVER_PROMPT = """你是一个专业的学术文献元数据提取助手。请仔细阅读这张中国高校学位论文封面图片，提取以下信息并严格以合法的 JSON 格式输出（不要输出任何 Markdown 代码块标记或额外解释）：

{
  "university": "培养单位/学校名称（优先识别顶部校名或底部落款；若顶部为艺术书法字，请结合校徽文字与右上角5位'单位代码/学校代码'准确推断完整校名）",
  "unit_code": "5位数字单位代码/学校代码（如10335，若无则填null）",
  "department": "所在院系/学院/学部名称（若无则填null）",
  "author": "论文作者/申请人/研究生姓名（注意：切勿填成指导教师或合作导师姓名）",
  "title_zh": "完整的中文论文题目（无论是否有'题目'前缀标签，均需完整提取；自动合并多行折行并去除下划线）",
  "title_en": "完整的英文论文题目（自动合并多行折行、去除下划线，并修复行尾断词连字符；若封面无英文题目则填null）",
  "degree": "学位级别（如：博士、硕士，若无法判断填null）"
}"""

def parse_vlm_json(raw_output: str) -> dict:
    """安全提取并解析模型返回的 JSON 字符串，防止前后夹杂多余字符"""
    cleaned = retest.sub(r"^```(?:json)?\s*|\s*```$", "", raw_output.strip(), flags=retest.IGNORECASE)
    match = retest.search(r"\{[\s\S]*\}", cleaned)
    if match:
        return json.loads(match.group(0))
    raise ValueError(f"无法解析模型输出为 JSON: {raw_output}")

def extract_universal_thesis_cover(image_path: str | Path) -> dict:
    """提取单张任意高校论文封面的核心元数据"""
    res_list = list(vlm_model.predict({
        "image": str(image_path),
        "query": UNIVERSAL_COVER_PROMPT
    }))
    if not res_list:
        return {}

    raw_text = res_list[0].get("result", "")
    metadata = parse_vlm_json(raw_text)

    # 后处理兜底：清洗可能残留的下划线或首尾空格
    for key in ["university", "department", "author", "title_zh", "title_en"]:
        if isinstance(metadata.get(key), str):
            val = retest.sub(r"_{2,}", "", metadata[key]).strip()
            metadata[key] = val if val else None

    return metadata

# 批量处理示例
if __name__ == "__main__":
    result = extract_universal_thesis_cover("../data/sample_image1.png")
    print(json.dumps(result, ensure_ascii=False, indent=2))
