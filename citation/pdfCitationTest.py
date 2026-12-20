import re
import time
import traceback
import urllib
from collections import defaultdict

import httpx
import requests
import networkx as nx
import matplotlib.pyplot as plt

# ============================================================
#citation主要是解析正文引用，获取引用以及上下文。解析参考文献条目，获取标题和DOI，并校验DOI。
#并判断正文中的引用是否正确，以及参考文献中的文献是否被正文引用
#以及校验参考文献是否存在重复：
#   1、标题是否一样；
#   2、标题一样的情况下DOI是否一样；
#画关系图
# ============================================================


# ============================================================
# 1. 模拟数据（保留原来的换行符，用来区分段落）
# 正文没有引用[5]
# 引用列表没有[7]
# ============================================================
paper_body = """近年来，深度学习在图像识别领域取得了突破性进展[1]。
长短期记忆网络在许多序列任务中表现出色[2,3]。
然而，现有的方法在处理复杂场景时仍有局限[4,6,7]。
我们在此基础上进行了改进[1,7]。"""

paper_refs = """
[1] Kaiming He. Deep Residual Learning for Image Recognition. DOI: 10.1136/bmj.a568
[2] Vaswani A. Attention is all you need. DOI: 10.1371/journal.pone.0253129]
[3] Devlin J. BERT. Title is little small. DOI: 10.2196/jmir.8.2.e8
[4] Kaiming He. Deep Residual Learning for Image Recognition. DOI: 10.1038/d41586-022-02351-1
[5] HOCHREITER S, SCHMIDHUBER J (1997) Long short-term memory.
[6] Dosovitskiy A. An Image is Worth 16x16 Words. DOI: 10.1001/jama.295.1.90
[8] Kaiming He. Deep Residual Learning for Image Recognition. DOI: 10.1136/bmj.a567
"""

contact_email = "fengchao2468@163.com"


# ============================================================
# 2. 升级版解析函数：提取位置与上下文
# ============================================================
def extract_nums(match_str):
    """辅助函数：把 '1, 3-5' 解析成 [1, 3, 4, 5]"""
    nums = []
    for part in match_str.split(','):
        part = part.strip()
        if '-' in part:
            start, end = map(int, part.split('-'))
            nums.extend(range(start, end + 1))
        elif part.isdigit():
            nums.append(int(part))
    return nums

def parse_body_with_locations(text):
    """解析正文，记录每个编号出现的段落、次数和上下文"""
    #记录的上下文有点长，尝试缩短为1句话
    # 按换行符切分段落（过滤掉空行）
    paragraphs = [p.strip() for p in text.split('\n') if p.strip()]

    # 数据结构：{ 编号: [{'para': 段号, 'context': 上下文}, ...] }
    citations_data = {}

    for p_idx, para in enumerate(paragraphs, start=1):
        # 用正则找所有 [x] 或 [x,y] 标记
        for match in re.finditer(r'\[([\d,\-\s]+)\]', para):
            nums = extract_nums(match.group(1))

            # 提取上下文（直接拿这一整句话做上下文演示）
            context = para

            for num in nums:
                if num not in citations_data:
                    citations_data[num] = []
                citations_data[num].append({
                    'para': p_idx,
                    'context': context
                })
    return citations_data

def parse_references(text):
    refs = {}
    pattern = r'\[(\d+)\]\s*(.+)'
    for match in re.finditer(pattern, text):
        num = int(match.group(1))
        content = match.group(2).strip()
        doi_match = re.search(r'(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)', content)
        refs[num] = {
            'doi': doi_match.group(1).strip() if doi_match else None,
            'title': content.split('DOI:')[0].strip()
        }
    return refs

# ============================================================
# 3. 交叉比对与生成报告（带位置追踪）
# ============================================================

def compare_data_between_body_references(body_data:dict, ref_data:dict):
    body_cites = set(body_data.keys())
    ref_nums = set(ref_data.keys())

    print(f"--- 基础信息 ---")
    print(f"文献条目数: {len(ref_nums)}")
    print(f"正文引用标记数: {sum(len(v) for v in body_data.values())} (去重后 {len(body_cites)} 个编号)")

    print("\n一、正文引用但文献表中缺失:")
    for num in sorted(body_cites - ref_nums):
        records = body_data[num]
        first_record = records[0]
        # 严格对齐截图格式输出
        print(f"  编号 [{num}]: 首见于第 {first_record['para']} 段，共 {len(records)} 次")
        print(f"     ↳ 引用语境: 「{first_record['context']}」")

    print("\n二、文献表中存在但正文未引用:")
    for num in sorted(ref_nums - body_cites):
        print(f"  编号 [{num}]: {ref_data[num]['title'][:40]}...")

    print("\n三、疑似重复条目:")
    titles = defaultdict(list)
    dois = {}
    for num, data in ref_data.items():
        t_lower = data['title'].lower()
        doi = data['doi']
        if t_lower in titles:
            print(f"  {titles[t_lower]} 与 [{num}]: 题名相同: {t_lower}")
            print("  开始校验DOI...")
            if doi in dois:
                print(f"  [{dois[doi]}] 与 [{num}]: doi相同")
            else:
                pre_num = titles[t_lower]
                for n in pre_num:
                    print(f"  但doi不相同：[{n}] doi={ref_data.get(n)['doi']},[{num}] doi={doi}")
                titles[t_lower].append(num)
                dois[doi] = num
        else:
            titles[t_lower].append(num)
            dois[doi] = num


