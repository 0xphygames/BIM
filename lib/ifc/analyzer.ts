import {
  DiagnosticRuleResult,
  SIMElement,
  StoreyInfo,
  StructuralRole,
  UnitInfo,
} from './types';
import {
  StepEntity,
  StepFile,
  parseNumberList,
  parseRef,
  parseRefList,
  parseTypedValue,
  splitStepArgs,
  unquoteStepString,
} from './step-parser';
import {
  GeometryCleanupConfig,
  reconstructElementGeometry,
  resolveLocalPlacement,
} from './geometry-reconstructor';

const SI_PREFIX_FACTORS: Record<string, number> = {
  '.MILLI.': 0.001,
  '.CENTI.': 0.01,
  '.DECI.': 0.1,
  '': 1.0,
  $: 1.0,
};

function extractUnits(step: StepFile): UnitInfo {
  const assignments = step.byType.get('IFCUNITASSIGNMENT') ?? [];
  let lengthPrefix: string | null = null;
  let lengthUnitName = 'METRE';
  let lengthFactor = 1.0;

  for (const assign of assignments) {
    const args = splitStepArgs(assign.rawArgs);
    const unitIds = parseRefList(args[0]);
    for (const uid of unitIds) {
      const u = step.entities.get(uid);
      if (!u) continue;
      if (u.type === 'IFCSIUNIT') {
        const uArgs = splitStepArgs(u.rawArgs);
        const unitType = uArgs[1];
        const prefix = uArgs[2] ?? '$';
        const name = uArgs[3] ?? '.METRE.';
        if (unitType === '.LENGTHUNIT.') {
          lengthPrefix = prefix === '$' ? null : prefix.replace(/\./g, '');
          lengthUnitName = name.replace(/\./g, '');
          lengthFactor = SI_PREFIX_FACTORS[prefix] ?? 1.0;
        }
      }
    }
  }

  return {
    originalLengthUnit: lengthPrefix ? `${lengthPrefix}_${lengthUnitName}` : lengthUnitName,
    lengthPrefix,
    lengthFactorToMeters: lengthFactor,
    normalizedUnit: 'METRE',
  };
}

function extractPropertySets(step: StepFile): Map<number, Record<string, Record<string, string | number | boolean | null>>> {
  // elementExpressId -> { psetName -> { propName -> value } }
  const elemProps = new Map<number, Record<string, Record<string, string | number | boolean | null>>>();

  const relProps = step.byType.get('IFCRELDEFINESBYPROPERTIES') ?? [];
  for (const rel of relProps) {
    const args = splitStepArgs(rel.rawArgs);
    const relatedObjects = parseRefList(args[4]);
    const propDefId = parseRef(args[5]);
    if (propDefId === null) continue;
    const psetEnt = step.entities.get(propDefId);
    if (!psetEnt || psetEnt.type !== 'IFCPROPERTYSET') continue;

    const psetArgs = splitStepArgs(psetEnt.rawArgs);
    const psetName = unquoteStepString(psetArgs[2]) || 'UnnamedPset';
    const propIds = parseRefList(psetArgs[4]);
    const propValues: Record<string, string | number | boolean | null> = {};

    for (const pid of propIds) {
      const pEnt = step.entities.get(pid);
      if (!pEnt || pEnt.type !== 'IFCPROPERTYSINGLEVALUE') continue;
      const pArgs = splitStepArgs(pEnt.rawArgs);
      const propName = unquoteStepString(pArgs[0]);
      const val = parseTypedValue(pArgs[2]);
      if (propName) {
        propValues[propName] = val;
      }
    }

    for (const objId of relatedObjects) {
      let byPset = elemProps.get(objId);
      if (!byPset) {
        byPset = {};
        elemProps.set(objId, byPset);
      }
      byPset[psetName] = propValues;
    }
  }

  return elemProps;
}

