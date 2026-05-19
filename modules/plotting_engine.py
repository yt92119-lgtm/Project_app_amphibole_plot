# ============================================================
# Module 4: Plotting Engine — 終端郵局「動態分揀機」
# ------------------------------------------------------------
# 職責：讀取蓋滿印章的 DataFrame，配合 SCHEMA_REGISTRY 動態
#       渲染子圖。完全資料驅動，不寫死 if 條件。
# 對外主要函數：
#   draw_default_view()    全憲法巡邏 → 自動子圖矩陣
#   draw_single_diagram()  單一憲法條目渲染
#   draw_trend()           跨學派 trend plot
#   draw_custom_xy()       使用者自訂 XY
#   draw_custom_xyz()      使用者自訂 3D ternary（plotly）
# ------------------------------------------------------------
# 注意：plotly 為 lazy import（在 draw_custom_xyz 內），
#       未安裝 plotly 的環境不影響 2D 繪圖功能。
# ============================================================

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.ticker import FormatStrFormatter, MultipleLocator
from matplotlib.lines import Line2D

# ------------------------------------------------------------
# ── 設計筆記 ──
# 本模組負責：接收已標籤化的 DataFrame + Style Assigner 產出的
#              _color / _marker / _fill_style 欄位，繪製分類圖。
#
# 三個公開 API：
#   draw_default_view()     — 預設多圖視圖（依資料覆蓋的群跳 default 圖）
#   draw_single_diagram()   — 使用者選定的單張圖
#   draw_trend()            — Trend 圖
#
# 與 v1.0 的差異：
#   - v1.0 只有一張圖；v3 支援 11 張圖 + trend
#   - v1.0 boundary 格式 {x0,y0,x1,y1}；v3 用 {type, x/y, x_range/y_range}
#   - v1.0 labels 用 {name, pos}；v3 用 {text, x, y}
#   - v3 新增 draw_default_view（多圖並列）
#   - v3 不用 set_aspect("equal")（Known Pitfall: 壓扁圖）
#   - v3 資料過濾靠 APPLICABLE_* 欄位，零條件判斷
# ============================================================


# ============================================================
# 公開 API
# ============================================================

def draw_default_view(df, schema_key, schema_registry, style_maps,
                      channel_config, ui_params):
    """
    預設視圖：依資料覆蓋的群，自動跳出對應 default 圖並列。
    沒資料的群不畫。

    Parameters
    ----------
    df : pd.DataFrame
        經 Data Loader + Style Assigner 處理完的 DataFrame
    schema_key : str
        如 "Leake_1997"
    schema_registry : dict
        完整 SCHEMA_REGISTRY
    style_maps : dict
        Style Assigner 回傳的 {"color": {...}, "marker": {...}, "fill": {...}}
    channel_config : dict
        {"color": col, "marker": col, "fill": col}
    ui_params : dict
        UI 參數，見下方 _default_ui_params()

    Returns
    -------
    fig : matplotlib.figure.Figure or None
        沒有任何 default 圖有資料時回傳 None
    """
    ui = _merge_ui_params(ui_params)
    schema = schema_registry[schema_key]
    diagrams = schema["diagrams"]

    # ── 找出所有有資料的 default 圖（藍圖 § 7.3）──
    default_diagrams = []
    for diag_id, diag in diagrams.items():
        if not diag.get("is_default_for_group", False):
            continue
        col = f"APPLICABLE_{diag_id}"
        if col in df.columns and df[col].any():
            default_diagrams.append((diag_id, diag))

    # ── Mg-Fe-Mn-Li 群特例：依資料動態決定 ──
    mfml_data = df[df["PRIMARY_GROUP"] == "Mg-Fe-Mn-Li"]
    if not mfml_data.empty and "CRYSTAL_SYSTEM" in df.columns:
        if "mono" in mfml_data["CRYSTAL_SYSTEM"].values:
            col = "APPLICABLE_Mg_Fe_Mn_Li_Mono"
            if col in df.columns and df[col].any():
                default_diagrams.append(
                    ("Mg_Fe_Mn_Li_Mono", diagrams["Mg_Fe_Mn_Li_Mono"])
                )
        if "ortho" in mfml_data["CRYSTAL_SYSTEM"].values:
            col = "APPLICABLE_Mg_Fe_Mn_Li_Ortho"
            if col in df.columns and df[col].any():
                default_diagrams.append(
                    ("Mg_Fe_Mn_Li_Ortho", diagrams["Mg_Fe_Mn_Li_Ortho"])
                )

    if not default_diagrams:
        return None

    # ── subplot 佈局（藍圖 § 7.5）──
    n = len(default_diagrams)
    nrows, ncols = _calc_layout(n)
    fig, axes = plt.subplots(
        nrows, ncols,
        figsize=(5 * ncols, 4.5 * nrows),
        constrained_layout=True,
    )

    # axes 統一成 flat 陣列
    if n == 1:
        axes_flat = [axes]
    else:
        axes_flat = axes.flat if hasattr(axes, "flat") else [axes]

    # ── 逐張繪製 ──
    for idx, (diag_id, diag_meta) in enumerate(default_diagrams):
        ax = axes_flat[idx]
        plot_df = df[df[f"APPLICABLE_{diag_id}"]].copy()
        _render_single_plot(ax, plot_df, diag_meta, channel_config,
                            style_maps, ui)

    # ── 多餘格隱藏 ──
    for idx in range(n, nrows * ncols):
        axes_flat[idx].axis("off")

    return fig


