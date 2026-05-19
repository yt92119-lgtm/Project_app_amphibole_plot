# ============================================================
# Module 1: Registry — 地質學「文字憲法」
# ------------------------------------------------------------
# 本檔為純資料模組，無 import 依賴。
# 包含：SCHEMA_REGISTRY（角閃石分類學派配置）
#       TREND_REGISTRY（跨學派 trend plot 圖框）
# ============================================================

SCHEMA_REGISTRY = {

    # ────────────────────────────────────────────────────────
    # Leake 1997 — 目前唯一可用的學派
    # ────────────────────────────────────────────────────────
    "Leake_1997": {
        "display_name": "Leake 1997",
        "available": True,
        "oxygen_basis": 23,

        # ── 必需 apfu 欄位（不含 Li，Li 為特例）──
        "required_apfu_columns": [
            "SI", "IVAL", "VIAL", "TI", "FE3", "FE2",
            "MG", "MN", "CA", "BNA", "ANA", "K",
        ],

        # ── Li 特例：Excel 無此 header 時 Data Loader 自動填 0 ──
        "optional_with_default_zero": {"LI": 0},

        # ── 第一層分群（決定 PRIMARY_GROUP 欄位）──
        # 規則用 pandas DataFrame.eval() 解析
        # 順序重要：逐條匹配，第一個贏
        "primary_grouping": {
            "Mg-Fe-Mn-Li": "CA_NA_B < 1.0",
            "Calcic":       "CA_NA_B >= 1.0 and BNA < 0.5 and CA >= 1.5",
            "Sodic-Calcic": "CA_NA_B >= 1.0 and 0.5 <= BNA < 1.5",
            "Sodic":        "BNA >= 1.5",
        },

        # ── 11 張圖（9 個主題獨立的圖，Mg-Fe-Mn-Li 拆 Mono/Ortho）──
        "diagrams": {

            # ============================================
            # Calcic 群（4 張）
            # ============================================

            # ── Calcic_Combined ──
            # 合併圖：Ca 群主流分類完整視角
            # 涵蓋 A-site high 與 A-site low（Ti < 0.5）
            "Calcic_Combined": {
                "display_name": "Calcic amphiboles",
                "group": "Calcic",
                "is_default_for_group": True,
                "applicable_when": "PRIMARY_GROUP == 'Calcic' and TI < 0.5",

                "x_col": "SI",
                "y_col": "MG_FE_RATIO",
                "x_label": "Si (apfu)",
                "y_label": "Mg / (Mg + Fe²⁺)",
                "x_range": (4.5, 8.0),
                "y_range": (0.0, 1.0),
                "x_invert": True,

                "boundaries": [
                    # Si 垂直分隔線
                    {"type": "vline", "x": 5.5, "y_range": (0.0, 1.0)},
                    {"type": "vline", "x": 6.5, "y_range": (0.0, 1.0)},
                    {"type": "vline", "x": 7.5, "y_range": (0.0, 1.0)},
                    # Mg/(Mg+Fe²⁺) 水平分隔線
                    {"type": "hline", "y": 0.5, "x_range": (4.5, 8.0)},
                    # tremolite/actinolite 子格邊界
                    {"type": "hline", "y": 0.9, "x_range": (7.5, 8.0)},
                ],

                "mineral_labels": [
                    # 上半（Mg-rich）
                    {"text": "tremolite",                              "x": 7.75, "y": 0.95},
                    {"text": "actinolite",                             "x": 7.75, "y": 0.7},
                    {"text": "edenite /\nmagnesiohornblende",          "x": 7.0,  "y": 0.75},
                    {"text": "pargasite /\nmagnesiohastingsite /\ntschermakite", "x": 6.0, "y": 0.75},
                    {"text": "magnesiosadanagaite",                    "x": 5.0,  "y": 0.75},
                    # 下半（Fe-rich）
                    {"text": "ferro-actinolite",                       "x": 7.75, "y": 0.25},
                    {"text": "ferro-edenite /\nferrohornblende",       "x": 7.0,  "y": 0.25},
                    {"text": "ferropargasite /\nhastingsite /\nferrotschermakite", "x": 6.0, "y": 0.25},
                    {"text": "sadanagaite",                            "x": 5.0,  "y": 0.25},
                ],
            },

            # ── Calcic_VIAl_Fe3 ──
            # VIAl-Fe³⁺ 細分圖：pargasite/hastingsite 格
            # （Si 5.5–6.5, A-high, Ti<0.5）
            "Calcic_VIAl_Fe3": {
                "display_name": "Calcic (VIAl-Fe³⁺ subdivision)",
                "group": "Calcic",
                "is_default_for_group": False,
                "applicable_when": (
                    "PRIMARY_GROUP == 'Calcic' and NA_K_A >= 0.5 and TI < 0.5 "
                    "and 5.5 <= SI < 6.5"
                ),

                "x_col": "FE3_VS_VI_AL",
                "y_col": "MG_FE_RATIO",
                "x_label": "Fe³⁺ / (Fe³⁺ + VIAl)",
                "y_label": "Mg / (Mg + Fe²⁺)",
                "x_range": (0.0, 1.0),
                "y_range": (0.0, 1.0),
                "x_invert": False,

                "boundaries": [
                    {"type": "vline", "x": 0.5, "y_range": (0.0, 1.0)},
                    {"type": "hline", "y": 0.5, "x_range": (0.0, 1.0)},
                ],

                "mineral_labels": [
                    {"text": "pargasite",           "x": 0.25, "y": 0.75},
                    {"text": "magnesiohastingsite",  "x": 0.75, "y": 0.75},
                    {"text": "ferropargasite",      "x": 0.25, "y": 0.25},
                    {"text": "hastingsite",         "x": 0.75, "y": 0.25},
                ],
            },

            # ── Calcic_A_high_Ti_low ──
            # A-site high 子集視角（Ti<0.5 部分）
            "Calcic_A_high_Ti_low": {
                "display_name": "Calcic A-site > 0.5, Ti<0.5",
                "group": "Calcic",
                "is_default_for_group": False,
                "applicable_when": (
                    "PRIMARY_GROUP == 'Calcic' and NA_K_A >= 0.5 and TI < 0.5"
                ),

                "x_col": "SI",
                "y_col": "MG_FE_RATIO",
                "x_label": "Si (apfu)",
                "y_label": "Mg / (Mg + Fe²⁺)",
                "x_range": (4.5, 7.5),
                "y_range": (0.0, 1.0),
                "x_invert": True,

                "boundaries": [
                    {"type": "vline", "x": 5.5, "y_range": (0.0, 1.0)},
                    {"type": "vline", "x": 6.5, "y_range": (0.0, 1.0)},
                    {"type": "hline", "y": 0.5, "x_range": (4.5, 7.5)},
                ],

                "mineral_labels": [
                    {"text": "edenite",                          "x": 7.0, "y": 0.75},
                    {"text": "pargasite /\nmagnesiohastingsite", "x": 6.0, "y": 0.75},
                    {"text": "magiosadanagaite",              "x": 5.0, "y": 0.75},
                    {"text": "ferro-edenite",                    "x": 7.0, "y": 0.25},
                    {"text": "ferropargasite /\nhastingsite",    "x": 6.0, "y": 0.25},
                    {"text": "sadanagaite",                      "x": 5.0, "y": 0.25},
                ],
            },

            # ── Calcic_A_low ──
            # A-site low 子集視角（CA_A<0.5，不含 cannilloite）
            "Calcic_A_low": {
                "display_name": "Calcic A-site > 0.5",
                "group": "Calcic",
                "is_default_for_group": False,
                "applicable_when": (
                    "PRIMARY_GROUP == 'Calcic' and NA_K_A < 0.5 and CA_A < 0.5"
                ),

                "x_col": "SI",
                "y_col": "MG_FE_RATIO",
                "x_label": "Si (apfu)",
                "y_label": "Mg / (Mg + Fe²⁺)",
                "x_range": (5.5, 8.0),
                "y_range": (0.0, 1.0),
                "x_invert": True,

                "boundaries": [
                    {"type": "vline", "x": 6.5, "y_range": (0.0, 1.0)},
                    {"type": "vline", "x": 7.5, "y_range": (0.0, 1.0)},
                    {"type": "hline", "y": 0.5, "x_range": (5.5, 8.0)},
                    {"type": "hline", "y": 0.9, "x_range": (7.5, 8.0)},
                ],

                "mineral_labels": [
                    {"text": "tremolite",          "x": 7.75, "y": 0.95},
                    {"text": "actinolite",         "x": 7.75, "y": 0.7},
                    {"text": "magnesiohornblende", "x": 7.0,  "y": 0.75},
                    {"text": "tschermakite",       "x": 6.0,  "y": 0.75},
                    {"text": "ferro-actinolite",   "x": 7.75, "y": 0.25},
                    {"text": "ferrohornblende",    "x": 7.0,  "y": 0.25},
                    {"text": "ferrotschermakite",  "x": 6.0,  "y": 0.25},
                ],
            },

            # ============================================
            # Sodic-Calcic 群（3 張）
            # ============================================

            # ── Sodic_Calcic_Combined ──
            "Sodic_Calcic_Combined": {
                "display_name": "Sodic-calcic amphiboles",
                "group": "Sodic-Calcic",
                "is_default_for_group": True,
                "applicable_when": "PRIMARY_GROUP == 'Sodic-Calcic'",

                "x_col": "SI",
                "y_col": "MG_FE_RATIO",
                "x_label": "Si (apfu)",
                "y_label": "Mg / (Mg + Fe²⁺)",
                "x_range": (5.5, 8.0),
                "y_range": (0.0, 1.0),
                "x_invert": True,

                "boundaries": [
                    {"type": "vline", "x": 6.5, "y_range": (0.0, 1.0)},
                    {"type": "vline", "x": 7.5, "y_range": (0.0, 1.0)},
                    {"type": "hline", "y": 0.5, "x_range": (5.5, 8.0)},
                ],

                "mineral_labels": [
                    {"text": "richterite /\nwinchite",                "x": 7.75, "y": 0.75},
                    {"text": "magnesiokatophorite /\nbarroisite",     "x": 7.0,  "y": 0.75},
                    {"text": "magnesiotaramite",                      "x": 6.0,  "y": 0.75},
                    {"text": "ferro-richterite /\nferrowinchite",     "x": 7.75, "y": 0.25},
                    {"text": "katophorite /\nferrobarroisite",        "x": 7.0,  "y": 0.25},
                    {"text": "taramite",                              "x": 6.0,  "y": 0.25},
                ],
            },

            # ── Sodic_Calcic_A_high ──
            "Sodic_Calcic_A_high": {
                "display_name": "Sodic-Calcic A-site > 0.5",
                "group": "Sodic-Calcic",
                "is_default_for_group": False,
                "applicable_when": "PRIMARY_GROUP == 'Sodic-Calcic' and NA_K_A >= 0.5",

                "x_col": "SI",
                "y_col": "MG_FE_RATIO",
                "x_label": "Si (apfu)",
                "y_label": "Mg / (Mg + Fe²⁺)",
                "x_range": (5.5, 8.0),
                "y_range": (0.0, 1.0),
                "x_invert": True,

                "boundaries": [
                    {"type": "vline", "x": 6.5, "y_range": (0.0, 1.0)},
                    {"type": "vline", "x": 7.5, "y_range": (0.0, 1.0)},
                    {"type": "hline", "y": 0.5, "x_range": (5.5, 8.0)},
                ],

                "mineral_labels": [
                    {"text": "richterite",          "x": 7.75, "y": 0.75},
                    {"text": "magnesiokatophorite", "x": 7.0,  "y": 0.75},
                    {"text": "magnesiotaramite",    "x": 6.0,  "y": 0.75},
                    {"text": "ferro-richterite",    "x": 7.75, "y": 0.25},
                    {"text": "katophorite",         "x": 7.0,  "y": 0.25},
                    {"text": "taramite",            "x": 6.0,  "y": 0.25},
                ],
            },

            # ── Sodic_Calcic_A_low ──
            "Sodic_Calcic_A_low": {
                "display_name": "Sodic-Calcic A-site < 0.5",
                "group": "Sodic-Calcic",
                "is_default_for_group": False,
                "applicable_when": "PRIMARY_GROUP == 'Sodic-Calcic' and NA_K_A < 0.5",

                "x_col": "SI",
                "y_col": "MG_FE_RATIO",
                "x_label": "Si (apfu)",
                "y_label": "Mg / (Mg + Fe²⁺)",
                "x_range": (6.5, 8.0),
                "y_range": (0.0, 1.0),
                "x_invert": True,

                "boundaries": [
                    {"type": "vline", "x": 7.5, "y_range": (0.0, 1.0)},
                    {"type": "hline", "y": 0.5, "x_range": (6.5, 8.0)},
                ],

                "mineral_labels": [
                    {"text": "winchite",        "x": 7.75, "y": 0.75},
                    {"text": "barroisite",      "x": 7.0,  "y": 0.75},
                    {"text": "ferrowinchite",   "x": 7.75, "y": 0.25},
                    {"text": "ferrobarroisite", "x": 7.0,  "y": 0.25},
                ],
            },

            # ============================================
            # Sodic 群（2 張）
            # ============================================

            # ── Sodic_VIAl_Fe3_A_low ──
            # VIAl-Fe³⁺ 視角，A-site low，不含 Li 變體
            "Sodic_VIAl_Fe3_A_low": {
                "display_name": "Sodic amphiboles",
                "group": "Sodic",
                "is_default_for_group": True,
                "applicable_when": (
                    "PRIMARY_GROUP == 'Sodic' and NA_K_A < 0.5 and LI < 0.5"
                ),

                "x_col": "FE3_VS_VI_AL",
                "y_col": "MG_FE_RATIO",
                "x_label": "Fe³⁺ / (Fe³⁺ + VIAl)",
                "y_label": "Mg / (Mg + Fe²⁺)",
                "x_range": (0.0, 1.0),
                "y_range": (0.0, 1.0),
                "x_invert": False,

                "boundaries": [
                    {"type": "vline", "x": 0.5, "y_range": (0.0, 1.0)},
                    {"type": "hline", "y": 0.5, "x_range": (0.0, 1.0)},
                ],

                "mineral_labels": [
                    {"text": "glaucophane",         "x": 0.25, "y": 0.75},
                    {"text": "magnesioriebeckite",  "x": 0.75, "y": 0.75},
                    {"text": "ferroglaucophane",    "x": 0.25, "y": 0.25},
                    {"text": "riebeckite",          "x": 0.75, "y": 0.25},
                ],
            },

            # ── Sodic_A_low ──
            # Si vs Mg/(Mg+Fe²⁺) 視角，同格雙礦物斜線並列
            "Sodic_A_low": {
                "display_name": "Sodic A-site low (Si view)",
                "group": "Sodic",
                "is_default_for_group": False,
                "applicable_when": (
                    "PRIMARY_GROUP == 'Sodic' and NA_K_A < 0.5 and LI < 0.5"
                ),

                "x_col": "SI",
                "y_col": "MG_FE_RATIO",
                "x_label": "Si (apfu)",
                "y_label": "Mg / (Mg + Fe²⁺)",
                "x_range": (7.0, 8.0),
                "y_range": (0.0, 1.0),
                "x_invert": True,

                "boundaries": [
                    {"type": "hline", "y": 0.5, "x_range": (7.0, 8.0)},
                ],

                "mineral_labels": [
                    {"text": "glaucophane /\nmagnesioriebeckite", "x": 7.5, "y": 0.75},
                    {"text": "ferroglaucophane /\nriebeckite",    "x": 7.5, "y": 0.25},
                ],
            },

            # ============================================
            # Mg-Fe-Mn-Li 群（2 張，預設圖依資料動態決定）
            # ============================================

            # ── Mg_Fe_Mn_Li_Mono ──
            # 單斜晶系（cummingtonite / grunerite）
            "Mg_Fe_Mn_Li_Mono": {
                "display_name": "Mg-Fe-Mn-Li (Monoclinic)",
                "group": "Mg-Fe-Mn-Li",
                "is_default_for_group": False,  # 動態決定（見藍圖 § 4.3 與 § 7.3）
                "applicable_when": (
                    "PRIMARY_GROUP == 'Mg-Fe-Mn-Li' and LI < 1.0 "
                    "and CRYSTAL_SYSTEM == 'mono'"
                ),

                "x_col": "SI",
                "y_col": "MG_FE_RATIO",
                "x_label": "Si (apfu)",
                "y_label": "Mg / (Mg + Fe²⁺)",
                "x_range": (7.0, 8.0),
                "y_range": (0.0, 1.0),
                "x_invert": True,

                "boundaries": [
                    {"type": "hline", "y": 0.5, "x_range": (7.0, 8.0)},
                ],

                "mineral_labels": [
                    {"text": "cummingtonite", "x": 7.5, "y": 0.75},
                    {"text": "grunerite",     "x": 7.5, "y": 0.25},
                ],
            },

            # ── Mg_Fe_Mn_Li_Ortho ──
            # 斜方晶系（anthophyllite / gedrite 系列）
            "Mg_Fe_Mn_Li_Ortho": {
                "display_name": "Mg-Fe-Mn-Li (Orthorhombic)",
                "group": "Mg-Fe-Mn-Li",
                "is_default_for_group": False,  # 動態決定
                "applicable_when": (
                    "PRIMARY_GROUP == 'Mg-Fe-Mn-Li' and LI < 1.0 "
                    "and CRYSTAL_SYSTEM == 'ortho'"
                ),

                "x_col": "SI",
                "y_col": "MG_FE_RATIO",
                "x_label": "Si (apfu)",
                "y_label": "Mg / (Mg + Fe²⁺)",
                "x_range": (6.0, 8.0),
                "y_range": (0.0, 1.0),
                "x_invert": True,

                "boundaries": [
                    {"type": "vline", "x": 7.0, "y_range": (0.0, 1.0)},
                    {"type": "hline", "y": 0.5, "x_range": (6.0, 8.0)},
                ],

                "mineral_labels": [
                    {"text": "anthophyllite",       "x": 7.5, "y": 0.75},
                    {"text": "gedrite",             "x": 6.5, "y": 0.75},
                    {"text": "ferro-anthophyllite", "x": 7.5, "y": 0.25},
                    {"text": "ferrogedrite",        "x": 6.5, "y": 0.25},
                ],
            },

        },  # end of diagrams
    },  # end of Leake_1997

    # ────────────────────────────────────────────────────────
    # Hawthorne 2012 — 完整實作
    # ────────────────────────────────────────────────────────
    "Hawthorne_2012": {
        "display_name": "Hawthorne 2012",
        "available": True,
        "oxygen_basis": 23,

        # ── 必需 apfu 欄位 ──
        # Hawthorne 需要 B-site 細分（BMG, BFE2, BMN）和 C-site 細分（CAL, CFE3, CTI）
        # 以及 A-site 的 ANA, K, ACA
        "required_apfu_columns": [
            "SI", "IVAL", "VIAL", "TI", "FE3", "FE2",
            "MG", "MN", "CA", "BNA", "ANA", "K",
        ],

        # ── 額外欄位（Hawthorne 特有，用於 B/C-site 細分）──
        # 如果 Excel 有這些欄位就讀，沒有的話 Data Loader 用近似公式估算
        "optional_with_default_zero": {"LI": 0},

        # ── Hawthorne B-site 分群所需的衍生欄位 ──
        # B_SUM_M2P = BMG + BFE2 + BMN（B-site 小二價陽離子總和）
        # B_SUM      = BLI + BNA + B_SUM_M2P + BCA（理論=2.0）
        # 比例欄位由 Data Loader 計算

        # ── 第一層分群（dominant-cation rule, 0.75/0.25 門檻）──
        # 順序重要：先判斷純端元群（≥0.75），再判過渡群
        "primary_grouping": {
            # 純端元群（單一價態 ≥ 0.75）
            "Mg-Fe-Mn":     "B_RATIO_CA_M2P >= 0.75 and B_SUM_M2P > BCA",
            "Calcium":      "B_RATIO_CA_M2P >= 0.75 and BCA >= B_SUM_M2P",
            "Sodium":       "B_RATIO_NA_LI >= 0.75 and BNA >= LI",
            "Lithium":      "B_RATIO_NA_LI >= 0.75 and LI > BNA",
            # 過渡群（0.25 < 比例 < 0.75）
            "Sodium-Calcium":                  "B_RATIO_CA_M2P > 0.25 and B_RATIO_CA_M2P < 0.75 and B_RATIO_NA_LI > 0.25 and B_RATIO_NA_LI < 0.75 and BCA >= B_SUM_M2P and BNA >= LI",
            "Sodium-(Mg-Fe-Mn)":               "B_RATIO_CA_M2P > 0.25 and B_RATIO_CA_M2P < 0.75 and B_RATIO_NA_LI > 0.25 and B_RATIO_NA_LI < 0.75 and B_SUM_M2P > BCA and BNA >= LI",
            "Lithium-(Mg-Fe-Mn)":              "B_RATIO_CA_M2P > 0.25 and B_RATIO_CA_M2P < 0.75 and B_RATIO_NA_LI > 0.25 and B_RATIO_NA_LI < 0.75 and B_SUM_M2P > BCA and LI > BNA",
            "Lithium-Calcium":                 "B_RATIO_CA_M2P > 0.25 and B_RATIO_CA_M2P < 0.75 and B_RATIO_NA_LI > 0.25 and B_RATIO_NA_LI < 0.75 and BCA >= B_SUM_M2P and LI > BNA",
        },

        # ── 圖（5 張：Ca, Na-Ca, Na, Ortho Mg-Fe-Mn, Mono ternary）──
        "diagrams": {

            # ============================================
            # Calcium（6 格）
            # ============================================
            "H12_Calcium": {
                "display_name": "Calcium amphiboles",
                "group": "Calcium",
                "is_default_for_group": True,
                "applicable_when": "PRIMARY_GROUP == 'Calcium'",

                "x_col": "C_PLUS",
                "y_col": "A_PLUS",
                "x_label": "C(Al + Fe³⁺ + 2Ti) apfu",
                "y_label": "A(Na + K + 2Ca) apfu",
                "x_range": (0.0, 2.0),
                "y_range": (0.0, 1.0),
                "x_invert": False,

                "boundaries": [
                    {"type": "vline", "x": 0.5, "y_range": (0.0, 1.0)},
                    {"type": "vline", "x": 1.5, "y_range": (0.0, 1.0)},
                    {"type": "hline", "y": 0.5, "x_range": (0.0, 2.0)},
                ],

                "mineral_labels": [
                    {"text": "tremolite",             "x": 0.25, "y": 0.25},
                    {"text": "magnesiohornblende",    "x": 1.0,  "y": 0.25},
                    {"text": "tschermakite",          "x": 1.75, "y": 0.25},
                    {"text": "edenite",               "x": 0.25, "y": 0.75},
                    {"text": "pargasite",             "x": 1.0,  "y": 0.75},
                    {"text": "sadanagaite",           "x": 1.75, "y": 0.75},
                ],
            },

            # ============================================
            # Sodium-Calcium（上半 3 格 + 下半 2 區斜線）
            # ============================================
            "H12_Sodium_Calcium": {
                "display_name": "Sodium-calcium amphiboles",
                "group": "Sodium-Calcium",
                "is_default_for_group": True,
                "applicable_when": "PRIMARY_GROUP == 'Sodium-Calcium'",

                "x_col": "C_PLUS",
                "y_col": "A_PLUS",
                "x_label": "C(Al + Fe³⁺ + 2Ti) apfu",
                "y_label": "A(Na + K + 2Ca) apfu",
                "x_range": (0.0, 2.0),
                "y_range": (0.0, 1.0),
                "x_invert": False,
                "hide_spines": True,  # 手動控制所有邊框

                "boundaries": [
                    # ── 分界線（實線）──
                    # 註解：依使用者指示將中央水平線延伸覆蓋 0.0 至 2.0
                    {"type": "hline", "y": 0.5, "x_range": (0.0, 2.0)},
                    {"type": "vline", "x": 1.5, "y_range": (0.0, 1.0)},
                    # 註解：依使用者指示將垂直線長度恢復原設定的 0.5 ~ 1.0
                    {"type": "vline", "x": 0.5, "y_range": (0.5, 1.0)},
                    # ── 外框（實線）──
                    # 頂
                    {"type": "hline", "y": 1.0, "x_range": (0.0, 2.0)},
                    # 右
                    {"type": "vline", "x": 2.0, "y_range": (0.0, 1.0)},
                    # 底右段
                    {"type": "hline", "y": 0.0, "x_range": (1.0, 2.0)},
                    # 左側梯形折線：(0,1)→(0,0.5)→(0.5,0)→(1,0)
                    {"type": "vline", "x": 0.0, "y_range": (0.5, 1.0)},
                    {"type": "line", "x1": 0.0, "y1": 0.5, "x2": 0.5, "y2": 0.0},
                    {"type": "hline", "y": 0.0, "x_range": (0.5, 1.0)},
                    # ── 外框（虛線）──
                    {"type": "hline", "y": 0.0, "x_range": (0.0, 0.5), "style": "dashed"},
                    {"type": "vline", "x": 0.0, "y_range": (0.0, 0.5), "style": "dashed"},
                ],

                "mineral_labels": [
                    {"text": "richterite",    "x": 0.25, "y": 0.75},
                    {"text": "katophorite",   "x": 1.0,  "y": 0.75},
                    {"text": "taramite",      "x": 1.75, "y": 0.75},
                    # 註解：依使用者指示修正 winchite 與 barroisite 的中心標籤座標
                    {"text": "winchite",      "x": 0.9,  "y": 0.25},
                    {"text": "barroisite",    "x": 1.75, "y": 0.25},
                ],
            },

            # ============================================
            # Sodium（外框折線 + 分界線）
            # ============================================
            "H12_Sodium": {
                "display_name": "Sodium amphiboles",
                "group": "Sodium",
                "is_default_for_group": True,
                "applicable_when": "PRIMARY_GROUP == 'Sodium'",

                "x_col": "C_PLUS",
                "y_col": "A_PLUS",
                "x_label": "C(Al + Fe³⁺ + 2Ti) apfu",
                "y_label": "A(Na + K + 2Ca) apfu",
                "x_range": (0.0, 2.0),
                "y_range": (0.0, 1.0),
                "x_invert": False,
                "hide_spines": True,

                "boundaries": [
                    # ── 分界線（實線）──
                    {"type": "hline", "y": 0.5, "x_range": (1.0, 2.0)},
                    {"type": "vline", "x": 1.5, "y_range": (0.5, 1.0)},
                    # ── 外框（實線折線）──
                    # (0.5,1)→(2,1) 頂
                    {"type": "hline", "y": 1.0, "x_range": (0.5, 2.0)},
                    # (2,1)→(2,0) 右
                    {"type": "vline", "x": 2.0, "y_range": (0.0, 1.0)},
                    # (2,0)→(1.5,0) 底右段
                    {"type": "hline", "y": 0.0, "x_range": (1.5, 2.0)},
                    # (1.5,0)→(0.5,1) 大斜線（同時是 eckermannite/glaucophane 分界）
                    {"type": "line", "x1": 1.5, "y1": 0.0, "x2": 0.5, "y2": 1.0},
                    # 註解：已移除原本存在於此處的 nyböite 右邊界多餘斜線 (1.0, 1.0 -> 2.0, 0.5)
                    # ── 外框（虛線）──
                    {"type": "hline", "y": 0.0, "x_range": (0.0, 1.5), "style": "dashed"},
                    {"type": "vline", "x": 0.0, "y_range": (0.0, 1.0), "style": "dashed"},
                    {"type": "hline", "y": 1.0, "x_range": (0.0, 0.5), "style": "dashed"},
                ],

                "mineral_labels": [
                    # 註解：依使用者指示將 glaucophane 向左微調 0.1，eckermannite 向右微調 0.1
                    {"text": "eckermannite", "x": 1.2,  "y": 0.75},
                    {"text": "nyböite",      "x": 1.75, "y": 0.75},
                    {"text": "glaucophane",  "x": 1.6,  "y": 0.25},
                ],
            },

            # ============================================
            # Mg-Fe-Mn Orthorhombic（4 格，C⁺ vs A⁺）
            # ============================================
            "H12_Mg_Fe_Mn_Ortho": {
                "display_name": "Mg-Fe-Mn (Orthorhombic)",
                "group": "Mg-Fe-Mn",
                "is_default_for_group": False,
                "applicable_when": (
                    "PRIMARY_GROUP == 'Mg-Fe-Mn' "
                    "and CRYSTAL_SYSTEM == 'ortho'"
                ),

                "x_col": "C_PLUS",
                "y_col": "A_PLUS",
                "x_label": "C(Al + Fe³⁺ + 2Ti) apfu",
                "y_label": "A(Na + K + 2Ca) apfu",
                "x_range": (0.0, 2.0),
                "y_range": (0.0, 1.0),
                "x_invert": False,

                "boundaries": [
                    {"type": "vline", "x": 1.0, "y_range": (0.0, 1.0)},
                    {"type": "hline", "y": 0.5, "x_range": (0.0, 2.0)},
                ],

                "mineral_labels": [
                    {"text": "anthophyllite",  "x": 0.5, "y": 0.25},
                    {"text": "gedrite",        "x": 1.5, "y": 0.25},
                    {"text": "ROOTNAME 1",     "x": 0.5, "y": 0.75},
                    {"text": "ROOTNAME 2",     "x": 1.5, "y": 0.75},
                ],
            },

            # ============================================
            # Mg-Fe-Mn Monoclinic（三角圖）
            # ============================================
            "H12_Mg_Fe_Mn_Mono": {
                "display_name": "Mg-Fe-Mn (Monoclinic, ternary)",
                "group": "Mg-Fe-Mn",
                "is_default_for_group": False,
                "applicable_when": (
                    "PRIMARY_GROUP == 'Mg-Fe-Mn' "
                    "and CRYSTAL_SYSTEM == 'mono'"
                ),

                "type": "ternary",

                # 三角圖三頂點：比例基於 (BMg+CMg+BFe2+CFe2+BMn+CMn) 總和
                # 頂點定義（bottom-left, bottom-right, top）
                "ternary_axes": {
                    "bottom_left":  {"col": "TERN_MG",  "label": "Mg"},
                    "bottom_right": {"col": "TERN_FE2", "label": "Fe²⁺"},
                    "top":          {"col": "TERN_MN",  "label": "Mn²⁺"},
                },

                # 分界線用三角座標的 Mn 比例和 Mg/(Mg+Fe²⁺) 比例定義
                # 水平線 1: Mn = 2/7 ≈ 0.286
                # 水平線 2: Mn = 4.5/7 ≈ 0.643
                # 垂直線:   Mg/(Mg+Fe²⁺) = 0.5（即 Mg = Fe²⁺ 的線）
                "ternary_boundaries": {
                    "mn_line_1": 2.0 / 7.0,    # cummingtonite/grunerite vs ROOTNAME 3
                    "mn_line_2": 4.5 / 7.0,    # ROOTNAME 3 vs mangano-ROOTNAME 3
                    "mg_fe_midline": 0.5,       # Mg vs Fe²⁺ 分界
                },

                "ternary_labels": [
                    {"text": "cummingtonite",       "region": "bottom_left"},
                    {"text": "grunerite",           "region": "bottom_right"},
                    {"text": "ROOTNAME 3",          "region": "middle_left"},
                    {"text": "ferro-ROOTNAME 3",    "region": "middle_right"},
                    {"text": "mangano-\nROOTNAME 3", "region": "top"},
                ],

                # 以下欄位不適用於 ternary，但保留空值確保 schema 一致
                "x_col": None,
                "y_col": None,
                "x_label": "",
                "y_label": "",
                "x_range": (0.0, 1.0),
                "y_range": (0.0, 1.0),
                "x_invert": False,
                "boundaries": [],
                "mineral_labels": [],
            },

        },  # end of diagrams
    },  # end of Hawthorne_2012

}  # end of SCHEMA_REGISTRY


