# ============================================================
# Module 3: Style Assigner — 資料護照「蓋章流水線」第二站
# ------------------------------------------------------------
# 職責：依使用者在 UI 選的分類通道（Mega_Group / Sample_ID /
#       Group_Type 等），為每筆資料加蓋視覺章：
#         _color  / _marker  / _fill
# 對外主要函數：assign_styles()
# ============================================================

import pandas as pd

# ------------------------------------------------------------
# ── 設計筆記 ──
# 本模組負責：依使用者指定的通道配置（channel_config），
#              將 DataFrame 每筆資料分配到對應的視覺樣式。
#
# 三個視覺通道：
#   _color       — 顏色（hex 字串）
#   _marker      — 形狀（matplotlib marker 代號）
#   _fill_style  — 填充樣式（"solid" / "rim" / "mantle"）
#
# v3 狀態：原樣沿用 v2 Batch 3 已驗證版本，藍圖 § 6 確認不重寫。
#
# ── v3 接口備註 ──
# DEFAULT_CHANNEL_CONFIG 中的欄位名（GROUP, SAMPLE, TEXTURE）
# 不是 Data Loader 產出的標準欄位——它們來自使用者 Excel 的原始資料。
# UI 層（Module 5）必須：
#   1. 偵測 DataFrame 實際可用的 categorical 欄位
#   2. 讓使用者選擇 channel 映射的欄位
#   3. 若使用者 Excel 無 GROUP / SAMPLE，改用 SAMPLE 或其他欄位
# DEFAULT_CHANNEL_CONFIG 僅作為後備預設值。
#
# 雙層 color 邏輯：
#   color_col == "GROUP" 時，color_map key 實際是 SAMPLE 值。
#   這代表 _color 映射欄位會隱式從 GROUP 切換到 SAMPLE。
#   Plotting Engine 的 _draw_data_points 分組依據是 channel_config["marker"]
#   對應的欄位，不受此影響。但 UI 層需注意：若 color=GROUP，
#   df["_color"] 的映射來源實際是 SAMPLE，圖例用 SAMPLE 分組。
#
# 與 v1.0 的差異（已在 v2 修正）：
#   1. fill_map 從硬編碼 {CORE, MANTLE, RIM} → 動態依資料 unique values 建立
#   2. 三通道的「對應欄位」可由 channel_config 切換（v1.0 寫死）
#   3. 新增 style_overrides 參數：使用者可指定個別值的樣式
#
# 與 v1.0 相同（原樣繼承）：
#   - MARKER_SHAPES、GROUP_PALETTES、SINGLE_PALETTE 三組常數
#   - color 通道的雙層邏輯（color_col 為 GROUP 時，Mega 決定色系、
#     Sample 決定色系內的具體色）
#   - 視覺渲染規則（solid/rim/mantle 的 facecolor/edgecolor/alpha 對照）
#     會在 Module 4 Plotting Engine 用到，本模組不負責渲染
#
# ── 完整業主備忘錄 ──
# 1. 角色嚴格切分:決定「怎麼看」的師父和「畫圖」的師父不互相干涉,中間用 DataFrame 加欄位傳遞視覺指令。
# 2. 候選池寫死,映射動態:視覺資源(色票、形狀)我來訂風格,實際每筆資料分到哪個等讀進資料才決定。
# 3. 永遠留覆寫後門:自動分配是預設,使用者要客製就傳覆寫字典,沒指定的維持自動。
# 4. 多層分群用多層視覺:資料有兩層結構(Group 內有 Sample),顏色通道就設計成兩層——色系對應上層,具體色對應下層。視覺層級要跟資料層級對應。
# 5. 每個視覺通道可以獨立關閉:不想用某個通道傳遞資訊時,靜音就好,不影響其他通道。
#
# ============================================================


# ---------- 視覺資源常數（原樣繼承自 v1.0） ----------

MARKER_SHAPES = ["o", "s", "D", "^", "v", "p", "h", "<", ">"]

