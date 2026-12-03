from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class LatticeInfo(BaseModel):
    a: float
    b: float
    c: float
    alpha: float
    beta: float
    gamma: float
    volume: float
    matrix: Optional[List[List[float]]] = None


class NeighborInfo(BaseModel):
    site_idx: int
    element: str
    distance_angstrom: float


class AtomSite(BaseModel):
    element: str
    coords: List[float] = Field(..., description="Cartesian [x, y, z] in Angstroms")
    color: str
    radius: float
    index: int
    label: Optional[str] = None
    fractional_coords: Optional[List[float]] = None
    coordination_number: Optional[int] = None
    coordination_geometry: Optional[str] = None
    wyckoff_symbol: Optional[str] = None
    neighbors: List[NeighborInfo] = Field(default_factory=list)


class BondInfo(BaseModel):
    site1_idx: int
    site2_idx: int
    length_angstrom: float
    color: Optional[str] = None


class BondAngleInfo(BaseModel):
    center_idx: int
    center_element: str
    neighbor1_idx: int
    neighbor1_element: str
    neighbor2_idx: int
    neighbor2_element: str
    angle_degree: float


class SymmetryAnalysis(BaseModel):
    crystal_system: str
    space_group_symbol: str
    space_group_number: int
    point_group: Optional[str] = None
    bravais_lattice: Optional[str] = None
    hall_symbol: Optional[str] = None
    num_symmetry_ops: Optional[int] = None
    is_centrosymmetric: Optional[bool] = None
    ase_validated: bool = False


class CrystalStructure3D(BaseModel):
    material_id: str
    formula: str
    lattice: LatticeInfo
    sites: List[AtomSite]
    bonds: List[BondInfo]
    elements: List[str]
    unit_cell_box: List[List[List[float]]]
    supercell: List[int] = Field(default_factory=lambda: [1, 1, 1])
    symmetry: Optional[SymmetryAnalysis] = None
    bond_angles: List[BondAngleInfo] = Field(default_factory=list)
    mean_coordination_number: Optional[float] = None
    bonding_character: Optional[str] = None


class PropertyValue(BaseModel):
    name: str
    value: Optional[float] = None
    formatted_value: str
    unit: str
    source: str
    method: str = "DFT"
    is_predicted: bool = False
    conditions: Optional[str] = None
    uncertainty: Optional[str] = None
    description: Optional[str] = None
    material_id: Optional[str] = None
    retrieved_at: Optional[str] = None


class PolymorphOption(BaseModel):
    material_id: str
    formula: str
    crystal_system: str
    space_group: str
    space_group_number: int
    energy_above_hull_eV_atom: Optional[float] = None
    is_stable: Optional[bool] = None
    band_gap_eV: Optional[float] = None
    density_g_cm3: Optional[float] = None
    volume_A3: Optional[float] = None
    source: str = "Local Dataset"


class MaterialDetail(BaseModel):
    material_id: str
    formula: str
    reduced_formula: Optional[str] = None
    composition: str
    elements: List[str]
    chemical_system: str
    crystal_system: str
    space_group: str
    space_group_number: int
    properties: Dict[str, PropertyValue]
    lattice: Optional[LatticeInfo] = None
    structure_3d: Optional[CrystalStructure3D] = None
    polymorphs_count: int = 1
    other_polymorphs: List[PolymorphOption] = []
    source: str = "Materials Project / Local Database"
    external_references: List[Dict[str, Any]] = Field(default_factory=list)
    formula_analysis: Optional[Dict[str, Any]] = None
    stability_assessment: Optional[Dict[str, Any]] = None
    electronic_assessment: Optional[Dict[str, Any]] = None


class MaterialSummary(BaseModel):
    material_id: str
    formula: str
    crystal_system: str
    space_group: str
    space_group_number: int
    energy_above_hull_eV_atom: Optional[float] = None
    is_stable: Optional[bool] = None
    band_gap_eV: Optional[float] = None
    density_g_cm3: Optional[float] = None
    source: str = "Local Dataset"


class SearchResponse(BaseModel):
    query: str
    normalized_formula: Optional[str] = None
    count: int
    matches: List[MaterialSummary]
    selected_material: Optional[MaterialDetail] = None
    requires_polymorph_selection: bool = False
    source: str
    message: Optional[str] = None
    external_databases_checked: List[str] = Field(default_factory=list)


class HealthStatus(BaseModel):
    status: str
    version: str
    database: Dict[str, Any]
    services: Dict[str, Any]
    models: Dict[str, Any]
