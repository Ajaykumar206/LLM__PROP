from datetime import datetime, timezone
from typing import Any, Dict, Optional


def make_provenance_property(
    name: str,
    value: Optional[float],
    unit: str,
    source_database: str,
    method: str,  # "DFT" | "Experimental" | "ML-Predicted" | "Derived" | "Unavailable"
    material_id: Optional[str] = None,
    conditions: Optional[str] = None,
    uncertainty: Optional[str] = None,
    description: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Creates a strictly provenance-tracked scientific property dictionary.
    Never mixes DFT, Experimental, and ML-Predicted values without explicit labeling.
    """
    is_pred = method.startswith("ML")
    if value is None:
        formatted = "Not Available"
    else:
        formatted = f"{value:.4g} {unit}".strip() if isinstance(value, (int, float)) else str(value)

    return {
        "name": name,
        "value": round(float(value), 5) if isinstance(value, (int, float)) else None,
        "formatted_value": formatted,
        "unit": unit,
        "material_id": material_id,
        "source": source_database,
        "method": method,
        "is_predicted": is_pred,
        "conditions": conditions or ("0 K, 0 GPa (DFT ground state)" if method == "DFT" else "Ambient / Unspecified"),
        "uncertainty": uncertainty,
        "description": description,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }

