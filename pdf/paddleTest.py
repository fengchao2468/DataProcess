
import os
from typing import List, Dict, Any
from paddleocr import PaddleOCR


##针对双栏结构且包含图表，普通 OCR 逐行扫描，左右两栏的文字会混在一起，结果就是image1_output_normalOCR.txt
##
def init_ocr_engine(lang: str = "ch", use_gpu: bool = False, page_num: int = 0) -> PaddleOCR:
    """
    步骤 1：初始化 PaddleOCR 引擎
    建议在程序启动时只调用一次，避免重复加载模型浪费时间。

    :param lang: 语言模型 ('ch'中英文, 'en'英文, 'japan'日文等)
    :param use_gpu: 是否使用 GPU 加速
    :param page_num: 识别 PDF 时的最大页数，0 表示识别全部页面
    :return: PaddleOCR 实例对象
    """
    device = "gpu" if use_gpu else "cpu"
    ocr = PaddleOCR(
        use_textline_orientation=True,  # 新版文字方向检测参数（替代旧版 use_angle_cls）
        lang=lang,
        device=device                   # 新版硬件指定参数（替代旧版 use_gpu）
    )
    return ocr


def recognize_image(ocr_engine: PaddleOCR, img_path: str, min_score: float = 0.5) -> List[Dict[str, Any]]:
    """
    步骤 2A：识别单张图片

    :param ocr_engine: 已初始化的 PaddleOCR 引擎
    :param img_path: 图片文件路径
    :param min_score: 置信度过滤阈值，低于该分数的结果将被忽略
    :return: 包含文本、置信度和坐标的字典列表
    """
    if not os.path.exists(img_path):
        raise FileNotFoundError(f"找不到图片文件: {img_path}")

    results = ocr_engine.predict(img_path)
    extracted_data = []

    for res in results:
        # 新版返回的结果对象可直接按字典访问 rec_texts, rec_scores, dt_polys
        texts = res.get("rec_texts", [])
        scores = res.get("rec_scores", [])
        boxes = res.get("dt_polys", [])

        for text, score, box in zip(texts, scores, boxes):
            if float(score) >= min_score:
                extracted_data.append({
                    "text": text,
                    "confidence": round(float(score), 4),
                    "box": box.tolist() if hasattr(box, "tolist") else box
                })

    return extracted_data


def recognize_pdf(ocr_engine: PaddleOCR, pdf_path: str, min_score: float = 0.5) -> Dict[int, List[str]]:
    """
    步骤 2B：识别多页 PDF 文件

    :param ocr_engine: 已初始化的 PaddleOCR 引擎
    :param pdf_path: PDF 文件路径
    :param min_score: 置信度过滤阈值
    :return: 字典，Key 为页码（从 1 开始），Value 为该页识别出的文本行列表
    """
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"找不到 PDF 文件: {pdf_path}")

    results = ocr_engine.predict(pdf_path)
    pdf_pages_data = {}

    for page_idx, res in enumerate(results):
        texts = res.get("rec_texts", [])
        scores = res.get("rec_scores", [])

        page_texts = [
            text for text, score in zip(texts, scores)
            if float(score) >= min_score
        ]
        pdf_pages_data[page_idx + 1] = page_texts

    return pdf_pages_data

def save_text_to_file(text_lines: List[str], output_path: str) -> None:
    """
    步骤 3：将提取出的文本列表保存为本地 TXT 文件

    :param text_lines: 字符串列表
    :param output_path: 输出文件路径
    """
    with open(output_path, "w", encoding="utf-8") as f:
        for line in text_lines:
            f.write(line + "\n")
    print(f"结果已成功保存至: {output_path}")


# ==========================================
# 主程序调用示例
# ==========================================
if __name__ == "__main__":
    # 1. 全局初始化一次引擎
    engine = init_ocr_engine(lang="en", use_gpu=False)

    # 2. 示例：调用图片识别函数
    # try:
    #     img_res = recognize_image(engine, "../data/image1.png", min_score=0.6)
    #     print("--- 图片识别结果 ---")
    #     for item in img_res:
    #         print(f"[{item['confidence']}] {item['text']}")
    #
    #     # 提取纯文本并保存
    #     img_lines = [item["text"] for item in img_res]
    #     save_text_to_file(img_lines, "image_output1.txt")
    # except FileNotFoundError as e:
    #     print(e)

    # 3. 示例：调用 PDF 识别函数
    try:
        pdf_res = recognize_pdf(engine, "../data/PMC10226256.pdf", min_score=0.6)
        print("\n--- PDF 识别结果 ---")
        all_pdf_lines = []
        for page_num, lines in pdf_res.items():
            all_pdf_lines.append(f"=== 第 {page_num} 页 ===")
            all_pdf_lines.extend(lines)

        save_text_to_file(all_pdf_lines, "output/PMC10226256_output.txt")
    except FileNotFoundError as e:
        print(e)
