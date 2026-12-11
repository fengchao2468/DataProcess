import retest
from pathlib import Path

def format_references_newlines(md_text: str) -> str:
    """
    修复 Markdown 参考文献因单换行 (\n) 导致预览粘连成一整段的问题，
    同时拆分同一行内粘连的多条文献编号（如 '...4529[6] Raederstorff...'）。
    """
    lines = md_text.splitlines()
    result_lines = []
    in_ref_section = False

    for line in lines:
        stripped = line.strip()

        # 1. 检测是否进入“参考文献”或“References”章节
        #从行首开始匹配，1-6个#；#后面匹配0或多个*；非捕获组，匹配中文参考文献或者英文References；\b单词边界
        if retest.match(r"^#{1,6}\s*(?:参考文献|References)\b", stripped, flags=retest.IGNORECASE):
            in_ref_section = True
            result_lines.append(line)
            continue

        # 遇到下一个一级/二级大标题（如“致谢”、“附录”），退出参考文献模式
        if in_ref_section and retest.match(r"^#{1,2}\s+(?!参考文献|References)", stripped, flags=retest.IGNORECASE):
            in_ref_section = False

        # 2. 在参考文献区域内（或行首以 [数字] 开头的文献行）
        # 行首必须是以方括号包裹的数字开头，后面匹配0个或多个*，紧接着必须是英文字母（英文作者姓氏）或汉字（中文作者姓名），排除 [1] = 10 这类公式编号
        if in_ref_section or retest.match(r"^\[\d+\]\s*[A-Za-z\u4e00-\u9fa5]", stripped):
            if stripped:
                # 拆分挤在同一行里的多条文献编号，如 "...4529[6] Raederstorff" -> "...4529\n\n[6] Raederstorff"
                # • 要求当前匹配的位置不能是行首（行首的 [5] 本来就在开头，不需要在它前面加换行）。

                split_line = retest.sub(
                    r"(?<!^)\s*(\[\d+\])\s*(?=[A-Z\u4e00-\u9fa5])",
                    r"\n\n\1 ",
                    stripped,
                )

                result_lines.append(split_line)
                result_lines.append("")  # 追加空行，确保 Markdown 预览独立分段换行
            continue
        if len(result_lines)>0:
            result_lines.pop();
        result_lines.append(line)
        result_lines.append("")

        # 合并多余连续空行（最多保留两个换行符 \n\n）
    output = "\n".join(result_lines)
    return retest.sub(r"\n{3,}", "\n\n", output)

if __name__ == "__main__":
    input_path = Path("../results/PPStructure/sample/sample_68.md")
    output_path = Path("../results/PPStructure/sample/cleaner/sample_68.md")
    data = input_path.read_text(encoding="utf-8", errors="replace")
    print(data.splitlines())
    data = format_references_newlines(data)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(data, encoding="utf-8")

    print(f"MD处理完成！已保存至: {output_path}")
