import json

import jmespath
import pandas as pd

raw = """
{
    "store": {
        "name": "极客书店",
        "books": [
            {"title": "Python 编程", "price": 80, "amount":5, "tags": ["编程", "入门"], "in_stock": true},
            {"title": "算法导论", "price": 120,"amount":4,  "tags": ["计算机", "进阶"], "in_stock": false},
            {"title": "深度学习", "price": 95, "amount":3 ,"tags": ["AI", "进阶"], "in_stock": true}
        ]
    }
}
"""

raw_json_bytes = b"""
{
  "code": 200,
  "payload": {
    "order_list": [
      {
        "order_id": "ORD-001",
        "user": {"name": "\xe5\xbc\xa0\xe4\xb8\x89", "vip_level": 3},
        "items": [
          {"sku": "A1", "price": 100, "qty": 2},
          {"sku": "B2", "price": 50, "qty": 1}
        ],
        "status": "paid"
      },
      {
        "order_id": "ORD-002",
        "user": null,
        "items": [
          {"sku": "C3", "price": 300, "qty": 1}
        ],
        "status": "paid"
      },
      {
        "order_id": "ORD-003",
        "user": {"name": "\xe6\x9d\x8e\xe5\x9b\x9b"},
        "items": [],
        "status": "cancelled"
      }
    ]
  }
}
"""

if __name__ == "__main__":
    data = json.loads(raw)
    print(data)
    exp = "store.name"
    exp = "store.books[0].price"
    exp = "store.books[*].title"
    exp = "store.books[?in_stock].amount"
    exp = "store.books[?price>`100`].title" #要加反引号
    exp = "store.books[*].tags" #[['编程', '入门'], ['计算机', '进阶'], ['AI', '进阶']]
    exp = "store.books[*].tags[]" # ['编程', '入门', '计算机', '进阶', 'AI', '进阶']
    exp = 'store.books[*].{"书名":title,"价格":price}'#双引号：JSON中的字段名，单引号：要匹配的文本内容
    result = jmespath.search(exp,data)
    print(result)
    print("#########################################")
    data = json.loads(raw_json_bytes)
    exp = """
    payload.order_list[?status=='paid'].
    {
        order_id:order_id,
        user_name:user.name,
        vip:user.vip_level,
        order_status:status,
        items_price:items[*].price,
        item_qty:items[*].qty,
        first_sku:items[0].sku
    }
    
    """
    result = jmespath.search(exp,data)
    print(result)

    df = pd.DataFrame(result) #交给pandas入表，专注做业务逻辑计算
    df = df.fillna({"vip":0}).fillna({"user_name":"匿名用户"}).astype({"vip":int})
    #计算每个order的总额
    df["total_amount"] = [sum(p*q for p,q in zip(prices,qtys) )
                              for prices,qtys in zip(df["items_price"],df["item_qty"])]
    print(df.to_dict("records"))
