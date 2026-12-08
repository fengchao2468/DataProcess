from pdf.pdfParser import  extract_pdf_hybrid
from utils.pipeline import run_pipeline
from web.webParser import parse_web

if __name__ == "__main__":
  #  extract_pdf_hybrid("data/sample.pdf", output_jsonl="results/sample_extracted.jsonl")
   # parse_web("https://huggingface.co/")
  # 测试输入（你可以替换成自己的本地 PDF 路径和目标网址）
  sample_pdfs = ["data/sample.pdf"]
  sample_urls = [
    "https://en.wikipedia.org/wiki/Rag",
    "https://wikipedia.org",  # 故意放一个重复链接测试去重
  ]
  run_pipeline(sample_pdfs, sample_urls, version_tag="v1.0_test")