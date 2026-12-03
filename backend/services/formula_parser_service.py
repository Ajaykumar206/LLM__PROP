import re
from typing import Dict, Any, List, Optional, Tuple
from pymatgen.core import Composition, Element
from backend.utils.logging_config import logger
from ml.featurizer import classify_material_family

# Common mineral, ceramic, semiconductor, battery & industrial material names -> chemical formula
COMMON_NAME_TO_FORMULA: Dict[str, str] = {
    "silica": "SiO2", "quartz": "SiO2", "cristobalite": "SiO2", "tridymite": "SiO2",
    "alumina": "Al2O3", "corundum": "Al2O3", "sapphire": "Al2O3",
    "titania": "TiO2", "rutile": "TiO2", "anatase": "TiO2", "brookite": "TiO2",
    "silicon": "Si", "germanium": "Ge", "diamond": "C", "graphite": "C", "graphene": "C",
    "gallium arsenide": "GaAs", "gallium nitride": "GaN", "indium phosphide": "InP",
    "silicon carbide": "SiC", "boron nitride": "BN", "aluminum nitride": "AlN",
    "zinc oxide": "ZnO", "zinc sulfide": "ZnS", "wurtzite": "ZnS", "sphalerite": "ZnS", "zincblende": "ZnS",
    "cadmium telluride": "CdTe", "cadmium sulfide": "CdS", "copper oxide": "CuO", "cuprite": "Cu2O",
    "magnesia": "MgO", "periclase": "MgO", "lime": "CaO", "calcite": "CaCO3", "aragonite": "CaCO3",
    "dolomite": "CaMg(CO3)2", "hematite": "Fe2O3", "magnetite": "Fe3O4", "pyrite": "FeS2",
    "halite": "NaCl", "table salt": "NaCl", "salt": "NaCl", "fluorite": "CaF2", "sylvite": "KCl",
    "perovskite": "CaTiO3", "barium titanate": "BaTiO3", "strontium titanate": "SrTiO3",
    "lead titanate": "PbTiO3", "lithium niobate": "LiNbO3", "lithium cobalt oxide": "LiCoO2",
    "lithium iron phosphate": "LiFePO4", "lfp": "LiFePO4", "ncm": "LiNiMnCoO2",
    "zirconia": "ZrO2", "ceria": "CeO2", "yttria": "Y2O3", "spinel": "MgAl2O4",
    "forsterite": "Mg2SiO4", "water": "H2O", "ice": "H2O", "ammonia": "NH3",
    "titanium": "Ti", "iron": "Fe", "copper": "Cu", "aluminum": "Al", "aluminium": "Al",
    "gold": "Au", "silver": "Ag", "platinum": "Pt", "nickel": "Ni", "cobalt": "Co",
    "lithium": "Li", "tungsten": "W", "molybdenum disulfide": "MoS2", "molybdenite": "MoS2",
    "tungsten disulfide": "WS2", "ybco": "YBa2Cu3O7", "hydroxyapatite": "Ca5(PO4)3OH",
    "tin oxide": "SnO2", "indium tin oxide": "In2O3", "vanadium dioxide": "VO2",
    "chromium oxide": "Cr2O3", "manganese oxide": "MnO2", "nickel oxide": "NiO",
    "benzene": "C6H6", "naphthalene": "C10H8", "anthracene": "C14H10",
}


