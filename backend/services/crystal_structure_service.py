import io
import math
import re
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
from backend.utils.logging_config import logger
from backend.schemas.material_schema import (
    CrystalStructure3D,
    LatticeInfo,
    AtomSite,
    BondInfo,
    BondAngleInfo,
    NeighborInfo,
    SymmetryAnalysis,
)

# CPK Elemental Colors & Approximate Covalent Radii (in Angstroms)
ELEMENT_DATA: Dict[str, Tuple[str, float]] = {
    "H": ("#ffffff", 0.31), "He": ("#d9ffff", 0.28),
    "Li": ("#cc80ff", 1.28), "Be": ("#c2ff00", 0.96), "B": ("#ffb5b5", 0.84), "C": ("#333333", 0.76),
    "N": ("#3050f8", 0.71), "O": ("#ff0d0d", 0.66), "F": ("#90e050", 0.57), "Ne": ("#b3e3f5", 0.58),
    "Na": ("#ab5cf2", 1.66), "Mg": ("#8aff00", 1.41), "Al": ("#bfa6a6", 1.21), "Si": ("#f0c8a0", 1.11),
    "P": ("#ff8000", 1.07), "S": ("#ffff30", 1.05), "Cl": ("#1ff01f", 1.02), "Ar": ("#80d1e3", 1.06),
    "K": ("#8f40d4", 2.03), "Ca": ("#3dff00", 1.76), "Sc": ("#e6e6e6", 1.70), "Ti": ("#bfc2c7", 1.60),
    "V": ("#a6a6ab", 1.53), "Cr": ("#8a99c7", 1.39), "Mn": ("#9c7ac7", 1.39), "Fe": ("#e06633", 1.32),
    "Co": ("#f090a0", 1.26), "Ni": ("#50d050", 1.24), "Cu": ("#c88033", 1.32), "Zn": ("#7d80b0", 1.22),
    "Ga": ("#c28f8f", 1.22), "Ge": ("#668f8f", 1.20), "As": ("#bd80e3", 1.19), "Se": ("#ffa100", 1.20),
    "Br": ("#a62929", 1.20), "Kr": ("#5cb8d1", 1.16), "Rb": ("#702eb0", 2.20), "Sr": ("#00ff00", 1.95),
    "Y": ("#94ffff", 1.90), "Zr": ("#94e0e0", 1.75), "Nb": ("#73c2c9", 1.64), "Mo": ("#54b5b5", 1.54),
    "Tc": ("#3b9e9e", 1.47), "Ru": ("#248f8f", 1.46), "Rh": ("#0a7d8c", 1.42), "Pd": ("#006985", 1.39),
    "Ag": ("#c0c0c0", 1.45), "Cd": ("#ffd98f", 1.44), "In": ("#a67573", 1.42), "Sn": ("#668080", 1.39),
    "Sb": ("#9e63b5", 1.39), "Te": ("#d47a00", 1.38), "I": ("#940094", 1.39), "Xe": ("#429eb0", 1.40),
    "Cs": ("#57178f", 2.44), "Ba": ("#00c900", 2.15), "La": ("#70d4ff", 2.07), "Ce": ("#ffffc7", 2.04),
    "Pr": ("#d9ffc7", 2.03), "Nd": ("#c7ffc7", 2.01), "Pm": ("#a3ffc7", 1.99), "Sm": ("#8fffc7", 1.98),
    "Eu": ("#61ffc7", 1.98), "Gd": ("#45ffc7", 1.96), "Tb": ("#30ffc7", 1.94), "Dy": ("#1fffc7", 1.92),
    "Ho": ("#00ff9c", 1.92), "Er": ("#00e675", 1.89), "Tm": ("#00d452", 1.90), "Yb": ("#00bf38", 1.87),
    "Lu": ("#00ab24", 1.87), "Hf": ("#4dc2ff", 1.75), "Ta": ("#4da6ff", 1.70), "W": ("#2194d6", 1.62),
    "Re": ("#267dab", 1.51), "Os": ("#266696", 1.44), "Ir": ("#175487", 1.41), "Pt": ("#d0d0e0", 1.36),
    "Au": ("#ffd123", 1.36), "Hg": ("#b8b8d0", 1.32), "Tl": ("#a6544d", 1.45), "Pb": ("#575961", 1.46),
    "Bi": ("#9e4fb5", 1.48), "Th": ("#00baff", 1.79), "U": ("#008fff", 1.70),
}

