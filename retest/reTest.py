import re

def re_test():
    text = "今天是2026-12-08 学习 Python"

    # 1. 调用 re.match() 函数进行匹配（注意：只从字符串开头匹配）
    result = re.match(r".*(\d{4})-(\d{2})-(\d{2})", text)

    if result:
        # 2. result 的类型就是 re.Match
        print(type(result))
        # 输出: <class 're.Match'>

        # 3. 通过 re.Match 对象提取匹配信息
        if result: print(result.group(0))
        # 完整匹配内容: 2026-12-08

        # 第1个括号分组: 2026
        print(result.group(1))
        print(result.group(2))
        print(result.group(3))
        #print(result.group(4)) 会报错no such group

        print(result.groups())
        # 所有分组元组: ('2026', '12', '08')

        print(result.span())
        # 匹配起止索引: (0, 10)

    else:
        print(f"None match {result}")
        print(type(result))

    ####------------------------(?P<>)-----------------####
    print("------------------------(?P<>)-----------------")
    log_data = """
    [2026-12-08 02:00:01] ERROR code=500 msg="Internal Server Error"
    [2026-12-08 02:05:12] WARN  code=404 msg="Page Not Found"
    """
    # 使用 (?P<名称>...) 定义命名分组
    pattern = re.compile(r'\[(?P<time>.*?)\]\s+(?P<level>\w+)\s+code=(?P<code>\d+)\s+msg="(?P<msg>.*?)"')
    # m.groupdict() 会自动把每个匹配项变成字典
    records = [m.groupdict() for m in pattern.finditer(log_data)]

    for r in records:
        print(r)

if __name__ == "__main__":
    re_test()
    print("------------------------(flags=re.DOTALL)-----------------")
    result=re.search(r"<div>(.*?)</div>", "<div>第一行\n第二行</div>", flags=re.DOTALL)
    print(result.group(0))

#---------------------finditer&findall---------------------------------------------------------------------
    print("------------------------(#####findall######)-----------------")
    text = "订单A：￥199（已付），订单B：￥299（未付）"
    # 返回一个迭代器，不会立刻在内存中生成所有结果
    matches = re.findall(r"订单([A-Z])：￥(\d+)", text)
    print(matches)
    print("------------------------(#####finditer######)-----------------")
    matches = re.finditer(r"订单([A-Z])：￥(\d+)", text)
    for m in matches:
        print(f"完整匹配: {m.group(0)} | 编号: {m.group(1)} | 金额: {m.group(2)} | 位置: {m.span()}")
    print("------------------------(#####match######)-----------------")
    m = re.match(r"订单([A-Z])：￥(\d+)", text)
    print(f"完整匹配: {m.group(0)} | 编号: {m.group(1)} | 金额: {m.group(2)} | 位置: {m.span()}")


    print("------------------------(#####greedy######)-----------------")
    html = "<div>第一段</div><div>第二段</div>"
    # 1. 贪婪模式（默认）：.* 会一路吞掉中间的 </div><div>，直到最后一个 </div> 才停下
    greedy = re.findall(r"<div>.*</div>", html)
    print("贪婪匹配:", greedy)
    # 输出: ['<div>第一段</div><div>第二段</div>']

    # 2. 非贪婪模式（加 ?）：.*? 一旦遇到第一个 </div> 就会立刻停止
    lazy = re.findall(r"<div>.*?</div>", html)
    print("非贪婪匹配:", lazy)
    # 输出: ['<div>第一段</div>', '<div>第二段</div>']
    print(re.findall(r"\d+?", "12345"))
    print(re.findall(r"\d+", "12345"))

    # 常规非贪婪写法
    print(re.findall(r'"(.*?)"', 'msg="hello" id="123"'))
    # 高性能替代写法：匹配“非双引号”的字符，天然不会越界，且几乎无回溯开销
    print(re.findall(r'"([^"]*)"', 'msg="hello" id="123"'))

    print("------------------------(#####非捕获组######)-----------------")

    # 匹配合法的 IPv4 地址（前3段为 "数字." 重复3次，最后1段为 "数字"）
    ip_pattern = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")

    match = ip_pattern.match("192.168.1.1")
    print(match.group(0))  # 输出: '192.168.1.1'
    print(match.groups())  # 输出: ()  <-- 没有任何多余的捕获分组


    ip_pattern = re.compile(r"^(\d{1,3}\.){3}\d{1,3}$")
    match = ip_pattern.match("192.168.1.1")
    print(match.group(0))  # 输出: '192.168.1.1'
    print(match.groups())  # 输出: ('1.',)

    fruits = ["apple", "banana", "apple", "orange", "banana"]

    # 集合推导式：所有字母转大写并自动去除重复项
    unique_fruits = [f.upper() for f in fruits]

    print(type(unique_fruits))  # <class 'set'>
    print(unique_fruits)

    t1=(1)
    t2=(2,)
    t3=1,2,3
    print(type(t1))
    print(type(t2))
    print(type(t3))