def draw_single_diagram(df, diagram_id, schema_key, schema_registry,
                        style_maps, channel_config, ui_params):
    """
    單張圖：使用者主動選擇細分圖時用。
    自動判斷 ternary 或一般 XY 圖。

    Returns
    -------
    fig : matplotlib.figure.Figure or None
    """
    ui = _merge_ui_params(ui_params)
    schema = schema_registry[schema_key]
    diag_meta = schema["diagrams"][diagram_id]

    # 過濾資料
    col = f"APPLICABLE_{diagram_id}"
    plot_df = df[df[col]].copy() if col in df.columns else df.iloc[0:0].copy()

    if plot_df.empty:
        return None

    # 判斷圖類型
    if diag_meta.get("type") == "ternary":
        return draw_ternary_diagram(plot_df, diag_meta, channel_config,
                                     style_maps, ui_params)

    fig, ax = plt.subplots(figsize=(5, 4.5), constrained_layout=True)
    _render_single_plot(ax, plot_df, diag_meta, channel_config,
                        style_maps, ui)

    return fig


def draw_trend(df, trend_id, trend_registry, style_maps,
               channel_config, ui_params):
    """
    Trend 圖（跨學派）。
    show_trend_background 控制是否畫邊界線和礦物標籤。

    Returns
    -------
    fig : matplotlib.figure.Figure
    """
    ui = _merge_ui_params(ui_params)
    trend_meta = trend_registry[trend_id]

    # 若使用者關閉 trend 背景，暫時清空 boundaries 和 labels
    if not ui.get("show_trend_background", True):
        trend_meta = dict(trend_meta)  # 淺複製避免改到 Registry
        trend_meta["boundaries"] = []
        trend_meta["mineral_labels"] = []

    # Trend 邊界用灰色細線（與 Classification 黑色粗線區分）
    ui["boundary_color"] = "#AAAAAA"
    ui["boundary_lw"] = 0.5

    fig, ax = plt.subplots(figsize=(5, 4.5), constrained_layout=True)
    # Trend 圖不過濾——全部資料都投
    _render_single_plot(ax, df.copy(), trend_meta, channel_config,
                        style_maps, ui)

    return fig


# ============================================================
# 內部：單圖渲染（核心函數）
# ============================================================

