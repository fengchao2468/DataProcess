import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.cross_decomposition import CCA
from sklearn.preprocessing import StandardScaler, normalize


# ==========================================
# 第 1 步：特征提取 (非结构化 -> R^d 向量)
# ==========================================
def step1_extract_features(raw_signals: list, raw_texts: list):
    """将不同模态的原始数据转化为定长数值特征向量"""
    # 模态 A（一维信号/波形）：提取均值、标准差、峰值、峰峰值、能量 5维统计量
    feats_A = []
    for sig in raw_signals:
        feats_A.append([
            np.mean(sig),
            np.std(sig),
            np.max(sig),
            np.ptp(sig),  # 峰峰值 (Max - Min)
            np.sum(sig**2) / len(sig),  # 平均能量
        ])

    # 模态 B（文本/日志）：提取字符长度、数字个数、关键词权重等 4维统计量（注意：维度 d_B=4 与 d_A=5 可以不同！）
    keywords = ["高频", "过载", "正常", "漂移"]
    feats_B = []
    for text in raw_texts:
        feats_B.append([
            len(text),
            sum(c.isdigit() for c in text),
            sum(1 for kw in keywords[:2] if kw in text),  # 异常词频
            sum(1 for kw in keywords[2:] if kw in text),  # 常态词频
        ])

    return np.array(feats_A, dtype=float), np.array(feats_B, dtype=float)


# ==========================================
# 第 2 步：标准化 (Z-score 消除量纲差异)
# ==========================================
def step2_standardize(X_A: np.ndarray, X_B: np.ndarray):
    """使各维特征均值为 0，方差为 1"""
    scaler_A = StandardScaler()
    scaler_B = StandardScaler()
    X_A_std = scaler_A.fit_transform(X_A)
    X_B_std = scaler_B.fit_transform(X_B)
    return X_A_std, X_B_std


# ==========================================
# 第 3 步：空间对齐 (CCA 寻找跨模态共享子空间)
# ==========================================
def step3_align_space(
        X_A_train: np.ndarray,
        X_B_train: np.ndarray,
        X_A_test: np.ndarray,
        X_B_test: np.ndarray,
        n_components: int = 2,
):
    """利用典型相关分析 (CCA) 将不同维度的模态 A 和模态 B 投影到同一共享子空间"""
    cca = CCA(n_components=n_components)
    # 在已知配对的训练集上学习共享投影矩阵
    cca.fit(X_A_train, X_B_train)
    # 将待匹配的测试集投影到共享子空间，此时两者维度均为 (N, n_components)
    Z_A, Z_B = cca.transform(X_A_test, X_B_test)
    return Z_A, Z_B


# ==========================================
# 第 4 步：L2 归一化 (单位化，使点积 = 余弦相似度)
# ==========================================
def step4_l2_normalize(Z_A: np.ndarray, Z_B: np.ndarray):
    """将向量模长缩放为 1"""
    Z_A_norm = normalize(Z_A, norm="l2", axis=1)
    Z_B_norm = normalize(Z_B, norm="l2", axis=1)
    return Z_A_norm, Z_B_norm


# ==========================================
# 第 5 步：计算相似度矩阵 (批量内积生成打分表)
# ==========================================
def step5_similarity_matrix(Z_A_norm: np.ndarray, Z_B_norm: np.ndarray):
    """一次矩阵乘法算出所有 (N, M) 候选对的余弦相似度"""
    sim_matrix = Z_A_norm @ Z_B_norm.T
    return sim_matrix


# ==========================================
# 第 6 步：匈牙利算法 (二分图全局最优一一匹配)
# ==========================================
def step6_hungarian_matching(sim_matrix: np.ndarray):
    """求最大权完美匹配（将相似度取负转化为最小权匹配，防止一对多冲突）"""
    cost_matrix = -sim_matrix
    row_ind, col_ind = linear_sum_assignment(cost_matrix)
    # 返回最优排列映射 pi: row_ind[i] -> col_ind[i]
    return row_ind, col_ind


# ==========================================
# 第 7 步：评估 (对比 Gold Pair 计算准确率与 Top-k)
# ==========================================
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


