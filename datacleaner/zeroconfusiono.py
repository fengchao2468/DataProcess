import retest

# 白名单：合法包含字母与数字 0 的常见缩写/型号（绝对不改）
VALID_ALPHANUM_WHITELIST = {
    "H2O", "CO2", "SO2", "NO2", "O2", "O3", "N2O", "SiO2", "TiO2", "Fe2O3", "Al2O3",
    "A0", "B0", "C0", "P0", "T0", "V0", "I0", "F0", "U0", "R0",
    "USB2", "USB3", "MP3", "MP4", "3D", "2D", "4K", "8K", "5G", "6G", "COVID"
}

def zero_confusion_o(text:str) ->str:
    """
    修复 OCR 中数字 '0' 与字母 'o'/'O' 的形近混淆：
    1. 数字串中间或末尾夹杂的字母 o/O（如 '20opm' -> '200pm', '1O0mg' -> '100mg', '50o' -> '500'）
    2. 国际标准纸张/图纸规格 A0~A5、B0~B5（如 'AO' -> 'A0', 'Bo' -> 'B0'）
    """
    text = retest.sub(
        r"(?<=[0-9])[oO](?=[0-9]|pm|nm|μm|um|mm|cm|m|mg|μg|ug|g|kg|mL|L|Hz|kHz|MHz|GHz|V|mV|A|mA|W|s|ms|min|h|℃|%|\b)",
        "0",
        text
    )

    # 规则 2：修复纸张/图纸尺寸规格 AO / Bo（如 "AO纸"、"AO幅面"、"size AO" -> "A0"）
    # 严格限定独立词边界，绝不会误伤正常英文单词（如 "About"、"BOOK"）
    text = retest.sub(r"\b([AB])[oO]\b", r"\g<1>0", text)

    return text

def o_confusion_zero(word:str) ->str:
    """
    修复英文单词中字母 'o' 或 'O' 被 OCR 误识别为数字 '0' 的错误。
    典型案例:
    - 单词中间: 'meth0d' -> 'method', 'pr0cess' -> 'process', 'C0NTROL' -> 'CONTROL'
    - 单词开头: '0ptical' -> 'Optical', '0nly' -> 'Only'
    - 单词结尾: 't0' -> 'to', 'tw0' -> 'two'
    安全放行:
    - 纯数字 (200, 10.5)、单位数值 (200pm, 100mg)、化学式 (CO2, H2O) 和纸张规格 (A0)
    """
    def _replace_word(match: retest.Match) -> str:
        text = match.group(0)
        if "0" not in text or text.upper() in VALID_ALPHANUM_WHITELIST:
            return text

        # 2. 排除合法的“字母+纯数字编号/型号”（如 Fig10, Table20, S10, G01, LED100）
        # 这类词的特征是：前半部分是纯字母，后半部分是纯数字（如 S10, V20, Type10）

        if retest.fullmatch(r"[a-zA-Z]+[0-9]+", text) and not retest.fullmatch(r"[a-zA-Z]+0", text):
            # 但像 "t0"、"d0"、"g0"、"tw0"、"als0"、"int0" 这种单个 0 结尾的极可能是单词
            return text

        # 3. 情况 A：单词开头是 '0' 紧跟至少 2 个英文字母（如 "0ptical" -> "Optical", "0ver" -> "Over"）
        if retest.match(r"^0[a-z]{2,}", text):
            text = "O" + text[1:]
        elif retest.match(r"^0[A-Z]{2,}", text):
            text = "O" + text[1:]

        # 4. 情况 B：'0' 被夹在英文字母中间（如 "meth0d" -> "method", "PR0JECT" -> "PROJECT"）
        # 如果前后都是大写，替换为大写 'O'；否则替换为小写 'o'
        text = retest.sub(r"(?<=[A-Z])0(?=[A-Z])", "O", text)
        text = retest.sub(r"(?<=[a-zA-Z])0(?=[a-zA-Z])", "o", text)

        # 5. 情况 C：小写英文单词末尾的单个 '0'（如 "t0" -> "to", "int0" -> "into", "als0" -> "also"）
        # 排除 A0/B0 等大写编号
        if retest.fullmatch(r"[a-z]+0", text):
            text = text[:-1] + "o"

        return text

    # 匹配文本中所有字母和数字混合的词块
    # r"\b[a-zA-Z0-9]+\b"（找词规则），\b（单词边界）：确保只抓完整的词，不从半截单词里硬切；[a-zA-Z0-9]+：匹配 1 个或多个连续的英文字母（大小写均可）或数字（0-9）
    # 通常 re.sub 的第二个参数是一个固定的替换字符串（如 "0"），但这里传入的是一个函数名 _replace_word。
    # _replace_word（回调函数），执行机制：正则每在文本里抓到一个词块（比如 "meth0d"），就会自动调用一次 _replace_word(match)，把匹配对象 match 传进去。
    return retest.sub(r"\b[a-zA-Z0-9]+\b", _replace_word, word)

if __name__ == "__main__":

    # str = r"bo0k"
    # print(zero_confusion_o(str))

    # 测试效果
    samples = [
        "0ptical meth0d is used t0 analyze the pr0cess of C0NTROL group.",
        "正常编号如 Fig10、Table20、A0纸张、CO2 和 200pm 均不受影响。",
    ]
    for s in samples:
        print("原文:", s)
        print("修复:", o_confusion_zero(s))
        print("-" * 30)