def _render_single_plot(ax, plot_df, diagram_meta, channel_config,
                        style_maps, ui):
    """
    在單一 axes 上繪製完整的一張圖：
    背景邊界 → 礦物標籤 → 資料點 → 座標軸設定 → 圖標題 → 圖例

    注意：x_col/y_col 透過 ui dict 暫存傳給 _draw_data_points，畫完清除。
    """
    base_fs = ui["base_fs"]

    # 注入座標欄位給 _draw_data_points 用
    ui["_x_col"] = diagram_meta["x_col"]
    ui["_y_col"] = diagram_meta["y_col"]

    # 1. 背景邊界線
    _draw_background_boundaries(
        ax, diagram_meta.get("boundaries", []),
        color=ui.get("boundary_color", "black"),
        linewidth=ui.get("boundary_lw", 0.8),
    )

    # 2. 底圖礦物名標籤
    if ui["show_mineral_labels"]:
        _draw_mineral_labels(ax, diagram_meta.get("mineral_labels", []),
                             fontsize=base_fs * 0.7)

    # 3. 資料點
    legend_entries = _draw_data_points(ax, plot_df, channel_config, ui)

    # 4. 座標軸設定
    _setup_axes(ax, diagram_meta, base_fs)

    # 5. 圖標題
    ax.set_title(diagram_meta["display_name"], fontsize=base_fs * 1.1,
                 pad=10)

    # 6. 圖例
    if ui["show_legend"] and legend_entries:
        _draw_legend(ax, legend_entries, ui["legend_position"], base_fs)

    # 清除暫存
    ui.pop("_x_col", None)
    ui.pop("_y_col", None)


# ============================================================
# 內部子元件
# ============================================================

def _setup_axes(ax, diagram_meta, base_fs):
    """
    設定 x/y 範圍、軸反向、軸標題、刻度格式、Mirror Ticks、spine 控制
    """
    ax.set_xlim(diagram_meta["x_range"])
    ax.set_ylim(diagram_meta["y_range"])

    # Si 軸反向（x_invert: True）
    if diagram_meta.get("x_invert", False):
        if not ax.xaxis_inverted():
            ax.invert_xaxis()

    ax.set_xlabel(diagram_meta["x_label"], fontsize=base_fs)
    ax.set_ylabel(diagram_meta["y_label"], fontsize=base_fs)

    # 刻度格式
    ax.xaxis.set_major_formatter(FormatStrFormatter("%.1f"))
    ax.yaxis.set_major_formatter(FormatStrFormatter("%.1f"))

    # 刻度間距：依 range 自動選擇
    x_span = diagram_meta["x_range"][1] - diagram_meta["x_range"][0]
    y_span = diagram_meta["y_range"][1] - diagram_meta["y_range"][0]
    ax.xaxis.set_major_locator(MultipleLocator(0.5 if x_span <= 4.0 else 1.0))
    ax.yaxis.set_major_locator(MultipleLocator(0.5 if y_span <= 4.0 else 1.0))

    # Spine 控制：hide_spines=True 時關閉所有預設邊框（由 boundaries 手動畫）
    if diagram_meta.get("hide_spines", False):
        for spine in ax.spines.values():
            spine.set_visible(False)
        # 刻度保留但不畫邊框
        ax.tick_params(
            which="both", direction="in",
            top=False, right=False,
            labeltop=False, labelright=False,
            labelsize=base_fs * 0.9,
        )
    else:
        # Mirror Ticks：四邊封閉 + 內縮（學術圖表標準）
        ax.tick_params(
            which="both", direction="in",
            top=True, right=True,
            labeltop=False, labelright=False,
            labelsize=base_fs * 0.9,
        )


def _draw_background_boundaries(ax, boundaries, color="black", linewidth=0.8):
    """
    畫邊界線。

    支援的 type：
      vline — 垂直線（x 固定，y_range 決定起止）
      hline — 水平線（y 固定，x_range 決定起止）
      line  — 任意兩點連線（x1,y1 → x2,y2）

    支援的 style 屬性（可選）：
      "dashed" — 虛線（用於組成空間邊界），顏色自動改為淺灰
    """
    for b in boundaries:
        btype = b["type"]
        bstyle = b.get("style", "solid")
        lc = "#AAAAAA" if bstyle == "dashed" else color
        lw = linewidth * 0.7 if bstyle == "dashed" else linewidth
        ls = "--" if bstyle == "dashed" else "-"

        # 維護註解 (重要)：
        # 下方各 ax.plot 呼叫皆強制加上了 `clip_on=False` 參數。
        # 這是為了避免 Matplotlib 的預設裁切機制將貼在極限邊緣（如 x=0.0 或 y=1.0）的黑實線外框
        # 削去一半的肉，進而因抗鋸齒渲染而退化成灰色細線。
        # 加上此參數能使實線外框保持 100% 飽滿的黑色與正確粗細，完美對齊中央分類線。

        if btype == "vline":
            ax.plot(
                [b["x"], b["x"]], list(b["y_range"]),
                color=lc, linewidth=lw, linestyle=ls, zorder=1,
                clip_on=False  # 註解：防止邊緣垂直線被裁切變細變灰
            )
        elif btype == "hline":
            ax.plot(
                list(b["x_range"]), [b["y"], b["y"]],
                color=lc, linewidth=lw, linestyle=ls, zorder=1,
                clip_on=False  # 註解：防止邊緣水平線被裁切變細變灰
            )
        elif btype == "line":
            ax.plot(
                [b["x1"], b["x2"]], [b["y1"], b["y2"]],
                color=lc, linewidth=lw, linestyle=ls, zorder=1,
                clip_on=False  # 註解：防止邊緣斜線被裁切變細變灰
            )


