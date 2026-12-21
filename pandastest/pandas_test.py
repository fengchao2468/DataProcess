import pandas as pd


if __name__ =="__main__":
    df = pd.read_csv("../data/chatFlowEntry_report_perf02.txt",encoding='utf-8',header=0)
    print(df["id"])
    print(df[["id","flowName"]])
    print(df["id"],df["flowName"])
    print(df.loc[0])

    print("######################")
    for r in df["id"]:
        print(r)

    data = df[["id","flowName"]]
    data = df.loc[0:1]
    #{'id': {0: 'EeBCazd5RoOJAi9jpIVKVw', 1: 'iWKvVIkaRZiMc3KS-Nyvpg'}, 'flowName': {0: 'Report009', 1: 'Report039'}, 'flowId': {0: '6zxrhD3pSeixu3zbqb7M6Q', 1: 'mvhhjOrtQpWHUJIlplXudA'}, 'accountId': {0: 'aQUQDAAdQDayLvtfeQd9aQ', 1: 'aQUQDAAdQDayLvtfeQd9aQ'}, 'haid': {0: 452, 1: 452}}
    print(data.to_dict()) #默认orient=‘dict’,每列一个字典，外层键是列名，内层键是索引，值是单元格值
    #[{'id': 'EeBCazd5RoOJAi9jpIVKw', 'flowName': 'Report009', 'flowId': '6zxrhD3pSeixu3zbqb7M6Q', 'accountId': 'aQUQDAAdQDayLvtfeQd9aQ', 'haid': 452}, {'id': 'iWKvVIkaRZiMc3KS-Nyvpg', 'flowName': 'Report039', 'flowId': 'mvhhjOrtQpWHUJIlplXudA', 'accountId': 'aQUQDAAdQDayLvtfeQd9aQ', 'haid': 452}]
    print(data.to_dict('records')) #外围结构是列表，里面每行一个字典，键是列名，值是单元格值。只有1行数据的时候报错

    print(data.to_dict('list'))#外围结构是字典，键是列名，值是列表格式，整列的数值

    print(data.to_dict('index')) #外围结构是字典，每行一个字典，索引（行号）做外层键
    print("######################")
    data = df.loc[0:1,["id","flowName"]]
    print(data.to_dict('index')) #外围结构是字典，每行一个字典，索引（行号）做外层键。只有1行数据的时候报错

    print("######################")

    print(df.query("flowName == 'Report027'").to_dict())

    #[{'haid': 455, 'account数': 1, 'avgT': 455.0}, {'haid': 453, 'account数': 2, 'avgT': 453.0}, {'haid': 454, 'account数': 2, 'avgT': 454.0}, {'haid': 456, 'account数': 2, 'avgT': 456.0}, {'haid': 458, 'account数': 2, 'avgT': 458.0}, {'haid': 457, 'account数': 2, 'avgT': 457.0}, {'haid': 459, 'account数': 2, 'avgT': 459.0}, {'haid': 452, 'account数': 12, 'avgT': 452.0}]
    print(df.dropna(subset=["id"]).groupby("haid").agg(
        account数=("haid","count"),
        avgT=("haid","mean")
         ).reset_index().sort_values("account数").to_dict("records")
    )
    #[{'account数': 1, 'avgT': 455.0}, {'account数': 2, 'avgT': 453.0}, {'account数': 2, 'avgT': 454.0}, {'account数': 2, 'avgT': 456.0}, {'account数': 2, 'avgT': 458.0}, {'account数': 2, 'avgT': 457.0}, {'account数': 2, 'avgT': 459.0}, {'account数': 12, 'avgT': 452.0}]
    print(df.dropna(subset=["id"]).groupby("haid").agg(
        account数=("haid","count"),
        avgT=("haid","mean")
        ).sort_values("avgT").to_dict("records")
     )

    print(df.dropna(subset=["id"]).groupby("haid").agg(
        account数=("haid","count"),
        avgT=("haid","mean")
        ).query("avgT > 452").sort_values("avgT").to_dict("records")
          )