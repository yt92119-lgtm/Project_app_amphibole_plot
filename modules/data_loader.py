# ============================================================
# Module 2: Data Loader — 資料護照「蓋章流水線」第一站
# ------------------------------------------------------------
# 職責：
#   1. 讀取並驗證 Excel 檔案（橫式 / 縱式）
#   2. 依憲法（SCHEMA_REGISTRY）計算 apfu 衍生欄位
#   3. 蓋上適用性印章 APPLICABLE_<scheme>
#   4. 產生分組統計訊息
# 對外主要函數：load_and_validate()
# ============================================================

import pandas as pd
import numpy as np
import re

# ------------------------------------------------------------
# ── 設計筆記 ──
# 本模組負責：
#   讀檔（直式 xlsx）→ 區塊解析（metadata / wt% / apfu）
#   → 欄位名標準化 → CRYSTAL_SYSTEM 正規化 → Li 特例
#   → 衍生欄位計算 → PRIMARY_GROUP → APPLICABLE_* × 11
#   → IS_RARE_VARIANT → 總覽統計
#
# v3.3 修改筆記：
#   - load_and_validate 調整為回傳 4 個元素，新增回傳 block_map
#   - block_map 用於動態記錄各欄位來自 Excel 的哪個分區（wt%/apfu/derived）
# ============================================================


# ────────────────────────────────────────────────────────────
# 欄位名對照表（藍圖 § 5.4.2）
# ────────────────────────────────────────────────────────────
# key = 使用者輸入經預處理（去空白、小寫、移除 +²³、空格→底線）後的字串
# value = 內部標準名（全大寫）
# None value = 忽略該列（如 "total"）

METADATA_NAME_MAP = {
    "group":          "GROUP",
    "area":           "AREA",
    "rock_type":      "ROCK_TYPE",
    "rocktype":       "ROCK_TYPE",
    "sample":         "SAMPLE",
    "texture":        "TEXTURE",
    "no.":            "ANALYSIS_NO",
    "no":             "ANALYSIS_NO",
    "analysis_no":    "ANALYSIS_NO",
    "crystal_system": "CRYSTAL_SYSTEM",
}

WT_NAME_MAP = {
    "sio2":    "SIO2",
    "tio2":    "TIO2",
    "al2o3":   "AL2O3",
    "cr2o3":   "CR2O3",
    "feot":    "FEOT",
    "feot_wt": "FEOT",
    "mno":     "MNO",
    "mgo":     "MGO",
    "cao":     "CAO",
    "na2o":    "NA2O",
    "k2o":     "K2O",
    "total":   "WT_TOTAL",
}

APFU_NAME_MAP = {
    "si":    "SI",
    "ival":  "IVAL",
    "aliv":  "IVAL",
    "al_iv": "IVAL",
    "vial":  "VIAL",
    "alvi":  "VIAL",
    "al_vi": "VIAL",
    "ti":    "TI",
    "cr":    "CR",
    "fe3":   "FE3",
    "feiii": "FE3",
    "fe2":   "FE2",
    "feii":  "FE2",
    "mn":    "MN",
    "mn2":   "MN2",
    "mn2+":  "MN2",
    "mnii":  "MN2",
    "mn3":   "MN3",
    "mn3+":  "MN3",
    "mniii": "MN3",
    "mg":    "MG",
    "ca":    "CA",
    "bna":   "BNA",
    "b_na":  "BNA",
    "b-na":  "BNA",
    "ana":   "ANA",
    "a_na":  "ANA",
    "a-na":  "ANA",
    "k":     "K",
    "li":    "LI",
    "total": "APFU_TOTAL",
    "o=":    "O_BASIS",
    "o_basis": "O_BASIS",
}