_BRAVAIS_MAP = {
    "cubic": {"P": "cP", "I": "cI", "F": "cF"},
    "tetragonal": {"P": "tP", "I": "tI"},
    "orthorhombic": {"P": "oP", "C": "oS", "A": "oS", "B": "oS", "I": "oI", "F": "oF"},
    "hexagonal": {"P": "hP"},
    "trigonal": {"P": "hP", "R": "hR"},
    "monoclinic": {"P": "mP", "C": "mS", "A": "mS", "I": "mS"},
    "triclinic": {"P": "aP"},
}


def _coord_geom_name(cn: int) -> str:
    return {
        1: "Terminal",
        2: "Linear / Bent",
        3: "Trigonal Planar / Pyramidal",
        4: "Tetrahedral / Square Planar",
        5: "Trigonal Bipyramidal / Square Pyramidal",
        6: "Octahedral",
        7: "Pentagonal Bipyramidal",
        8: "Cubic / Square Antiprismatic",
        12: "Cuboctahedral / Icosahedral",
    }.get(cn, f"{cn}-coordinate")


class CrystalStructureService:
    """
    Crystallographic processing module powered by Pymatgen and ASE.
    Analyzes symmetry, Bravais lattice, coordination geometry, bond lengths, bond angles,
    and outputs validated 3D structures with optional supercell expansion.
    """

    @classmethod
    def get_element_style(cls, element: str) -> Tuple[str, float]:
        clean = re.sub(r"[^A-Za-z]", "", element).capitalize()
        if clean in ELEMENT_DATA:
            return ELEMENT_DATA[clean]
        return ("#64748b", 1.2)

    @classmethod
    def process_cif(
        cls,
        cif_content: str,
        material_id: str,
        formula: str,
        supercell: Tuple[int, int, int] = (1, 1, 1),
    ) -> CrystalStructure3D:
        from pymatgen.core import Structure
        struct = Structure.from_str(cif_content, fmt="cif")
        return cls._from_pymatgen_structure(struct, material_id, formula, supercell=supercell, cif_content=cif_content)

    @classmethod
    def _validate_with_ase(cls, cif_content: Optional[str], struct) -> bool:
        try:
            import ase.io
            if cif_content:
                atoms = ase.io.read(io.StringIO(cif_content), format="cif")
                return len(atoms) > 0 and float(atoms.get_volume()) > 0
            from pymatgen.io.ase import AseAtomsAdaptor
            atoms = AseAtomsAdaptor.get_atoms(struct)
            return len(atoms) > 0 and float(atoms.get_volume()) > 0
        except Exception:
            return False

    @classmethod
    def _from_pymatgen_structure(
        cls,
        struct,
        material_id: str,
        formula: str,
        supercell: Tuple[int, int, int] = (1, 1, 1),
        cif_content: Optional[str] = None,
    ) -> CrystalStructure3D:
        # Analyze symmetry on the unit cell before supercell expansion
        symmetry_info = cls._analyze_symmetry(struct, cif_content)

        # Clamp supercell to safe bounds (max 3x3x3)
        sx, sy, sz = (max(1, min(3, int(v))) for v in supercell)
        render_struct = struct.copy()
        if (sx, sy, sz) != (1, 1, 1) and len(struct) * sx * sy * sz <= 400:
            render_struct.make_supercell([sx, sy, sz])
        else:
            sx, sy, sz = 1, 1, 1

        lattice = render_struct.lattice
        matrix = lattice.matrix.tolist()
        lattice_info = LatticeInfo(
            a=round(float(lattice.a), 4),
            b=round(float(lattice.b), 4),
            c=round(float(lattice.c), 4),
            alpha=round(float(lattice.alpha), 2),
            beta=round(float(lattice.beta), 2),
            gamma=round(float(lattice.gamma), 2),
            volume=round(float(lattice.volume), 3),
            matrix=matrix,
        )

        cart_coords = np.array([site.coords for site in render_struct])
        center = cart_coords.mean(axis=0) if len(cart_coords) > 0 else np.zeros(3)

        # Wyckoff labels on base structure if available
        wyckoff_map: Dict[int, str] = {}
        try:
            from pymatgen.symmetry.analyzer import SpacegroupAnalyzer
            sga = SpacegroupAnalyzer(struct, symprec=0.1)
            sym_ds = sga.get_symmetry_dataset()
            wyckoffs = getattr(sym_ds, "wyckoffs", None) or (sym_ds.get("wyckoffs") if isinstance(sym_ds, dict) else None)
            if wyckoffs:
                for idx, w in enumerate(wyckoffs):
                    wyckoff_map[idx] = str(w)
        except Exception:
            pass

        sites: List[AtomSite] = []
        elements_set = set()
        for i, site in enumerate(render_struct):
            elem = str(site.specie.symbol)
            elements_set.add(elem)
            color, radius = cls.get_element_style(elem)
            centered_coords = (site.coords - center).tolist()
            frac_coords = site.frac_coords.tolist()
            sites.append(AtomSite(
                element=elem,
                coords=[round(c, 4) for c in centered_coords],
                color=color,
                radius=round(radius * 0.45, 3),
                index=i,
                label=f"{elem}{i + 1}",
                fractional_coords=[round(f, 4) for f in frac_coords],
                wyckoff_symbol=wyckoff_map.get(i % max(1, len(struct))),
            ))

        bonds = cls._calculate_bonds(sites)

        # Coordination & bond angles via Pymatgen neighbor search (periodic) on base unit cell
        bond_angles: List[BondAngleInfo] = []
        cns: List[int] = []
        try:
            n_sites = len(render_struct)
            if n_sites <= 160:
                for i, site in enumerate(render_struct):
                    r1 = ELEMENT_DATA.get(site.specie.symbol, ("#64748b", 1.2))[1]
                    cutoff = max(2.2, r1 * 2.5 + 0.8)
                    nbrs = render_struct.get_neighbors(site, cutoff)
                    # Filter physically plausible first-shell neighbors using covalent radii
                    valid_nbrs = []
                    for n_site in nbrs:
                        el2 = str(n_site.specie.symbol)
                        r2 = ELEMENT_DATA.get(el2, ("#64748b", 1.2))[1]
                        dist = float(n_site.nn_distance)
                        if 0.5 < dist <= (r1 + r2) * 1.28:
                            valid_nbrs.append((n_site, dist))
                    valid_nbrs.sort(key=lambda x: x[1])
                    cn = len(valid_nbrs)
                    cns.append(cn)
                    sites[i].coordination_number = cn
                    sites[i].coordination_geometry = _coord_geom_name(cn) if cn > 0 else "Isolated"
                    sites[i].neighbors = [
                        NeighborInfo(
                            site_idx=int(ns.index),
                            element=str(ns.specie.symbol),
                            distance_angstrom=round(d, 3),
                        )
                        for ns, d in valid_nbrs[:12]
                    ]
                    # Compute representative bond angles for first few atoms
                    if len(bond_angles) < 24 and 2 <= len(valid_nbrs) <= 8:
                        v0 = site.coords
                        for a_idx in range(min(3, len(valid_nbrs))):
                            for b_idx in range(a_idx + 1, min(4, len(valid_nbrs))):
                                n1, _ = valid_nbrs[a_idx]
                                n2, _ = valid_nbrs[b_idx]
                                u = n1.coords - v0
                                v = n2.coords - v0
                                denom = float(np.linalg.norm(u) * np.linalg.norm(v))
                                if denom > 1e-6:
                                    cos_ang = max(-1.0, min(1.0, float(np.dot(u, v) / denom)))
                                    ang = math.degrees(math.acos(cos_ang))
                                    bond_angles.append(BondAngleInfo(
                                        center_idx=i,
                                        center_element=sites[i].element,
                                        neighbor1_idx=int(n1.index),
                                        neighbor1_element=str(n1.specie.symbol),
                                        neighbor2_idx=int(n2.index),
                                        neighbor2_element=str(n2.specie.symbol),
                                        angle_degree=round(ang, 2),
                                    ))
        except Exception as e:
            logger.debug(f"Coordination/angle computation warning for {material_id}: {e}")

        mean_cn = round(float(np.mean(cns)), 2) if cns else None
        bonding_char = cls._infer_bonding_character(sorted(elements_set))
        unit_cell_box = cls._compute_unit_cell_edges(np.array(matrix), center)

        return CrystalStructure3D(
            material_id=material_id,
            formula=formula,
            lattice=lattice_info,
            sites=sites,
            bonds=bonds,
            elements=sorted(list(elements_set)),
            unit_cell_box=unit_cell_box,
            supercell=[sx, sy, sz],
            symmetry=symmetry_info,
            bond_angles=bond_angles,
            mean_coordination_number=mean_cn,
            bonding_character=bonding_char,
        )

    @classmethod
    def _analyze_symmetry(cls, struct, cif_content: Optional[str]) -> SymmetryAnalysis:
        ase_ok = cls._validate_with_ase(cif_content, struct)
        try:
            from pymatgen.symmetry.analyzer import SpacegroupAnalyzer
            sga = SpacegroupAnalyzer(struct, symprec=0.1)
            cs = str(sga.get_crystal_system()).capitalize()
            spg_sym = str(sga.get_space_group_symbol())
            spg_num = int(sga.get_space_group_number())
            pg = str(sga.get_point_group_symbol())
            hall = str(sga.get_hall())
            ops = len(sga.get_symmetry_operations())
            is_centro = bool(sga.is_laue())
            centering = spg_sym[0] if spg_sym else "P"
            bravais = _BRAVAIS_MAP.get(cs.lower(), {}).get(centering, f"{cs[:1].lower()}{centering}")
            return SymmetryAnalysis(
                crystal_system=cs,
                space_group_symbol=spg_sym,
                space_group_number=spg_num,
                point_group=pg,
                bravais_lattice=bravais,
                hall_symbol=hall,
                num_symmetry_ops=ops,
                is_centrosymmetric=is_centro,
                ase_validated=ase_ok,
            )
        except Exception as e:
            logger.debug(f"SpacegroupAnalyzer fallback: {e}")
            return SymmetryAnalysis(
                crystal_system="Unknown",
                space_group_symbol="P1",
                space_group_number=1,
                ase_validated=ase_ok,
            )

    @classmethod
    def _infer_bonding_character(cls, elements: List[str]) -> str:
        try:
            from pymatgen.core import Element
            xs = [float(Element(e).X) for e in elements if Element(e).X]
            metals = [Element(e).is_metal for e in elements]
            if len(elements) == 1:
                return "Metallic bonding" if metals[0] else "Covalent network / Molecular"
            if len(xs) >= 2:
                diff = max(xs) - min(xs)
                if diff >= 1.7:
                    return f"Predominantly Ionic (Δχ = {diff:.2f})"
                if all(metals):
                    return f"Metallic / Intermetallic (Δχ = {diff:.2f})"
                if diff >= 0.6:
                    return f"Mixed Ionic–Covalent (Δχ = {diff:.2f})"
                return f"Predominantly Covalent (Δχ = {diff:.2f})"
        except Exception:
            pass
        return "Mixed Inorganic Bonding"

    @classmethod
    def _calculate_bonds(cls, sites: List[AtomSite], struct=None) -> List[BondInfo]:
        bonds: List[BondInfo] = []
        n = len(sites)
        if n == 0 or n > 400:
            return bonds
        coords = np.array([s.coords for s in sites])
        for i in range(n):
            r1 = ELEMENT_DATA.get(sites[i].element, ("#64748b", 1.2))[1]
            for j in range(i + 1, n):
                r2 = ELEMENT_DATA.get(sites[j].element, ("#64748b", 1.2))[1]
                dist = float(np.linalg.norm(coords[i] - coords[j]))
                if 0.5 < dist <= (r1 + r2) * 1.25:
                    bonds.append(BondInfo(
                        site1_idx=i,
                        site2_idx=j,
                        length_angstrom=round(dist, 3),
                        color="#cbd5e1",
                    ))
        return bonds

    @classmethod
    def _compute_unit_cell_edges(cls, matrix: np.ndarray, center: np.ndarray) -> List[List[List[float]]]:
        va, vb, vc = matrix[0], matrix[1], matrix[2]
        p000 = -center
        p100 = p000 + va
        p010 = p000 + vb
        p001 = p000 + vc
        p110 = p000 + va + vb
        p101 = p000 + va + vc
        p011 = p000 + vb + vc
        p111 = p000 + va + vb + vc
        edges = [
            [p000.tolist(), p100.tolist()], [p100.tolist(), p110.tolist()],
            [p110.tolist(), p010.tolist()], [p010.tolist(), p000.tolist()],
            [p001.tolist(), p101.tolist()], [p101.tolist(), p111.tolist()],
            [p111.tolist(), p011.tolist()], [p011.tolist(), p001.tolist()],
            [p000.tolist(), p001.tolist()], [p100.tolist(), p101.tolist()],
            [p110.tolist(), p111.tolist()], [p010.tolist(), p011.tolist()],
        ]
        return [[[round(coord, 4) for coord in pt] for pt in edge] for edge in edges]


crystal_structure_service = CrystalStructureService()
