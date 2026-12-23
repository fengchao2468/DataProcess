import json
from pathlib import Path
import os
os.environ["HF_ENDPOINT"] = "https://alpha.hf-mirror.com" #访问不了官网，改为镜像.docling 首次运行回去Hugging face下载模型
from docling.document_converter import DocumentConverter, PdfFormatOption

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (
    PdfPipelineOptions,
    TableFormerMode,
    RapidOcrOptions,
)

from docling_core.types.doc import ImageRefMode, PictureItem, TableItem, FormulaItem, TextItem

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

    #启用后Docling会根据书签、编号、字体样式自动推断标题的真实层级，解决默认扁平的问题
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

    result = converter.convert("../data/PMC10226256.pdf")  # 本地路径或 URL 均可
    doc = result.document
    # # 1. 导出为 Markdown（最常用）
    # md_text = doc.export_to_markdown()
    # Path("PMC10226256.md").write_text(md_text, encoding="utf-8")
    # #
    # # 2. 导出为无损 JSON（保留所有版面坐标 bbox、页码、表格结构）
    # json_text = doc.model_dump_json(indent=2)
    # Path("PMC10226256.json").write_text(json_text, encoding="utf-8")
    #
    # doc.save_as_markdown(
    #     filename=Path("output/PMC10226256.md"),
    #     image_mode=ImageRefMode.REFERENCED,  # 生成 ![](paper_artifacts/image_001.png) 相对路径链接
    # )

    # for idx, table in enumerate(doc.tables):
    #     # 直接转为 Pandas DataFrame（必须传入 doc 对象以解析单元格引用）
    #     df = table.export_to_dataframe(doc=doc)
    #     print(f"--- 第 {idx + 1} 张表 ---")
    #     print(df)
    #     df.to_csv(f"table_{idx + 1}.csv", index=False, encoding="utf-8-sig")

    clean_paragraphs = []
    furniture_paragraphs = []
    item_labels =set()
    for item, level in doc.iterate_items(included_content_layers={ContentLayer.BODY,ContentLayer.FURNITURE}):
        if item.content_layer == ContentLayer.BODY and hasattr(item, "text"):
            clean_paragraphs.append(item.text)
        elif item.content_layer ==ContentLayer.FURNITURE and hasattr(item, "text"):
            # print("#######FURNITURE")
            furniture_paragraphs.append(item.text)

        if isinstance(item,TextItem):
            print(f"[{item.label}] [{level}][{item.prov[0].page_no}] {item.text}")


        # elif isinstance(item,PictureItem):
        #     print("#######PictureItem")
            # print(item.label,item.image,item.meta)
        elif isinstance(item,TableItem):

            print(f"#######TableItem{item.label}")
            for ref in item.captions:          # table.captions 是 list[RefItem]
                caption_item = ref.resolve(doc) # 返回 TextItem
                print(caption_item.text)        # 实际的标题文本
            df = item.export_to_dataframe()
            print(df)
            for cell in item.data.table_cells:
                print(f"{cell.start_col_offset_idx},{cell.end_col_offset_idx}")
                print(f"{cell.start_row_offset_idx},{cell.end_row_offset_idx}")
                print(f"{cell.row_span},{cell.col_span}")
                print(f"{cell.row_header},{cell.column_header}")#是否为行标题，是否为列标题
                print(f"{cell.text}")
            print(item.captions) #返回的是[RefItem(cref='#/texts/34')]，要去doc.texts[34]这里取值
            # print(item.image)

        elif isinstance(item,FormulaItem):
            print("#######FormulaItem")
            print(item.text)

        item_labels.add(item.label)
    print("\n".join(item_labels))

  #  print("\n\n".join(clean_paragraphs))
  #   Path("PMC10226256_body.text").write_text("\n\n".join(clean_paragraphs), encoding="utf-8")

  #  print("\n\n".join(furniture_paragraphs))
  #   Path("PMC10226256_furniture.text").write_text("\n\n".join(furniture_paragraphs), encoding="utf-8")

    # for text in doc.texts:
    #     print(f"[{text.label}] {text.text}")
    #
    for idx,table in enumerate(doc.tables,start=1):
        df = table.export_to_dataframe(doc=doc)
        t_list = df.to_dict("records")

        # with open(f"PMC10226256_tables_{idx}.jsonl","w",encoding="utf-8") as f:
        #     f.writelines(
        #         json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n"
        #         for rec in t_list if rec
        #     )
        for ref in table.captions:          # table.captions 是 list[RefItem]
          caption_item = ref.resolve(doc) # 返回 TextItem
          print(caption_item.text)        # 实际的标题文本


    # for idx,picture in enumerate(doc.pictures,start=1):
    #     cap = picture.caption_text(doc)
    #     img = picture.get_image(doc)
    #     img.save(Path(f"PMC10226256_pic_{idx}.png"),format="PNG")
    #     Path(f"PMC10226256_pic_{idx}.text").write_text(cap, encoding="utf-8")

    # 初始化分块器（自动按章节结构 + 表格边界切分）
    # chunker = HybridChunker(
    #     max_tokens=512,      # 每个分块最大 Token 数
    #     merge_peers=True,    # 自动合并同级过短的相邻段落
    # )
    #
    # for i, chunk in enumerate(chunker.chunk(dl_doc=doc)):
    #     # contextualize() 会自动在分块顶部加上当前所属的“一级标题 > 二级标题”上下文
    #     enriched_text = chunker.contextualize(chunk=chunk)
    #     print(f"=== Chunk {i + 1} ===")
    #     print(enriched_text)