# 顯示用還原表（內部名 → 軸標題/表頭用的化學表記）
DISPLAY_NAME_MAP = {
    "GROUP": "Group",
    "AREA": "Area",
    "ROCK_TYPE": "Rock type",
    "SAMPLE": "Sample",
    "TEXTURE": "Texture",
    "ANALYSIS_NO": "No.",
    "CRYSTAL_SYSTEM": "Crystal system",
    "O_BASIS": "O =",
    "SIO2": "SiO₂", "TIO2": "TiO₂", "AL2O3": "Al₂O₃",
    "CR2O3": "Cr₂O₃", "FEOT": "FeOt", "MNO": "MnO",
    "MGO": "MgO", "CAO": "CaO", "NA2O": "Na₂O", "K2O": "K₂O",
    "SI": "Si", "IVAL": "IVAl", "VIAL": "VIAl",
    "TI": "Ti", "CR": "Cr", "FE3": "Fe³⁺", "FE2": "Fe²⁺",
    "MN": "Mn", "MN2": "Mn²⁺", "MN3": "Mn³⁺",
    "MG": "Mg", "CA": "Ca",
    "BNA": "BNa", "ANA": "ANa", "K": "K", "LI": "Li",
    "WT_TOTAL": "wt% Total", "APFU_TOTAL": "apfu Total",
    "TOTAL_AL": "Total Al",
    # Hawthorne 衍生欄位
    "C_PLUS": "C⁺", "A_PLUS": "A⁺",
    "B_SUM_M2P": "BΣM²⁺", "B_RATIO_CA_M2P": "B(Ca+ΣM²⁺)/ΣB",
    "B_RATIO_NA_LI": "B(Na+Li)/ΣB",
    # Ternary 欄位
    "TERN_MG": "Mg (ternary)", "TERN_FE2": "Fe²⁺ (ternary)", "TERN_MN": "Mn²⁺ (ternary)",
    # Leake 衍生欄位
    "MG_FE_RATIO": "Mg/(Mg+Fe²⁺)", "FE3_VS_VI_AL": "Fe³⁺/(Fe³⁺+VIAl)",
    "CA_NA_B": "Ca+BNa", "NA_K_A": "ANa+K", "CA_A": "Ca(A)",
}


# ============================================================
# 公開 API
# ============================================================

