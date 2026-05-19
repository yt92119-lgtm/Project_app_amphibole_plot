# ============================================================
# Mineral Chemi Visualizer — Amphibole Module v3.3 (Modular)
# 設計：Wen-Han & Claude
# 拆分日期：2026-05-20
# ------------------------------------------------------------
# 執行：streamlit run app_amphibole_plot.py
# 依賴：streamlit, pandas, numpy, matplotlib, openpyxl, plotly, kaleido
# ============================================================
#
# ┌──────────────────────────────────────────────────────────────┐
# │  Amphibole Plot — 資料流架構                                 │
# │  (Constitutional Pipeline: 憲法頒布 → 護照蓋章 → 動態分揀)   │
# ├──────────────────────────────────────────────────────────────┤
# │                                                              │
# │  modules/registry.py  ◄── 憲法 (SCHEMA_REGISTRY 靜態配置)    │
# │       ▲                                                      │
# │       │ (被以下各站查詢)                                     │
# │       │                                                      │
# │  [Excel file]                                                │
# │       │                                                      │
# │       ▼                                                      │
# │  modules/data_loader.load_and_validate()                     │
# │       │  → DataFrame + apfu 衍生欄                           │
# │       │  → 蓋上適用性印章 APPLICABLE_<scheme>                │
# │       ▼                                                      │
# │  modules/style_assigner.assign_styles()                      │
# │       │  → 加蓋視覺章 _color / _marker / _fill               │
# │       │  ← 讀取本檔 UI 通道選擇                              │
# │       ▼                                                      │
# │  modules/plotting_engine.draw_default_view() / 其他          │
# │       │  ← 巡邏憲法 → 自動產生子圖                           │
# │       ▼                                                      │
# │  st.pyplot()  →  匯出 (600 DPI PNG / SVG)                    │
# │                                                              │
# ├──────────────────────────────────────────────────────────────┤
# │  本檔（中控台）職責：                                        │
# │    1. Streamlit UI 與 sidebar 元件                           │
# │    2. 協調呼叫上述流水線                                     │
# │    3. Excel 範本下載（_generate_example_template）           │
# │  本檔不含繪圖邏輯、不含分類邏輯、不含 Registry 資料。         │
# └──────────────────────────────────────────────────────────────┘

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import io
import string

# ── 從 modules/ 引入流水線各站 ──
from modules.registry import SCHEMA_REGISTRY, TREND_REGISTRY
from modules.data_loader import load_and_validate
from modules.style_assigner import assign_styles
from modules.plotting_engine import (
    draw_default_view,
    draw_single_diagram,
    draw_trend,
    draw_custom_xy,
    draw_custom_xyz,
)

# ============================================================
# Excel Template Generator
# ============================================================

