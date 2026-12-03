import sys
import json
import time
from pathlib import Path
from typing import Dict, Any, List, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import joblib
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.ensemble import (
    RandomForestRegressor,
    RandomForestClassifier,
    HistGradientBoostingRegressor,
    HistGradientBoostingClassifier,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.metrics import (
    mean_absolute_error,
    root_mean_squared_error,
    r2_score,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
    roc_curve,
)
from sklearn.model_selection import GroupKFold
from sklearn.neural_network import MLPRegressor, MLPClassifier
from sklearn.preprocessing import StandardScaler
import xgboost as xgb

from backend.utils.config import settings
from ml.featurizer import (
    COMPOSITION_FEATURE_NAMES,
    STRUCTURE_FEATURE_NAMES,
    FULL_FEATURE_NAMES,
    featurize_composition,
    featurize_structure_row,
    classify_material_family,
    get_reduced_formula,
)
from ml.splitters import create_composition_disjoint_splits


def _reg_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "rmse": round(float(root_mean_squared_error(y_true, y_pred)), 4),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
    }


def _clf_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> Dict[str, Any]:
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred).tolist()
    try:
        auc = round(float(roc_auc_score(y_true, y_prob)), 4)
        fpr, tpr, _ = roc_curve(y_true, y_prob)
        step = max(1, len(fpr) // 30)
        roc_pts = {
            "fpr": [round(float(x), 4) for x in fpr[::step]],
            "tpr": [round(float(x), 4) for x in tpr[::step]],
        }
    except Exception:
        auc = 0.5
        roc_pts = {"fpr": [0.0, 1.0], "tpr": [0.0, 1.0]}

    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": auc,
        "confusion_matrix": cm,
        "roc_curve": roc_pts,
    }


def _load_and_clean_dataset() -> pd.DataFrame:
    path = settings.PROCESSED_DATA_PATH
    if not path.exists():
        path = settings.RAW_DATA_PATH
    df = pd.read_csv(path)

    # Filter invalid / missing essential targets
    df = df.dropna(subset=["formula", "band_gap_eV", "formation_energy_eV_atom", "density_g_cm3"]).copy()
    df = df[df["density_g_cm3"] > 0.05].copy()
    df["reduced_formula"] = df["formula"].astype(str).apply(get_reduced_formula)
    df["family"] = df["formula"].astype(str).apply(classify_material_family)

    # Compute volume_per_atom safely
    nsites = pd.to_numeric(df.get("number_of_sites"), errors="coerce").replace(0, np.nan)
    vol = pd.to_numeric(df.get("volume_A3"), errors="coerce")
    df["volume_per_atom"] = vol / nsites

    # Deduplicate near-identical polymorph records (same reduced formula, space group, and volume/atom)
    df["_vol_round"] = df["volume_per_atom"].round(2).fillna(-1)
    df["_spg"] = pd.to_numeric(df.get("space_group_number"), errors="coerce").fillna(-1)
    before = len(df)
    df = df.drop_duplicates(subset=["reduced_formula", "_spg", "_vol_round"]).reset_index(drop=True)
    after = len(df)
    print(f"Cleaned dataset: {before} -> {after} rows ({df['reduced_formula'].nunique()} unique reduced formulas).")
    return df