def load_and_validate(uploaded_file, schema_key, schema_registry, mn_assume="MN2"):
    """
    主入口：讀補正後的直式 Excel 資料並建立 block_map 用於動態單位判定。
    """
    messages = []
    schema_info = schema_registry[schema_key]

    # ── Step 1: 讀檔為原始二維表 ──
    try:
        raw = pd.read_excel(uploaded_file, header=None)
    except Exception as e:
        messages.append({"level": "error", "text": f"讀檔失敗：{e}"})
        return None, None, messages, {}

    if raw.empty:
        messages.append({"level": "error", "text": "檔案內容為空"})
        return None, None, messages, {}

    # ── Step 2: 直式區塊解析 ──
    parse_result = _parse_vertical_excel(raw, schema_key)

    if parse_result["error"]:
        messages.append({"level": "error", "text": parse_result["error"]})
        return None, None, messages, {}

    other_schemes = parse_result["other_schemes"]

    # ── Step 3: 轉置為橫式 DataFrame ──
    df = _build_horizontal_df(
        parse_result["metadata"],
        parse_result["wt"],
        parse_result["apfu"],
        parse_result["n_data_cols"],
    )

    if df.empty:
        messages.append({"level": "error", "text": "解析後資料為空（無有效資料欄）"})
        return None, None, messages, {}

    # ── 建立區塊歸屬映射表 block_map ──
    block_map = {}
    for c in parse_result["metadata"].keys():
        block_map[c] = "metadata"
    for c in parse_result["wt"].keys():
        block_map[c] = "wt"
    for c in parse_result["apfu"].keys():
        block_map[c] = "apfu"

    # ── Step 4: CRYSTAL_SYSTEM 正規化 ──
    if "CRYSTAL_SYSTEM" in df.columns:
        df["CRYSTAL_SYSTEM"] = df["CRYSTAL_SYSTEM"].apply(_normalize_crystal_system)

    # ── Step 5: Li 特例處理 ──
    li_auto_filled = False
    if "LI" not in df.columns:
        df["LI"] = 0.0
        li_auto_filled = True

    # ── Step 6: 驗證必需 apfu 欄位 ──
    required_cols = schema_info["required_apfu_columns"]
    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        messages.append({
            "level": "error",
            "text": (
                f"缺少必填 apfu 欄位：{', '.join(missing_cols)}。\n"
                f"所需欄位（{schema_info['display_name']}）：{', '.join(required_cols)}\n"
                "請使用 Data Format Helper 確認資料格式。"
            ),
        })
        return None, None, messages, {}

    for c in required_cols + ["LI"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    # ── Step 7: 衍生欄位計算 ──
    df = _compute_derived_fields(df, schema_key=schema_key, mn_assume=mn_assume)

    # 將衍生計算出來的欄位加入 block_map，設定為 'derived'
    for c in df.columns:
        if c not in block_map:
            block_map[c] = "derived"

    # ── Step 8: PRIMARY_GROUP 分群 ──
    df = _assign_primary_group(df, schema_info)

    # ── Step 9: APPLICABLE_* 標籤計算 ──
    df = _compute_applicable_labels(df, schema_info)

    # ── Step 10: IS_RARE_VARIANT 判定 ──
    df = _compute_rare_variant(df)

    # ── Step 11: 總覽統計 ──
    stats = _build_stats(df, schema_key, other_schemes, li_auto_filled, schema_info)

    # 加入分群結果訊息
    _append_group_messages(messages, stats)

    return df, stats, messages, block_map


# ============================================================
# 內部函數：直式 Excel 解析
# ============================================================

def _preprocess_label(raw_name):
    s = str(raw_name).strip().lower()
    s = s.replace("+", "").replace("²", "2").replace("³", "3")
    s = s.replace(" ", "_")
    return s


def _standardize_column_name(raw_name, block):
    s = _preprocess_label(raw_name)
    if block == "metadata":
        return METADATA_NAME_MAP.get(s)
    elif block == "wt":
        return WT_NAME_MAP.get(s)
    elif block == "apfu":
        return APFU_NAME_MAP.get(s)
    return None


def _match_scheme_key(scheme_str, target_schema_key):
    import re
    def get_alpha(s):
        return re.sub(r"[^a-z]", "", s.strip().lower())
    def get_digits(s):
        return re.sub(r"[^0-9]", "", s.strip())

    alpha_a, digits_a = get_alpha(scheme_str), get_digits(scheme_str)
    alpha_b, digits_b = get_alpha(target_schema_key), get_digits(target_schema_key)

    if alpha_a != alpha_b:
        return False
    if digits_a == digits_b:
        return True
    if digits_a.endswith(digits_b) or digits_b.endswith(digits_a):
        return True
    return False


def _parse_vertical_excel(raw, target_schema_key):
    n_data_cols = raw.shape[1] - 1
    current_block = "metadata"
    current_scheme = None

    metadata_rows = {}
    wt_rows = {}
    apfu_blocks = {}
    scheme_key_map = {}
    other_schemes = []

    for i in range(raw.shape[0]):
        label_raw = str(raw.iloc[i, 0]).strip()
        values = raw.iloc[i, 1:].tolist()

        if label_raw.lower() == "wt%":
            current_block = "wt"
            continue

        if label_raw.lower().startswith("scheme:"):
            scheme_name = label_raw.split(":", 1)[1].strip()
            current_block = "apfu"
            current_scheme = scheme_name
            apfu_blocks[scheme_name] = {}
            scheme_key_map[scheme_name] = _match_scheme_key(scheme_name, target_schema_key)
            continue

        std_name = _standardize_column_name(label_raw, current_block)
        if std_name is None:
            continue

        if current_block == "metadata":
            metadata_rows[std_name] = values
        elif current_block == "wt":
            wt_rows[std_name] = values
        elif current_block == "apfu":
            apfu_blocks[current_scheme][std_name] = values

    target_apfu = None
    for scheme_name, is_target in scheme_key_map.items():
        if is_target:
            target_apfu = apfu_blocks[scheme_name]
        else:
            other_schemes.append(scheme_name)

    if target_apfu is None:
        available = list(apfu_blocks.keys()) if apfu_blocks else ["(無)"]
        return {
            "metadata": {}, "wt": {}, "apfu": {},
            "n_data_cols": 0, "other_schemes": [],
            "error": (
                f"Excel 不含 {target_schema_key} 對應的 Scheme 區塊。"
                f"找到的 Scheme: {', '.join(available)}"
            ),
        }

    return {
        "metadata": metadata_rows,
        "wt": wt_rows,
        "apfu": target_apfu,
        "n_data_cols": n_data_cols,
        "other_schemes": other_schemes,
        "error": None,
    }


def _build_horizontal_df(metadata, wt, apfu, n_data_cols):
    all_rows = {}
    all_rows.update(metadata)
    all_rows.update(wt)
    all_rows.update(apfu)
    if not all_rows:
        return pd.DataFrame()
    df = pd.DataFrame(all_rows)
    return df


# ============================================================
# 內部函數：正規化與特例處理
# ============================================================

def _normalize_crystal_system(value):
    if pd.isna(value):
        return np.nan
    s = str(value).strip().lower()
    if s.startswith("mono"):
        return "mono"
    elif s.startswith("ortho"):
        return "ortho"
    else:
        return np.nan


# ============================================================
# 內部函數：衍生欄位
# ============================================================

def _compute_derived_fields(df, schema_key=None, mn_assume="MN2"):
    has_mn = "MN" in df.columns
    has_mn2 = "MN2" in df.columns
    has_mn3 = "MN3" in df.columns

    if has_mn2 and has_mn3:
        pass
    elif has_mn2 and not has_mn3:
        df["MN3"] = 0.0
    elif has_mn3 and not has_mn2:
        df["MN2"] = 0.0
    elif has_mn:
        if mn_assume == "MN3":
            df["MN3"] = df["MN"]
            df["MN2"] = 0.0
        else:
            df["MN2"] = df["MN"]
            df["MN3"] = 0.0
    else:
        df["MN2"] = 0.0
        df["MN3"] = 0.0

    if "MN" not in df.columns:
        df["MN"] = df["MN2"] + df["MN3"]

    mg_fe_denom = df["MG"] + df["FE2"]
    df["MG_FE_RATIO"] = np.where(mg_fe_denom > 0, df["MG"] / mg_fe_denom, np.nan)

    fe3_vial_denom = df["FE3"] + df["VIAL"]
    df["FE3_VS_VI_AL"] = np.where(fe3_vial_denom > 0, df["FE3"] / fe3_vial_denom, np.nan)

    df["CA_NA_B"] = df["CA"] + df["BNA"]
    df["NA_K_A"] = df["ANA"] + df["K"]
    df["CA_A"] = (df["CA"] - 1.5).clip(lower=0)
    df["TOTAL_AL"] = df["IVAL"] + df["VIAL"]
    df["VIAL_GE_FE3"] = df["VIAL"] >= df["FE3"]

    if schema_key == "Hawthorne_2012":
        df["C_PLUS"] = df["VIAL"] + df["FE3"] + 2 * df["TI"]
        if "ACA" in df.columns:
            df["A_PLUS"] = df["ANA"] + df["K"] + 2 * df["ACA"]
        else:
            df["A_PLUS"] = df["ANA"] + df["K"] + 2 * df["CA_A"]

        bca = df["CA"].clip(upper=2.0)
        b_sum_m2p = (2.0 - df["BNA"] - bca - df["LI"]).clip(lower=0)
        df["B_SUM_M2P"] = b_sum_m2p
        df["BCA"] = bca

        b_sum = df["BNA"] + df["LI"] + b_sum_m2p + bca
        df["B_SUM"] = b_sum

        df["B_RATIO_CA_M2P"] = np.where(b_sum > 0, (bca + b_sum_m2p) / b_sum, np.nan)
        df["B_RATIO_NA_LI"] = np.where(b_sum > 0, (df["BNA"] + df["LI"]) / b_sum, np.nan)

        tern_total = df["MG"] + df["FE2"] + df["MN2"]
        df["TERN_MG"] = np.where(tern_total > 0, df["MG"] / tern_total, np.nan)
        df["TERN_FE2"] = np.where(tern_total > 0, df["FE2"] / tern_total, np.nan)
        df["TERN_MN"] = np.where(tern_total > 0, df["MN2"] / tern_total, np.nan)

    return df


def _assign_primary_group(df, schema_info):
    grouping_rules = schema_info["primary_grouping"]
    df["PRIMARY_GROUP"] = "Unassigned"

    for group_name, rule_str in grouping_rules.items():
        unassigned_mask = df["PRIMARY_GROUP"] == "Unassigned"
        if not unassigned_mask.any():
            break

        try:
            rule_mask = df.eval(rule_str)
            assign_mask = unassigned_mask & rule_mask
            df.loc[assign_mask, "PRIMARY_GROUP"] = group_name
        except Exception as e:
            raise ValueError(
                f"primary_grouping 規則 eval 失敗：群={group_name}, "
                f"規則='{rule_str}', 錯誤={e}"
            )
    return df


def _compute_applicable_labels(df, schema_info):
    diagrams = schema_info["diagrams"]
    for diag_id, diag in diagrams.items():
        col_name = f"APPLICABLE_{diag_id}"
        try:
            result = df.eval(diag["applicable_when"])
            df[col_name] = result.fillna(False).astype(bool)
        except Exception:
            df[col_name] = False
    return df


def _compute_rare_variant(df):
    applicable_cols = [c for c in df.columns if c.startswith("APPLICABLE_")]
    df["IS_RARE_VARIANT"] = (
        (df["PRIMARY_GROUP"] != "Unassigned") &
        (~df[applicable_cols].any(axis=1))
    )
    df.loc[df["IS_RARE_VARIANT"], applicable_cols] = False
    return df


def _build_stats(df, schema_key, other_schemes, li_auto_filled, schema_info):
    group_counts = df["PRIMARY_GROUP"].value_counts().to_dict()

    all_groups = list(schema_info["primary_grouping"].keys()) + ["Unassigned"]
    for g in all_groups:
        group_counts.setdefault(g, 0)

    rare_mask = df["IS_RARE_VARIANT"]
    rare_breakdown = {}
    for g in schema_info["primary_grouping"].keys():
        rare_breakdown[g] = int(((df["PRIMARY_GROUP"] == g) & rare_mask).sum())

    target_mg_group = "Mg-Fe-Mn" if schema_key == "Hawthorne_2012" else "Mg-Fe-Mn-Li"
    mfml_mask = df["PRIMARY_GROUP"] == target_mg_group
    
    if mfml_mask.any() and "CRYSTAL_SYSTEM" in df.columns:
        missing_cs = int(mfml_mask & df["CRYSTAL_SYSTEM"].isna()).sum()
    elif mfml_mask.any():
        missing_cs = int(mfml_mask.sum())
    else:
        missing_cs = 0

    return {
        "total": len(df),
        "scheme_used": schema_key,
        "scheme_ignored": other_schemes,
        "li_auto_filled": li_auto_filled,
        "group_counts": group_counts,
        "rare_variant_count": int(rare_mask.sum()),
        "rare_variant_breakdown": rare_breakdown,
        "missing_crystal_system_count": missing_cs,
    }


def _append_group_messages(messages, stats):
    lines = []
    for g in stats["group_counts"].keys():
        if g == "Unassigned":
            continue
        count = stats["group_counts"].get(g, 0)
        if count == 0:
            continue
        pct = count / stats["total"] * 100 if stats["total"] > 0 else 0
        line = f"  {g}: {count} ({pct:.0f}%)"
        
        rare_in_group = stats["rare_variant_breakdown"].get(g, 0)
        if rare_in_group > 0:
            line += f"  — rare variant: {rare_in_group}"
        lines.append(line)

    if lines:
        messages.append({
            "level": "info",
            "text": "Group distribution:\n" + "\n".join(lines),
        })

    n_unassigned = stats["group_counts"].get("Unassigned", 0)
    if n_unassigned > 0:
        messages.append({
            "level": "warning",
            "text": (
                f"⚠ {n_unassigned} 筆資料未歸入 any群（Unassigned）。"
                "可能原因：稀少角閃石變體、apfu 計算錯誤、或 EPMA 分析品質問題。"
            ),
        })

    n_rare = stats["rare_variant_count"]
    if n_rare > 0:
        messages.append({
            "level": "info",
            "text": (
                f"ℹ {n_rare} 筆 rare variant（有群歸屬但不符主流圖條件，不會出現在分類圖上）"
            ),
        })

    if stats["missing_crystal_system_count"] > 0:
        mg_group_display = "Mg-Fe-Mn" if stats["scheme_used"] == "Hawthorne_2012" else "Mg-Fe-Mn-Li"
        messages.append({
            "level": "warning",
            "text": (
                f"⚠ {stats['missing_crystal_system_count']} 筆 {mg_group_display} 群資料"
                "未指定 CRYSTAL_SYSTEM（mono/ortho），無法投圖"
            ),
        })


# === End of Module 2 ===
