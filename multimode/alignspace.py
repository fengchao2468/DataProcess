from sklearn.cross_decomposition import CCA
import numpy as np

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