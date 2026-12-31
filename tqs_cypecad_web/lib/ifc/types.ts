export type CompatibilityStatus =
  | 'SUPPORTED'
  | 'CONDITIONALLY_SUPPORTED'
  | 'REFERENCE_ONLY'
  | 'REQUIRES_RECONSTRUCTION'
  | 'UNSUPPORTED'
  | 'UNKNOWN';

export type ProvenanceSource =
  | 'declared_ifc'
  | 'computed_from_geometry'
  | 'inferred_heuristic'
  | 'reconstructed';

export type StructuralRole = 'COLUMN' | 'BEAM' | 'SLAB' | 'FOOTING' | 'WALL' | 'UNKNOWN';

export type ProfileKind = 'RECTANGLE' | 'CIRCLE' | 'ARBITRARY_POLYGON';

export interface Point2D {
  x: number;
  y: number;
}

export interface Point3D {
  x: number;
  y: number;
  z: number;
}

export interface BoundingBox3D {
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
  minZ: number;
  maxZ: number;
}

export interface UnitInfo {
  originalLengthUnit: string;
  lengthPrefix: string | null;
  lengthFactorToMeters: number;
  normalizedUnit: 'METRE';
}

export interface StoreyInfo {
  expressId: number;
  globalId: string;
  name: string;
  rawElevation: number;
  elevationMeters: number;
  elementIds: number[];
}

export interface ParametricProfile {
  kind: ProfileKind;
  /** Width (b) in meters for RECTANGLE */
  xDimMeters?: number;
  /** Depth/Height (h) in meters for RECTANGLE */
  yDimMeters?: number;
  /** Radius in meters for CIRCLE */
  radiusMeters?: number;
  /** Outer 2D polygon in meters relative to local placement origin */
  outerPolygonMeters?: Point2D[];
  /** Inner void polygons in meters relative to local placement origin */
  voidPolygonsMeters?: Point2D[][];
}

export interface ExtrusionParameters {
  /** Local placement origin relative to parent storey in meters */
  localOriginMeters: Point3D;
  /** Local X axis direction (unit vector in XY plane) */
  localRefDirection: Point3D;
  /** Local Z axis direction (unit vector, typically (0,0,1)) */
  localAxis: Point3D;
  /** Solid placement inside local frame: axis of extrusion */
  solidAxis: Point3D;
  /** Solid placement inside local frame: ref direction */
  solidRefDirection: Point3D;
  /** Extrusion depth in meters */
  depthMeters: number;
  /** Beam centerline in world meters (when role === 'BEAM') */
  axisWorldMeters?: [Point3D, Point3D];
}

export interface ReconstructionMetrics {
  method: string;
  provenance: ProvenanceSource;
  originalFaceCount: number;
  originalRepresentationType: string;
  targetRepresentationType: 'SweptSolid';
  bboxDeltaMeters: number;
  areaRatio: number;
  warnings: string[];
}

export interface SIMElement {
  expressId: number;
  globalId: string;
  ifcClass: 'IFCCOLUMN' | 'IFCBEAM' | 'IFCSLAB' | string;
  role: StructuralRole;
  name: string;
  objectType: string;
  storeyName: string;
  storeyGlobalId: string;
  storeyExpressId: number | null;
  materialName: string;
  tqsPadrao: Record<string, string | number | boolean | null>;
  tqsGeometria: Record<string, string | number | boolean | null>;
  /** Raw world bounding box in meters */
  worldBBoxMeters: BoundingBox3D;
  /** Raw outer XY polygon in world meters (for 2D floor plan overlay) */
  originalPlanPolygonMeters: Point2D[];
  /** Reconstructed parametric profile */
  profile: ParametricProfile;
  /** Reconstructed extrusion and placement */
  extrusion: ExtrusionParameters;
  /** Reconstruction quality & provenance */
  reconstruction: ReconstructionMetrics;
  /** Step snippet preview before and after */
  stepPreviewBefore: string;
  stepPreviewAfter?: string;
}

export interface DiagnosticRuleResult {
  ruleId: string;
  severity: 'CRITICAL' | 'WARNING' | 'INFO';
  targetSoftware: 'CYPECAD';
  status: CompatibilityStatus;
  title: string;
  description: string;
  affectedCount: number;
  recommendation: string;
}

export interface ConversionOptions {
  targetSchema: 'IFC2X3' | 'IFC4';
  outputLengthUnit: 'METRE' | 'CENTIMETRE';
  insertIfcSite: boolean;
  relativeStoreyPlacement: boolean;
  includeBeamAxisRepresentation: boolean;
  emitCommonPropertySets: boolean;
  emitSlabQuantities: boolean;
  preserveTqsPropertySets: boolean;
  preserveGlobalIds: boolean;
  slabMinEdgeMeters: number;
  slabMinVoidAreaM2: number;
  deduplicateCoincidentSlabVoids: boolean;
  /**
   * Perfil Revit (IFC4 para Revit): une prumadas de pilar (D1) e grava nomes
   * Família:Tipo, IfcColumnType/IfcBeamType/IfcSlabType e Psets de referência (D2).
   * Opcional; padrão falso mantém a saída CYPECAD inalterada.
   */
  revitMode?: boolean;
}

export interface GeneratedDxfFile {
  storeyName: string;
  fileName: string;
  content: string;
  beamCount: number;
  columnCount: number;
  slabCount: number;
}

export interface ConversionReport {
  sourceFileName: string;
  outputFileName: string;
  generatedAt: string;
  /** Resultado da união de prumadas (D1); presente só no modo Revit. */
  columnStackMerge?: import('./column-stacks').ColumnStackReport;
  schemaInput: string;
  schemaOutput: string;
  generatorSoftware: string;
  projectName: string;
  buildingName: string;
  units: UnitInfo;
  outputUnitLabel: string;
  storeys: StoreyInfo[];
  totalElements: number;
  convertedCount: number;
  brepBeforeCount: number;
  brepAfterCount: number;
  sweptSolidAfterCount: number;
  compatibilityBeforePercent: number;
  compatibilityAfterPercent: number;
  compatibilityStatusBefore: CompatibilityStatus;
  compatibilityStatusAfter: CompatibilityStatus;
  nativeElementCreationVerified: boolean;
  maxBBoxDeltaMm: number;
  meanBBoxDeltaMm: number;
  countsByRole: Record<string, number>;
  rulesBefore: DiagnosticRuleResult[];
  rulesAfter: DiagnosticRuleResult[];
  elements: SIMElement[];
}

export interface ConversionResult {
  ifcContent: string;
  dxfFiles: GeneratedDxfFile[];
  report: ConversionReport;
}
