import numpy as np
from sklearn.preprocessing import StandardScaler, normalize


def step2_standardize(X_A: np.ndarray, X_B: np.ndarray):
    """使各维特征均值为 0，方差为 1"""
    scaler_A = StandardScaler()
    scaler_B = StandardScaler()
    X_A_std = scaler_A.fit_transform(X_A)
    X_B_std = scaler_B.fit_transform(X_B)
    return X_A_std, X_B_std