def _draw_mineral_labels(ax, labels, fontsize):
    """
    畫底圖礦物名標籤。

    支援 text 中含 '\\n' 換行（同格雙礦物用 "name1 /\\nname2" 斜線並列）。
    加半透明白底 bbox 避免與邊界線重疊時不可讀（藍圖 § A.6）。
    """
    for lbl in labels:
        ax.text(
            lbl["x"], lbl["y"], lbl["text"],
            ha="center", va="center",
            fontsize=fontsize,
            fontstyle="italic",
            color="#444444",
            alpha=0.75,
            zorder=2,
            bbox=dict(facecolor="white", alpha=0.6, edgecolor="none",
                      pad=1.5),
        )


def _draw_data_points(ax, plot_df, channel_config, ui):
    """
    讀 DataFrame 的 _color, _marker, _fill_style 欄位繪製資料點。

    渲染規格（藍圖 § 7.4 / 沿用 v1.0）：
      solid  → facecolor=color, edgecolor=white, lw=0.5, alpha=0.85
      rim    → facecolor=none,  edgecolor=color, lw=1.5, alpha=1.0
      mantle → facecolor=color, edgecolor=color, lw=1.0, alpha=0.4

    Returns
    -------
    legend_entries : list of (handle, label)
        供 _draw_legend 使用
    """
    s_size = ui["marker_size"]
    x_col = ui.get("_x_col", None)
    y_col = ui.get("_y_col", None)

    if x_col is None or y_col is None:
        return []

    legend_entries = []
    plotted_labels = set()

    # 依 marker 對應的欄位分組（確保同 label 用同一 marker/color）
    marker_col = channel_config["marker"]

    for _, group_df in plot_df.groupby(
        [marker_col, "_fill_style"], sort=False
    ):
        if group_df.empty:
            continue

        row = group_df.iloc[0]
        color = row["_color"]
        marker = row["_marker"]
        fill = row["_fill_style"]
        label_val = row[marker_col]

        # 渲染規格
        if fill == "rim":
            fc, ec, lw, alpha = "none", color, 1.5, 1.0
        elif fill == "mantle":
            fc, ec, lw, alpha = color, color, 1.0, 0.4
        else:  # solid
            fc, ec, lw, alpha = color, "white", 0.5, 0.85

        ax.scatter(
            group_df[x_col], group_df[y_col],
            s=s_size,
            facecolors=fc, edgecolors=ec,
            linewidths=lw, alpha=alpha,
            marker=marker, zorder=4,
            clip_on=False  # 註解：防止剛好落在座標軸極限邊緣的資料點被裁切掉一半
        )

        # 圖例：每個 label_val 只加一次
        if label_val not in plotted_labels:
            handle = Line2D(
                [0], [0],
                marker=marker, color="none",
                markerfacecolor=color, markeredgecolor="white",
                markeredgewidth=0.5, markersize=7,
                label=str(label_val),
            )
            legend_entries.append((handle, str(label_val)))
            plotted_labels.add(label_val)

    return legend_entries