def _generate_example_template():
    """Generate blank Excel template (vertical format), return bytes."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Amphibole Data"

    block_font = Font(bold=True, size=11, color="FFFFFF")
    block_fill = PatternFill("solid", fgColor="4472C4")
    label_font = Font(size=10)
    optional_font = Font(italic=True, color="808080")

    ws.column_dimensions['A'].width = 20
    for c in ['B','C','D','E','F','G','H','I','J','K']:
        ws.column_dimensions[c].width = 14

    row = 1
    ws.cell(row=row, column=1, value="── Metadata ──").font = Font(bold=True, color="4472C4")
    row += 1
    for label in ["Group", "Area", "Rock type", "Sample", "Texture", "No.", "Crystal system"]:
        ws.cell(row=row, column=1, value=label).font = label_font
        row += 1
    row += 1

    ws.cell(row=row, column=1, value="wt%").font = block_font
    ws.cell(row=row, column=1).fill = block_fill
    row += 1
    for field in ["SiO2","TiO2","Al2O3","Cr2O3","FeOt","MnO","MgO","CaO","Na2O","K2O","Total"]:
        ws.cell(row=row, column=1, value=field).font = label_font
        row += 1
    row += 1

    ws.cell(row=row, column=1, value="Scheme: Leake97").font = block_font
    ws.cell(row=row, column=1).fill = block_fill
    row += 1
    ws.cell(row=row, column=1, value="O=").font = optional_font
    row += 1
    for field in ["Si","IVAl","VIAl","Ti","Cr","Fe3+ ","Fe2+ ","Mn","Mg","Ca","BNa","ANa","K","Total"]:
        ws.cell(row=row, column=1, value=field).font = label_font
        row += 1
    row += 2

    notes = [
        "── Notes ──",
        "Column A = field names, Column B onward = one analysis per column",
        "\"wt%\" and \"Scheme: Leake97\" are block headers — do not rename",
        "Crystal system: only for Mg-Fe-Mn-Li group (mono / ortho)",
        "Accepted variants: Fe3+ / FE3, IVAl / AlIV, BNa / B_Na / B-Na",
        "Rows not in the whitelist are ignored (safe to add comments)",
    ]
    for note in notes:
        ws.cell(row=row, column=1, value=note).font = Font(italic=True, color="888888", size=9)
        row += 1

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ============================================================
# Streamlit App
# ============================================================

st.set_page_config(page_title="Amphibole Visualizer v3", layout="wide")
st.title("Amphibole Classification Visualizer (v3.0)")

# ────────────────────────────────────────────────────────────
# Sidebar
# ────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Settings")

    # ── Schema ──
    available_schemas = [k for k, v in SCHEMA_REGISTRY.items() if v.get("available")]
    schema_key = st.selectbox(
        "Classification Scheme",
        available_schemas,
        format_func=lambda k: SCHEMA_REGISTRY[k]["display_name"],
    )
    for k, v in SCHEMA_REGISTRY.items():
        if not v.get("available"):
            st.caption(f"🔒 {v.get('display_name', k)} (coming soon)")

    st.divider()

    # ── Mn valence assumption (relevant for Hawthorne) ──
    mn_assume = "MN2"
    if schema_key == "Hawthorne_2012":
        mn_assume = st.radio(
            "Mn valence assumption (when only Mn is provided)",
            ["MN2", "MN3"],
            format_func=lambda x: "Mn²⁺ (default)" if x == "MN2" else "Mn³⁺",
            horizontal=True,
        )

    st.divider()

    # ── Upload ──
    with st.expander("📂 Upload Data", expanded=True):
        uploaded_file = st.file_uploader("Upload Excel file (.xlsx)", type=["xlsx"])

        with st.expander("📋 Data Format Helper"):
            st.markdown("""
**Vertical Excel format (one analysis per column)**

Column A = field names, Column B onward = data.

**Metadata block** (before wt%)
- `Rock type`, `Sample` (required), `No.`, `Crystal system` (Mg-Fe-Mn-Li only)

**wt% block** (starts with `wt%` header row)
- SiO2, TiO2, Al2O3, Cr2O3, FeOt, MnO, MgO, CaO, Na2O, K2O, Total

**apfu block** (starts with `Scheme: Leake97` header row)
- O= (oxygen basis, optional)
- Si, IVAl, VIAl, Ti, Cr, Fe3+, Fe2+, Mn, Mg, Ca, BNa, ANa, K, Total

