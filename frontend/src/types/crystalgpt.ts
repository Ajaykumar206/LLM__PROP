export interface LatticeInfo {
  a: number;
  b: number;
  c: number;
  alpha: number;
  beta: number;
  gamma: number;
  volume: number;
  matrix?: number[][];
}

export interface NeighborInfo {
  site_idx: number;
  element: string;
  distance_angstrom: number;
}

export interface AtomSite {
  element: string;
  coords: [number, number, number];
  color: string;
  radius: number;
  index: number;
  label?: string;
  fractional_coords?: [number, number, number];
  coordination_number?: number;
  coordination_geometry?: string;
  wyckoff_symbol?: string;
  neighbors?: NeighborInfo[];
}

export interface BondInfo {
  site1_idx: number;
  site2_idx: number;
  length_angstrom: number;
  color?: string;
}

export interface BondAngleInfo {
  center_idx: number;
  center_element: string;
  neighbor1_idx: number;
  neighbor1_element: string;
  neighbor2_idx: number;
  neighbor2_element: string;
  angle_degree: number;
}

export interface SymmetryAnalysis {
  crystal_system: string;
  space_group_symbol: string;
  space_group_number: number;
  point_group?: string;
  bravais_lattice?: string;
  hall_symbol?: string;
  num_symmetry_ops?: number;
  is_centrosymmetric?: boolean;
  ase_validated?: boolean;
}

export interface CrystalStructure3D {
  material_id: string;
  formula: string;
  lattice: LatticeInfo;
  sites: AtomSite[];
  bonds: BondInfo[];
  elements: string[];
  unit_cell_box: number[][][];
  supercell?: number[];
  symmetry?: SymmetryAnalysis;
  bond_angles?: BondAngleInfo[];
  mean_coordination_number?: number;
  bonding_character?: string;
}

export interface PropertyValue {
  name: string;
  value: number | null;
  formatted_value: string;
  unit: string;
  source: string;
  method: string;
  is_predicted: boolean;
  conditions?: string;
  uncertainty?: string;
  description?: string;
  material_id?: string;
  retrieved_at?: string;
}

export interface PolymorphOption {
  material_id: string;
  formula: string;
  crystal_system: string;
  space_group: string;
  space_group_number: number;
  energy_above_hull_eV_atom?: number | null;
  is_stable?: boolean | null;
  band_gap_eV?: number | null;
  density_g_cm3?: number | null;
  volume_A3?: number | null;
  source?: string;
}

export interface MaterialDetail {
  material_id: string;
  formula: string;
  reduced_formula?: string;
  composition: string;
  elements: string[];
  chemical_system: string;
  crystal_system: string;
  space_group: string;
  space_group_number: number;
  properties: Record<string, PropertyValue>;
  lattice?: LatticeInfo | null;
  structure_3d?: CrystalStructure3D | null;
  polymorphs_count: number;
  other_polymorphs: PolymorphOption[];
  source: string;
  external_references?: Record<string, any>[];
  formula_analysis?: Record<string, any>;
  stability_assessment?: Record<string, any>;
  electronic_assessment?: Record<string, any>;
}

export interface XRDResult {
  status: string;
  input_type: string;
  filename: string;
  wavelength_angstrom: number;
  detected_peaks_count?: number;
  top_peaks: Array<{
    two_theta_deg: number;
    relative_intensity: number;
    d_spacing_angstrom?: number;
    fwhm_deg?: number;
    hkl_label?: string;
  }>;
  pattern?: { two_theta: number[]; intensity: number[] };
  phase_matches?: Array<{
    material_id: string;
    formula: string;
    matched_peak_fraction: number;
    matched_peaks_count: number;
    observed_peaks_checked: number;
    reference_peaks: Array<{ two_theta_deg: number; intensity: number }>;
  }>;
  potential_phase_mixture?: boolean;
  cubic_lattice_estimates?: Record<string, number>;
  uncertainties?: string[];
  vision_xrd?: Record<string, any>;
}

export interface ComparisonResult {
  status: string;
  count: number;
  materials: Array<{
    material_id: string;
    formula: string;
    crystal_system: string;
    space_group: string;
    source: string;
    electronic_assessment?: Record<string, any>;
    stability_assessment?: Record<string, any>;
  }>;
  comparison_table: Array<{
    property: string;
    key: string;
    unit: string;
    values: Record<string, { formula: string; value: number | null; formatted: string; method: string }>;
  }>;
  chart_series: Array<Record<string, any>>;
}

export interface ScientificPayload {
  material?: MaterialDetail | null;
  comparison?: ComparisonResult | null;
  vision?: Record<string, any> | null;
  xrd?: XRDResult | null;
  ml_prediction?: Record<string, any> | null;
  polymorph_matches?: any[];
  external_databases_checked?: string[];
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  attachments?: Array<{ filename: string; type: string; previewUrl?: string }>;
  scientific_payload?: ScientificPayload | null;
  follow_ups?: string[];
  model_used?: string;
  tokens_used?: number | null;
  created_at?: string;
  isStreaming?: boolean;
}

export interface ConversationSummary {
  id: string;
  title: string;
  active_material_id?: string | null;
  active_formula?: string | null;
  created_at?: string;
  updated_at?: string;
}