# 五個色系，給 color_col == "GROUP" 時的雙層邏輯用
# 同 Mega_Group 的樣本拿同一色系內的不同色，視覺上一眼分群
GROUP_PALETTES = [
    # 冷色系（藍-綠-青）
    ["#2E86C1", "#28B463", "#1ABC9C", "#5B7FFF", "#48C9B0", "#85C1E9"],
    # 暖色系（紅-橘-金）
    ["#E74C3C", "#E67E22", "#F4D03F", "#D35400", "#F1948A", "#F5B041"],
    # 紫色系
    ["#8E44AD", "#A569BD", "#6C3483", "#BB8FCE", "#9B59B6", "#D2B4DE"],
    # 深綠-橄欖色系
    ["#1E8449", "#239B56", "#52BE80", "#7DCEA0", "#186A3B", "#82E0AA"],
    # 灰藍色系
    ["#34495E", "#5D6D7E", "#85929E", "#2C3E50", "#AEB6BF", "#708090"],
]

# 單調色盤：color_col 不是 GROUP 時用
SINGLE_PALETTE = [
    "#2E86C1", "#E74C3C", "#28B463", "#E67E22",
    "#9B59B6", "#1ABC9C", "#E84393", "#636E72",
    "#F4D03F", "#5B7FFF",
]

# 填充樣式：三個語意值，Module 4 Plotting Engine 渲染時對應到
#   solid  → facecolor=color, edgecolor=white, alpha=0.85
#   rim    → facecolor=none,  edgecolor=color, alpha=1.0
#   mantle → facecolor=color, edgecolor=color, alpha=0.4
FILL_STYLES = ["solid", "rim", "mantle"]

# 預設通道配置（藍圖 § 6.1 + 白皮書 § 1.3）
DEFAULT_CHANNEL_CONFIG = {
    "color":  "GROUP",
    "marker": "SAMPLE",
    "fill":   "TEXTURE",
}


# ============================================================
# 公開 API
# ============================================================

def assign_styles(df, channel_config=None, style_overrides=None):
    """
    依 channel_config 將 df 每筆資料分配到視覺樣式，
    寫入 _color / _marker / _fill_style 三個內部欄位。

    Parameters
    ----------
    df : pd.DataFrame
        經 Data Loader 處理過的 DataFrame
    channel_config : dict, optional
        三通道對應的欄位名，格式：
            {"color": "GROUP", "marker": "SAMPLE", "fill": "TEXTURE"}
        若為 None，使用 DEFAULT_CHANNEL_CONFIG
    style_overrides : dict, optional
        使用者手動指定的樣式覆寫，格式：
            {
                "color":  {"Mafic_unit_A": "#FF0000"},
                "marker": {"WH-23-01": "*"},
                "fill":   {"Core": "rim"},
            }
        沒被指定的值維持自動分配結果。

    Returns
    -------
    df : pd.DataFrame
        多了 _color, _marker, _fill_style 三欄
    style_maps : dict
        {"color": {value: hex}, "marker": {value: marker}, "fill": {value: style}}
        供 Plotting Engine 畫圖例用
    """
    # ── 處理預設值 ──
    if channel_config is None:
        channel_config = DEFAULT_CHANNEL_CONFIG.copy()
    if style_overrides is None:
        style_overrides = {}

    # ── None channel 處理：統一外觀 ──
    NONE_SENTINEL = "(None)"
    none_defaults = {
        "color": "#2E86C1",
        "marker": "o",
        "fill": "solid",
    }

    # 驗證非 None 的 channel 欄位都存在
    for channel, col_name in channel_config.items():
        if col_name != NONE_SENTINEL and col_name not in df.columns:
            raise KeyError(
                f"channel_config['{channel}'] 指定的欄位 '{col_name}' 不存在於 DataFrame。"
                f"可用欄位：{list(df.columns)}"
            )

    # ── Color channel ──
    color_col = channel_config["color"]
    if color_col == NONE_SENTINEL:
        df["_color"] = none_defaults["color"]
        color_map = {}
    else:
        color_map = _build_color_map(df, color_col)
        color_map.update(style_overrides.get("color", {}))
        if color_col == "GROUP" and "SAMPLE" in df.columns:
            df["_color"] = df["SAMPLE"].map(color_map).fillna("#808080")
        else:
            df["_color"] = df[color_col].map(color_map).fillna("#808080")

    # ── Marker channel ──
    marker_col = channel_config["marker"]
    if marker_col == NONE_SENTINEL:
        df["_marker"] = none_defaults["marker"]
        marker_map = {}
    else:
        marker_map = _build_marker_map(df, marker_col)
        marker_map.update(style_overrides.get("marker", {}))
        df["_marker"] = df[marker_col].map(marker_map).fillna("o")

    # ── Fill channel ──
    fill_col = channel_config["fill"]
    if fill_col == NONE_SENTINEL:
        df["_fill_style"] = none_defaults["fill"]
        fill_map = {}
    else:
        fill_map = _build_fill_map(df, fill_col)
        fill_map.update(style_overrides.get("fill", {}))
        df["_fill_style"] = df[fill_col].map(fill_map).fillna("solid")

    style_maps = {
        "color": color_map,
        "marker": marker_map,
        "fill": fill_map,
    }
    return df, style_maps