**Notes:**
- Li is optional (auto-filled as 0 if absent)
- Rows not in the whitelist are automatically ignored
            """)

            template_bytes = _generate_example_template()
            st.download_button(
                "📥 Download Excel Template",
                template_bytes,
                "Amphibole_v3_template.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

    st.divider()

    # ── Plot Mode ──
    plot_mode = st.radio(
        "Plot Mode",
        ["Classification", "Trend Plot", "Custom XY", "Custom XYZ"],
        horizontal=True,
    )

    # ── Mode-specific sidebar options ──
    diagram_id_selected = None
    selected_group = None
    show_trend_background = True
    trend_id_selected = None

    if plot_mode == "Classification":
        view_mode_class = st.radio(
            "View Mode", ["Default Multi-Diagram", "Single Diagram"],
        )
        if view_mode_class == "Single Diagram":
            st.caption("Group/diagram selection appears after data is loaded.")

    elif plot_mode == "Trend Plot":
        view_mode_class = None
        trend_id_selected = st.selectbox(
            "Trend Plot",
            list(TREND_REGISTRY.keys()),
            format_func=lambda tid: TREND_REGISTRY[tid]["display_name"],
        )
        trend_has_bg = len(TREND_REGISTRY.get(trend_id_selected, {}).get("boundaries", [])) > 0
        if trend_has_bg:
            show_trend_background = st.checkbox("Show Background Grid", value=True)

    elif plot_mode == "Custom XY":
        view_mode_class = None
        st.caption("Axis selection appears after data is loaded.")

    elif plot_mode == "Custom XYZ":
        view_mode_class = None
        st.caption("Axis selection appears after data is loaded.")
        show_xyz_projection = st.checkbox("Show XY Projection", value=True)
        xyz_marker_size = st.slider("3D Marker Size", 2, 15, 5, key="xyz_ms")
        xyz_show_grid = st.checkbox("Show Axis Grid", value=True, key="xyz_grid")
        xyz_camera_preset = st.selectbox(
            "Camera Angle",
            ["Default", "Top-down (XY)", "Front (XZ)", "Side (YZ)", "Isometric"],
            key="xyz_cam",
        )
    else:
        view_mode_class = None
        show_xyz_projection = True

    st.divider()

    # ── Layout / Style ──
    with st.expander("📐 Layout / Style", expanded=False):
        base_fs = st.slider("Font Size", 6, 16, 10)
        marker_size = st.slider("Marker Size", 10, 150, 50)
        show_legend = st.checkbox("Show Legend", value=True)
        show_mineral_labels = st.checkbox("Show Mineral Labels", value=True)
        legend_position = st.selectbox(
            "Legend Position",
            ["upper right", "upper left", "lower right", "lower left", "outside right"],
        )
        sample_view_mode = st.radio(
            "Sample View", ["All in One", "One per Sample"], horizontal=True,
        )

    # ── Export ──
    with st.expander("📥 Export", expanded=False):
        export_name = st.text_input("Filename", "Amphibole_v3")
        export_format = st.radio("Format", ["PNG", "SVG"], horizontal=True)
        if export_format == "PNG":
            export_dpi = st.slider("Resolution (DPI)", 150, 600, 300, step=50)
        else:
            export_dpi = 300

    st.divider()

    # ── Available Diagrams ──
    with st.expander("📖 Available Diagrams"):
        for sk, sv in SCHEMA_REGISTRY.items():
            if not sv.get("available"):
                continue
            diagrams = sv.get("diagrams", {})
            groups_seen = []
            for did, d in diagrams.items():
                g = d["group"]
                if g not in groups_seen:
                    groups_seen.append(g)
                    st.markdown(f"**{g} group:**")
                prefix = "★ " if d.get("is_default_for_group") else "   "
                suffix = " (default)" if d.get("is_default_for_group") else ""
                st.text(f"  {prefix}{did}{suffix}")
            st.markdown("**Trend plots:**")
            for tid in TREND_REGISTRY:
                st.text(f"   {tid}")


# ────────────────────────────────────────────────────────────
# Main Area
# ────────────────────────────────────────────────────────────
if uploaded_file is not None:

    # ── Load ──
    df, stats, messages, block_map = load_and_validate(uploaded_file, schema_key, SCHEMA_REGISTRY, mn_assume=mn_assume)

    has_error = False
    for msg in messages:
        if msg["level"] == "error":
            st.error(msg["text"]); has_error = True
        elif msg["level"] == "warning":
            st.warning(msg["text"])
        elif msg["level"] == "info":
            st.info(msg["text"])

    if has_error or df is None:
        st.stop()

    # ── Overview ──
    st.subheader("Data Overview")
    st.markdown(
        f"**Total:** {stats['total']} analyses "
        f"(Scheme: {SCHEMA_REGISTRY[schema_key]['display_name']})"
    )

    # ── Visual Channels (動態選單，排除 CRYSTAL_SYSTEM) ──
    NONE_SENTINEL = "(None)"
    metadata_fields = {"GROUP", "AREA", "ROCK_TYPE", "SAMPLE", "TEXTURE", "ANALYSIS_NO"}
    selectable_cols = [c for c in df.columns if c in metadata_fields]
    channel_options = [NONE_SENTINEL] + selectable_cols

    # ── 輔助函數：篩選可作圖欄位與獲取帶單位的軸標籤 ──
    def _is_plotable_numeric(col, df_ref):
        if col.startswith("APPLICABLE_") or col == "IS_RARE_VARIANT":
            return False
        if col == "ANALYSIS_NO":
            return False
        return pd.api.types.is_numeric_dtype(df_ref[col]) and not pd.api.types.is_bool_dtype(df_ref[col])

    def _get_axis_label(col_name, block_map_ref):
        base_name = DISPLAY_NAME_MAP.get(col_name, col_name)
        btype = block_map_ref.get(col_name, "derived")
        if btype == "wt":
            return f"{base_name} (wt%)"
        elif btype == "apfu":
            return f"{base_name} (apfu)"
        else:
            return base_name

    with st.expander("🎨 Visual Channels", expanded=False):
        def _didx(col, cols):
            return cols.index(col) if col in cols else 0
        color_col_choice = st.selectbox("Color", channel_options, index=_didx("GROUP", channel_options))
        marker_col_choice = st.selectbox("Marker shape", channel_options, index=_didx("SAMPLE", channel_options))
        fill_col_choice = st.selectbox("Fill style", channel_options, index=_didx("TEXTURE", channel_options))

    # ── Data Preview ──
    with st.expander("🔍 Data Preview", expanded=False):
        wt_cols = {"SIO2","TIO2","AL2O3","CR2O3","FEOT","MNO","MGO","CAO","NA2O","K2O","WT_TOTAL"}
        apfu_cols = {"SI","IVAL","VIAL","TI","CR","FE3","FE2","MN","MG","CA","BNA","ANA","K","LI","APFU_TOTAL"}
        derived_cols = {"MG_FE_RATIO","FE3_VS_VI_AL","CA_NA_B","NA_K_A","CA_A"}
        fmt_dict = {}
        for c in df.columns:
            if c in wt_cols: fmt_dict[c] = "{:.2f}"
            elif c in apfu_cols: fmt_dict[c] = "{:.3f}"
            elif c in derived_cols: fmt_dict[c] = "{:.2f}"
        st.dataframe(df.style.format(fmt_dict, na_rep=""), use_container_width=True, height=400)

    # ── Channel Config ──
    channel_config = {}
    for ch, col in [("color", color_col_choice), ("marker", marker_col_choice), ("fill", fill_col_choice)]:
        if col == NONE_SENTINEL:
            channel_config[ch] = NONE_SENTINEL
        elif col in df.columns:
            channel_config[ch] = col
        else:
            channel_config[ch] = NONE_SENTINEL

    # ── Style Assigner ──
    df_styled, style_maps = assign_styles(df.copy(), channel_config)

    # ── UI params ──
    ui_params = {
        "base_fs": base_fs, "marker_size": marker_size,
        "show_legend": show_legend, "show_mineral_labels": show_mineral_labels,
        "legend_position": legend_position,
        "show_trend_background": show_trend_background,
    }

    # ── Single Diagram selection ──
    if plot_mode == "Classification" and view_mode_class == "Single Diagram":
        active_groups = [
            g for g in SCHEMA_REGISTRY[schema_key]["primary_grouping"].keys()
            if (df["PRIMARY_GROUP"] == g).any()
        ]
        if active_groups:
            selected_group = st.selectbox("Select Group", active_groups)
            diagrams_in_group = {
                did: d for did, d in SCHEMA_REGISTRY[schema_key]["diagrams"].items()
                if d["group"] == selected_group
            }
            if diagrams_in_group:
                diagram_id_selected = st.selectbox(
                    "Select Diagram",
                    list(diagrams_in_group.keys()),
                    format_func=lambda did: diagrams_in_group[did]["display_name"],
                )
        else:
            st.info("No groups with data in the current dataset.")

    # ── Plot ──
    fig = None
    plotly_fig = None

    if plot_mode == "Classification":
        if sample_view_mode == "All in One":
            if view_mode_class == "Default Multi-Diagram":
                fig = draw_default_view(df_styled, schema_key, SCHEMA_REGISTRY,
                                        style_maps, channel_config, ui_params)
            elif view_mode_class == "Single Diagram" and diagram_id_selected:
                fig = draw_single_diagram(df_styled, diagram_id_selected, schema_key,
                                          SCHEMA_REGISTRY, style_maps, channel_config, ui_params)
        else:
            sample_col = channel_config.get("marker", "SAMPLE")
            if sample_col not in df_styled.columns:
                sample_col = "SAMPLE" if "SAMPLE" in df_styled.columns else None
            if sample_col:
                unique_samples = df_styled[sample_col].dropna().unique()
                if len(unique_samples) == 0:
                    st.warning("No samples found.")
                else:
                    if view_mode_class == "Default Multi-Diagram":
                        for si, sid in enumerate(unique_samples):
                            sdf = df_styled[df_styled[sample_col] == sid]
                            st.markdown(f"**({string.ascii_lowercase[si % 26]}) {sid}**")
                            sf = draw_default_view(sdf, schema_key, SCHEMA_REGISTRY,
                                                   style_maps, channel_config, ui_params)
                            if sf: st.pyplot(sf); plt.close(sf)
                            else: st.caption(f"{sid}: no applicable data")
                    elif view_mode_class == "Single Diagram" and diagram_id_selected:
                        for si, sid in enumerate(unique_samples):
                            sdf = df_styled[df_styled[sample_col] == sid]
                            st.markdown(f"**({string.ascii_lowercase[si % 26]}) {sid}**")
                            sf = draw_single_diagram(sdf, diagram_id_selected, schema_key,
                                                     SCHEMA_REGISTRY, style_maps, channel_config, ui_params)
                            if sf: st.pyplot(sf); plt.close(sf)
                            else: st.caption(f"{sid}: no applicable data")
            else:
                st.warning("Cannot find a sample column for One per Sample mode.")

    elif plot_mode == "Trend Plot":
        if sample_view_mode == "All in One":
            fig = draw_trend(df_styled, trend_id_selected, TREND_REGISTRY,
                             style_maps, channel_config, ui_params)
        else:
            sample_col = channel_config.get("marker", "SAMPLE")
            if sample_col in df_styled.columns:
                for si, sid in enumerate(df_styled[sample_col].dropna().unique()):
                    sdf = df_styled[df_styled[sample_col] == sid]
                    st.markdown(f"**({string.ascii_lowercase[si % 26]}) {sid}**")
                    sf = draw_trend(sdf, trend_id_selected, TREND_REGISTRY,
                                    style_maps, channel_config, ui_params)
                    if sf: st.pyplot(sf); plt.close(sf)

    elif plot_mode == "Custom XY":
        # ── 自選軸篩選（已導入 _is_plotable_numeric 過濾非作圖數值） ──
        numeric_cols = [c for c in df.columns if _is_plotable_numeric(c, df)]

        col_a, col_b = st.columns(2)
        with col_a:
            xy_x_col = st.selectbox("X axis", numeric_cols, index=0, format_func=lambda c: _get_axis_label(c, block_map))
            xy_x_auto = st.checkbox("Auto X range", value=True)
            if not xy_x_auto:
                xy_x_min = st.number_input("X min", value=float(df[xy_x_col].min()))
                xy_x_max = st.number_input("X max", value=float(df[xy_x_col].max()))
                xy_x_range = (xy_x_min, xy_x_max)
            else:
                xy_x_range = None
        with col_b:
            xy_y_col = st.selectbox("Y axis", numeric_cols,
                                    index=min(1, len(numeric_cols)-1), format_func=lambda c: _get_axis_label(c, block_map))
            xy_y_auto = st.checkbox("Auto Y range", value=True)
            if not xy_y_auto:
                xy_y_min = st.number_input("Y min", value=float(df[xy_y_col].min()))
                xy_y_max = st.number_input("Y max", value=float(df[xy_y_col].max()))
                xy_y_range = (xy_y_min, xy_y_max)
            else:
                xy_y_range = None

        xy_use_colorbar = st.checkbox("Enable Color Bar (continuous color)", value=False, key="xy_cb")
        xy_colorbar_col = None
        if xy_use_colorbar:
            xy_colorbar_col = st.selectbox("Color Bar value", numeric_cols, format_func=lambda c: _get_axis_label(c, block_map), key="xy_cbc")

        # ── 獲取動態單位標籤 ──
        xy_x_label = _get_axis_label(xy_x_col, block_map)
        xy_y_label = _get_axis_label(xy_y_col, block_map)

        fig = draw_custom_xy(df_styled, xy_x_col, xy_y_col,
                             xy_x_label, xy_y_label,
                             xy_x_range, xy_y_range,
                             style_maps, channel_config, ui_params,
                             colorbar_col=xy_colorbar_col)

    elif plot_mode == "Custom XYZ":
        # ── 3D 自選軸篩選 ──
        numeric_cols = [c for c in df.columns if _is_plotable_numeric(c, df)]

        col_a, col_b, col_c = st.columns(3)
        with col_a:
            xyz_x_col = st.selectbox("X axis", numeric_cols, index=0,
                                     format_func=lambda c: _get_axis_label(c, block_map), key="xyz_x")
            xyz_x_auto = st.checkbox("Auto X range", value=True, key="xyz_xa")
            if not xyz_x_auto:
                xyz_x_range = (
                    st.number_input("X min", value=float(df[xyz_x_col].min()), key="xyz_xmin"),
                    st.number_input("X max", value=float(df[xyz_x_col].max()), key="xyz_xmax"),
                )
            else:
                xyz_x_range = None
        with col_b:
            xyz_y_col = st.selectbox("Y axis", numeric_cols,
                                     index=min(1, len(numeric_cols)-1),
                                     format_func=lambda c: _get_axis_label(c, block_map), key="xyz_y")
            xyz_y_auto = st.checkbox("Auto Y range", value=True, key="xyz_ya")
            if not xyz_y_auto:
                xyz_y_range = (
                    st.number_input("Y min", value=float(df[xyz_y_col].min()), key="xyz_ymin"),
                    st.number_input("Y max", value=float(df[xyz_y_col].max()), key="xyz_ymax"),
                )
            else:
                xyz_y_range = None
        with col_c:
            xyz_z_col = st.selectbox("Z axis", numeric_cols,
                                     index=min(2, len(numeric_cols)-1),
                                     format_func=lambda c: _get_axis_label(c, block_map), key="xyz_z")
            xyz_z_auto = st.checkbox("Auto Z range", value=True, key="xyz_za")
            if not xyz_z_auto:
                xyz_z_range = (
                    st.number_input("Z min", value=float(df[xyz_z_col].min()), key="xyz_zmin"),
                    st.number_input("Z max", value=float(df[xyz_z_col].max()), key="xyz_zmax"),
                )
            else:
                xyz_z_range = None

        xyz_use_colorbar = st.checkbox("Enable Color Bar (continuous color)", value=False, key="xyz_cb")
        xyz_colorbar_col = None
        if xyz_use_colorbar:
            xyz_colorbar_col = st.selectbox("Color Bar value", numeric_cols,
                                            format_func=lambda c: _get_axis_label(c, block_map), key="xyz_cbc")

        # ── 獲取動態單位標籤 ──
        xyz_x_label = _get_axis_label(xyz_x_col, block_map)
        xyz_y_label = _get_axis_label(xyz_y_col, block_map)
        xyz_z_label = _get_axis_label(xyz_z_col, block_map)

        plotly_fig = draw_custom_xyz(
            df_styled, xyz_x_col, xyz_y_col, xyz_z_col,
            xyz_x_label, xyz_y_label, xyz_z_label,
            xyz_x_range, xyz_y_range, xyz_z_range,
            channel_config, style_maps,
            show_projection_xy=show_xyz_projection,
            marker_size=xyz_marker_size,
            show_grid=xyz_show_grid,
            camera_preset=xyz_camera_preset,
            colorbar_col=xyz_colorbar_col,
        )

    # ── Display ──
    if plot_mode == "Custom XYZ":
        if plotly_fig is not None:
            import plotly.io as pio
            st.plotly_chart(plotly_fig, use_container_width=True)
        else:
            st.info("No data for the selected axes.")
    elif fig is not None:
        st.pyplot(fig); plt.close(fig)
    elif sample_view_mode == "All in One" and plot_mode in ("Classification", "Custom XY"):
        st.info("No applicable data for the selected diagram(s).")

    # ── Export ──
    st.divider()
    fig_export = None
    plotly_export = None

    if plot_mode == "Classification":
        if view_mode_class == "Default Multi-Diagram":
            fig_export = draw_default_view(df_styled, schema_key, SCHEMA_REGISTRY,
                                           style_maps, channel_config, ui_params)
        elif view_mode_class == "Single Diagram" and diagram_id_selected:
            fig_export = draw_single_diagram(df_styled, diagram_id_selected, schema_key,
                                             SCHEMA_REGISTRY, style_maps, channel_config, ui_params)
    elif plot_mode == "Trend Plot":
        fig_export = draw_trend(df_styled, trend_id_selected, TREND_REGISTRY,
                                style_maps, channel_config, ui_params)
    elif plot_mode == "Custom XY":
        fig_export = draw_custom_xy(df_styled, xy_x_col, xy_y_col,
                                     xy_x_label, xy_y_label,
                                     xy_x_range, xy_y_range,
                                     style_maps, channel_config, ui_params,
                                     colorbar_col=xy_colorbar_col)
    elif plot_mode == "Custom XYZ":
        plotly_export = plotly_fig if 'plotly_fig' in dir() else None

    if fig_export is not None:
        col1, col2 = st.columns(2)
        buf_png = io.BytesIO()
        fig_export.savefig(buf_png, format="png", dpi=export_dpi, bbox_inches="tight")
        col1.download_button(f"📥 Download PNG ({export_dpi} DPI)", buf_png.getvalue(),
                             f"{export_name}.png", mime="image/png")
        buf_svg = io.BytesIO()
        fig_export.savefig(buf_svg, format="svg", bbox_inches="tight")
        col2.download_button("📥 Download SVG", buf_svg.getvalue(),
                             f"{export_name}.svg", mime="image/svg+xml")
        plt.close(fig_export)

    if plotly_export is not None:
        import plotly.io as pio
        col1, col2, col3 = st.columns(3)

        html_str = pio.to_html(plotly_export, full_html=True, include_plotlyjs="cdn")
        col1.download_button("📥 Download HTML (interactive)", html_str,
                             f"{export_name}_3d.html", mime="text/html")

        try:
            png_bytes = pio.to_image(plotly_export, format="png", width=1200, height=800, scale=2)
            col2.download_button("📥 Download PNG", png_bytes,
                                 f"{export_name}_3d.png", mime="image/png")
            svg_bytes = pio.to_image(plotly_export, format="svg", width=1200, height=800)
            col3.download_button("📥 Download SVG", svg_bytes,
                                 f"{export_name}_3d.svg", mime="image/svg+xml")
        except Exception:
            col2.caption("PNG/SVG export requires Chrome + kaleido. Run `plotly_get_chrome` to install.")

else:
    st.info("👈 Upload an Excel file to get started.")


# === End of Module 5 ===
