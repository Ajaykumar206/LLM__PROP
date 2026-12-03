import math
from typing import Dict, List, Optional, Tuple
import numpy as np
from pymatgen.core import Composition, Element

# Precompute deterministic elemental property lookup table once for speed and consistency
_ELEMENT_PROPS_CACHE: Dict[str, Dict[str, float]] = {}

_CRYSTAL_SYSTEM_MAP: Dict[str, int] = {
    "triclinic": 0,
    "monoclinic": 1,
    "orthorhombic": 2,
    "tetragonal": 3,
    "trigonal": 4,
    "hexagonal": 5,
    "cubic": 6,
}

_ELECTRON_SHELL_CAPS = {"s": 2, "p": 6, "d": 10, "f": 14}


def _parse_valence_counts(el: Element) -> Tuple[float, float, float, float, float]:
    """Extracts valence s, p, d, f electron counts and unfilled valence count."""
    s_v = p_v = d_v = f_v = 0.0
    unfilled = 0.0
    try:
        # pymatgen electronic_structure e.g. '[Ar].3d6.4s2'
        parts = el.electronic_structure.split(".")
        max_n = 0
        parsed = []
        for part in parts:
            if part.startswith("["):
                continue
            for orb in ("s", "p", "d", "f"):
                if orb in part:
                    idx = part.index(orb)
                    n_val = int(part[:idx])
                    occ = int(part[idx + 1 :])
                    max_n = max(max_n, n_val)
                    parsed.append((n_val, orb, occ))
                    break
        for n_val, orb, occ in parsed:
            cap = _ELECTRON_SHELL_CAPS[orb]
            is_valence = (n_val == max_n) or (orb in ("d", "f") and occ < cap)
            if is_valence:
                if orb == "s":
                    s_v += occ
                elif orb == "p":
                    p_v += occ
                elif orb == "d":
                    d_v += occ
                elif orb == "f":
                    f_v += occ
                if occ < cap:
                    unfilled += cap - occ
    except Exception:
        pass
    return s_v, p_v, d_v, f_v, unfilled


def _get_element_props(symbol: str) -> Dict[str, float]:
    if symbol in _ELEMENT_PROPS_CACHE:
        return _ELEMENT_PROPS_CACHE[symbol]

    el = Element(symbol)
    s_v, p_v, d_v, f_v, unfilled = _parse_valence_counts(el)

    X = float(el.X) if el.X and not math.isnan(el.X) else 0.0
    radius = float(el.atomic_radius) if el.atomic_radius else (float(el.van_der_waals_radius or 1.5))
    mass = float(el.atomic_mass) if el.atomic_mass else 1.0
    ie = float(el.ionization_energy) if el.ionization_energy else 0.0
    ea = float(el.electron_affinity) if el.electron_affinity else 0.0
    mend = float(el.mendeleev_no) if el.mendeleev_no else 0.0

    props = {
        "Z": float(el.Z),
        "mass": mass,
        "X": X,
        "row": float(el.row),
        "group": float(el.group),
        "mendeleev": mend,
        "radius": radius,
        "ie": ie,
        "ea": ea,
        "s_val": s_v,
        "p_val": p_v,
        "d_val": d_v,
        "f_val": f_v,
        "total_val": s_v + p_v + d_v + f_v,
        "unfilled_val": unfilled,
        "is_metal": 1.0 if el.is_metal else 0.0,
        "is_tm": 1.0 if el.is_transition_metal else 0.0,
        "is_alkali_alkaline": 1.0 if (el.is_alkali or el.is_alkaline) else 0.0,
        "is_metalloid": 1.0 if el.is_metalloid else 0.0,
        "is_halogen": 1.0 if el.is_halogen else 0.0,
        "is_chalcogen": 1.0 if el.is_chalcogen else 0.0,
        "is_lanth_act": 1.0 if (el.is_lanthanoid or el.is_actinoid) else 0.0,
        "is_oxygen": 1.0 if el.symbol == "O" else 0.0,
        "is_nonmetal": 1.0 if (not el.is_metal and not el.is_metalloid) else 0.0,
    }
    _ELEMENT_PROPS_CACHE[symbol] = props
    return props


_AGG_KEYS = [
    "Z", "mass", "X", "row", "group", "mendeleev", "radius", "ie", "ea",
    "s_val", "p_val", "d_val", "f_val", "total_val", "unfilled_val",
]

_FRAC_KEYS = [
    "is_metal", "is_tm", "is_alkali_alkaline", "is_metalloid",
    "is_halogen", "is_chalcogen", "is_lanth_act", "is_oxygen", "is_nonmetal",
]


def get_composition_feature_names() -> List[str]:
    names: List[str] = []
    for k in _AGG_KEYS:
        names.extend([f"{k}_wmean", f"{k}_wstd", f"{k}_min", f"{k}_max", f"{k}_range"])
    names.extend([f"frac_{k}" for k in _FRAC_KEYS])
    names.extend([
        "num_elements",
        "stoich_entropy",
        "stoich_l2",
        "stoich_l3",
        "max_frac",
        "min_frac",
        "avg_atomic_volume_est",
    ])
    return names


def get_structure_feature_names() -> List[str]:
    return [
        "crystal_system_code",
        "space_group_number",
        "volume_per_atom",
        "packing_fraction_est",
        "lattice_a_A",
        "lattice_b_A",
        "lattice_c_A",
        "alpha_degree",
        "beta_degree",
        "gamma_degree",
        "lattice_anisotropy",
        "angle_deviation",
        "number_of_sites",
    ]