function extractMaterials(step: StepFile): Map<number, string> {
  const matByElem = new Map<number, string>();
  const rels = step.byType.get('IFCRELASSOCIATESMATERIAL') ?? [];
  for (const rel of rels) {
    const args = splitStepArgs(rel.rawArgs);
    const relatedIds = parseRefList(args[4]);
    const matRef = parseRef(args[5]);
    if (matRef === null) continue;
    const matEnt = step.entities.get(matRef);
    let matName = 'Concreto Estrutural';
    if (matEnt?.type === 'IFCMATERIAL') {
      matName = unquoteStepString(splitStepArgs(matEnt.rawArgs)[0]) || matName;
    }
    for (const eid of relatedIds) {
      matByElem.set(eid, matName);
    }
  }
  return matByElem;
}

function roleFromClass(ifcClass: string): StructuralRole {
  switch (ifcClass.toUpperCase()) {
    case 'IFCCOLUMN':
      return 'COLUMN';
    case 'IFCBEAM':
      return 'BEAM';
    case 'IFCSLAB':
      return 'SLAB';
    case 'IFCFOOTING':
      return 'FOOTING';
    case 'IFCWALL':
    case 'IFCWALLSTANDARDCASE':
      return 'WALL';
    default:
      return 'UNKNOWN';
  }
}

export interface AnalyzedIfcModel {
  fileName: string;
  schema: string;
  generatorSoftware: string;
  projectName: string;
  buildingName: string;
  hasIfcSite: boolean;
  units: UnitInfo;
  storeys: StoreyInfo[];
  elements: SIMElement[];
  rulesBefore: DiagnosticRuleResult[];
  brepCount: number;
  globalPlacementCount: number;
}