def _draw_legend(ax, legend_entries, position, base_fs):
    """
    畫圖例。

    Parameters
    ----------
    legend_entries : list of (handle, label)
    position : str
        "upper right", "upper left", "lower right", "lower left", "outside right"
    base_fs : float
    """
    handles = [h for h, _ in legend_entries]
    labels = [l for _, l in legend_entries]

    if position == "outside right":
        ax.legend(
            handles, labels,
            loc="center left", bbox_to_anchor=(1.02, 0.5),
            fontsize=base_fs * 0.75, framealpha=0.8,
            handletextpad=0.4, borderpad=0.3,
        )
    else:
        ax.legend(
            handles, labels,
            loc=position,
            fontsize=base_fs * 0.75, framealpha=0.8,
            handletextpad=0.4, borderpad=0.3,
        )


# ============================================================
# 內部：三角圖渲染
# ============================================================

def _ternary_to_cartesian(a, b, c):
    """
    三角座標 (a, b, c) → 直角座標 (x, y)
    a = bottom-left, b = bottom-right, c = top
    """
    total = a + b + c
    if isinstance(total, (int, float)):
        if total == 0:
            return 0, 0
    a, b, c = a / total, b / total, c / total
    x = 0.5 * (2 * b + c)
    y = c * (3 ** 0.5 / 2)
    return x, y


