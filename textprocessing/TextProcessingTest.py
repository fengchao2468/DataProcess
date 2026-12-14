from functools import partial
from os.path import join

from text_preprocessing import preprocess_text, substitute_token, remove_itemized_bullet_and_numbering, remove_name, \
    remove_ssn, remove_credit_card_number, remove_special_character, remove_whitespace, tokenize_word, \
    remove_phone_number, expand_contraction, normalize_unicode, check_spelling
from text_preprocessing import to_lower,remove_email,remove_url,remove_punctuation,lemmatize_word

def ensure_str(func):
    def wrapper(text):
        if isinstance(text, list):
            text = " ".join(text)
        res = func(text)
        return " ".join(res) if isinstance(res, list) else res
    return wrapper

if __name__ =="__main__":
    raw_text = "Hello!!! Contact us at support@example.com or visit https://example.com. Running faster!"
    clean_text = preprocess_text(raw_text)
    print("默认清洗:", clean_text) #（转小写、去邮箱、去网址、去标点、去数字、去停用词、词形还原等）

    custom_pipeline = [to_lower,remove_email,remove_url,remove_punctuation,lemmatize_word]
    clean_text_custom = preprocess_text(raw_text,custom_pipeline)
    print("自定义清洗:", clean_text_custom)

    #
    #默认清洗: hello contact u visit running faster
    #自定义清洗: hello contact u at or visit running faster
    #自定义清洗2: hello contact us at  or visit  running faster
    custom_pipeline = [to_lower,remove_email,remove_url,remove_punctuation]
    clean_text_custom = preprocess_text(raw_text,custom_pipeline)
    print("自定义清洗2:", clean_text_custom)

    steps = [to_lower, remove_url, lemmatize_word]
    sample = "Cats are running at https://example.org"
    print(preprocess_text(sample, steps)) #cat are running at


    raw = "1. John Doe (SSN: 123-45-6789) paid $500 via card 4532015112830366: Team A vs Team B! 2. my phone number is (123) 456-7890. I can't go. café naïve"

    # 自定义词替换规则
    custom_sub = partial(substitute_token, sub_dict={"vs": "versus"})


    pipeline = [
        normalize_unicode,
        remove_itemized_bullet_and_numbering, # str -> str ，remove_itemized_bullet_and_numbering 的正则规则通常要求序号前面带有空白或换行符（例如匹配 "\s\d+\."）
        remove_credit_card_number, # str -> str
        remove_phone_number, # str -> str. 去除美国号码，不适用中国号码
        remove_ssn, # str -> str
        remove_special_character, # str -> 默认只清理“不在常规 ASCII 标点范围内的特殊字符”（即保留了 string.punctuation），因此 $ 和常规标点被放行了
        expand_contraction,  # str -> str
        remove_punctuation,
        remove_name, #Union[str, List[str]]) -> List[str] remove_name 底层使用的是 NLTK 的 ne_chunk（基于早期的最大熵统计模型，而非词典）。
        " ".join,
        to_lower, # str -> str
        #check_spelling, # 会把ssn改为son
        tokenize_word, # str -> List[str]
        custom_sub, # List[str] -> List[str]
        " ".join, #List[str] -> str
        remove_whitespace, # str -> str
     #
        lemmatize_word #Union[str, List[str]]) -> List[str]
    ]
  #  safe_pipeline = [ensure_str(step) for step in pipeline]

    print(preprocess_text(raw, pipeline))
#############################################
    raw = "café naïve"
    pipeline = [normalize_unicode]
    print(preprocess_text(raw, pipeline))
