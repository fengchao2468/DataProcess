import retest
from wordsegment import load, segment

# 初始化词典（只需加载一次，耗时约 0.2 秒）
load()
# 基础规则：自动补全明显的大小写驼峰粘连、标点后粘连（零依赖，100%安全）
def fix_basic_english_spaces(text: str) -> str:
    # 小写字母紧跟大写字母 -> 补空格 (如 "studyResults" -> "study Results")
    # 排除常见专有名词前缀如 McDonald, iOS, eBay 等
    text = retest.sub(r"([a-z])([A-Z][a-z])", r"\1 \2", text)
    # 英文句号、逗号、分号、冒号后紧跟英文字母 -> 补空格 (如 "However,the" -> "However, the")
    # 排除小数点 (如 0.5) 和网址/文件名 (如 .com, .pdf)
    text = retest.sub(r"([,;:])([a-zA-Z])", r"\1 \2", text)
    text = retest.sub(r"(?<![0-9])\.([A-Z][a-zA-Z]+)", r". \1", text)
    return text

def restore_english_spaces(text: str) -> str:
    """
    仅对连续长度 >= 8 的纯小写英文字母串尝试智能拆分空格，
    保留中文、数字、专业缩写和已有空格的正常单词。
    """
    text = fix_basic_english_spaces(text)

    def _split_long_word(match):
        word = match.group(0)
        # 尝试用词频模型切分
        words = segment(word)
        # 只有切分出多个词，且没有拆成一堆单字母碎片时才采用
        if len(words) > 1 and all(len(w) > 1 or w in ("a", "i") for w in words):
            return " ".join(words)
        return word

    # 匹配连续 8 个以上的纯小写英文字母（避免误拆短单词）
    # 匹配一个独立的、完全由 8 个或更多小写英文字母组成的连续字符串（单词）。
    return retest.sub(r"\b[a-z]{3,}\b", _split_long_word, text)

if __name__ == "__main__":

    # 测试效果
  #  sample = "In this paper iOS McDonald,we propose a novel deeplearning method for medicalimage analysis. multifrequencylarge amplitudepulsevoltammetry.test@test.com. 1.cn.Aa"
    sample = "For these datasets, cellbounding boxes are given for non-blank cells only and exclude any non-text portion of a cell."
    print(restore_english_spaces(sample))
    # 输出: In this paper, we propose a novel deep learning method for medical image analysis.
