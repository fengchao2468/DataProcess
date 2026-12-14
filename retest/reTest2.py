import re

if __name__ == "__main__":

    text = "US $1756"
    print(text)
    pattern = re.compile(r"(\bUS\s*)(\$)(?=\d+)")
    pattern2 = re.compile(r"(\$)")
    text = pattern.sub(r"\1\\\2", text)
    print(text)
    text = "US $1756"
    print(pattern.sub(r"\1", text))

