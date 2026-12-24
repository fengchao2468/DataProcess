import unicodedata

import charset_normalizer


def detect_encoding(raw:bytes)->str:
    result = charset_normalizer.from_bytes(raw).best()
    return result.encoding if result and result.encoding else "utf-8"

def decode_bytes(raw:bytes)->str:
    src_enc = detect_encoding(raw)
    text = raw.decode(src_enc, errors='replace')
    return text

def unicode_normalize(option:str,text:str)->str:
    if option not in {"NFC","NFD","NFKC","NFKD"}:
        raise ValueError(f"option={option}，输入错误")
    return unicodedata.normalize(option,text)

def strip_invisible(text:str)->str:
    return "".join(
        ch for ch in text
        if ch in "\n\t" or unicodedata.category(ch) not in("Cc","Cf")
    )

if __name__ == "__main__":
    unknown_bytes = b'\xc3\xa9l\xc3\xa9phant'  # 这是一个UTF-8编码的'éléphant'
    ascii_bytes = b'hello world'
    print(detect_encoding(unknown_bytes))
    print(detect_encoding(ascii_bytes))

    print(decode_bytes(unknown_bytes))
    print(decode_bytes(ascii_bytes))

    for option in {"NFC","NFD","NFKC","NFKD"}:
        text = unicode_normalize(option,decode_bytes(unknown_bytes))
        length = len(text)
        print(f"{option},{text},{length}")