# ============================================================
# TREND_REGISTRY — 跨學派 trend plot 圖框
# ============================================================
# Trend 圖框與 schema 無關，跨學派共用。
# 未來新增 trend plot（如 Cr_vs_Mg_FE_RATIO、Si_vs_NA_K_A）
# 只需在此加條目。

TREND_REGISTRY = {

    "BNa_vs_IVAl": {
        "display_name": "BNa vs IVAl",
        "x_col": "IVAL",
        "y_col": "BNA",
        "x_label": "IVAl (apfu)",
        "y_label": "BNa (apfu)",
        "x_range": (0.0, 2.0),
        "y_range": (0.0, 2.0),
        "x_invert": False,
        "boundaries": [
            # 水平線（BNa = 0.5, 1.5）
            {"type": "hline", "y": 0.5, "x_range": (0.0, 2.0)},
            {"type": "hline", "y": 1.5, "x_range": (0.0, 2.0)},
            # 垂直線（IVAl = 0.5, 1.5）
            {"type": "vline", "x": 0.5, "y_range": (0.0, 2.0)},
            {"type": "vline", "x": 1.5, "y_range": (0.0, 2.0)},
        ],
        "mineral_labels": [
            {"text": "glaucophane",                           "x": 0.25, "y": 1.75},
            {"text": "winchite",                              "x": 0.25, "y": 1.0},
            {"text": "barroisite /\nmagnesiokatophorite",     "x": 1.0,  "y": 1.0},
            {"text": "Mg-taramite",                           "x": 1.75, "y": 1.0},
            {"text": "actinolite",                            "x": 0.25, "y": 0.25},
            {"text": "Mg-hornblende /\nedenite",              "x": 1.0,  "y": 0.25},
            {"text": "pargasite",                             "x": 1.75, "y": 0.25},
        ],
    },

}  # end of TREND_REGISTRY

# === End of Module 1 ===
