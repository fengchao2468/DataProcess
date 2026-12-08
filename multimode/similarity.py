import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.cross_decomposition import CCA
from sklearn.preprocessing import StandardScaler, normalize

def step5_similarity_matrix(Z_A_norm: np.ndarray, Z_B_norm: np.ndarray):
    """一次矩阵乘法算出所有 (N, M) 候选对的余弦相似度"""
    sim_matrix = Z_A_norm @ Z_B_norm.T
    return sim_matrix