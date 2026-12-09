import json
import os
import retest
import time
from typing import Dict, List

import pymupdf  # PyMuPDF
from rapidocr_onnxruntime import RapidOCR

from utils.utils import clean_text


# 全局初始化 OCR 引擎
ocr_engine = RapidOCR()

def evaluate_text_quality(text: str) -> tuple[bool, str]:
    """评估提取出的文本是否合格（长度、乱码、有效字符密度）"""
    if len(text) < 30:
        return False, f"字数过少({len(text)}字)"
    if text.count("\ufffd") > 3:
        return False, "包含乱码字符"

    valid_chars = retest.findall(r"[\u4e00-\u9fa5a-zA-Z0-9]", text)
    valid_ratio = len(valid_chars) / len(text)
    if valid_ratio < 0.5:
        return False, f"有效文字占比过低({valid_ratio:.0%}，疑似纯标点噪音)"

    return True, "合格"


def get_large_image_ratio(page: pymupdf.Page) -> float:
    """【优化点1】计算页面中嵌入图片的累计面积占比，识别图文混排页"""
    images = page.get_images(full=True)
    if not images:
        return 0.0
    page_area = page.rect.width * page.rect.height
    if page_area <= 0:
        return 0.0

    img_area = 0.0
    for img in images:
        try:
            bbox = page.get_image_bbox(img)
            img_area += bbox.width * bbox.height
        except Exception:
            continue
    return img_area / page_area


def run_ocr_on_page(page: pymupdf.Page, dpi_scale: float = 2.0) -> str:
    """将单页 PDF 渲染为高清图像并执行 OCR 识别"""
    pix = page.get_pixmap(matrix=pymupdf.Matrix(dpi_scale, dpi_scale))
    ocr_result, _ = ocr_engine(pix.tobytes("png"))
    if not ocr_result:
        return ""

    # 【优化点2】修复索引：item[1]为识别文本，item[2]为置信度
    valid_lines = [
        item[1]
        for item in ocr_result
        if len(item) >= 3 and float(item[2]) > 0.6
    ]
    return clean_text("\n".join(valid_lines))


def extract_pdf_hybrid(
        pdf_path: str, output_jsonl: str = "extracted_pdf.jsonl"
) -> List[Dict]:
    """核心主函数：常规提取 + 大图混排补充 + 全页 OCR 兜底"""
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"找不到文件: {pdf_path}")

    results = []
    stats = {
        "text_direct": 0,
        "hybrid_merged": 0,
        "ocr_fallback": 0,
        "empty_or_failed": 0,
    }
    start_time = time.time()

    # 【优化点3】使用 with 安全管理文件句柄，防止内存泄漏
    with pymupdf.open(pdf_path) as doc:
        total_pages = len(doc)
        print(f"开始处理: {pdf_path} (共 {total_pages} 页)\n" + "-" * 50)

        for page_idx in range(total_pages):
            page_num = page_idx + 1
            try:
                page = doc[page_idx]
                cleaned_text = clean_text(page.get_text("text"))
                is_valid, reason = evaluate_text_quality(cleaned_text)
                img_ratio = get_large_image_ratio(page)

                # 分支 A：常规文本合格
                if is_valid:
                    # 【优化点4】若页面还包含占比较大的插图（>=25%），补充 OCR 提取图内文字
                    if img_ratio >= 0.25:
                        print(
                            f"[第 {page_num:03d} 页]"
                            f" 检测到图文混排(图占{img_ratio:.0%}) -> 补充识别图内文字..."
                        )
                        ocr_text = run_ocr_on_page(page, dpi_scale=2.0)
                        if len(ocr_text) > len(cleaned_text) * 1.15:
                            cleaned_text = ocr_text
                            extract_method = "hybrid_ocr_enhanced"
                            stats["hybrid_merged"] += 1
                        else:
                            extract_method = "text_direct"
                            stats["text_direct"] += 1
                    else:
                        extract_method = "text_direct"
                        stats["text_direct"] += 1

                # 分支 B：常规文本不合格（扫描件/纯标点假文本页），启动全页 OCR 兜底
                else:
                    print(
                        f"[第 {page_num:03d} 页] 常规提取未通过({reason}) -> 启动"
                        " OCR 兜底..."
                    )
                    ocr_text = run_ocr_on_page(page, dpi_scale=2.0)
                    ocr_valid, ocr_reason = evaluate_text_quality(ocr_text)

                    if ocr_valid:
                        cleaned_text = ocr_text
                        extract_method = "ocr_fallback"
                        stats["ocr_fallback"] += 1
                        print(
                            f"[第 {page_num:03d} 页] OCR 识别成功！(提取"
                            f" {len(cleaned_text)} 字)"
                        )
                    else:
                        stats["empty_or_failed"] += 1
                        print(
                            f"[第 {page_num:03d} 页] OCR"
                            f" 后仍无有效内容({ocr_reason})，跳过。"
                        )
                        continue

                results.append({
                    "source_uri": pdf_path,
                    "source_type": "pdf",
                    "page": page_num,
                    "extract_method": extract_method,
                    "char_count": len(cleaned_text),
                    "content": cleaned_text,
                })

            except Exception as e:
                stats["empty_or_failed"] += 1
                print(f"[第 {page_num:03d} 页] 解析异常已跳过: {e}")

   # with open(output_jsonl, "w", encoding="utf-8") as f:
   #     for item in results:
   #          f.write(json.dumps(item, ensure_ascii=False) + "\n")

    # elapsed = time.time() - start_time
    # print("-" * 50)
    # print(f"处理完成！总耗时: {elapsed:.2f} 秒")
    # print(f"常规文本直接提取:   {stats['text_direct']} 页")
    # print(f"图文混排OCR增强:    {stats['hybrid_merged']} 页")
    # print(f"扫描页OCR兜底提取:  {stats['ocr_fallback']} 页")
    # print(f"无效空白/异常跳过:  {stats['empty_or_failed']} 页")
    # print(f"结果已保存至:       {output_jsonl}")

    return results