# ============================================================
# 4. DOI 核验
# ============================================================

def verify_doi(ref_data):
    print("\n四、DOI 核验 (Crossref) [正在联网查询...]")
    result = {}
    for num, data in ref_data.items():
        doi = data['doi']
        if doi:
            try:
                encoded_doi = urllib.parse.quote(doi, safe="/")
                print(f"  - [{num}]: https://api.crossref.org/works/{encoded_doi}")
                r = httpx.get(
                    f"https://api.crossref.org/works/{encoded_doi}",
                    params={"mailto": f"{contact_email}"},
                    headers={"User-Agent": "PaperValidator/1.0"},
                    verify=False,   # 跳过本地代理自签名证书校验
                    timeout=30.0,
                )
                time.sleep(1)
                if r.status_code == 200:
                    data = r.json()['message']
                    print(f"  - [{num}] {doi} : {r}:{data.get('title', ['未知'])[0]}")
                    result[num] = data.get('title', ['未知'])[0]
                else:
                    print(f"  - [{num}]无效")
                    result[num] = None
            except Exception as e:
                traceback.print_exc()
                print(f"  - [{num}]异常")
                result[num] = None
        else:
            print(f"  - [{num}]中无 DOI")
            result[num] = None
    return result


# ============================================================
# 5. 在图上增加“段号”标注
# ============================================================

def do_graph(body_data:dict,ref_data:dict):

    # 按优先级指定常见中文字体（Windows / macOS / Linux 自动回退匹配）
    plt.rcParams["font.sans-serif"] = [
        "SimHei",            # Windows 常见：黑体
        "Microsoft YaHei",   # Windows 常见：微软雅黑
        "PingFang SC",       # macOS 常见：苹方
        "Arial Unicode MS",  # macOS 常见：全字符集字体
        "WenQuanYi Micro Hei", # Linux 常见：文泉驿微米黑
        "Noto Sans CJK SC",  # Linux / 思源黑体
        "DejaVu Sans",       # 兜底英文字体
    ]

    # 解决设置中文字体后，坐标轴负号 "-" 显示成方框的问题
    plt.rcParams["axes.unicode_minus"] = False


    G = nx.DiGraph()
    target_node = "Target Paper\n(主论文)"
    G.add_node(target_node)

    for num in body_cites:
        # 如果缺失，标红
        if num in (body_cites - ref_nums):
            # 节点名带上首现段号
            para_num = body_data[num][0]['para']
            node_name = f"[{num}]\n首现于第{para_num}段\n(缺失)"
            G.add_node(node_name, status="missing")
            G.add_edge(target_node, node_name)
        else:
            short_doi = ref_data[num]['doi'][:10] + "..." if ref_data[num]['doi'] else "无DOI"
            node_name = f"[{num}]\n{short_doi}"
            G.add_node(node_name, status="normal")
            G.add_edge(target_node, node_name)

    for num in (ref_nums - body_cites):
        node_name = f"[{num}]\n(未引用)"
        G.add_node(node_name, status="orphan")

    plt.figure(figsize=(12, 8))
    pos = nx.spring_layout(G, seed=42, k=0.8)
    colors = ['blue' if n == target_node else 'red' if G.nodes[n].get('status')=='missing' else 'gray' if G.nodes[n].get('status')=='orphan' else 'lightgreen' for n in G.nodes()]
    sizes = [2500 if n == target_node else 1800 for n in G.nodes()]

    nx.draw_networkx_edges(G, pos, arrows=True, arrowsize=20, edge_color='gray')
    nx.draw_networkx_nodes(G, pos, node_color=colors, node_size=sizes, alpha=0.9)
    nx.draw_networkx_labels(G, pos, font_size=9, font_weight='bold')

    plt.title("Citation Map with Location Tracking")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig("citation_check_with_location.png", dpi=150)
    print("\n[提示] 关联图已生成: citation_check_with_location.png")

if __name__ == "__main__":
    body_data = parse_body_with_locations(paper_body)
    ref_data = parse_references(paper_refs)
    body_cites = set(body_data.keys())
    ref_nums = set(ref_data.keys())

    compare_data_between_body_references(body_data, ref_data)

    verify_doi(ref_data)

    do_graph(body_data,ref_data)