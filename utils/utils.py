import retest
from typing import List, Optional

from datasketch import MinHash, MinHashLSH  # 近似去重
from pydantic import BaseModel, Field, ValidationError, field_validator

# ==========================================
# 2. 文本基础清洗函数
# ==========================================
def clean_text(raw_text: str) -> str:
    """基础文本清洗：统一换行、合并多余空格"""
    if not raw_text:
        return ""
    text = retest.sub(r"\r\n|\r", "\n", raw_text)
    text = retest.sub(r"\n{2,}", "\n", text)
    text = retest.sub(r"[ \t]{2,}", " ", text)
    return text.strip()
# ==========================================
# 1. 数据质量标准定义 (Pydantic 校验规则)
# ==========================================
class DocumentRecord(BaseModel):
    doc_id: str  # 唯一ID（基于内容哈希）
    source_type: str  # 来源类型: pdf 或 web
    source_uri: str  # 文件路径或网页 URL（数据关联/血缘）
    page_or_section: Optional[str] = None
    content: str = Field(..., min_length=30)  # 有效性检查：正文不少于30字
    char_count: int
    collected_at: str  # 时效性记录

    @field_validator("content")
    @classmethod
    def check_no_garbled_text(cls, v: str) -> str:
        # 准确性检查：如果乱码占位符过多，判定为质量不合格
        if v.count("\ufffd") > 3:
            raise ValueError("文本包含过多乱码字符")
        return v

# ==========================================
# 4. 去重引擎（精确去重 + MinHash 近似去重）
# ==========================================
class Deduplicator:

    def __init__(self, similarity_threshold: float = 0.8):
        self.exact_hashes = set()
        # LSH 索引，阈值 0.8 表示文本相似度超过 80% 即视为重复
        self.lsh = MinHashLSH(threshold=similarity_threshold, num_perm=128)

    def _get_minhash(self, text: str) -> MinHash:
        m = MinHash(num_perm=128)
        # 按 3-gram（每3个连续字符）切分，兼容中英文
        shingles = [text[i : i + 3] for i in range(max(1, len(text) - 2))]
        for s in shingles:
            m.update(s.encode("utf-8"))
        return m

    def is_duplicate(self, doc_id: str, text: str) -> tuple[bool, str]:
        # 第一关：MD5 精确去重
        if doc_id in self.exact_hashes:
            return True, "精确重复(MD5一致)"

        # 第二关：MinHash 近似去重
        mh = self._get_minhash(text)
        similar_docs = self.lsh.query(mh)
        if similar_docs:
            return True, f"近似重复(与 {similar_docs[0][:8]} 高度相似)"

        # 未重复，加入索引库
        self.exact_hashes.add(doc_id)
        self.lsh.insert(doc_id, mh)
        return False, "通过"