COMPOSITION_FEATURE_NAMES: List[str] = get_composition_feature_names()
STRUCTURE_FEATURE_NAMES: List[str] = get_structure_feature_names()
FULL_FEATURE_NAMES: List[str] = COMPOSITION_FEATURE_NAMES + STRUCTURE_FEATURE_NAMES


def featurize_composition(formula: str) -> Optional[np.ndarray]:
    """Computes deterministic, leakage-free composition descriptor vector for any valid formula."""
    try:
        comp = Composition(str(formula).strip())
        frac_comp = comp.fractional_composition
        el_amt = frac_comp.get_el_amt_dict()
        if not el_amt:
            return None
    except Exception:
        return None

    symbols = list(el_amt.keys())
    weights = np.array([float(el_amt[s]) for s in symbols], dtype=np.float64)
    weights = weights / (weights.sum() or 1.0)
    props_list = [_get_element_props(s) for s in symbols]

    feats: List[float] = []
    for k in _AGG_KEYS:
        vals = np.array([p[k] for p in props_list], dtype=np.float64)
        wmean = float(np.sum(weights * vals))
        wvar = float(np.sum(weights * (vals - wmean) ** 2))
        wstd = math.sqrt(max(0.0, wvar))
        vmin = float(np.min(vals))
        vmax = float(np.max(vals))
        feats.extend([wmean, wstd, vmin, vmax, vmax - vmin])

    for k in _FRAC_KEYS:
        vals = np.array([p[k] for p in props_list], dtype=np.float64)
        feats.append(float(np.sum(weights * vals)))

    n_el = float(len(symbols))
    entropy = float(-np.sum(weights * np.log(np.clip(weights, 1e-12, 1.0))))
    l2 = float(np.sqrt(np.sum(weights ** 2)))
    l3 = float(np.cbrt(np.sum(weights ** 3)))
    radii = np.array([p["radius"] for p in props_list], dtype=np.float64)
    avg_vol_est = float(np.sum(weights * (4.0 / 3.0) * math.pi * (radii ** 3)))

    feats.extend([n_el, entropy, l2, l3, float(np.max(weights)), float(np.min(weights)), avg_vol_est])
    return np.array(feats, dtype=np.float32)


def featurize_structure_row(
    comp_vec: np.ndarray,
    crystal_system: Optional[str] = None,
    space_group_number: Optional[float] = None,
    volume_A3: Optional[float] = None,
    number_of_sites: Optional[float] = None,
    lattice_a_A: Optional[float] = None,
    lattice_b_A: Optional[float] = None,
    lattice_c_A: Optional[float] = None,
    alpha_degree: Optional[float] = None,
    beta_degree: Optional[float] = None,
    gamma_degree: Optional[float] = None,
) -> np.ndarray:
    """Builds the structure feature vector (NaN for missing fields so SimpleImputer handles them cleanly)."""
    cs_str = str(crystal_system or "").strip().lower()
    cs_code = float(_CRYSTAL_SYSTEM_MAP.get(cs_str, -1))
    if cs_code < 0:
        cs_code = float("nan")

    spg = float(space_group_number) if space_group_number and not math.isnan(float(space_group_number)) else float("nan")
    nsites = float(number_of_sites) if number_of_sites and float(number_of_sites) > 0 else float("nan")
    vol = float(volume_A3) if volume_A3 and float(volume_A3) > 0 else float("nan")

    vol_per_atom = (vol / nsites) if (not math.isnan(vol) and not math.isnan(nsites)) else float("nan")
    avg_atom_vol = float(comp_vec[-1]) if comp_vec is not None else float("nan")
    packing_est = (avg_atom_vol / vol_per_atom) if (not math.isnan(vol_per_atom) and vol_per_atom > 0) else float("nan")

    a = float(lattice_a_A) if lattice_a_A and float(lattice_a_A) > 0 else float("nan")
    b = float(lattice_b_A) if lattice_b_A and float(lattice_b_A) > 0 else float("nan")
    c = float(lattice_c_A) if lattice_c_A and float(lattice_c_A) > 0 else float("nan")
    alpha = float(alpha_degree) if alpha_degree and not math.isnan(float(alpha_degree)) else float("nan")
    beta = float(beta_degree) if beta_degree and not math.isnan(float(beta_degree)) else float("nan")
    gamma = float(gamma_degree) if gamma_degree and not math.isnan(float(gamma_degree)) else float("nan")

    if not (math.isnan(a) or math.isnan(b) or math.isnan(c)):
        anisotropy = max(a, b, c) / max(1e-6, min(a, b, c))
    else:
        anisotropy = float("nan")

    if not (math.isnan(alpha) or math.isnan(beta) or math.isnan(gamma)):
        angle_dev = abs(alpha - 90.0) + abs(beta - 90.0) + abs(gamma - 90.0)
    else:
        angle_dev = float("nan")

    return np.array(
        [cs_code, spg, vol_per_atom, packing_est, a, b, c, alpha, beta, gamma, anisotropy, angle_dev, nsites],
        dtype=np.float32,
    )


def classify_material_family(formula: str) -> str:
    """Assigns material family for slice-based generalization reporting."""
    try:
        comp = Composition(str(formula).strip())
        elems = {el.symbol for el in comp.elements}
    except Exception:
        return "Other"

    if len(elems) == 1:
        return "Elemental"
    if "O" in elems:
        return "Oxides"
    if elems & {"F", "Cl", "Br", "I"}:
        return "Halides"
    if elems & {"S", "Se", "Te"}:
        return "Chalcogenides"
    if elems & {"N", "C", "B", "P"}:
        return "Pnictides/Carbides/Borides"
    return "Intermetallics/Other"


def get_reduced_formula(formula: str) -> str:
    try:
        return Composition(str(formula).strip()).reduced_formula
    except Exception:
        return str(formula).strip()