def draw_ternary_diagram(df, diagram_meta, channel_config, style_maps, ui_params):
    """
    三角圖渲染。

    diagram_meta 需含 ternary_axes, ternary_boundaries, ternary_labels。
    """
    import numpy as np

    ui = _merge_ui_params(ui_params)
    base_fs = ui["base_fs"]
    axes_def = diagram_meta["ternary_axes"]
    bounds = diagram_meta["ternary_boundaries"]
    labels = diagram_meta["ternary_labels"]

    col_bl = axes_def["bottom_left"]["col"]   # Mg
    col_br = axes_def["bottom_right"]["col"]  # Fe2+
    col_top = axes_def["top"]["col"]          # Mn

    # 過濾有效資料
    needed = [col_bl, col_br, col_top]
    plot_df = df.dropna(subset=needed).copy()

    fig, ax = plt.subplots(figsize=(5, 4.5), constrained_layout=True)
    ax.set_aspect("equal")
    ax.axis("off")

    # ── 三角形邊框 ──
    tri_corners = np.array([
        [0, 0],                     # bottom-left (a=1)
        [1, 0],                     # bottom-right (b=1)
        [0.5, 3**0.5 / 2],         # top (c=1)
        [0, 0],                     # close triangle
    ])
    ax.plot(tri_corners[:, 0], tri_corners[:, 1],
            color="black", linewidth=1.2, zorder=2)

    # ── 分界線 ──
    mn_line_1 = bounds["mn_line_1"]   # Mn = 2/7
    mn_line_2 = bounds["mn_line_2"]   # Mn = 4.5/7
    mg_fe_mid = bounds["mg_fe_midline"]  # 0.5

    # 水平線 1（Mn = mn_line_1）：左端 (Mg=1-mn_line_1, Mn=mn_line_1) → 右端 (Fe=1-mn_line_1, Mn=mn_line_1)
    x1, y1 = _ternary_to_cartesian(1 - mn_line_1, 0, mn_line_1)
    x2, y2 = _ternary_to_cartesian(0, 1 - mn_line_1, mn_line_1)
    ax.plot([x1, x2], [y1, y2], color="black", linewidth=0.8, zorder=1)

    # 水平線 2（Mn = mn_line_2）
    x1, y1 = _ternary_to_cartesian(1 - mn_line_2, 0, mn_line_2)
    x2, y2 = _ternary_to_cartesian(0, 1 - mn_line_2, mn_line_2)
    ax.plot([x1, x2], [y1, y2], color="black", linewidth=0.8, zorder=1)

    # 垂直線（Mg = Fe²⁺，即 Mg/(Mg+Fe²⁺) = 0.5）
    x_bot, y_bot = _ternary_to_cartesian(0.5, 0.5, 0)
    x_mid1, y_mid1 = _ternary_to_cartesian(
        (1 - mn_line_1) * mg_fe_mid, (1 - mn_line_1) * (1 - mg_fe_mid), mn_line_1
    )
    x_mid2, y_mid2 = _ternary_to_cartesian(
        (1 - mn_line_2) * mg_fe_mid, (1 - mn_line_2) * (1 - mg_fe_mid), mn_line_2
    )
    ax.plot([x_bot, x_mid2], [y_bot, y_mid2], color="black", linewidth=0.8, zorder=1)

    # ── 礦物標籤 ──
    label_positions = {
        "bottom_left":  (0.22, 0.08),
        "bottom_right": (0.78, 0.08),
        "middle_left":  (0.25, 0.30),
        "middle_right": (0.72, 0.30),
        "top":          (0.50, 0.62),
    }
    for lbl in labels:
        pos = label_positions.get(lbl["region"], (0.5, 0.5))
        ax.text(pos[0], pos[1], lbl["text"],
                ha="center", va="center",
                fontsize=base_fs * 0.7, fontstyle="italic",
                color="#444444", alpha=0.75, zorder=3,
                bbox=dict(facecolor="white", alpha=0.6, edgecolor="none", pad=1.5))

    # ── 頂點標籤 ──
    ax.text(0, -0.05, axes_def["bottom_left"]["label"],
            ha="center", va="top", fontsize=base_fs * 0.9, fontweight="bold")
    ax.text(1, -0.05, axes_def["bottom_right"]["label"],
            ha="center", va="top", fontsize=base_fs * 0.9, fontweight="bold")
    ax.text(0.5, 3**0.5/2 + 0.05, axes_def["top"]["label"],
            ha="center", va="bottom", fontsize=base_fs * 0.9, fontweight="bold")

    # ── 資料點 ──
    if not plot_df.empty:
        xs, ys = [], []
        for _, row in plot_df.iterrows():
            px, py = _ternary_to_cartesian(row[col_bl], row[col_br], row[col_top])
            xs.append(px)
            ys.append(py)

        if "_color" in plot_df.columns:
            colors = plot_df["_color"].tolist()
        else:
            colors = "#2E86C1"

        if "_marker" in plot_df.columns:
            # 逐點畫以支持不同 marker
            for i, (px, py) in enumerate(zip(xs, ys)):
                row = plot_df.iloc[i]
                fc = row.get("_color", "#2E86C1")
                mk = row.get("_marker", "o")
                fill = row.get("_fill_style", "solid")

                if fill == "rim":
                    facecolor, edgecolor, lw, alpha = "none", fc, 1.5, 1.0
                elif fill == "mantle":
                    facecolor, edgecolor, lw, alpha = fc, fc, 1.0, 0.4
                else:
                    facecolor, edgecolor, lw, alpha = fc, "white", 0.5, 0.85

                ax.scatter(px, py, s=ui["marker_size"],
                           facecolors=facecolor, edgecolors=edgecolor,
                           linewidths=lw, alpha=alpha, marker=mk, zorder=4,
                           clip_on=False) # 註解：防止邊緣資料點被裁切
        else:
            ax.scatter(xs, ys, s=ui["marker_size"],
                       c=colors, edgecolors="white", linewidths=0.5,
                       alpha=0.85, zorder=4,
                       clip_on=False) # 註解：防止邊緣資料點被裁切

    # ── 標題 ──
    ax.set_title(diagram_meta["display_name"], fontsize=base_fs * 1.1, pad=15)

    # ── 圖例 ──
    if ui["show_legend"] and "_marker" in plot_df.columns:
        marker_col = channel_config.get("marker", "SAMPLE")
        if marker_col in plot_df.columns:
            seen = set()
            handles = []
            for _, row in plot_df.iterrows():
                label_val = row.get(marker_col, "")
                if label_val not in seen:
                    seen.add(label_val)
                    handles.append(Line2D(
                        [0], [0], marker=row.get("_marker", "o"), color="none",
                        markerfacecolor=row.get("_color", "#2E86C1"),
                        markeredgecolor="white", markeredgewidth=0.5,
                        markersize=7, label=str(label_val),
                    ))
            if handles:
                ax.legend(handles=handles, loc=ui["legend_position"],
                          fontsize=base_fs * 0.75, framealpha=0.8)

    return fig


# ============================================================
# 內部：佈局計算
# ============================================================

def _calc_layout(n):
    """
    依圖數決定 subplot 佈局（藍圖 § 7.5）

    | 圖數 | Layout |
    |------|--------|
    | 1    | 1 × 1  |
    | 2    | 1 × 2  |
    | 3    | 1 × 3  |
    | 4    | 2 × 2  |
    | 5–6  | 2 × 3  |
    """
    if n <= 1:
        return 1, 1
    elif n == 2:
        return 1, 2
    elif n == 3:
        return 1, 3
    elif n == 4:
        return 2, 2
    else:
        return 2, 3


