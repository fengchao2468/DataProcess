import json
import os
import retest
import time
from typing import Dict, List

import trafilatura  # 提取网页正文
from trafilatura.settings import use_config

from utils.utils import clean_text


def parse_web(url: str) -> List[dict]:
    # 1. 自定义浏览器 User-Agent，避免被维基百科等网站拒绝访问
    config = use_config()
    config.set(
        "DEFAULT",
        "USER_AGENT",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    )

    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        print(f"[失败] 无法下载网页: {url}")
        return []

    # trafilatura 自动过滤广告、导航栏，只留正文
    extracted = trafilatura.extract(
        downloaded, include_comments=False, include_tables=True
    )
    cleaned = clean_text(extracted or "")
    print(f"[调试信息] {url} 提取到 {len(cleaned)} 个字符")
    return [{
        "source_type": "web",
        "source_uri": url,
        "page_or_section": "main_article",
        "content": cleaned,
    }]
