from pathlib import Path
from docling.document_converter import DocumentConverter, PdfFormatOption

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (
    PdfPipelineOptions,
    TableFormerMode,
    RapidOcrOptions,
)

from docling_core.types.doc import ImageRefMode

from docling_core.types.doc import ContentLayer

from docling.document_converter import DocumentConverter
from docling.chunking import HybridChunker


if __name__ == '__main__':
    # encoding = "utf-8"
    # source = "https://arxiv.org/pdf/2408.09869"  # 也支持本地路径
    # converter = DocumentConverter()
    # result = converter.convert(source)
    #
    # print(result.document.export_to_markdown())   # 导出 Markdown
    # result.document.save_as_json("output.json")   # 无损 JSON

    # 1. 配置 PDF 解析管线
    pipeline_options = PdfPipelineOptions()

    # 开启 OCR（处理扫描件或嵌入式乱码字体）
    pipeline_options.do_ocr = True
    # 使用 RapidOCR 引擎（内置 PP-OCR 模型，对中文和英文混合识别效果极佳）
    pipeline_options.ocr_options = RapidOcrOptions()

    # 开启表格结构识别，并设为 ACCURATE（高精度模式，复杂合并单元格必开）
    pipeline_options.do_table_structure = True
    pipeline_options.table_structure_options.mode = TableFormerMode.ACCURATE

    # 开启数学公式识别（自动转为标准 LaTeX $...$ 和 $$...$$）
    pipeline_options.do_formula_enrichment = True

    # 开启代码块识别
    pipeline_options.do_code_enrichment = True

    # 保存文档中的图表图片（用于导出 Markdown 时保留图片文件）
    pipeline_options.generate_picture_images = True
    pipeline_options.images_scale = 2.0  # 2倍高清分辨率导出图片

    if hasattr(pipeline_options, "heading_hierarchy_options"):
        from docling.datamodel.pipeline_options import HeadingHierarchyOptions
        pipeline_options.heading_hierarchy_options = HeadingHierarchyOptions(enabled=True)
    elif hasattr(pipeline_options, "do_heading_hierarchy"):
        pipeline_options.do_heading_hierarchy = True

    # 2. 初始化转换器
    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
        }
    )

    result = converter.convert("../data/PMC10019765.pdf")  # 本地路径或 URL 均可
    doc = result.document
    # # 1. 导出为 Markdown（最常用）
    # md_text = doc.export_to_markdown()
    # Path("output.md").write_text(md_text, encoding="utf-8")
    #
    # # 2. 导出为无损 JSON（保留所有版面坐标 bbox、页码、表格结构）
    # json_text = doc.model_dump_json(indent=2)
    # Path("output.json").write_text(json_text, encoding="utf-8")

    # doc.save_as_markdown(
    #     filename=Path("output/PMC10019765.md"),
    #     image_mode=ImageRefMode.REFERENCED,  # 生成 ![](paper_artifacts/image_001.png) 相对路径链接
    # )

    # for idx, table in enumerate(doc.tables):
    #     # 直接转为 Pandas DataFrame（必须传入 doc 对象以解析单元格引用）
    #     df = table.export_to_dataframe(doc=doc)
    #     print(f"--- 第 {idx + 1} 张表 ---")
    #     print(df)
    #     df.to_csv(f"table_{idx + 1}.csv", index=False, encoding="utf-8-sig")

    # clean_paragraphs = []
    # for item, level in doc.iterate_items():
    #     if item.content_layer == ContentLayer.BODY and hasattr(item, "text"):
    #         clean_paragraphs.append(item.text)

    # print("\n\n".join(clean_paragraphs))

    # 初始化分块器（自动按章节结构 + 表格边界切分）
    chunker = HybridChunker(
        max_tokens=512,      # 每个分块最大 Token 数
        merge_peers=True,    # 自动合并同级过短的相邻段落
    )

    for i, chunk in enumerate(chunker.chunk(dl_doc=doc)):
        # contextualize() 会自动在分块顶部加上当前所属的“一级标题 > 二级标题”上下文
        enriched_text = chunker.contextualize(chunk=chunk)
        print(f"=== Chunk {i + 1} ===")
        print(enriched_text)