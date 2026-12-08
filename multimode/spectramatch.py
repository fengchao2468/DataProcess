import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.signal import find_peaks, peak_widths, savgol_filter
from sklearn.preprocessing import StandardScaler, normalize


# ==========================================
# 第 1 步：光谱曲线特征提取（兼顾形状与频谱结构）
# ==========================================
def extract_single_spectrum_features(
        wl: np.ndarray, intensity: np.ndarray
) -> np.ndarray:
    """提取单条光谱的物理几何特征（抗功率缩放与基线漂移）"""
    # 1. Savitzky-Golay 平滑滤波去噪（保峰形去毛刺）
    smooth = savgol_filter(intensity, window_length=11, polyorder=3)

    # 2. 基线归零 + 面积归一化（彻底消除光源功率波动与直流基线）
    baseline = np.percentile(smooth, 10)
    spec = np.maximum(smooth - baseline, 0.0)
    area = np.trapezoid(spec, wl) + 1e-12
    spec_norm = spec / area  # 归一化后的概率密度谱

    # 3. 提取几何形状特征
    centroid_wl = np.sum(wl * spec_norm)  # 谱重心波长
    rms_width = np.sqrt(
        np.sum(((wl - centroid_wl) ** 2) * spec_norm)
    )  # 均方根带宽
    skewness = np.sum(((wl - centroid_wl) ** 3) * spec_norm) / (
            rms_width**3 + 1e-12
    )  # 偏度（不对称性）
    kurtosis = np.sum(((wl - centroid_wl) ** 4) * spec_norm) / (
            rms_width**4 + 1e-12
    )  # 峰度（尖锐度）

    # 4. 寻峰提取 FWHM 与多峰间距 (FSR)
    peaks, _ = find_peaks(spec_norm, height=np.max(spec_norm) * 0.4, distance=5)
    dwl = np.mean(np.diff(wl))
    if len(peaks) > 0:
        main_peak = peaks[np.argmax(spec_norm[peaks])]
        widths, _, _, _ = peak_widths(spec_norm, [main_peak], rel_height=0.5)
        fwhm = widths[0] * dwl
    else:
        fwhm = 0.0

    num_peaks = float(len(peaks))
    mean_fsr = np.mean(np.diff(wl[peaks])) if len(peaks) >= 2 else 0.0

    # 5. 一阶导数能量（反映光谱边缘陡峭程度）
    deriv_energy = np.sum(np.gradient(spec_norm, wl) ** 2)

    return np.array([
        centroid_wl,
        rms_width,
        skewness,
        kurtosis,
        fwhm,
        num_peaks,
        mean_fsr,
        deriv_energy,
    ])


def batch_extract(wl: np.ndarray, spectra_matrix: np.ndarray) -> np.ndarray:
    """批量提取 (N, L) 光谱矩阵的特征 -> (N, 8)"""
    return np.array(
        [extract_single_spectrum_features(wl, row) for row in spectra_matrix]
    )


# ==========================================
# 第 2 ~ 7 步：同模态光谱匹配闭环（跳过第3步跨模态对齐）
# ==========================================
def match_spectra(wl, spectra_A, spectra_B, gold_pairs=None):
    # 1. 特征提取
    feat_A = batch_extract(wl, spectra_A)
    feat_B = batch_extract(wl, spectra_B)

    # 2. Z-score 标准化（用 A 的均值方差统一缩放 A 和 B，保持同一坐标系）
    scaler = StandardScaler().fit(feat_A)
    feat_A_std = scaler.transform(feat_A)
    feat_B_std = scaler.transform(feat_B)

    # (注：同模态特征物理意义完全一致，无需第 3 步 CCA 空间对齐)

    # 4. L2 归一化
    norm_A = normalize(feat_A_std, norm="l2", axis=1)
    norm_B = normalize(feat_B_std, norm="l2", axis=1)

    # 5. 余弦相似度矩阵
    sim_matrix = norm_A @ norm_B.T

    # 6. 匈牙利算法求全局最优一对一匹配
    row_ind, col_ind = linear_sum_assignment(-sim_matrix)

    # 7. 打印结果与评估
    print("=== 光谱曲线一对一匹配结果 ===")
    for r, c in zip(row_ind, col_ind):
        print(
            f"基准光谱 A[{r}] <---> 实测光谱 B[{c}] | 相似度:"
            f" {sim_matrix[r, c]:.4f}"
        )

    if gold_pairs is not None:
        acc = np.mean(col_ind == gold_pairs)
        print(f"\n匹配准确率: {acc * 100:.1f}%")


# ================= 模拟测试 =================
if __name__ == "__main__":
    np.random.seed(42)
    wl = np.linspace(1548, 1552, 800)  # 800个波长采样点

    # 构造 4 条特征各异的基准光谱 (A0 ~ A3)
    s0 = np.exp(-4 * np.log(2) * ((wl - 1549.2) / 0.15) ** 2)  # 窄单峰 FBG
    s1 = np.exp(-4 * np.log(2) * ((wl - 1550.5) / 0.45) ** 2)  # 宽单峰 FBG
    s2 = (
            0.8 * np.exp(-4 * np.log(2) * ((wl - 1549.5) / 0.2) ** 2)
            + 0.4 * np.exp(-4 * np.log(2) * ((wl - 1549.9) / 0.25) ** 2)
    )  # 非对称双峰（啁啾/双折射）
    s3 = (1 + np.cos(2 * np.pi * (wl - 1548) / 0.6)) ** 4 * np.exp(
        -(((wl - 1550) / 1.5) ** 2)
    )  # FPL 多峰梳状谱

    spectra_A = np.vstack([s0, s1, s2, s3])

    # 构造乱序实测光谱 B（顺序打乱为 [s2, s0, s3, s1]，且加入功率衰减、基线抬升和噪声）
    raw_B = [s2, s0, s3, s1]
    spectra_B = np.vstack([
        s * np.random.uniform(0.4, 1.5)
        + np.random.uniform(0.05, 0.2)
        + np.random.normal(0, 0.015, len(wl))
        for s in raw_B
    ])
    gold = np.array([1, 3, 0, 2])  # A[0]->B[1], A[1]->B[3], A[2]->B[0], A[3]->B[2]

    match_spectra(wl, spectra_A, spectra_B, gold_pairs=gold)
