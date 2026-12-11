
import retest
def clean(text:str) -> str:

    # 1. 将过时的 {\tt ...} 替换为标准的 \mathrm{...}
    md_text = retest.sub(r"\\tt(\s+[^}]+)", r"\\mathrm{\1}", text)
    print(md_text)
    # 2. 去掉 \mathrm{F B G} 内部多余的单字符空格
    md_text = retest.sub(r"\\mathrm\{([A-Za-z\s]+)\}", lambda m: f"\\mathrm{{{m.group(1).replace(' ', '')}}}", md_text)
    print(md_text)
    # 3. 小于号的时候，要在小于号后面加个空格，直接相连会导致后面内容不显示
   # md_text = re.sub(r"\s*<(\w)",r"< \1",md_text)
    md_text = retest.sub(r"\$\$[\s\S]*?\$\$|(?<!\$)\$(?!\$)[^\n$]+?(?<!\$)\$(?!\$)",
                         lambda m: retest.sub(r"<(\w)", r"< \1", m.group(0)),
                         md_text)

    return md_text

if __name__ == "__main__":
    str=r"$$F W H M_{_{\mathrm{F P I}}}<F W H M_{_{\mathrm{F B G}}}$$"
    #$$F W H M_{_{\mathrm{F P I}}}<F W H M_{_{\mathrm{F B G}}}$$
    print(clean(str))