import numpy as np
from sklearn.preprocessing import StandardScaler, normalize

def step4_l2_normalize(Z_A: np.ndarray, Z_B: np.ndarray):
    """将向量模长缩放为 1"""
    Z_A_norm = normalize(Z_A, norm="l2", axis=1)
    Z_B_norm = normalize(Z_B, norm="l2", axis=1)
    return Z_A_norm, Z_B_norm