class FormulaParserService:
    """
    General-purpose chemical formula parser and material composition analyzer powered by Pymatgen.
    Works for any valid inorganic chemical formula or known material name.
    """

    def resolve_query_to_formula(self, raw_query: str) -> Tuple[str, Optional[str]]:
        """
        Resolves a user query (formula or common name) into a normalized formula and optional matched common name.
        Returns (normalized_formula_or_query, matched_name_or_None).
        """
        q = (raw_query or "").strip()
        if not q:
            return "", None

        low = q.lower()
        if low in COMMON_NAME_TO_FORMULA:
            return COMMON_NAME_TO_FORMULA[low], q

        # Check if query is directly a valid formula
        if self.is_valid_formula(q):
            return self._canonical_formula(q), None

        # Try auto-casing lowercase chemical strings e.g. "batio3" -> "BaTiO3", "sio2" -> "SiO2"
        autocased = self._try_autocase_formula(q)
        if autocased and self.is_valid_formula(autocased):
            return self._canonical_formula(autocased), None

        # Substring match against common names if user wrote e.g. "rutile titanium dioxide"
        for name, formula in COMMON_NAME_TO_FORMULA.items():
            if name in low and len(name) >= 4:
                return formula, name

        return q, None

    def _canonical_formula(self, formula: str) -> str:
        try:
            comp = Composition(formula)
            return comp.formula.replace(" ", "")
        except Exception:
            return formula

    def is_valid_formula(self, formula: str) -> bool:
        if not formula or not isinstance(formula, str):
            return False
        s = formula.strip()
        if not s or any(ch in s for ch in ("?", "!", "@", "#", "$", ";", "/", "\\")):
            return False
        # Must contain at least one uppercase or parseable element
        try:
            comp = Composition(s)
            if len(comp.elements) == 0:
                return False
            # Reject accidental English words parsed as elements like "CoIn" unless actually intended?
            # Pymatgen raises CompositionError on invalid symbols; valid symbols are genuine elements.
            return all(el.Z >= 1 and el.Z <= 118 for el in comp.elements)
        except Exception:
            return False

    def _try_autocase_formula(self, text: str) -> Optional[str]:
        if " " in text:
            return None
        from backend.utils.validators import VALID_ELEMENTS
        i = 0
        n = len(text)
        out = []
        while i < n:
            if i + 1 < n and text[i : i + 2].capitalize() in VALID_ELEMENTS and not text[i + 1].isdigit():
                # Prefer 2-letter element only if valid, wait: e.g. 'sio2' -> 'Si' + 'O' + '2'
                # Careful: 'co' could be C+O or Co; check if single-letter + rest works when ambiguous
                out.append(text[i : i + 2].capitalize())
                i += 2
            elif text[i].upper() in VALID_ELEMENTS:
                out.append(text[i].upper())
                i += 1
            elif text[i].isdigit() or text[i] in "().":
                out.append(text[i])
                i += 1
            else:
                return None
        return "".join(out)

    def analyze_formula(self, formula: str) -> Optional[Dict[str, Any]]:
        """
        Computes complete stoichiometric, elemental, mass, and oxidation-state analysis.
        """
        norm, matched_name = self.resolve_query_to_formula(formula)
        if not self.is_valid_formula(norm):
            return None

        try:
            comp = Composition(norm)
            reduced = comp.reduced_formula
            pretty = comp.reduced_composition.alphabetical_formula
            el_amt = comp.get_el_amt_dict()
            total_atoms = float(comp.num_atoms)
            molar_mass = float(comp.weight)

            elemental_breakdown: List[Dict[str, Any]] = []
            for el_sym, count in el_amt.items():
                el = Element(el_sym)
                wt_frac = float(comp.get_wt_fraction(el))
                at_frac = float(count / total_atoms) if total_atoms else 0.0
                elemental_breakdown.append({
                    "symbol": el_sym,
                    "name": el.long_name,
                    "atomic_number": int(el.Z),
                    "atomic_mass_amu": round(float(el.atomic_mass), 4),
                    "stoichiometric_count": round(float(count), 4),
                    "atomic_percent": round(at_frac * 100.0, 2),
                    "weight_percent": round(wt_frac * 100.0, 2),
                    "electronegativity": round(float(el.X), 3) if el.X else None,
                    "common_oxidation_states": list(el.common_oxidation_states),
                    "category": (
                        "Transition Metal" if el.is_transition_metal
                        else "Alkali/Alkaline" if (el.is_alkali or el.is_alkaline)
                        else "Metalloid" if el.is_metalloid
                        else "Halogen" if el.is_halogen
                        else "Chalcogen" if el.is_chalcogen
                        else "Metal" if el.is_metal
                        else "Nonmetal"
                    ),
                })

            # Oxidation state guesses (bounded for performance on large compositions)
            oxi_guesses: List[Dict[str, float]] = []
            if len(el_amt) <= 6 and total_atoms <= 40:
                try:
                    guesses = comp.oxi_state_guesses(max_sites=-1)[:4]
                    oxi_guesses = [{k: float(v) for k, v in g.items()} for g in guesses]
                except Exception:
                    oxi_guesses = []

            elements_sorted = sorted(el_amt.keys())
            return {
                "input_query": formula,
                "matched_common_name": matched_name,
                "formula": norm,
                "reduced_formula": reduced,
                "chemical_system": "-".join(elements_sorted),
                "elements": elements_sorted,
                "num_elements": len(elements_sorted),
                "total_atoms_per_formula_unit": round(total_atoms, 4),
                "molar_mass_g_mol": round(molar_mass, 4),
                "material_family": classify_material_family(reduced),
                "elemental_breakdown": elemental_breakdown,
                "oxidation_state_possibilities": oxi_guesses,
                "is_charge_balanced_guess_found": len(oxi_guesses) > 0,
            }
        except Exception as e:
            logger.warning(f"Formula analysis failed for '{formula}': {e}")
            return None


formula_parser_service = FormulaParserService()