export function analyzeTqsIfc(
  step: StepFile,
  sourceFileName: string,
  cleanup: GeometryCleanupConfig = {}
): AnalyzedIfcModel {
  const units = extractUnits(step);
  const scale = units.lengthFactorToMeters;

  const projectEnt = (step.byType.get('IFCPROJECT') ?? [])[0];
  const projectName = projectEnt
    ? unquoteStepString(splitStepArgs(projectEnt.rawArgs)[2])
    : step.header.fileName || sourceFileName;

  const buildingEnt = (step.byType.get('IFCBUILDING') ?? [])[0];
  const buildingName = buildingEnt
    ? unquoteStepString(splitStepArgs(buildingEnt.rawArgs)[2])
    : 'Edificio';

  const hasIfcSite = (step.byType.get('IFCSITE') ?? []).length > 0;
  const appEnt = (step.byType.get('IFCAPPLICATION') ?? [])[0];
  const generatorSoftware = appEnt
    ? unquoteStepString(splitStepArgs(appEnt.rawArgs)[2]) || step.header.preprocessor
    : step.header.preprocessor || 'TQS';

  const elemProps = extractPropertySets(step);
  const elemMaterials = extractMaterials(step);

  // Extract Storeys
  const storeyEntities = step.byType.get('IFCBUILDINGSTOREY') ?? [];
  const storeyMap = new Map<number, StoreyInfo>();
  const storeyByName = new Map<string, StoreyInfo>();

  for (const sEnt of storeyEntities) {
    const sArgs = splitStepArgs(sEnt.rawArgs);
    const globalId = unquoteStepString(sArgs[0]);
    const name = unquoteStepString(sArgs[2]) || `Storey_${sEnt.id}`;
    const placementId = parseRef(sArgs[5]);
    const placedZ = resolveLocalPlacement(step, placementId, scale).origin.z;
    const rawElevToken = sArgs[9];
    const rawElevation = rawElevToken && rawElevToken !== '$' ? Number(rawElevToken) : placedZ / scale;
    const elevMeters = Number.isFinite(rawElevation) && rawElevation !== 0 ? rawElevation * scale : placedZ;

    const info: StoreyInfo = {
      expressId: sEnt.id,
      globalId,
      name,
      rawElevation: Number.isFinite(rawElevation) ? rawElevation : 0,
      elevationMeters: Number(elevMeters.toFixed(4)),
      elementIds: [],
    };
    storeyMap.set(sEnt.id, info);
    storeyByName.set(name.toUpperCase(), info);
  }

  // Containment mapping: elementId -> storeyId
  const elemToStorey = new Map<number, number>();
  const relContained = step.byType.get('IFCRELCONTAINEDINSPATIALSTRUCTURE') ?? [];
  for (const rel of relContained) {
    const args = splitStepArgs(rel.rawArgs);
    const relElems = parseRefList(args[4]);
    const structId = parseRef(args[5]);
    if (structId !== null && storeyMap.has(structId)) {
      for (const eid of relElems) {
        elemToStorey.set(eid, structId);
      }
    }
  }

  const targetClasses = ['IFCCOLUMN', 'IFCBEAM', 'IFCSLAB', 'IFCFOOTING', 'IFCWALL', 'IFCWALLSTANDARDCASE'];
  const productEntities: StepEntity[] = [];
  for (const cls of targetClasses) {
    const list = step.byType.get(cls);
    if (list) productEntities.push(...list);
  }

  const elements: SIMElement[] = [];
  let brepCount = 0;
  let globalPlacementCount = 0;
  let missingCommonPsetCount = 0;

  for (const ent of productEntities) {
    const args = splitStepArgs(ent.rawArgs);
    const globalId = unquoteStepString(args[0]);
    const name = unquoteStepString(args[2]) || `${ent.type}_${ent.id}`;
    const objectType = unquoteStepString(args[4]) || '';
    const placementId = parseRef(args[5]);
    const role = roleFromClass(ent.type);

    const psets = elemProps.get(ent.id) ?? {};
    const tqsPadrao = psets['Pset_TQS_Padrao'] ?? {};
    const tqsGeometria = psets['Pset_TQS_Geometria'] ?? {};

    let storeyId = elemToStorey.get(ent.id) ?? null;
    if (storeyId === null && typeof tqsPadrao['Planta'] === 'string') {
      const matched = storeyByName.get(String(tqsPadrao['Planta']).toUpperCase());
      if (matched) storeyId = matched.expressId;
    }

    const storey = storeyId !== null ? storeyMap.get(storeyId) : undefined;
    const storeyElevMeters = storey?.elevationMeters ?? 0;
    if (storey) {
      storey.elementIds.push(ent.id);
    }

    if (placementId !== null) {
      const pEnt = step.entities.get(placementId);
      const pArgs = pEnt ? splitStepArgs(pEnt.rawArgs) : [];
      if (parseRef(pArgs[0]) === null) {
        globalPlacementCount++;
      }
    }

    if (
      (role === 'COLUMN' && !psets['Pset_ColumnCommon']) ||
      (role === 'BEAM' && !psets['Pset_BeamCommon']) ||
      (role === 'SLAB' && !psets['Pset_SlabCommon'])
    ) {
      missingCommonPsetCount++;
    }

    const geo = reconstructElementGeometry(
      step,
      ent,
      role,
      tqsGeometria,
      storeyElevMeters,
      scale,
      cleanup
    );

    if (
      geo.reconstruction.originalRepresentationType === 'SurfaceModel' ||
      geo.reconstruction.originalRepresentationType === 'Brep'
    ) {
      brepCount++;
    }

    elements.push({
      expressId: ent.id,
      globalId,
      ifcClass: ent.type,
      role,
      name,
      objectType,
      storeyName: storey?.name ?? String(tqsPadrao['Planta'] ?? 'Unassigned'),
      storeyGlobalId: storey?.globalId ?? '',
      storeyExpressId: storey?.expressId ?? null,
      materialName: elemMaterials.get(ent.id) ?? 'Concreto Estrutural',
      tqsPadrao,
      tqsGeometria,
      worldBBoxMeters: geo.worldBBoxMeters,
      originalPlanPolygonMeters: geo.originalPlanPolygonMeters,
      profile: geo.profile,
      extrusion: geo.extrusion,
      reconstruction: geo.reconstruction,
      stepPreviewBefore: geo.stepPreviewBefore,
    });
  }

  if (cleanup.deduplicateCoincidentSlabVoids !== false) {
    const absPolyArea = (pts: { x: number; y: number }[]) => {
      let sum = 0;
      for (let i = 0; i < pts.length; i++) {
        const a = pts[i];
        const b = pts[(i + 1) % pts.length];
        sum += a.x * b.y - b.x * a.y;
      }
      return Math.abs(sum) / 2;
    };
    const worldBoxOf = (pts: { x: number; y: number }[], ox: number, oy: number) => {
      let minX = Infinity;
      let maxX = -Infinity;
      let minY = Infinity;
      let maxY = -Infinity;
      for (const p of pts) {
        const wx = ox + p.x;
        const wy = oy + p.y;
        if (wx < minX) minX = wx;
        if (wx > maxX) maxX = wx;
        if (wy < minY) minY = wy;
        if (wy > maxY) maxY = wy;
      }
      return { minX, maxX, minY, maxY, area: Math.max(1e-6, (maxX - minX) * (maxY - minY)) };
    };

    const slabs = elements.filter((e) => e.role === 'SLAB');
    for (const slab of slabs) {
      const voids = slab.profile.voidPolygonsMeters;
      if (!voids || voids.length === 0) continue;

      const sameStoreyOthers = slabs.filter(
        (o) => o.expressId !== slab.expressId && o.storeyName === slab.storeyName
      );
      if (sameStoreyOthers.length === 0) continue;

      const ox = slab.extrusion.localOriginMeters.x;
      const oy = slab.extrusion.localOriginMeters.y;

      let removedCount = 0;
      const keptVoids = voids.filter((vp) => {
        const vBox = worldBoxOf(vp, ox, oy);
        const vPolyArea = Math.max(1e-6, absPolyArea(vp));

        const matchesOtherSlab = sameStoreyOthers.some((other) => {
          const oOuter = other.profile.outerPolygonMeters;
          if (!oOuter || oOuter.length < 3) return false;
          const oBox = worldBoxOf(
            oOuter,
            other.extrusion.localOriginMeters.x,
            other.extrusion.localOriginMeters.y
          );
          const oPolyArea = Math.max(1e-6, absPolyArea(oOuter));

          const ix = Math.max(0, Math.min(vBox.maxX, oBox.maxX) - Math.max(vBox.minX, oBox.minX));
          const iy = Math.max(0, Math.min(vBox.maxY, oBox.maxY) - Math.max(vBox.minY, oBox.minY));
          const interArea = ix * iy;
          const overlapV = interArea / vBox.area;
          const overlapO = interArea / oBox.area;
          const polyRatio = Math.min(vPolyArea, oPolyArea) / Math.max(vPolyArea, oPolyArea);

          return overlapV > 0.85 && overlapO > 0.85 && polyRatio > 0.7;
        });

        if (matchesOtherSlab) {
          removedCount++;
          return false;
        }
        return true;
      });

      if (removedCount > 0) {
        slab.profile.voidPolygonsMeters = keptVoids.length > 0 ? keptVoids : undefined;
        slab.reconstruction.method =
          keptVoids.length > 0 ? 'SLAB_POLYGON_WITH_VOIDS_SWEPT_SOLID' : 'SLAB_POLYGON_SWEPT_SOLID';
        slab.reconstruction.warnings.push(
          `${removedCount} abertura(s) interna(s) coincidente(s) com outra(s) laje(s) do mesmo pavimento removida(s) para evitar vigas de contorno duplicadas no CYPECAD.`
        );
      }
    }
  }

  const storeys = Array.from(storeyMap.values()).sort(
    (a, b) => a.elevationMeters - b.elevationMeters
  );

  const rulesBefore: DiagnosticRuleResult[] = [];
  if (brepCount > 0) {
    rulesBefore.push({
      ruleId: 'CYPECAD_BREP_GEOMETRY',
      severity: 'CRITICAL',
      targetSoftware: 'CYPECAD',
      status: 'REQUIRES_RECONSTRUCTION',
      title: 'Geometria B-Rep / SurfaceModel não paramétrica',
      description: `${brepCount} de ${elements.length} elementos utilizam IfcFaceBasedSurfaceModel em vez de IfcExtrudedAreaSolid (SweptSolid). O assistente de Introdução Automática do CYPECAD não consegue extrair seções nem eixos analíticos de malhas B-Rep.`,
      affectedCount: brepCount,
      recommendation:
        'Reconstruir sólidos paramétricos (IfcRectangleProfileDef, IfcCircleProfileDef e IfcArbitraryClosedProfileDef) via IfcExtrudedAreaSolid.',
    });
  }

  if (!hasIfcSite) {
    rulesBefore.push({
      ruleId: 'CYPECAD_MISSING_SITE',
      severity: 'WARNING',
      targetSoftware: 'CYPECAD',
      status: 'CONDITIONALLY_SUPPORTED',
      title: 'Ausência de IfcSite na hierarquia espacial',
      description:
        'O arquivo TQS agrega IfcBuilding diretamente em IfcProject, omitindo IfcSite na árvore espacial padrão IFC2X3/IFC4.',
      affectedCount: 1,
      recommendation: 'Inserir entidade IfcSite intermediária (IfcProject → IfcSite → IfcBuilding → IfcBuildingStorey).',
    });
  }

  if (globalPlacementCount > 0) {
    rulesBefore.push({
      ruleId: 'CYPECAD_GLOBAL_PLACEMENT',
      severity: 'WARNING',
      targetSoftware: 'CYPECAD',
      status: 'CONDITIONALLY_SUPPORTED',
      title: 'LocalPlacement absoluto na origem global',
      description: `${globalPlacementCount} elementos possuem IfcLocalPlacement referenciado ao sistema global ($) em vez do pavimento (IfcBuildingStorey).`,
      affectedCount: globalPlacementCount,
      recommendation: 'Vincular IfcLocalPlacement de cada elemento ao respectivo IfcBuildingStorey com cota relativa.',
    });
  }

  if (units.lengthFactorToMeters !== 1.0) {
    rulesBefore.push({
      ruleId: 'CYPECAD_UNIT_CENTIMETRE',
      severity: 'INFO',
      targetSoftware: 'CYPECAD',
      status: 'CONDITIONALLY_SUPPORTED',
      title: `Unidade de comprimento em ${units.originalLengthUnit}`,
      description: `O modelo original está em ${units.originalLengthUnit} (fator ${units.lengthFactorToMeters} para metros). Normalizar para METRE reduz risco de erro de escala na importação.`,
      affectedCount: elements.length,
      recommendation: 'Converter todas as coordenadas, elevações e seções para metros (SI).',
    });
  }

  if (missingCommonPsetCount > 0) {
    rulesBefore.push({
      ruleId: 'CYPECAD_MISSING_COMMON_PSETS',
      severity: 'INFO',
      targetSoftware: 'CYPECAD',
      status: 'CONDITIONALLY_SUPPORTED',
      title: 'PropertySets padrão IFC ausentes (Pset_*Common)',
      description: `${missingCommonPsetCount} elementos (pilares/lajes) não possuem Pset_ColumnCommon ou Pset_SlabCommon com LoadBearing=.T.`,
      affectedCount: missingCommonPsetCount,
      recommendation: 'Emitir Pset_ColumnCommon, Pset_BeamCommon e Pset_SlabCommon com LoadBearing=.T.',
    });
  }

  return {
    fileName: sourceFileName,
    schema: step.header.schema || 'IFC2X3',
    generatorSoftware,
    projectName,
    buildingName,
    hasIfcSite,
    units,
    storeys,
    elements,
    rulesBefore,
    brepCount,
    globalPlacementCount,
  };
}
