import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.cross_decomposition import CCA
from sklearn.preprocessing import StandardScaler, normalize


def step6_hungarian_matching(sim_matrix: np.ndarray):
    """求最大权完美匹配（将相似度取负转化为最小权匹配，防止一对多冲突）"""
    cost_matrix = -sim_matrix
    row_ind, col_ind = linear_sum_assignment(cost_matrix)
    # 返回最优排列映射 pi: row_ind[i] -> col_ind[i]
    return row_ind, col_ind