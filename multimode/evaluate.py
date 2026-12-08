import numpy as np

def step7_evaluate(
        sim_matrix: np.ndarray, pred_cols: np.ndarray, gold_cols: np.ndarray, k: int = 2
):
    """计算匈牙利全局匹配准确率，以及相似度矩阵的 Top-k 召回率"""
    # 1. 匈牙利一对一匹配准确率
    hungarian_acc = np.mean(pred_cols == gold_cols)

    # 2. Top-k 命中率（真实配对是否出现在相似度最高的前 k 个候选中）
    top_k_indices = np.argsort(-sim_matrix, axis=1)[:, :k]
    top_k_hits = [
        gold_cols[i] in top_k_indices[i] for i in range(len(gold_cols))
    ]
    top_k_acc = np.mean(top_k_hits)

    return hungarian_acc, top_k_acc