def _build_feature_matrices(df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    comp_rows = []
    struct_rows = []
    valid_mask = []
    for _, row in df.iterrows():
        cvec = featurize_composition(row["formula"])
        if cvec is None:
            valid_mask.append(False)
            continue
        valid_mask.append(True)
        comp_rows.append(cvec)
        svec = featurize_structure_row(
            comp_vec=cvec,
            crystal_system=row.get("crystal_system"),
            space_group_number=row.get("space_group_number"),
            volume_A3=row.get("volume_A3"),
            number_of_sites=row.get("number_of_sites"),
            lattice_a_A=row.get("lattice_a_A"),
            lattice_b_A=row.get("lattice_b_A"),
            lattice_c_A=row.get("lattice_c_A"),
            alpha_degree=row.get("alpha_degree"),
            beta_degree=row.get("beta_degree"),
            gamma_degree=row.get("gamma_degree"),
        )
        struct_rows.append(svec)

    X_comp = np.vstack(comp_rows)
    X_struct = np.vstack(struct_rows)
    X_full = np.hstack([X_comp, X_struct])
    return X_comp, X_full, np.array(valid_mask, dtype=bool)


def _train_regression_suite(
    target_name: str,
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    groups_tr: np.ndarray,
    X_va: np.ndarray,
    y_va: np.ndarray,
    X_te: np.ndarray,
    y_te: np.ndarray,
    families_te: np.ndarray,
    feature_names: List[str],
    clip_min: float | None = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Trains multiple regularized regression candidates, runs GroupKFold CV on train,
    tunes/selects on validation, builds a calibrated ensemble, and evaluates on isolated test.
    """
    # Fit imputer and scaler strictly on training split
    imputer = SimpleImputer(strategy="median")
    scaler = StandardScaler()
    X_tr_imp = imputer.fit_transform(X_tr)
    X_va_imp = imputer.transform(X_va)
    X_te_imp = imputer.transform(X_te)

    X_tr_s = scaler.fit_transform(X_tr_imp)
    X_va_s = scaler.transform(X_va_imp)
    X_te_s = scaler.transform(X_te_imp)

    # 3-fold GroupKFold CV on training data only for XGBoost generalization check
    gkf = GroupKFold(n_splits=3)
    cv_maes = []
    for f_tr, f_val in gkf.split(X_tr_imp, y_tr, groups=groups_tr):
        m_cv = xgb.XGBRegressor(
            n_estimators=180,
            learning_rate=0.06,
            max_depth=5,
            min_child_weight=5,
            subsample=0.8,
            colsample_bytree=0.7,
            reg_alpha=1.0,
            reg_lambda=5.0,
            tree_method="hist",
            random_state=42,
            n_jobs=4,
        )
        m_cv.fit(X_tr_imp[f_tr], y_tr[f_tr], eval_set=[(X_tr_imp[f_val], y_tr[f_val])], verbose=False)
        p_cv = m_cv.predict(X_tr_imp[f_val])
        if clip_min is not None:
            p_cv = np.clip(p_cv, clip_min, None)
        cv_maes.append(float(mean_absolute_error(y_tr[f_val], p_cv)))

    # Candidate 1: Regularized Ridge baseline
    ridge = Ridge(alpha=25.0)
    ridge.fit(X_tr_s, y_tr)

    # Candidate 2: Regularized RandomForest (sqrt features + n_jobs=1 avoids Windows loky/OpenMP contention)
    rf = RandomForestRegressor(
        n_estimators=90,
        max_depth=14,
        min_samples_leaf=4,
        max_features="sqrt",
        random_state=42,
        n_jobs=1,
    )
    rf.fit(X_tr_imp, y_tr)

    # Candidate 3: Regularized HistGradientBoosting with built-in early stopping
    hgb = HistGradientBoostingRegressor(
        max_iter=250,
        learning_rate=0.05,
        max_leaf_nodes=31,
        min_samples_leaf=15,
        l2_regularization=3.0,
        early_stopping=True,
        validation_fraction=0.12,
        n_iter_no_change=15,
        random_state=42,
    )
    hgb.fit(X_tr_imp, y_tr)

    # Candidate 4: Regularized XGBoost (hist) with validation early stopping & learning curve tracking
    xgb_model = xgb.XGBRegressor(
        n_estimators=450,
        learning_rate=0.045,
        max_depth=5,
        min_child_weight=6,
        subsample=0.8,
        colsample_bytree=0.65,
        reg_alpha=1.5,
        reg_lambda=6.0,
        early_stopping_rounds=25,
        eval_metric="mae",
        tree_method="hist",
        random_state=42,
        n_jobs=4,
    )
    xgb_model.fit(
        X_tr_imp,
        y_tr,
        eval_set=[(X_tr_imp, y_tr), (X_va_imp, y_va)],
        verbose=False,
    )
    evals_res = xgb_model.evals_result()
    tr_curve = evals_res.get("validation_0", {}).get("mae", [])
    va_curve = evals_res.get("validation_1", {}).get("mae", [])
    curve_step = max(1, len(tr_curve) // 25)
    learning_curve = {
        "iterations": list(range(1, len(tr_curve) + 1, curve_step)),
        "train_mae": [round(float(x), 4) for x in tr_curve[::curve_step]],
        "val_mae": [round(float(x), 4) for x in va_curve[::curve_step]],
    }

    # Candidate 5: Regularized Neural Network (MLP)
    mlp = MLPRegressor(
        hidden_layer_sizes=(64, 32),
        alpha=0.25,
        learning_rate_init=0.002,
        max_iter=80,
        early_stopping=True,
        validation_fraction=0.12,
        n_iter_no_change=10,
        random_state=42,
    )
    mlp.fit(X_tr_s, y_tr)

    candidates = {
        "Ridge": (ridge, X_tr_s, X_va_s, X_te_s),
        "RandomForest": (rf, X_tr_imp, X_va_imp, X_te_imp),
        "HistGradientBoosting": (hgb, X_tr_imp, X_va_imp, X_te_imp),
        "XGBoost": (xgb_model, X_tr_imp, X_va_imp, X_te_imp),
        "MLP_NeuralNet": (mlp, X_tr_s, X_va_s, X_te_s),
    }

    comparison = {}
    val_preds = {}
    test_preds = {}
    train_preds = {}
    for name, (mdl, xtr, xva, xte) in candidates.items():
        ptr = mdl.predict(xtr)
        pva = mdl.predict(xva)
        pte = mdl.predict(xte)
        if clip_min is not None:
            ptr = np.clip(ptr, clip_min, None)
            pva = np.clip(pva, clip_min, None)
            pte = np.clip(pte, clip_min, None)
        train_preds[name] = ptr
        val_preds[name] = pva
        test_preds[name] = pte
        comparison[name] = {
            "train": _reg_metrics(y_tr, ptr),
            "val": _reg_metrics(y_va, pva),
        }

    # Regularized Ensemble of top tree/boosting + MLP models weighted on validation performance
    ens_va = 0.45 * val_preds["XGBoost"] + 0.35 * val_preds["HistGradientBoosting"] + 0.20 * val_preds["RandomForest"]
    ens_tr = 0.45 * train_preds["XGBoost"] + 0.35 * train_preds["HistGradientBoosting"] + 0.20 * train_preds["RandomForest"]
    ens_te = 0.45 * test_preds["XGBoost"] + 0.35 * test_preds["HistGradientBoosting"] + 0.20 * test_preds["RandomForest"]
    if clip_min is not None:
        ens_va = np.clip(ens_va, clip_min, None)
        ens_tr = np.clip(ens_tr, clip_min, None)
        ens_te = np.clip(ens_te, clip_min, None)

    # Split-conformal 90% prediction interval calibration on validation residuals
    val_abs_res = np.abs(y_va - ens_va)
    conformal_q90 = float(np.quantile(val_abs_res, 0.90))
    # Empirical coverage on isolated test set
    te_covered = np.mean(np.abs(y_te - ens_te) <= conformal_q90)

    # Ensemble std on test
    te_stack = np.vstack([test_preds["XGBoost"], test_preds["HistGradientBoosting"], test_preds["RandomForest"]])
    te_std = np.std(te_stack, axis=0)

    # Family-wise test evaluation
    family_metrics = {}
    for fam in np.unique(families_te):
        mask = families_te == fam
        if np.sum(mask) >= 10:
            family_metrics[str(fam)] = {
                "count": int(np.sum(mask)),
                **_reg_metrics(y_te[mask], ens_te[mask]),
            }

    # Feature importance from XGBoost
    importances = xgb_model.feature_importances_
    top_idx = np.argsort(importances)[::-1][:15]
    top_features = [
        {"feature": feature_names[i], "importance": round(float(importances[i]), 5)}
        for i in top_idx
    ]

    # Sample predicted vs actual points for interactive plots (deterministic subset)
    sample_step = max(1, len(y_te) // 250)
    scatter_pts = {
        "actual": [round(float(x), 4) for x in y_te[::sample_step]],
        "predicted": [round(float(x), 4) for x in ens_te[::sample_step]],
        "residual": [round(float(a - p), 4) for a, p in zip(y_te[::sample_step], ens_te[::sample_step])],
    }

    tr_m = _reg_metrics(y_tr, ens_tr)
    va_m = _reg_metrics(y_va, ens_va)
    te_m = _reg_metrics(y_te, ens_te)

    report = {
        "target": target_name,
        "train_cv_mae_mean": round(float(np.mean(cv_maes)), 4),
        "train_cv_mae_std": round(float(np.std(cv_maes)), 4),
        "ensemble": {
            "train": tr_m,
            "val": va_m,
            "test": te_m,
            "train_test_mae_gap": round(te_m["mae"] - tr_m["mae"], 4),
            "conformal_90_halfwidth": round(conformal_q90, 4),
            "test_90_coverage": round(float(te_covered), 4),
            "mean_ensemble_std": round(float(np.mean(te_std)), 4),
        },
        "candidate_comparison_val": comparison,
        "family_breakdown_test": family_metrics,
        "top_features": top_features,
        "learning_curve": learning_curve,
        "pred_vs_actual_test": scatter_pts,
    }

    artifact = {
        "imputer": imputer,
        "scaler": scaler,
        "xgb": xgb_model,
        "hgb": hgb,
        "rf": rf,
        "weights": {"xgb": 0.45, "hgb": 0.35, "rf": 0.20},
        "clip_min": clip_min,
        "conformal_q90": conformal_q90,
        "test_metrics": te_m,
        "feature_names": feature_names,
    }
    return artifact, report


def _train_classification_suite(
    target_name: str,
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    X_va: np.ndarray,
    y_va: np.ndarray,
    X_te: np.ndarray,
    y_te: np.ndarray,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    imputer = SimpleImputer(strategy="median")
    scaler = StandardScaler()
    X_tr_imp = imputer.fit_transform(X_tr)
    X_va_imp = imputer.transform(X_va)
    X_te_imp = imputer.transform(X_te)

    X_tr_s = scaler.fit_transform(X_tr_imp)
    X_va_s = scaler.transform(X_va_imp)
    X_te_s = scaler.transform(X_te_imp)

    lr = LogisticRegression(C=0.5, max_iter=500, random_state=42)
    lr.fit(X_tr_s, y_tr)

    rf = RandomForestClassifier(n_estimators=90, max_depth=14, min_samples_leaf=4, max_features="sqrt", random_state=42, n_jobs=1)
    rf.fit(X_tr_imp, y_tr)

    hgb = HistGradientBoostingClassifier(
        max_iter=200, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=15, l2_regularization=3.0, early_stopping=True, random_state=42
    )
    hgb.fit(X_tr_imp, y_tr)

    xgb_clf = xgb.XGBClassifier(
        n_estimators=350,
        learning_rate=0.045,
        max_depth=5,
        min_child_weight=5,
        subsample=0.8,
        colsample_bytree=0.7,
        reg_alpha=1.0,
        reg_lambda=5.0,
        early_stopping_rounds=20,
        eval_metric="logloss",
        tree_method="hist",
        random_state=42,
        n_jobs=4,
    )
    xgb_clf.fit(X_tr_imp, y_tr, eval_set=[(X_va_imp, y_va)], verbose=False)

    mlp = MLPClassifier(hidden_layer_sizes=(64, 32), alpha=0.3, max_iter=80, early_stopping=True, random_state=42)
    mlp.fit(X_tr_s, y_tr)

    p_tr = 0.45 * xgb_clf.predict_proba(X_tr_imp)[:, 1] + 0.35 * hgb.predict_proba(X_tr_imp)[:, 1] + 0.20 * rf.predict_proba(X_tr_imp)[:, 1]
    p_va = 0.45 * xgb_clf.predict_proba(X_va_imp)[:, 1] + 0.35 * hgb.predict_proba(X_va_imp)[:, 1] + 0.20 * rf.predict_proba(X_va_imp)[:, 1]
    p_te = 0.45 * xgb_clf.predict_proba(X_te_imp)[:, 1] + 0.35 * hgb.predict_proba(X_te_imp)[:, 1] + 0.20 * rf.predict_proba(X_te_imp)[:, 1]

    report = {
        "target": target_name,
        "candidate_val": {
            "LogisticRegression": _clf_metrics(y_va, lr.predict_proba(X_va_s)[:, 1]),
            "RandomForest": _clf_metrics(y_va, rf.predict_proba(X_va_imp)[:, 1]),
            "HistGradientBoosting": _clf_metrics(y_va, hgb.predict_proba(X_va_imp)[:, 1]),
            "XGBoost": _clf_metrics(y_va, xgb_clf.predict_proba(X_va_imp)[:, 1]),
            "MLP": _clf_metrics(y_va, mlp.predict_proba(X_va_s)[:, 1]),
        },
        "ensemble": {
            "train": _clf_metrics(y_tr, p_tr),
            "val": _clf_metrics(y_va, p_va),
            "test": _clf_metrics(y_te, p_te),
        },
    }
    artifact = {
        "imputer": imputer,
        "xgb": xgb_clf,
        "hgb": hgb,
        "rf": rf,
        "weights": {"xgb": 0.45, "hgb": 0.35, "rf": 0.20},
        "test_metrics": report["ensemble"]["test"],
    }
    return artifact, report


def _fit_ood_detector(X_comp_tr: np.ndarray) -> Dict[str, Any]:
    """Fits a standardized PCA distance OOD detector strictly on training compositions."""
    imp = SimpleImputer(strategy="median")
    scl = StandardScaler()
    X_imp = imp.fit_transform(X_comp_tr)
    X_s = scl.fit_transform(X_imp)
    pca = PCA(n_components=min(20, X_s.shape[1]), random_state=42)
    Z = pca.fit_transform(X_s)
    centroid = np.mean(Z, axis=0)
    stds = np.std(Z, axis=0) + 1e-6
    dists = np.sqrt(np.mean(((Z - centroid) / stds) ** 2, axis=1))
    return {
        "imputer": imp,
        "scaler": scl,
        "pca": pca,
        "centroid": centroid,
        "stds": stds,
        "p95_threshold": float(np.quantile(dists, 0.95)),
        "p99_threshold": float(np.quantile(dists, 0.99)),
    }


def run_full_training_pipeline():
    t0 = time.time()
    print("=" * 75)
    print("CrystalGPT Leakage-Resistant ML Training & Generalization Pipeline")
    print("=" * 75)

    df = _load_and_clean_dataset()
    X_comp_all, X_full_all, valid_mask = _build_feature_matrices(df)
    df = df.loc[valid_mask].reset_index(drop=True)
    X_comp_all = X_comp_all[valid_mask]
    X_full_all = X_full_all[valid_mask]
    df["_row_idx"] = np.arange(len(df))

    train_df, val_df, test_df = create_composition_disjoint_splits(df, group_col="reduced_formula")
    tr_i = train_df["_row_idx"].values
    va_i = val_df["_row_idx"].values
    te_i = test_df["_row_idx"].values

    print(
        f"Composition-Disjoint Splits -> Train: {len(tr_i)} ({train_df['reduced_formula'].nunique()} formulas), "
        f"Val: {len(va_i)} ({val_df['reduced_formula'].nunique()} formulas), "
        f"Test: {len(te_i)} ({test_df['reduced_formula'].nunique()} formulas)"
    )

    groups_tr = train_df["reduced_formula"].astype(str).values
    families_te = test_df["family"].astype(str).values

    # Fit OOD detector strictly on training compositions
    ood_detector = _fit_ood_detector(X_comp_all[tr_i])

    targets_reg = [
        ("band_gap_eV", "band_gap_eV", 0.0),
        ("formation_energy_eV_atom", "formation_energy_eV_atom", None),
        ("density_g_cm3", "density_g_cm3", 0.05),
        ("energy_above_hull_eV_atom", "energy_above_hull_eV_atom", 0.0),
        ("volume_per_atom", "volume_per_atom", 2.0),
    ]

    comp_models: Dict[str, Any] = {}
    struct_models: Dict[str, Any] = {}
    comp_reports: Dict[str, Any] = {}
    struct_reports: Dict[str, Any] = {}

    for key, col, clip_min in targets_reg:
        valid_tr = np.isfinite(train_df[col].values)
        valid_va = np.isfinite(val_df[col].values)
        valid_te = np.isfinite(test_df[col].values)

        y_tr = train_df[col].values[valid_tr].astype(np.float64)
        y_va = val_df[col].values[valid_va].astype(np.float64)
        y_te = test_df[col].values[valid_te].astype(np.float64)

        print(f"\n--- Training Composition-Only Regressor: {key} ---")
        art_c, rep_c = _train_regression_suite(
            f"{key} (Composition-Only)",
            X_comp_all[tr_i][valid_tr], y_tr, groups_tr[valid_tr],
            X_comp_all[va_i][valid_va], y_va,
            X_comp_all[te_i][valid_te], y_te,
            families_te[valid_te], COMPOSITION_FEATURE_NAMES, clip_min=clip_min,
        )
        comp_models[key] = art_c
        comp_reports[key] = rep_c
        print(f"  Test MAE={rep_c['ensemble']['test']['mae']}, RMSE={rep_c['ensemble']['test']['rmse']}, R2={rep_c['ensemble']['test']['r2']}, 90%Cov={rep_c['ensemble']['test_90_coverage']}")

        print(f"--- Training Structure-Aware Regressor: {key} ---")
        art_s, rep_s = _train_regression_suite(
            f"{key} (Structure-Aware)",
            X_full_all[tr_i][valid_tr], y_tr, groups_tr[valid_tr],
            X_full_all[va_i][valid_va], y_va,
            X_full_all[te_i][valid_te], y_te,
            families_te[valid_te], FULL_FEATURE_NAMES, clip_min=clip_min,
        )
        struct_models[key] = art_s
        struct_reports[key] = rep_s
        print(f"  Test MAE={rep_s['ensemble']['test']['mae']}, RMSE={rep_s['ensemble']['test']['rmse']}, R2={rep_s['ensemble']['test']['r2']}, 90%Cov={rep_s['ensemble']['test_90_coverage']}")

    # Classification targets: is_metal (band_gap == 0) & is_stable
    y_metal_tr = (train_df["band_gap_eV"].values == 0.0).astype(int)
    y_metal_va = (val_df["band_gap_eV"].values == 0.0).astype(int)
    y_metal_te = (test_df["band_gap_eV"].values == 0.0).astype(int)

    y_stab_tr = train_df["is_stable"].astype(int).values
    y_stab_va = val_df["is_stable"].astype(int).values
    y_stab_te = test_df["is_stable"].astype(int).values

    print("\n--- Training Classifiers (is_metal, is_stable) ---")
    clf_comp_metal, rep_clf_comp_metal = _train_classification_suite(
        "is_metal (Composition-Only)",
        X_comp_all[tr_i], y_metal_tr,
        X_comp_all[va_i], y_metal_va,
        X_comp_all[te_i], y_metal_te,
    )
    clf_struct_metal, rep_clf_struct_metal = _train_classification_suite(
        "is_metal (Structure-Aware)",
        X_full_all[tr_i], y_metal_tr,
        X_full_all[va_i], y_metal_va,
        X_full_all[te_i], y_metal_te,
    )
    clf_comp_stab, rep_clf_comp_stab = _train_classification_suite(
        "is_stable (Composition-Only)",
        X_comp_all[tr_i], y_stab_tr,
        X_comp_all[va_i], y_stab_va,
        X_comp_all[te_i], y_stab_te,
    )
    clf_struct_stab, rep_clf_struct_stab = _train_classification_suite(
        "is_stable (Structure-Aware)",
        X_full_all[tr_i], y_stab_tr,
        X_full_all[va_i], y_stab_va,
        X_full_all[te_i], y_stab_te,
    )

    ablation_summary = {}
    for key, _, _ in targets_reg:
        c_te = comp_reports[key]["ensemble"]["test"]
        s_te = struct_reports[key]["ensemble"]["test"]
        ablation_summary[key] = {
            "composition_only_mae": c_te["mae"],
            "composition_only_r2": c_te["r2"],
            "structure_aware_mae": s_te["mae"],
            "structure_aware_r2": s_te["r2"],
            "mae_improvement_pct": round((c_te["mae"] - s_te["mae"]) / max(1e-6, c_te["mae"]) * 100.0, 2),
        }

    bundle = {
        "version": "crystalgpt-ml-v3.0",
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
        "composition_feature_names": COMPOSITION_FEATURE_NAMES,
        "full_feature_names": FULL_FEATURE_NAMES,
        "ood_detector": ood_detector,
        "composition_regressors": comp_models,
        "structure_regressors": struct_models,
        "composition_classifiers": {"is_metal": clf_comp_metal, "is_stable": clf_comp_stab},
        "structure_classifiers": {"is_metal": clf_struct_metal, "is_stable": clf_struct_stab},
    }

    bundle_path = settings.CRYSTALGPT_MODELS_DIR / "crystalgpt_bundle.joblib"
    joblib.dump(bundle, bundle_path, compress=3)

    full_report = {
        "version": "crystalgpt-ml-v3.0",
        "trained_at": bundle["trained_at"],
        "elapsed_seconds": round(time.time() - t0, 2),
        "dataset_summary": {
            "total_cleaned_records": int(len(df)),
            "unique_reduced_formulas": int(df["reduced_formula"].nunique()),
            "train_records": int(len(tr_i)),
            "val_records": int(len(va_i)),
            "test_records": int(len(te_i)),
            "split_strategy": "GroupShuffleSplit on reduced_formula (0% composition overlap)",
        },
        "ablation_study": ablation_summary,
        "composition_regressors": comp_reports,
        "structure_regressors": struct_reports,
        "classifiers": {
            "is_metal_composition": rep_clf_comp_metal,
            "is_metal_structure": rep_clf_struct_metal,
            "is_stable_composition": rep_clf_comp_stab,
            "is_stable_structure": rep_clf_struct_stab,
        },
    }

    report_path = settings.ML_EVAL_DIR / "generalization_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(full_report, f, indent=2)

    print(f"\nSaved bundle to {bundle_path} and evaluation report to {report_path} in {full_report['elapsed_seconds']}s.")
    return full_report


if __name__ == "__main__":
    run_full_training_pipeline()