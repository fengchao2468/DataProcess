import json
import re
from pathlib import Path
from xml.etree.ElementTree import Element

import httpx
import xml.etree.ElementTree as ET

# 默认使用 Hugging Face 公共节点（如自建 Docker 服务可改为 "http://localhost:8070"）
DEFAULT_BASE_HOST = "https://grobidorg-grobid.hf.space"
REFERENCE_GROBID_URL = "/api/processReferences"
HEADER_NAMES_GROBID_URL = "/api/processHeaderDocument"

def _get_text(elem) -> str:
    #elem.text 只能拿到第一个子标签之前的那一截文字，一旦段落中间混入了参考文献引用、斜体、上下标等子标签，后面的文字全会丢失！
    return " ".join("".join(elem.itertext()).split()) if elem is not None else ""

def _request_grobid(pdf_path:str,data:dict,url:str)-> str:
    with open(pdf_path, "rb") as f:
        response = httpx.post(
            f"{DEFAULT_BASE_HOST.rstrip('/')}{url}",
            files={"input": (pdf_path, f, "application/pdf")},
            data=data,
            verify=False,
            timeout=120.0,
        )
    response.raise_for_status()

    clean_xml = re.sub(r'\sxmlns="[^"]+"', "", response.text)
    return clean_xml

def parse_headers_document(pdf_path:str,out_path:str)-> dict:
    data = {"consolidateHeader": "1","consolidateFunders":"1","includeRawAffiliations":"1","includeRawCopyrights":"1","teiCoordinates":1}
    clean_xml = _request_grobid(pdf_path,data,HEADER_NAMES_GROBID_URL)

    xml_file = Path(out_path)
    xml_file.parent.mkdir(parents=True, exist_ok=True)
    xml_file.write_text(clean_xml, encoding="utf-8")

    root = ET.fromstring(clean_xml)

    #title
    title = _get_text(root.find(".//titleStmt/title[@type='main']")) or _get_text(root.find(".//titleStmt/title"))

    #authors
    authors = []
    for author_el in root.findall(".//sourceDesc/biblStruct/analytic/author"):
        pers = author_el.find("persName")
        if pers is None:
            continue

        forenames = [_get_text(fn) for fn in pers.findall("forename")]
        surname = _get_text(pers.find("surname"))
        role = _get_text(pers.find("roleName")).rstrip(";")
        orcid = _get_text(author_el.find("idno[@type='ORCID']"))
        email = _get_text(author_el.find("email"))
        is_corresp = author_el.attrib.get("role") == "corresp"

        affiliations = []
        for aff_el in author_el.findall("affiliation"):
            dept = [_get_text(dt) for dt in aff_el.findall("orgName[@type='department']")]
            inst = _get_text(aff_el.find("orgName[@type='institution']"))
            city = _get_text(aff_el.find(".//settlement"))
            state = _get_text(aff_el.find(".//region"))
            country = _get_text(aff_el.find(".//country"))
            affiliations.append({
                "department": dept,
                "institution": inst,
                "location": ", ".join(x for x in (city, state, country) if x),
            })

        authors.append({
            "full_name": f"{' '.join(forenames)} {surname}".strip(),
            "first_name": " ".join(forenames),
            "last_name": surname,
            "role": role,
            "is_corresponding": is_corresp,
            "email": email,
            "orcid": orcid,
            "affiliations": affiliations,
        })

        pub_date = _get_text(root.find(".//fileDesc/publicationStmt//date[@type='published']"))
        #DOI
        doi = _get_text(root.find(".//fileDesc/sourceDesc//idno[@type='DOI']"))

        # 4. 结构化摘要 (Abstract)
        abstract_paragraphs = [
            _get_text(p) for p in root.findall(".//profileDesc/abstract//p")
        ]
        abstract = "\n\n".join(abstract_paragraphs)
        result = {
            "title": title,
            "published_date": pub_date,
            "doi": doi,
            "authors": authors,
            "abstract": abstract,
        }

    return result

def parse_reference_document(pdf_path:str,out_path:str)-> dict:
    data = {"consolidateCitations":"0","includeRawCitations":"1","teiCoordinates":["biblStruct", "ref"]}
    clean_xml = _request_grobid(pdf_path,data,REFERENCE_GROBID_URL)

    xml_file = Path(out_path)
    xml_file.parent.mkdir(parents=True, exist_ok=True)
    xml_file.write_text(clean_xml, encoding="utf-8")

    root = ET.fromstring(clean_xml)

    #参考文献列表 (References)
    references = []
    for idx, bibl in enumerate(root.findall(".//back//listBibl/biblStruct"), start=1):
        #当 Python 解析器读取到 xml:id="b0" 时，会自动把前缀 xml: 替换成花括号包裹的完整命名空间 URI，因此在 bibl.attrib 字典里的实际键名（Key）就变成了："{http://w3.org}id"
        #直接写 bibl.attrib.get("xml:id") 或 bibl.attrib.get("id")，都会返回 None
        ref_id = bibl.attrib.get("{http://w3.org}id", f"b{idx-1}")
        ref_title = _get_text(bibl.find(".//analytic/title[@type='main']")) or _get_text(bibl.find(".//analytic/title"))
        ref_journal = _get_text(bibl.find(".//monogr/title"))
        ref_url = bibl.find(".//ptr").attrib.get("target", "") if bibl.find(".//ptr") is not None else ""
        ref_doi = _get_text(bibl.find(".//idno[@type='DOI']"))

        # 卷、期、页码
        vol = _get_text(bibl.find(".//monogr/imprint/biblScope[@unit='volume']"))
        issue = _get_text(bibl.find(".//monogr/imprint/biblScope[@unit='issue']"))
        page_el = bibl.find(".//monogr/imprint/biblScope[@unit='page']")
        if page_el is not None:
            if "from" in page_el.attrib and "to" in page_el.attrib:
                pages = f"{page_el.attrib['from']}-{page_el.attrib['to']}"
            else:
                pages = _get_text(page_el)
        else:
            pages = ""

        # 发表年份（优先取 when 属性的前 4 位年份）
        year_el = bibl.find(".//monogr/imprint/date[@type='published']") or bibl.find(".//monogr/imprint/date")
        year_raw = year_el.attrib.get("when", _get_text(year_el)) if year_el is not None else ""
        year = year_raw[:4] if len(year_raw) >= 4 else year_raw

        # 引文作者列表
        ref_authors = []
        for a in bibl.findall(".//analytic/author/persName"):
            fn = " ".join(_get_text(x) for x in a.findall("forename"))
            sn = _get_text(a.find("surname"))
            ref_authors.append(f"{fn} {sn}".strip())

        references.append({
            "index": idx,
            "xml_id": ref_id,
            "title": ref_title or ref_journal,
            "authors": ref_authors,
            "journal": ref_journal,
            "year": year,
            "volume": vol,
            "issue": issue,
            "pages": pages,
            "doi": ref_doi,
            "url": ref_url,
        })


    result= {"references_count": len(references),
             "references": references,}

    return result



if __name__ == "__main__":
    # print(parse_headers_document("../data/PMC10226256.pdf","output/PMC10226256_headers.xml"))
    print(parse_reference_document("../data/PMC10226256.pdf","output/PMC10226256_reference.xml"))