# ============================================================
# 內部 builder 函數
# ------------------------------------------------------------
# 每個 builder 吃 (df, col_name)，回傳 {值: 樣式} dict。
# 三個通道邏輯獨立，未來想替換任一通道只動一個函數。
# ============================================================

def _build_color_map(df, color_col):
    """
    建立 color_map: {欄位值: hex 顏色字串}

    特例：color_col 為 GROUP 時走「雙層邏輯」（繼承 v1.0）
      - Mega_Group 決定色系（從 GROUP_PALETTES 抽）
      - 同 Mega 內各 Sample 在色系內輪流取色
      - 此時 color_map 的 key 是 SAMPLE（而非 GROUP 本身）
    其他欄位：單層邏輯，key = 該欄位 unique values，循環取 SINGLE_PALETTE
    """
    color_map = {}

    if color_col == "GROUP":
        # 雙層邏輯：需要 SAMPLE 與 GROUP 兩個欄位
        if "SAMPLE" not in df.columns:
            # 若沒有 SAMPLE，退回單層邏輯
            return _build_single_layer_color_map(df, color_col)

        unique_megas = [m for m in df["GROUP"].dropna().unique() if str(m).strip() != ""]
        unique_samples = df["SAMPLE"].dropna().unique().tolist()

        for mg_idx, mg in enumerate(unique_megas):
            palette = GROUP_PALETTES[mg_idx % len(GROUP_PALETTES)]
            samples_in_group = df[df["GROUP"] == mg]["SAMPLE"].unique()
            for s_idx, sid in enumerate(samples_in_group):
                color_map[sid] = palette[s_idx % len(palette)]

        # 沒 Mega 歸屬的樣本給灰色
        for sid in unique_samples:
            if sid not in color_map:
                color_map[sid] = "#808080"
    else:
        color_map = _build_single_layer_color_map(df, color_col)

    return color_map


def _build_single_layer_color_map(df, color_col):
    """單層 color_map：unique values 循環取 SINGLE_PALETTE"""
    color_map = {}
    unique_vals = [v for v in df[color_col].dropna().unique() if str(v).strip() != ""]
    for i, val in enumerate(unique_vals):
        color_map[val] = SINGLE_PALETTE[i % len(SINGLE_PALETTE)]
    return color_map


def _build_marker_map(df, marker_col):
    """
    建立 marker_map: {欄位值: matplotlib marker 代號}
    單層邏輯：unique values 循環取 MARKER_SHAPES
    """
    marker_map = {}
    unique_vals = [v for v in df[marker_col].dropna().unique() if str(v).strip() != ""]
    for i, val in enumerate(unique_vals):
        marker_map[val] = MARKER_SHAPES[i % len(MARKER_SHAPES)]
    return marker_map


def _build_fill_map(df, fill_col):
    """
    建立 fill_map: {欄位值: "solid" / "rim" / "mantle"}

    動態邏輯（修 v1.0 硬編碼 bug）：
      - 讀 fill_col 的 unique values（去除 NaN 與空字串）
      - 按出現順序套用 FILL_STYLES，超過 3 個循環使用
      - 沒有任何語意特例——使用者若要 CORE→solid、RIM→rim 等地質慣例，
        透過 style_overrides 在 UI 層覆寫
    """
    fill_map = {}
    unique_vals = [v for v in df[fill_col].dropna().unique() if str(v).strip() != ""]
    for i, val in enumerate(unique_vals):
        fill_map[val] = FILL_STYLES[i % len(FILL_STYLES)]
    return fill_map


# === End of Module 3 ===
