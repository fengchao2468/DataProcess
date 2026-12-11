import json
import re
import httpx
import xml.etree.ElementTree as ET

# 默认使用 Hugging Face 公共节点（如自建 Docker 服务可改为 "http://localhost:8070"）
DEFAULT_BASE_HOST = "https://grobidorg-grobid.hf.space"
CITATION_GROBID_URL = "/api/processFulltextDocument"
HEADER_NAMES_GROBID_URL = "/api/processHeaderNames"


def _post_grobid_text(endpoint: str, payload: dict, base_url: str = DEFAULT_BASE_HOST) -> ET.Element:
    """底层公共请求与 XML 命名空间清洗"""
    url = f"{base_url.rstrip('/')}{endpoint}"
    # print(payload)
    response = httpx.post(url, data=payload, verify=False, timeout=60.0)
    response.raise_for_status()

    # 全局剥离 xmlns，确保 ElementTree 查找零命名空间障碍
    clean_xml = re.sub(r'\sxmlns="[^"]+"', "", response.text)
    # 包裹一层虚拟根节点，防止部分单片段接口返回多个并列同级标签导致 ET.fromstring 报错
    return ET.fromstring(f"<root>{clean_xml}</root>")


def _get_text(elem) -> str:
    return " ".join("".join(elem.itertext()).split()) if elem is not None else ""


# ==================== 1. 解析单条纯文本参考文献 ====================
def parse_citation(citation_text: str, consolidate: bool = False, base_url: str = DEFAULT_BASE_HOST) -> dict:
    """调用 /api/processCitation 拆解单条参考文献"""
    root = _post_grobid_text(
        "/api/processCitation",
        {"citations": citation_text, "consolidateCitations": "1" if consolidate else "0"},
        base_url=base_url,
    )
    bibl = root.find(".//biblStruct")
    if bibl is None:
        return {"raw": citation_text}

    title_el = bibl.find(".//analytic/title[@type='main']")
    if title_el is None:
        title_el = bibl.find(".//analytic/title")

    year_el = bibl.find(".//monogr/imprint/date[@type='published']")
    if year_el is None:
        year_el = bibl.find(".//monogr/imprint/date")
    year_raw = year_el.attrib.get("when", _get_text(year_el)) if year_el is not None else ""

    authors = []
    for a in bibl.findall(".//analytic/author/persName"):
        fns = [_get_text(x) for x in a.findall("forename")]
        sn = _get_text(a.find("surname"))
        authors.append(f"{sn} {''.join(fns)}".strip())

    return {
        "title": _get_text(title_el),
        "authors": authors,
        "journal": _get_text(bibl.find(".//monogr/title")),
        "year": year_raw[:4] if len(year_raw) >= 4 else year_raw,
        "volume": _get_text(bibl.find(".//monogr/imprint/biblScope[@unit='volume']")),
        "issue": _get_text(bibl.find(".//monogr/imprint/biblScope[@unit='issue']")),
        "pages": _get_text(bibl.find(".//monogr/imprint/biblScope[@unit='page']")),
        "doi": _get_text(bibl.find(".//idno[@type='DOI']")),
    }


# ==================== 2. 解析论文头部作者栏人名 ====================
def parse_header_names(names_text: str, base_url: str = DEFAULT_BASE_HOST) -> list[dict]:
    """调用 /api/processHeaderNames 拆分作者名、中间名、姓、头衔"""
    root = _post_grobid_text("/api/processHeaderNames", {"names": names_text}, base_url=base_url)
    results = []
    for pers in root.findall(".//persName"):
        first = _get_text(pers.find("forename[@type='first']"))
        middle = _get_text(pers.find("forename[@type='middle']"))
        surname = _get_text(pers.find("surname"))
        role = _get_text(pers.find("roleName"))
        results.append({
            "full_name": " ".join(x for x in (first, middle, surname) if x),
            "first_name": first,
            "middle_name": middle,
            "last_name": surname,
            "role": role,
        })
    return results


