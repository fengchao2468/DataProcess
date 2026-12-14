import cv2
from paddleocr import PPStructureV3, PaddleOCR, TextRecognition
import numpy as np


def extract_document_layout(img_path: str, output_dir: str = "../results"):
    img = cv2.imread(img_path)
    # 如果原图本身已经是高清整页图（宽度 > 1500），只需放大 1.5 倍即可，不要过度放大
  #  img_upscaled = cv2.resize(img, None, fx=2.5, fy=2.5, interpolation=cv2.INTER_CUBIC)

    pipeline = PPStructureV3(
        # lang="en",
        # # 1. 恢复为 'max' 并给足上限（3200），既不压缩清晰度，也不让图片过大超出感受野
        # text_det_limit_side_len=3200,
        # text_det_limit_type="max",
        # # 2. 核心：大幅降低像素阈值和框阈值（默认 0.3 和 0.6），把笔画较细的衬线体作者行捞出来！
        # text_det_thresh=0.15,
        # text_det_box_thresh=0.25,
        # text_det_unclip_ratio=1.6,
        # text_detection_model_name="PP-OCRv5_server_det",
        # text_recognition_model_name="PP-OCRv5_server_rec",

        lang="en",
        # 2. 核心：改回 'max'，避免图像被过度拉伸导致词间距断裂！
        text_det_limit_side_len=2500,
        text_det_limit_type="min",
        # 3. 极低检测阈值：把 "as a"、"model" 和整行作者全部捞出来
        # text_det_thresh=0.1,
        # text_det_box_thresh=0.2,
        # text_det_unclip_ratio=1.8,
        # 4. 关键：如果 PP-OCRv5_server_det 对这种细衬线体依然容易断框，
        # 强烈建议将检测模型切换为 PP-OCRv4_server_det（识别依然保留高精度的 PP-OCRv5_server_rec）！
        text_detection_model_name="PP-OCRv5_server_det",
        text_recognition_model_name="PP-OCRv5_server_rec",
        #use_formula_recognition=False,
    )

    local_ocr = PaddleOCR(
        lang="en",
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        text_det_limit_side_len=2500,
        text_det_limit_type="max",
        text_det_thresh=0.1,
        text_det_box_thresh=0.15,
        text_det_unclip_ratio=1.5,
        text_detection_model_name="PP-OCRv5_server_det",
        text_recognition_model_name="PP-OCRv5_server_rec",
    )

    # 1. 直接实例化纯文本识别器（完全跳过出问题的 det 检测器！）
    rec_only = TextRecognition(model_name="PP-OCRv5_server_rec")

    output = pipeline.predict(img)
    for res in output:
        for idx,block in enumerate(res["parsing_res_list"]):
            print(f"块 {idx} | 类型: {block.label:<10} | 坐标: {[int(v) for v in block.bbox]} | 内容: {block.content!r}")
        for block in res["parsing_res_list"]:
            # 命中被漏检的作者块（排除顶部微小的 Original Paper 标签：y1 > 80）
            if block.label == "text" and len(block.content.strip()) < 15:
                x1, y1, x2, y2 = [int(v) for v in block.bbox]
                if y1 < 50:
                    continue

                # 2. 关键：上边界保留 y1（不再 +15 削掉第一行顶部），下边界保持 y2 + 50，且不盲目 resize 放大
                author_crop = img[max(0, y1-15) : y2 + 50, max(0, x1 - 10) : x2 + 10]
                cv2.imwrite("debug_author_final.png", author_crop)

                ocr_res = local_ocr.predict(author_crop)
                print("=== 完整作者识别结果 ===")
                for r in ocr_res:
                    print("\n".join(r["rec_texts"]))


if __name__ == "__main__":
    extract_document_layout("../data/image_9765.png")