# ============================================================
# 內部：UI 參數預設值
# ============================================================

def _merge_ui_params(ui_params):
    """
    合併使用者 UI 參數與預設值。
    """
    defaults = {
        "base_fs": 10,
        "marker_size": 50,
        "show_mineral_labels": True,
        "show_legend": True,
        "legend_position": "upper right",
    }
    merged = defaults.copy()
    if ui_params:
        merged.update(ui_params)
    return merged


# ============================================================
# Custom XY Plot（使用者自選軸）
# ============================================================

def draw_custom_xy(df, x_col, y_col, x_label, y_label,
                   x_range, y_range, style_maps, channel_config, ui_params,
                   colorbar_col=None):
    """
    Custom XY scatter with optional color bar.

    Parameters
    ----------
    colorbar_col : str or None
        If set, overrides Style Assigner color with continuous colorscale.
    """
    ui = _merge_ui_params(ui_params)

    plot_df = df.dropna(subset=[x_col, y_col]).copy()
    if plot_df.empty:
        return None

    x_auto = (plot_df[x_col].min() * 0.95, plot_df[x_col].max() * 1.05) if not x_range else x_range
    y_auto = (plot_df[y_col].min() * 0.95, plot_df[y_col].max() * 1.05) if not y_range else y_range

    fig, ax = plt.subplots(figsize=(5, 4.5), constrained_layout=True)

    if colorbar_col and colorbar_col in plot_df.columns:
        # Continuous color mode — ignore Style Assigner color
        sc = ax.scatter(
            plot_df[x_col], plot_df[y_col],
            c=plot_df[colorbar_col],
            cmap="viridis",
            s=ui["marker_size"],
            alpha=0.85,
            edgecolors="white", linewidths=0.5,
            zorder=4,
        )
        cbar = fig.colorbar(sc, ax=ax, shrink=0.8, pad=0.02)
        from matplotlib.ticker import FormatStrFormatter as _FSF
        cbar.set_label(colorbar_col, fontsize=ui["base_fs"] * 0.9)
        cbar.ax.tick_params(labelsize=ui["base_fs"] * 0.8)
    else:
        # Style Assigner mode — use _render_single_plot
        diagram_meta = {
            "display_name": f"{y_label} vs {x_label}",
            "x_col": x_col, "y_col": y_col,
            "x_label": x_label, "y_label": y_label,
            "x_range": x_auto, "y_range": y_auto,
            "x_invert": False, "boundaries": [], "mineral_labels": [],
        }
        _render_single_plot(ax, plot_df, diagram_meta, channel_config,
                            style_maps, ui)
        return fig

    # Manual axis setup for colorbar mode
    ax.set_xlim(x_auto)
    ax.set_ylim(y_auto)
    ax.set_xlabel(x_label, fontsize=ui["base_fs"])
    ax.set_ylabel(y_label, fontsize=ui["base_fs"])
    ax.set_title(f"{y_label} vs {x_label}", fontsize=ui["base_fs"] * 1.1, pad=10)
    ax.tick_params(which="both", direction="in", top=True, right=True,
                   labeltop=False, labelright=False, labelsize=ui["base_fs"] * 0.9)
    return fig


# ============================================================
# Custom XYZ 3D Plot（Plotly）
# ============================================================

# Camera presets
_CAMERA_PRESETS = {
    "Default": dict(eye=dict(x=1.5, y=1.5, z=1.2)),
    "Top-down (XY)": dict(eye=dict(x=0, y=0, z=2.5), up=dict(x=0, y=1, z=0)),
    "Front (XZ)": dict(eye=dict(x=0, y=-2.5, z=0.5)),
    "Side (YZ)": dict(eye=dict(x=2.5, y=0, z=0.5)),
    "Isometric": dict(eye=dict(x=1.25, y=1.25, z=1.25)),
}