# ==================== 3. 解析参考文献作者列表字符串 ====================
def parse_citation_names(names_text: str, base_url: str = DEFAULT_BASE_HOST) -> list[dict]:
    """调用 /api/processCitationNames 拆解引文中的人名列表"""
    root = _post_grobid_text("/api/processCitationNames", {"names": names_text}, base_url=base_url)
    results = []
    for pers in root.findall(".//persName"):
        fns = [_get_text(x) for x in pers.findall("forename")]
        surname = _get_text(pers.find("surname"))
        results.append({
            "first_name": " ".join(fns),
            "last_name": surname,
            "display": f"{surname} {''.join(fns)}".strip(),
        })
    return results


# ==================== 4. 解析作者机构与地址字符串 ====================
def parse_affiliations(affiliations_text: str, base_url: str = DEFAULT_BASE_HOST) -> list[dict]:
    """调用 /api/processAffiliations 拆解部门、大学、城市、邮编、国家"""
    root = _post_grobid_text("/api/processAffiliations", {"affiliations": affiliations_text}, base_url=base_url)
    results = []
    for aff in root.findall(".//affiliation"):
        results.append({
            "department": _get_text(aff.find("orgName[@type='department']")),
            "institution": _get_text(aff.find("orgName[@type='institution']")),
            "laboratory": _get_text(aff.find("orgName[@type='laboratory']")),
            "settlement": _get_text(aff.find(".//settlement")),
            "region": _get_text(aff.find(".//region")),
            "post_code": _get_text(aff.find(".//postCode")),
            "country": _get_text(aff.find(".//country")),
        })
    return results


# ==================== 5. 提取并标准化自然语言日期 ====================
def parse_date(date_text: str, base_url: str = DEFAULT_BASE_HOST) -> dict:
    """调用 /api/processDate 将自然语言日期转为标准 YYYY-MM-DD"""
    root = _post_grobid_text("/api/processDate", {"date": date_text}, base_url=base_url)
    date_el = root.find(".//date")
    if date_el is None:
        return {"raw": date_text, "normalized": ""}
    return {
        "raw": _get_text(date_el) or date_text,
        "normalized": date_el.attrib.get("when", ""),
    }


# ==================== 6. 从致谢段落提取基金机构与项目编号 ====================
def parse_funding_acknowledgement(ack_text: str, consolidate:bool = False,base_url: str = DEFAULT_BASE_HOST) -> dict:
    """调用 /api/processFundingAcknowledgement 抽取基金资助方和基金编号"""
    root = _post_grobid_text("/api/processFundingAcknowledgement", {"text": ack_text,"consolidateFunders":1 if consolidate else 0}, base_url=base_url)
    funders = []
    for org in root.findall(".//orgName"):
        funders.append({
            "name": _get_text(org),
            "type": org.attrib.get("type", ""),
        })

    grant_numbers = [_get_text(g) for g in root.findall(".//idno[@type='grant-number']")]
    if not grant_numbers:
        grant_numbers = [_get_text(g) for g in root.findall(".//rs[@type='grantNumber']")]

    return {
        "funders": funders,
        "grant_numbers": grant_numbers,
    }


# ==================== 测试运行示例 ====================
if __name__ == "__main__":
    print("1. 引文解析:,consolidate=true", json.dumps(
        parse_citation("Laakso M, Björk BC. Hybrid open access: a longitudinal study. J Informetr 2016;10(4):919-932.",True),
        ensure_ascii=False,
    ))

    print("1. 引文解析,consolidate=false:", json.dumps(
        parse_citation("Laakso M, Björk BC. Hybrid open access: a longitudinal study. J Informetr 2016;10(4):919-932."),
        ensure_ascii=False,
    ))

    print("2. 头部人名:", json.dumps(
        parse_header_names("Clifton David Fuller, MD, PhD; Michael Kevin Rooney, MD"),
        ensure_ascii=False,
    ))
    print("3. 引文人名:", json.dumps(
        parse_citation_names("Piwowar H, Priem J, Larivière V, Alperin JP"),
        ensure_ascii=False,
    ))
    print("4. 机构解析:", json.dumps(
        parse_affiliations("Department of Radiation Oncology, The University of Texas MD Anderson Cancer Center, Houston, TX 77045, United States"),
        ensure_ascii=False,
    ))
    print("5. 日期解析:", json.dumps(
        parse_date("published 16.03.2023"),
        ensure_ascii=False,
    ))
    print("6. 基金提取:", json.dumps(
        parse_funding_acknowledgement("This work is supported by the National Institutes of Health (P30CA016672) and National Science Foundation.",True),
        ensure_ascii=False,
    ))
