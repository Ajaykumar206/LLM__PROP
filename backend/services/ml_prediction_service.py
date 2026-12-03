import json
from pathlib import Path
from typing import Dict, Any, Optional
import joblib
import numpy as np
from backend.utils.config import settings
from backend.utils.logging_config import logger
from ml.featurizer import featurize_composition, featurize_structure_row, get_reduced_formula


class MLPredictionService:
    """
    Production inference service for CrystalGPT's leakage-resistant ML ensembles
    (XGBoost + HistGradientBoosting + RandomForest) with calibrated conformal uncertainty
    and Out-of-Distribution (OOD) detection.
    """

    def __init__(self):
        self.bundle: Optional[Dict[str, Any]] = None
        self.eval_report: Optional[Dict[str, Any]] = None
        self.bundle_path = settings.CRYSTALGPT_MODELS_DIR / "crystalgpt_bundle.joblib"
        self.report_path = settings.ML_EVAL_DIR / "generalization_report.json"

    def load(self) -> bool:
        if self.bundle is not None:
            return True
        if self.bundle_path.exists():
            try:
                self.bundle = joblib.load(self.bundle_path)
                logger.info(f"Loaded CrystalGPT ML bundle ({self.bundle.get('version')}).")
            except Exception as e:
                logger.warning(f"Failed to load CrystalGPT ML bundle: {e}")
                return False
        if self.report_path.exists():
            try:
                self.eval_report = json.loads(self.report_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return self.bundle is not None

    def is_loaded(self) -> bool:
        return self.load()

    def get_evaluation_report(self) -> Dict[str, Any]:
        self.load()
        return self.eval_report or {"status": "not_trained_yet"}

    def check_ood(self, comp_vec: np.ndarray) -> Dict[str, Any]:
        if not self.load() or "ood_detector" not in self.bundle:
            return {"is_ood": False, "distance": 0.0, "status": "Unknown"}
        det = self.bundle["ood_detector"]
        x_imp = det["imputer"].transform(comp_vec.reshape(1, -1))
        x_s = det["scaler"].transform(x_imp)
        z = det["pca"].transform(x_s)[0]
        dist = float(np.sqrt(np.mean(((z - det["centroid"]) / det["stds"]) ** 2)))
        p95 = det["p95_threshold"]
        p99 = det["p99_threshold"]
        is_ood = dist > p99
        near_ood = p95 < dist <= p99
        return {
            "is_ood": bool(is_ood),
            "near_ood": bool(near_ood),
            "distance": round(dist, 3),
            "p95_threshold": round(p95, 3),
            "p99_threshold": round(p99, 3),
            "status": (
                "Out-of-Distribution (high extrapolation uncertainty)" if is_ood
                else "Boundary of Training Distribution (moderate uncertainty)" if near_ood
                else "In-Distribution"
            ),
        }

    def predict(
        self,
        formula: str,
        crystal_system: Optional[str] = None,
        space_group_number: Optional[int] = None,
        volume_A3: Optional[float] = None,
        number_of_sites: Optional[int] = None,
        lattice_a_A: Optional[float] = None,
        lattice_b_A: Optional[float] = None,
        lattice_c_A: Optional[float] = None,
        alpha_degree: Optional[float] = None,
        beta_degree: Optional[float] = None,
        gamma_degree: Optional[float] = None,
    ) -> Dict[str, Any]:
        comp_vec = featurize_composition(formula)
        if comp_vec is None:
            return {"status": "error", "error": f"Could not featurize invalid formula '{formula}'."}

        if not self.load():
            return {"status": "unavailable", "error": "ML model bundle has not been trained yet."}

        has_struct = any(v is not None for v in (crystal_system, space_group_number, volume_A3, lattice_a_A))
        if has_struct:
            s_vec = featurize_structure_row(
                comp_vec, crystal_system, space_group_number, volume_A3, number_of_sites,
                lattice_a_A, lattice_b_A, lattice_c_A, alpha_degree, beta_degree, gamma_degree
            )
            X_in = np.hstack([comp_vec, s_vec]).reshape(1, -1)
            reg_map = self.bundle["structure_regressors"]
            clf_map = self.bundle["structure_classifiers"]
            tier = "Structure-Aware Ensemble (XGBoost + HistGB + RandomForest)"
        else:
            X_in = comp_vec.reshape(1, -1)
            reg_map = self.bundle["composition_regressors"]
            clf_map = self.bundle["composition_classifiers"]
            tier = "Composition-Only Ensemble (XGBoost + HistGB + RandomForest)"

        ood_info = self.check_ood(comp_vec)
        ood_scale = 1.5 if ood_info["is_ood"] else (1.2 if ood_info["near_ood"] else 1.0)

        meta = {
            "band_gap_eV": ("Band Gap", "eV"),
            "formation_energy_eV_atom": ("Formation Energy per Atom", "eV/atom"),
            "density_g_cm3": ("Density", "g/cm³"),
            "energy_above_hull_eV_atom": ("Energy Above Hull", "eV/atom"),
            "volume_per_atom": ("Volume per Atom", "Å³/atom"),
        }

        predictions: Dict[str, Any] = {}
        for key, (label, unit) in meta.items():
            art = reg_map.get(key)
            if not art:
                continue
            X_imp = art["imputer"].transform(X_in)
            w = art["weights"]
            p_xgb = float(art["xgb"].predict(X_imp)[0])
            p_hgb = float(art["hgb"].predict(X_imp)[0])
            p_rf = float(art["rf"].predict(X_imp)[0])
            val = w["xgb"] * p_xgb + w["hgb"] * p_hgb + w["rf"] * p_rf
            if art.get("clip_min") is not None:
                val = max(float(art["clip_min"]), val)
            ens_std = float(np.std([p_xgb, p_hgb, p_rf]))
            ci90 = float(art["conformal_q90"]) * ood_scale
            test_m = art.get("test_metrics", {})

            predictions[key] = {
                "property_name": label,
                "target_key": key,
                "predicted_value": round(val, 4),
                "formatted_value": f"{val:.3f} {unit}",
                "unit": unit,
                "model_name": tier,
                "model_version": self.bundle.get("version"),
                "is_trained": True,
                "method": "ML-Predicted (DFT-trained ensemble)",
                "uncertainty_90ci": f"± {ci90:.3f} {unit}",
                "interval_90": [round(max(art["clip_min"], val - ci90) if art.get("clip_min") is not None else val - ci90, 4), round(val + ci90, 4)],
                "ensemble_disagreement_std": round(ens_std, 4),
                "test_mae": test_m.get("mae"),
                "test_rmse": test_m.get("rmse"),
                "test_r2": test_m.get("r2"),
            }

        # Electronic & Stability classification probabilities
        classifications: Dict[str, Any] = {}
        for ckey in ("is_metal", "is_stable"):
            cart = clf_map.get(ckey)
            if not cart:
                continue
            X_imp = cart["imputer"].transform(X_in)
            w = cart["weights"]
            prob = (
                w["xgb"] * float(cart["xgb"].predict_proba(X_imp)[0, 1])
                + w["hgb"] * float(cart["hgb"].predict_proba(X_imp)[0, 1])
                + w["rf"] * float(cart["rf"].predict_proba(X_imp)[0, 1])
            )
            classifications[ckey] = {
                "probability": round(prob, 4),
                "predicted_label": bool(prob >= 0.5),
                "test_accuracy": cart.get("test_metrics", {}).get("accuracy"),
                "test_roc_auc": cart.get("test_metrics", {}).get("roc_auc"),
            }

        # Harmonize band gap with metal probability if band gap < 0.05 or high metal prob
        bg_val = predictions.get("band_gap_eV", {}).get("predicted_value")
        p_metal = classifications.get("is_metal", {}).get("probability", 0.0)
        if p_metal >= 0.65 and bg_val is not None and bg_val < 0.25:
            elec_class = "Metallic Conductor (ML-predicted)"
        elif bg_val is not None:
            if bg_val == 0:
                elec_class = "Metallic Conductor (ML-predicted)"
            elif bg_val <= 2.0:
                elec_class = "Narrow/Standard Semiconductor (ML-predicted)"
            elif bg_val <= 4.0:
                elec_class = "Wide-Band-Gap Semiconductor (ML-predicted)"
            else:
                elec_class = "Insulator / Ultra-Wide-Band-Gap (ML-predicted)"
        else:
            elec_class = "Unknown"

        return {
            "status": "success",
            "formula": formula,
            "reduced_formula": get_reduced_formula(formula),
            "model_tier": tier,
            "model_version": self.bundle.get("version"),
            "ood_assessment": ood_info,
            "predictions": predictions,
            "classifications": classifications,
            "electronic_classification": elec_class,
        }


ml_prediction_service = MLPredictionService()