def draw_custom_xyz(df, x_col, y_col, z_col,
                    x_label, y_label, z_label,
                    x_range, y_range, z_range,
                    channel_config, style_maps,
                    show_projection_xy=True,
                    marker_size=5,
                    show_grid=True,
                    camera_preset="Default",
                    colorbar_col=None):
    """
    Custom XYZ 3D scatter（Plotly interactive）.

    Parameters
    ----------
    marker_size : int
    show_grid : bool
    camera_preset : str
    colorbar_col : str or None
        Continuous color. Overrides Style Assigner color.
    """
    import plotly.graph_objects as go

    plot_df = df.dropna(subset=[x_col, y_col, z_col]).copy()
    if plot_df.empty:
        return None

    # Compute z_floor for projection (auto or manual)
    if z_range:
        z_floor = z_range[0]
    else:
        z_floor = float(plot_df[z_col].min())

    traces = []

    if colorbar_col and colorbar_col in plot_df.columns:
        # ── Continuous color mode ──
        traces.append(go.Scatter3d(
            x=plot_df[x_col], y=plot_df[y_col], z=plot_df[z_col],
            mode="markers",
            marker=dict(
                size=marker_size,
                color=plot_df[colorbar_col],
                colorscale="Viridis",
                colorbar=dict(title=colorbar_col, thickness=15, len=0.6),
                opacity=0.85,
                line=dict(width=0.5, color="white"),
            ),
        ))

        if show_projection_xy:
            traces.append(go.Scatter3d(
                x=plot_df[x_col], y=plot_df[y_col],
                z=[z_floor] * len(plot_df),
                mode="markers",
                marker=dict(size=max(2, marker_size // 2),
                            color=plot_df[colorbar_col],
                            colorscale="Viridis", opacity=0.2),
                showlegend=False,
            ))

    else:
        # ── Discrete color mode (Style Assigner) ──
        color_col = channel_config.get("color", None)
        if color_col and color_col in plot_df.columns and "_color" in plot_df.columns:
            for group_val in plot_df[color_col].dropna().unique():
                gdf = plot_df[plot_df[color_col] == group_val]
                hex_color = gdf["_color"].iloc[0] if "_color" in gdf.columns else "#2E86C1"

                traces.append(go.Scatter3d(
                    x=gdf[x_col], y=gdf[y_col], z=gdf[z_col],
                    mode="markers",
                    name=str(group_val),
                    marker=dict(size=marker_size, color=hex_color, opacity=0.85,
                                line=dict(width=0.5, color="white")),
                ))

                if show_projection_xy:
                    traces.append(go.Scatter3d(
                        x=gdf[x_col], y=gdf[y_col],
                        z=[z_floor] * len(gdf),
                        mode="markers",
                        name=f"{group_val} (proj.)",
                        marker=dict(size=max(2, marker_size // 2),
                                    color=hex_color, opacity=0.2, symbol="circle"),
                        showlegend=False,
                    ))
        else:
            traces.append(go.Scatter3d(
                x=plot_df[x_col], y=plot_df[y_col], z=plot_df[z_col],
                mode="markers",
                marker=dict(size=marker_size, color="#2E86C1", opacity=0.85),
            ))

    fig = go.Figure(data=traces)

    # ── Axis styling ──
    axis_common = dict(
        showgrid=show_grid,
        gridcolor="#DDDDDD" if show_grid else "rgba(0,0,0,0)",
        showline=True,
        linecolor="black",
        linewidth=2,
        zeroline=False,
        backgroundcolor="white",
    )
    scene = dict(
        xaxis=dict(title=x_label, **axis_common),
        yaxis=dict(title=y_label, **axis_common),
        zaxis=dict(title=z_label, **axis_common),
    )
    if x_range:
        scene["xaxis"]["range"] = list(x_range)
    if y_range:
        scene["yaxis"]["range"] = list(y_range)
    if z_range:
        scene["zaxis"]["range"] = list(z_range)

    # Camera
    camera = _CAMERA_PRESETS.get(camera_preset, _CAMERA_PRESETS["Default"])

    fig.update_layout(
        scene=scene,
        scene_camera=camera,
        title=f"{z_label} vs {y_label} vs {x_label}",
        margin=dict(l=0, r=0, t=40, b=0),
        height=700,
        paper_bgcolor="white",
        plot_bgcolor="white",
    )

    return fig


# === End of Module 4 ===