# ==========================================
# 实战举例：传感器信号 (模态 A) <-> 状态文本 (模态 B)
# ==========================================
if __name__ == "__main__":
    np.random.seed(42)

    # --- 构造模拟数据（4 种典型工况，用于训练对齐投影 + 测试匹配） ---
    t = np.linspace(0, 1, 100)

    # 训练集（12组已知配对，用于学习 CCA 空间对齐矩阵）
    train_signals, train_texts = [], []
    for _ in range(3):
        train_signals.extend([
            np.sin(2 * np.pi * 2 * t)
            + np.random.normal(0, 0.1, 100),  # 工况0：低频平稳
            5.0 * np.sin(2 * np.pi * 20 * t)
            + np.random.normal(0, 0.3, 100),  # 工况1：高频剧烈震荡
            np.linspace(0, 4, 100)
            + np.random.normal(0, 0.1, 100),  # 工况2：线性缓慢漂移
            8.0 * np.ones(100)
            + np.random.normal(0, 0.2, 100),  # 工况3：高幅值过载
        ])
        train_texts.extend([
            "通道1运行正常，波形平稳无异常",
            "警告：检测到20Hz高频剧烈振动",
            "传感器基线发生缓慢漂移现象",
            "严重告警：幅值8.0持续过载",
        ])

    # 待匹配的测试集（4个未知对应关系的样本，故意打乱模态 B 的顺序！）
    test_signals = [
        np.sin(2 * np.pi * 2 * t) + np.random.normal(0, 0.1, 100),  # 真实对应 0
        5.2 * np.sin(2 * np.pi * 20 * t)
        + np.random.normal(0, 0.3, 100),  # 真实对应 1
        np.linspace(0, 4.2, 100) + np.random.normal(0, 0.1, 100),  # 真实对应 2
        8.1 * np.ones(100) + np.random.normal(0, 0.2, 100),  # 真实对应 3
    ]
    # 故意打乱顺序的文本日志：
    test_texts = [
        "严重告警：幅值8.1持续过载",  # 索引 0 (应匹配信号 3)
        "通道2运行正常，波形平稳",  # 索引 1 (应匹配信号 0)
        "传感器基线发生缓慢漂移",  # 索引 2 (应匹配信号 2)
        "警告：检测到20Hz高频振动",  # 索引 3 (应匹配信号 1)
    ]
    gold_pairs = np.array([1, 3, 2, 0])  # 信号 [0,1,2,3] 对应的正确文本索引

    # --- 执行 7 步流水线 ---
    # 1. 特征提取
    X_A_tr, X_B_tr = step1_extract_features(train_signals, train_texts)
    X_A_te, X_B_te = step1_extract_features(test_signals, test_texts)

    # 2. 标准化（注意：测试集严格使用训练集的均值和方差进行变换，防止数据泄露）
    scaler_A, scaler_B = StandardScaler().fit(X_A_tr), StandardScaler().fit(
        X_B_tr
    )
    X_A_tr_std, X_B_tr_std = scaler_A.transform(X_A_tr), scaler_B.transform(
        X_B_tr
    )
    X_A_te_std, X_B_te_std = scaler_A.transform(X_A_te), scaler_B.transform(
        X_B_te
    )

    # 3. 空间对齐（5维信号特征 与 4维文本特征 -> 统一映射到 2维共享子空间）
    Z_A, Z_B = step3_align_space(
        X_A_tr_std, X_B_tr_std, X_A_te_std, X_B_te_std, n_components=2
    )

    # 4. L2 归一化
    Z_A_norm, Z_B_norm = step4_l2_normalize(Z_A, Z_B)

    # 5. 计算相似度矩阵
    sim_matrix = step5_similarity_matrix(Z_A_norm, Z_B_norm)
    print("=== 第 5 步：跨模态余弦相似度矩阵 (行=信号, 列=文本) ===")
    print(np.round(sim_matrix, 3))

    # 6. 匈牙利算法求解全局最优一对一匹配
    rows, pred_cols = step6_hungarian_matching(sim_matrix)
    print("\n=== 第 6 步：匈牙利算法全局最优配对结果 ===")
    for r, c in zip(rows, pred_cols):
        print(
            f"信号[{r}] <---> 文本[{c}] ('{test_texts[c]}') | 相似度:"
            f" {sim_matrix[r, c]:.3f}"
        )

    # 7. 评估匹配效果
    acc, top2_acc = step7_evaluate(sim_matrix, pred_cols, gold_pairs, k=2)
    print(f"\n=== 第 7 步：评估指标 ===")
    print(
        f"全局一对一匹配准确率 (Accuracy): {acc * 100:.1f}% | Top-2 命中率:"
        f" {top2_acc * 100:.1f}%"
    )
