import os
import json
import logging
from paddleocr import PPStructureV3
from paddlex.inference.pipelines import load_pipeline_config
from datacleaner.cleanerTest import clean_and_merge_academic_blocks

# 屏蔽冗余日志
logging.getLogger("ppocr").setLevel(logging.ERROR)


def extract_document_layout(img_path: str, output_dir: str = "../results"):
    """
    使用 PaddleOCR 3.x 的 PPStructureV3 提取双栏排版文档：
    1. 自动区分左栏、右栏，还原正确的阅读顺序
    2. 自动识别表格并导出为 Markdown 和 HTML
    3. 自动保存结构化 JSON 结果
    """
    if not os.path.exists(img_path):
        raise FileNotFoundError(f"找不到文件: {img_path}")

    os.makedirs(output_dir, exist_ok=True)

    config = load_pipeline_config("PP-StructureV3")

# 2. 按需修改表格子产线参数
    sub_modules = config["SubPipelines"]["TableRecognition"]["SubModules"]

    # 将有线表结构模型替换为无线表结构模型，实现全量强制走无线表逻辑
    #解决三线表表头对不齐的问题
    sub_modules["WiredTableStructureRecognition"]["model_name"] = "SLANeXt_wireless"
    sub_modules["WiredTableCellsDetection"]["model_name"] = "RT-DETR-L_wireless_table_cell_det"


    # 1. 初始化版面分析引擎
    # use_doc_orientation_classify: 文档方向矫正
    # use_doc_unwarping: 文本图像矫正（针对拍照弯曲）
    # use_table_recognition: 开启表格结构识别
    # use_chart_recognition:开启图表识别
    pipeline = PPStructureV3(

      #  paddlex_config="../config/PP-StructureV3.yaml",
        paddlex_config=config,

       # use_doc_orientation_classify=False,
      #  use_doc_unwarping=False,   #“文本图像矫正（文档展平）”
     #   use_table_recognition=False, #表格识别子产线，用于将文档中的传统二维表格（有线表、无线表等）还原为结构化的 HTML 或 Markdown 表格数据。关闭时，表格可能仅作为普通文本块按行输出
      #  use_chart_recognition=False, #图变表格，不再是图片格式；用于理解文档中的统计图表（如柱状图、折线图、饼图等），并将其底层数据提取转换（还原）为结构化的表格数据。关闭时，图表则仅保留为图片占位或提取图内零散文字
       device="cpu",  # 如有显卡可改为 "gpu"

        # #####针对英文论文的小字体，指定英文专用高精度识别模型
     #   text_recognition_model_name="en_PP-OCRv4_mobile_rec",#纯英文字符集模型，字典里只有 A-Z、a-z、0-9 和基础英文标点
        # 2. 表格内含大量 ✓、*、† 等上标符号时，关闭公式识别可防止单元格坐标被打乱
      #  use_formula_recognition=False,#关闭后，影响正文的识别
        # 放大检测端限制边长，保住小字细节
     #   text_det_limit_side_len=2048, #从2560改为2048
      #  text_det_limit_type="max",
      #  text_det_unclip_ratio=1.5, #恢复默认的文本检测框外扩比例（切勿用 1.8，防止表格相邻列文本框粘连）

      #  z针对第31页，表格中两列内容合并：2. 缩小文本框外扩比例（默认 1.5 -> 1.25），防止表格里相邻列的文字外扩后粘连在一起！
       # text_det_unclip_ratio=1.25,
       # text_det_limit_side_len=2048,


        # 针对论文小字调优第一次
        # 1. 调大检测边长上限（默认 960）：提升高分辨率论文截图的小字检出率
        # text_det_limit_side_len=1920,
        # text_det_limit_type='max',
        # # 2. 降低检测二值化阈值（默认 0.3）和框阈值（默认 0.6）：防止小字和上标数字被过滤掉
        # text_det_thresh=0.2,
        # text_det_box_thresh=0.4,
        # # 3. 适当放大文本框裁剪比例（默认 1.5）：避免上标数字（如 Koong¹）顶部被裁断
        # text_det_unclip_ratio=1.8,
        # # 4. 英文论文建议显式指定 lang='en'，识别精度高于中英混合模型
        # lang='en',

        #第二次
        lang="en",
            # 2. 关键：改用 "min" 或调大上限到 4000，防止超宽长图被缩小！
        text_det_limit_side_len=2500,
        text_det_limit_type="min",  # 保证短边至少达到 2500，绝不向下压缩原图
            # 3. 识别模型务必换成 server 级高精度模型（mobile 模型对密集小字极易乱码）
        text_detection_model_name="PP-OCRv5_server_det",
        text_recognition_model_name="PP-OCRv5_server_rec",
            # 4. 稍微降低 unclip_ratio，防止行距较近的 5 行小字粘连在一起
        text_det_unclip_ratio=1.5,

        use_formula_recognition=False,
        # layout_threshold={
        #     "footnote": 0.1,  # 降低脚注检出门槛
        #     "text": 0.55      # 略微提高普通正文门槛，减少误判
        # }
        enable_mkldnn=False,# 在 CPU 上启用 oneDNN（MKL-DNN）加速时的一个已知缺陷，禁用


    )

    # 2. 执行版面解析与推理
    results = pipeline.predict(input=img_path,
        # 4. 针对无线三线表，开启基于单元格的 OCR 切分重识别（防止跨列粘连）
       # use_ocr_results_with_table_cells=True,
                               )


    for idx, res in enumerate(results):
        # 方式 A：直接利用官方内置方法一键导出为 Markdown（已自动排好双栏顺序并嵌入表格）
        md_path = os.path.join(output_dir, f"page_{idx + 1}.md")

        res.save_to_markdown(save_path=output_dir)
        print(f"✅ 已自动按双栏阅读顺序生成 Markdown 文件至目录: {output_dir}")

        # 方式 B：一键导出包含所有坐标、版面类型、表格HTML的完整 JSON
        res.save_to_json(save_path=output_dir)

        res.save_to_img(save_path=output_dir) #版本分析结果图

        # 方式 C：在代码中逐块遍历解析（如果你想自定义处理逻辑）
        print("\n--- 按阅读顺序解析出的版面区块 ---")
        references = []
        title = []
        abstract = []
        author = []
        parsing_res_list = res.json["res"].get("parsing_res_list", [])
        labels = set()
        for block in clean_and_merge_academic_blocks(parsing_res_list):
            block_label = block.get("block_label")     # 类型: text(正文), table(表格), figure(图表), title(标题)等
            block_content = block.get("block_content") # 提取出的文本或表格 HTML/Markdown
            block_order = block.get("block_order")     # 自动计算出的阅读顺序序号
            labels.add(block_label)
            print(f"[顺序 {block_order} | 类型: {block_label}]")
            print(block_content)
            print("-" * 40)

            if block_label.lower() =='reference':
                references.append(block_content)

            elif block_label.lower() =='doc_title':
                title.append(block_content)

            elif block_label.lower() =='abstract':
                abstract.append(block_content)

            elif block_label.lower() =='author':
                author.append(block_content)

        print("-" * 40)

        print("references:", references)
        print("title:", title)
        print("abstract:", abstract)
        print("author:", author)
        print(f"labels:{labels}")

# ==========================================
# 调用示例
# ==========================================
if __name__ == "__main__":
    # 传入你的论文图片路径
    extract_document_layout("../data/PMC10226256.pdf", output_dir="../results/PPStructure/PMC10226256") #image1.png
