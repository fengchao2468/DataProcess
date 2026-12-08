import numpy as np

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

def step1_extract_signal_features(sig: np.ndarray) -> np.ndarray:
    """从一维信号/光谱中提取 7 维经典时域 + 频域特征"""
    # 1. 时域特征（反映幅值与波动剧烈程度）
    mean_val = np.mean(sig)  # 均值（直流分量/基线）
    std_val = np.std(sig)  # 标准差（波动幅度）
    rms_val = np.sqrt(np.mean(sig**2))  # 均方根（信号有效能量）
    peak_to_peak = np.ptp(sig)  # 峰峰值（Max - Min）
    kurtosis = np.mean(((sig - mean_val) / (std_val + 1e-8)) ** 4)  # 峰度（检测脉冲/尖峰异常）

    # 2. 频域特征（通过 FFT 反映周期性与主频位置）
    fft_vals = np.abs(np.fft.rfft(sig))
    fft_vals[0] = 0  # 去掉直流分量干扰
    dominant_freq_idx = np.argmax(fft_vals)  # 主频所在索引位置（对应光谱峰值波长/主振频率）
    spectral_energy = np.sum(fft_vals**2) / len(fft_vals)  # 频谱总能量

    return np.array([
        mean_val,
        std_val,
        rms_val,
        peak_to_peak,
        kurtosis,
        dominant_freq_idx,
        spectral_energy,
    ])

import numpy as np
from scipy.signal import find_peaks, peak_widths, savgol_filter

# 提取光谱
def extract_spectrum_features(
        wavelengths: np.ndarray,
        intensities: np.ndarray,
        smooth: bool = True,
        keep_intensity: bool = False,
        keep_wavelength: bool = True,
) -> np.ndarray:
    """通用光谱曲线物理与几何特征提取器（兼容 FBG 单峰与 FPL 梳状谱）

    参数:
        wavelengths: 波长数组 (nm), shape=(L,)
        intensities: 光强/反射率数组 (线性刻度), shape=(L,)
        smooth: 是否开启 Savitzky-Golay 平滑滤波去毛刺 (默认 True)
        keep_intensity: 是否保留绝对光强特征（峰值高度、积分面积）。
                        做“抗功率衰减匹配”时建议 False；做“损耗/断裂诊断”时设为 True。
        keep_wavelength: 是否保留绝对波长位置（主峰波长、谱重心）。
                         若光谱存在温度/应变引起的整体左右平移，建议设为 False。
    """
    # 1. 平滑滤波去噪（保峰形去尖刺）
    if smooth and len(intensities) >= 11:
        sig = savgol_filter(intensities, window_length=11, polyorder=3)
    else:
        sig = intensities.copy()

    # 2. 基线归零与面积归一化
    baseline = np.percentile(sig, 10)
    spec = np.maximum(sig - baseline, 0.0)
    total_area = np.trapezoid(spec, wavelengths) + 1e-12
    spec_norm = spec / total_area  # 归一化后的概率密度谱（消除功率缩放）

    # 3. 位置特征（主峰波长、谱重心）
    max_idx = np.argmax(spec)
    peak_wl = wavelengths[max_idx]
    peak_val = spec[max_idx]
    centroid_wl = np.sum(wavelengths * spec_norm)

    # 4. 谱宽与形状特征（FWHM、均方根带宽、偏度、峰度）
    peaks, _ = find_peaks(spec_norm, height=np.max(spec_norm) * 0.4, distance=5)
    dwl = np.mean(np.diff(wavelengths))
    if len(peaks) > 0:
        main_peak = peaks[np.argmax(spec_norm[peaks])]
        widths, _, _, _ = peak_widths(spec_norm, [main_peak], rel_height=0.5)
        fwhm_nm = widths[0] * dwl
    else:
        fwhm_nm = 0.0

    rms_width = np.sqrt(np.sum(((wavelengths - centroid_wl) ** 2) * spec_norm))
    skewness = np.sum(((wavelengths - centroid_wl) ** 3) * spec_norm) / (
            rms_width**3 + 1e-12
    )
    kurtosis = np.sum(((wavelengths - centroid_wl) ** 4) * spec_norm) / (
            rms_width**4 + 1e-12
    )

    # 5. 多峰梳状谱特征（峰数、平均 FSR）与边缘陡峭度（一阶导数能量）
    num_peaks = float(len(peaks))
    mean_fsr = np.mean(np.diff(wavelengths[peaks])) if len(peaks) >= 2 else 0.0
    deriv_energy = np.sum(np.gradient(spec_norm, wavelengths) ** 2)

    # 6. 按开关灵活组装最终特征向量
    features = [
        fwhm_nm,
        rms_width,
        skewness,
        kurtosis,
        num_peaks,
        mean_fsr,
        deriv_energy,
    ]

    if keep_wavelength:
        features = [peak_wl, centroid_wl] + features  # 加上波长位置 (2维)

    if keep_intensity:
        features = features + [peak_val, np.log1p(total_area)]  # 加上绝对光强 (2维)

    return np.array(features, dtype=float)


# ================= 使用场景速查 =================
if __name__ == "__main__":
    wl = np.linspace(1548, 1552, 800)
    fbg = 0.85 * np.exp(-4 * np.log(2) * ((wl - 1550.2) / 0.2) ** 2) + 0.05

    # 模式 A（默认，9维）：抗光源功率衰减，但区分不同波长的传感器通道
    f_default = extract_spectrum_features(
        wl, fbg, keep_intensity=False, keep_wavelength=True
    )

    # 模式 B（7维）：既抗功率衰减，又抗温度/应变导致的整体波长漂移（纯波形认人）
    f_shift_inv = extract_spectrum_features(
        wl, fbg, keep_intensity=False, keep_wavelength=False
    )

    # 模式 C（11维）：全特征模式（适合同一台设备下的异常/损耗诊断）
    f_full = extract_spectrum_features(
        wl, fbg, keep_intensity=True, keep_wavelength=True
    )

    print(
        f"模式 A 维度: {len(f_default)} | 模式 B 维度: {len(f_shift_inv)} | 模式 C"
        f" 维度: {len(f_full)}"
    )

