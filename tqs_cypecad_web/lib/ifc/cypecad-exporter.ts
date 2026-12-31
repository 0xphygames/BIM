import { AnalyzedIfcModel } from './analyzer';
import { encodeStepString } from './step-parser';
import { ConversionOptions, Point2D, Point3D, SIMElement } from './types';
import {
  beamFamilyType,
  columnFamilyType,
  revitElementName,
  revitObjectType,
  slabFamilyType,
  type FamilyType,
} from './revit-naming';

const IFC_GUID_CHARS = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$';

function deterministicIfcGuid(seed: string): string {
  let h1 = 0x811c9dc5;
  let h2 = 0x9e3779b9;
  for (let i = 0; i < seed.length; i++) {
    const ch = seed.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 0x01000193) >>> 0;
    h2 = Math.imul(h2 ^ (ch + i), 0x85ebca6b) >>> 0;
  }
  let out = '';
  // First char must be 0..3 in IFC2X3/4 GUID spec
  out += IFC_GUID_CHARS[h1 & 3];
  for (let i = 1; i < 22; i++) {
    h1 = (Math.imul(h1, 1664525) + 1013904223) >>> 0;
    h2 = (Math.imul(h2 ^ h1, 22695477) + 1) >>> 0;
    out += IFC_GUID_CHARS[((h1 ^ h2) >>> 0) % 64];
  }
  return out;
}

function fmt(n: number): string {
  if (Math.abs(n) < 1e-9) return '0.';
  const rounded = Number(n.toFixed(6));
  const str = String(rounded);
  return str.includes('.') ? str : `${str}.`;
}

function fmtTuple3(p: Point3D, scale = 1): string {
  return `(${fmt(p.x * scale)},${fmt(p.y * scale)},${fmt(p.z * scale)})`;
}

function fmtTuple2(p: Point2D, scale = 1): string {
  return `(${fmt(p.x * scale)},${fmt(p.y * scale)})`;
}

class StepBuilder {
  private nextId = 1;
  private lines: string[] = [];

  add(type: string, args: string): number {
    const id = this.nextId++;
    this.lines.push(`#${id}=${type}(${args});`);
    return id;
  }

  getLines(): string[] {
    return this.lines;
  }
}

export function exportCypecadIfc(
  model: AnalyzedIfcModel,
  options: ConversionOptions
): { ifcContent: string; elementStepPreviews: Map<number, string> } {
  const b = new StepBuilder();
  const scaleOut = options.outputLengthUnit === 'METRE' ? 1.0 : 100.0;
  const elementStepPreviews = new Map<number, string>();

  // Owner & Application
  const orgId = b.add('IFCORGANIZATION', `$,'BIM Structural Interoperability','TQS to CYPECAD Converter',$,$`);
  const appId = b.add(
    'IFCAPPLICATION',
    `#${orgId},'1.1','BIM Structural Interoperability Converter','BSI_CONV'`
  );
  const personId = b.add('IFCPERSON', `$,'Engenharia Estrutural',$,$,$,$,$,$`);
  const paoId = b.add('IFCPERSONANDORGANIZATION', `#${personId},#${orgId},$`);
  const unixNow = Math.floor(Date.now() / 1000);
  const ownerHistoryId = b.add('IFCOWNERHISTORY', `#${paoId},#${appId},$,.ADDED.,$,$,$,${unixNow}`);

  // Common geometry constants
  const ptOrigin3D = b.add('IFCCARTESIANPOINT', `(0.,0.,0.)`);
  const dirZ = b.add('IFCDIRECTION', `(0.,0.,1.)`);
  const dirX = b.add('IFCDIRECTION', `(1.,0.,0.)`);
  const dirY = b.add('IFCDIRECTION', `(0.,1.,0.)`);
  const ptOrigin2D = b.add('IFCCARTESIANPOINT', `(0.,0.)`);
  const dir2DX = b.add('IFCDIRECTION', `(1.,0.)`);
  const axis2DOrigin = b.add('IFCAXIS2PLACEMENT2D', `#${ptOrigin2D},#${dir2DX}`);

  const worldAxis3D = b.add('IFCAXIS2PLACEMENT3D', `#${ptOrigin3D},#${dirZ},#${dirX}`);
  const worldPlacement = b.add('IFCLOCALPLACEMENT', `$,#${worldAxis3D}`);

  // Units
  const timeUnit = b.add('IFCSIUNIT', `*,.TIMEUNIT.,$,.SECOND.`);
  const radUnit = b.add('IFCSIUNIT', `*,.PLANEANGLEUNIT.,$,.RADIAN.`);
  const dimExp = b.add('IFCDIMENSIONALEXPONENTS', `0,0,0,0,0,0,0`);
  const degMeasure = b.add('IFCMEASUREWITHUNIT', `IFCRATIOMEASURE(0.01745329251994328),#${radUnit}`);
  const degUnit = b.add('IFCCONVERSIONBASEDUNIT', `#${dimExp},.PLANEANGLEUNIT.,'DEGREE',#${degMeasure}`);

  const lengthUnit =
    options.outputLengthUnit === 'METRE'
      ? b.add('IFCSIUNIT', `*,.LENGTHUNIT.,$,.METRE.`)
      : b.add('IFCSIUNIT', `*,.LENGTHUNIT.,.CENTI.,.METRE.`);
  const areaUnit = b.add('IFCSIUNIT', `*,.AREAUNIT.,$,.SQUARE_METRE.`);
  const volUnit = b.add('IFCSIUNIT', `*,.VOLUMEUNIT.,$,.CUBIC_METRE.`);
  const massUnit = b.add('IFCSIUNIT', `*,.MASSUNIT.,.KILO.,.GRAM.`);
  const forceUnit = b.add('IFCSIUNIT', `*,.FORCEUNIT.,$,.NEWTON.`);
  const unitAssign = b.add(
    'IFCUNITASSIGNMENT',
    `(#${lengthUnit},#${areaUnit},#${volUnit},#${massUnit},#${forceUnit},#${timeUnit},#${degUnit})`
  );

  // Contexts
  const modelCtx = b.add(
    'IFCGEOMETRICREPRESENTATIONCONTEXT',
    `$,'Model',3,1.E-005,#${worldAxis3D},$`
  );
  const bodySubCtx = b.add(
    'IFCGEOMETRICREPRESENTATIONSUBCONTEXT',
    `'Body','Model',*,*,*,*,#${modelCtx},$,.MODEL_VIEW.,$`
  );
  const axisSubCtx = b.add(
    'IFCGEOMETRICREPRESENTATIONSUBCONTEXT',
    `'Axis','Model',*,*,*,*,#${modelCtx},$,.GRAPH_VIEW.,$`
  );

  // Project
  const projectGuid = deterministicIfcGuid(`PROJECT:${model.projectName}`);
  const projectId = b.add(
    'IFCPROJECT',
    `'${projectGuid}',#${ownerHistoryId},'${encodeStepString(model.projectName)}',$,$,$,$,(#${modelCtx}),#${unitAssign}`
  );

  // Optional Site
  let parentOfBuildingId = projectId;
  let buildingRelPlacement = worldPlacement;
  if (options.insertIfcSite) {
    const sitePlacement = b.add('IFCLOCALPLACEMENT', `#${worldPlacement},#${worldAxis3D}`);
    const siteGuid = deterministicIfcGuid(`SITE:${model.projectName}`);
    const siteId = b.add(
      'IFCSITE',
      `'${siteGuid}',#${ownerHistoryId},'Terreno',$,$,#${sitePlacement},$,$,.ELEMENT.,$,$,$,$,$`
    );
    b.add(
      'IFCRELAGGREGATES',
      `'${deterministicIfcGuid('AGG:PROJ_SITE')}',#${ownerHistoryId},$,$,#${projectId},(#${siteId})`
    );
    parentOfBuildingId = siteId;
    buildingRelPlacement = sitePlacement;
  }

  // Building
  const buildingPlacement = b.add('IFCLOCALPLACEMENT', `#${buildingRelPlacement},#${worldAxis3D}`);
  const buildingGuid = deterministicIfcGuid(`BLDG:${model.buildingName}`);
  const buildingId = b.add(
    'IFCBUILDING',
    `'${buildingGuid}',#${ownerHistoryId},'${encodeStepString(model.buildingName)}',$,$,#${buildingPlacement},$,$,.ELEMENT.,$,$,$`
  );
  b.add(
    'IFCRELAGGREGATES',
    `'${deterministicIfcGuid('AGG:BLDG')}',#${ownerHistoryId},$,$,#${parentOfBuildingId},(#${buildingId})`
  );

  // Surface styles by role
  const makeSurfaceStyle = (name: string, r: number, g: number, bl: number) => {
    const col = b.add('IFCCOLOURRGB', `$,${fmt(r)},${fmt(g)},${fmt(bl)}`);
    const rend = b.add(
      'IFCSURFACESTYLERENDERING',
      `#${col},0.,$,$,$,$,IFCNORMALISEDRATIOMEASURE(0.00390625),IFCSPECULAREXPONENT(64.),.NOTDEFINED.`
    );
    const style = b.add('IFCSURFACESTYLE', `'${name}',.BOTH.,(#${rend})`);
    return b.add('IFCPRESENTATIONSTYLEASSIGNMENT', `(#${style})`);
  };
  const styleColumn = makeSurfaceStyle('Pilares', 0.74, 0.16, 0.16);
  const styleBeam = makeSurfaceStyle('Vigas', 0.25, 0.45, 0.72);
  const styleSlab = makeSurfaceStyle('Lajes', 0.45, 0.52, 0.58);

  // Storeys
  const storeyPlacementMap = new Map<number, number>();
  const storeyOutIdMap = new Map<number, number>();
  const storeyOutIds: number[] = [];

  for (const st of model.storeys) {
    const ptZ = b.add('IFCCARTESIANPOINT', fmtTuple3({ x: 0, y: 0, z: st.elevationMeters }, scaleOut));
    const ax = b.add('IFCAXIS2PLACEMENT3D', `#${ptZ},#${dirZ},#${dirX}`);
    const stPlacement = b.add('IFCLOCALPLACEMENT', `#${buildingPlacement},#${ax}`);
    const stGuid = options.preserveGlobalIds
      ? st.globalId
      : deterministicIfcGuid(`STOREY:${st.globalId}`);
    const stId = b.add(
      'IFCBUILDINGSTOREY',
      `'${stGuid}',#${ownerHistoryId},'${encodeStepString(st.name)}',$,$,#${stPlacement},$,$,.ELEMENT.,${fmt(
        st.elevationMeters * scaleOut
      )}`
    );
    storeyPlacementMap.set(st.expressId, stPlacement);
    storeyOutIdMap.set(st.expressId, stId);
    storeyOutIds.push(stId);
  }

  if (storeyOutIds.length > 0) {
    b.add(
      'IFCRELAGGREGATES',
      `'${deterministicIfcGuid('AGG:BLDG_STOREYS')}',#${ownerHistoryId},$,$,#${buildingId},(${storeyOutIds
        .map((id) => `#${id}`)
        .join(',')})`
    );
  }

  // Group elements by storey & material (slabs grouped with thickness for IfcMaterialLayerSetUsage)
  const elementsByOutStorey = new Map<number, number[]>();
  const nonSlabElementsByMaterial = new Map<string, number[]>();
  const slabsByMatThickness = new Map<
    string,
    { matName: string; thicknessMeters: number; slabOutIds: number[] }
  >();
  const allMaterialNames = new Set<string>();

  // Common Psets cache (LoadBearing = .T.)
  // Psets de elemento: LoadBearing = .T. sempre; `extra` acrescenta propriedades (ex.: IsExternal, Reference)
  const emitCommonPset = (
    elemOutId: number,
    psetName: string,
    extra: { name: string; token: string }[] = []
  ) => {
    const props = [{ name: 'LoadBearing', token: 'IFCBOOLEAN(.T.)' }, ...extra];
    const propIds = props.map((p) =>
      b.add('IFCPROPERTYSINGLEVALUE', `'${p.name}',$,${p.token},$`)
    );
    const psId = b.add(
      'IFCPROPERTYSET',
      `'${deterministicIfcGuid(`PSET:${psetName}:${elemOutId}`)}',#${ownerHistoryId},'${psetName}',$,(${propIds
        .map((id) => `#${id}`)
        .join(',')})`
    );
    b.add(
      'IFCRELDEFINESBYPROPERTIES',
      `'${deterministicIfcGuid(`REL:${psetName}:${elemOutId}`)}',#${ownerHistoryId},$,$,(#${elemOutId}),#${psId}`
    );
  };

  // D2 (modo Revit): tipos IFC por família:tipo, criados sob demanda
  const typeIdByObjectType = new Map<string, number>();
  const ensureRevitType = (ft: FamilyType, typeClass: string, predefined: string): number => {
    const objectType = revitObjectType(ft);
    const existing = typeIdByObjectType.get(objectType);
    if (existing !== undefined) return existing;
    // Atributos IFC2X3/IFC4 de IfcXxxType: GUID, owner, Name, Desc, ApplicableOccurrence, HasPropertySets,
    // RepresentationMaps, Tag, ElementType, PredefinedType (mesma ordem do IFC de referência do Revit).
    const id = b.add(
      typeClass,
      `'${deterministicIfcGuid(`TYPE:${typeClass}:${objectType}`)}',#${ownerHistoryId},'${encodeStepString(
        objectType
      )}',$,$,$,$,$,$,${predefined}`
    );
    typeIdByObjectType.set(objectType, id);
    return id;
  };

  for (const el of model.elements) {
    const parentStoreyOutId =
      el.storeyExpressId !== null ? storeyOutIdMap.get(el.storeyExpressId) : undefined;
    const parentStoreyPlacement =
      el.storeyExpressId !== null ? storeyPlacementMap.get(el.storeyExpressId) : undefined;

    const previewStartIdx = b.getLines().length;

    // 1. Local placement
    const locPt =
      options.relativeStoreyPlacement && parentStoreyPlacement
        ? el.extrusion.localOriginMeters
        : {
            x: el.extrusion.localOriginMeters.x,
            y: el.extrusion.localOriginMeters.y,
            z:
              el.extrusion.localOriginMeters.z +
              (el.storeyExpressId !== null
                ? model.storeys.find((s) => s.expressId === el.storeyExpressId)?.elevationMeters ?? 0
                : 0),
          };
    const locPtId = b.add('IFCCARTESIANPOINT', fmtTuple3(locPt, scaleOut));
    const locAxisId = b.add('IFCDIRECTION', fmtTuple3(el.extrusion.localAxis, 1));
    const locRefId = b.add('IFCDIRECTION', fmtTuple3(el.extrusion.localRefDirection, 1));
    const locAx3D = b.add('IFCAXIS2PLACEMENT3D', `#${locPtId},#${locAxisId},#${locRefId}`);
    const relTo = options.relativeStoreyPlacement && parentStoreyPlacement ? parentStoreyPlacement : worldPlacement;
    const elemPlacementId = b.add('IFCLOCALPLACEMENT', `#${relTo},#${locAx3D}`);

    // 2. Profile
    let profileId: number;
    if (el.profile.kind === 'CIRCLE') {
      const r = (el.profile.radiusMeters ?? 0.2) * scaleOut;
      profileId = b.add('IFCCIRCLEPROFILEDEF', `.AREA.,$,#${axis2DOrigin},${fmt(r)}`);
    } else if (el.profile.kind === 'RECTANGLE') {
      const xd = (el.profile.xDimMeters ?? 0.2) * scaleOut;
      const yd = (el.profile.yDimMeters ?? 0.2) * scaleOut;
      profileId = b.add('IFCRECTANGLEPROFILEDEF', `.AREA.,$,#${axis2DOrigin},${fmt(xd)},${fmt(yd)}`);
    } else {
      const poly = el.profile.outerPolygonMeters ?? [];
      const closedPoly = poly.length > 0 ? [...poly, poly[0]] : [{ x: 0, y: 0 }];
      const ptIds = closedPoly.map((p) => b.add('IFCCARTESIANPOINT', fmtTuple2(p, scaleOut)));
      const polyId = b.add('IFCPOLYLINE', `(${ptIds.map((id) => `#${id}`).join(',')})`);

      if (el.profile.voidPolygonsMeters && el.profile.voidPolygonsMeters.length > 0) {
        const voidIds = el.profile.voidPolygonsMeters.map((vp) => {
          const closedVoid = [...vp, vp[0]];
          const vPtIds = closedVoid.map((p) => b.add('IFCCARTESIANPOINT', fmtTuple2(p, scaleOut)));
          return b.add('IFCPOLYLINE', `(${vPtIds.map((id) => `#${id}`).join(',')})`);
        });
        profileId = b.add(
          'IFCARBITRARYPROFILEDEFWITHVOIDS',
          `.AREA.,$,#${polyId},(${voidIds.map((id) => `#${id}`).join(',')})`
        );
      } else {
        profileId = b.add('IFCARBITRARYCLOSEDPROFILEDEF', `.AREA.,$,#${polyId}`);
      }
    }

    // 3. Extruded Area Solid
    const solidAxisId = b.add('IFCDIRECTION', fmtTuple3(el.extrusion.solidAxis, 1));
    const solidRefId = b.add('IFCDIRECTION', fmtTuple3(el.extrusion.solidRefDirection, 1));
    const solidPosId = b.add('IFCAXIS2PLACEMENT3D', `#${ptOrigin3D},#${solidAxisId},#${solidRefId}`);
    const solidId = b.add(
      'IFCEXTRUDEDAREASOLID',
      `#${profileId},#${solidPosId},#${dirZ},${fmt(el.extrusion.depthMeters * scaleOut)}`
    );

    const styleRef =
      el.role === 'COLUMN' ? styleColumn : el.role === 'BEAM' ? styleBeam : styleSlab;
    b.add('IFCSTYLEDITEM', `#${solidId},(#${styleRef}),$`);

    const bodyReprId = b.add(
      'IFCSHAPEREPRESENTATION',
      `#${bodySubCtx},'Body','SweptSolid',(#${solidId})`
    );
    const reprList: number[] = [bodyReprId];

    if (options.includeBeamAxisRepresentation && el.role === 'BEAM') {
      const pEnd = b.add(
        'IFCCARTESIANPOINT',
        fmtTuple2({ x: el.extrusion.depthMeters, y: 0 }, scaleOut)
      );
      const axisPoly = b.add('IFCPOLYLINE', `(#${ptOrigin2D},#${pEnd})`);
      const axisReprId = b.add(
        'IFCSHAPEREPRESENTATION',
        `#${axisSubCtx},'Axis','Curve2D',(#${axisPoly})`
      );
      reprList.push(axisReprId);
    }

    const shapeDefId = b.add(
      'IFCPRODUCTDEFINITIONSHAPE',
      `$,$,(${reprList.map((id) => `#${id}`).join(',')})`
    );

    // 4. Product Entity
    const elemGuid = options.preserveGlobalIds
      ? el.globalId
      : deterministicIfcGuid(`ELEM:${el.globalId}`);
    // IFC2X3 não tem PredefinedType em IfcColumn/IfcBeam; em IFC4 o Revit usa esse campo
    // para classificar pilar e viga (sem ele aparece como "Outro").
    const predefinedByClass: Record<string, string> = {
      IFCSLAB: 'FLOOR',
      IFCCOLUMN: 'COLUMN',
      IFCBEAM: 'BEAM',
    };
    const extraPredefined =
      el.ifcClass === 'IFCSLAB'
        ? ',.FLOOR.'
        : options.targetSchema === 'IFC4'
          ? `,.${predefinedByClass[el.ifcClass] ?? 'NOTDEFINED'}.`
          : '';
    // D2 (modo Revit): nome Família:Tipo:Id, ObjectType Família:Tipo, e IfcXxxType ligado por IfcRelDefinesByType
    const revitFt: FamilyType | null = !options.revitMode
      ? null
      : el.role === 'COLUMN'
        ? columnFamilyType(el.profile)
        : el.role === 'BEAM'
          ? beamFamilyType(el.profile)
          : el.role === 'SLAB'
            ? slabFamilyType(el.extrusion.depthMeters)
            : null;
    const elemName = revitFt ? revitElementName(revitFt, el.expressId) : el.name;
    const elemObjectType = revitFt ? revitObjectType(revitFt) : el.objectType;
    const elemDescription = revitFt ? '$' : `'${encodeStepString(el.objectType)}'`;

    const elemOutId = b.add(
      el.ifcClass,
      `'${elemGuid}',#${ownerHistoryId},'${encodeStepString(elemName)}',${elemDescription},'${encodeStepString(
        elemObjectType
      )}',#${elemPlacementId},#${shapeDefId},$${extraPredefined}`
    );

    if (revitFt) {
      const typeClass =
        el.role === 'COLUMN' ? 'IFCCOLUMNTYPE' : el.role === 'BEAM' ? 'IFCBEAMTYPE' : 'IFCSLABTYPE';
      const typePredefined =
        el.role === 'COLUMN' ? '.COLUMN.' : el.role === 'BEAM' ? '.NOTDEFINED.' : '.FLOOR.';
      const typeId = ensureRevitType(revitFt, typeClass, typePredefined);
      b.add(
        'IFCRELDEFINESBYTYPE',
        `'${deterministicIfcGuid(`RELTYPE:${elemOutId}`)}',#${ownerHistoryId},$,$,(#${elemOutId}),#${typeId}`
      );
    }

    const previewLines = b.getLines().slice(previewStartIdx);
    elementStepPreviews.set(el.expressId, previewLines.slice(-8).join('\n'));

    // 5. PropertySets & Quantities
    if (options.emitCommonPropertySets) {
      const isExternalProp = { name: 'IsExternal', token: 'IFCBOOLEAN(.F.)' };
      const referenceProp = (ft: FamilyType | null) =>
        ft ? [{ name: 'Reference', token: `IFCLABEL('${encodeStepString(ft.type)}')` }] : [];
      if (el.role === 'COLUMN') {
        emitCommonPset(elemOutId, 'Pset_ColumnCommon', revitFt ? [isExternalProp, ...referenceProp(revitFt)] : []);
      } else if (el.role === 'BEAM') {
        const spanProp = {
          name: 'Span',
          token: `IFCLENGTHMEASURE(${fmt(el.extrusion.depthMeters * scaleOut)})`,
        };
        emitCommonPset(
          elemOutId,
          'Pset_BeamCommon',
          revitFt ? [spanProp, isExternalProp, ...referenceProp(revitFt)] : []
        );
      } else if (el.role === 'SLAB') {
        emitCommonPset(elemOutId, 'Pset_SlabCommon', [isExternalProp, ...referenceProp(revitFt)]);
      }
    }

    if (options.emitSlabQuantities && el.role === 'SLAB') {
      const polyArea = (pts: Point2D[]) => {
        let sum = 0;
        for (let i = 0; i < pts.length; i++) {
          const p1 = pts[i];
          const p2 = pts[(i + 1) % pts.length];
          sum += p1.x * p2.y - p2.x * p1.y;
        }
        return Math.abs(sum) / 2;
      };
      const outerPts = el.profile.outerPolygonMeters ?? [];
      const grossArea = polyArea(outerPts);
      const voidsArea = (el.profile.voidPolygonsMeters ?? []).reduce(
        (acc, vp) => acc + polyArea(vp),
        0
      );
      const netArea = Math.max(0.01, grossArea - voidsArea);
      let perim = 0;
      for (let i = 0; i < outerPts.length; i++) {
        const p1 = outerPts[i];
        const p2 = outerPts[(i + 1) % outerPts.length];
        perim += Math.hypot(p2.x - p1.x, p2.y - p1.y);
      }
      const qWidth = b.add(
        'IFCQUANTITYLENGTH',
        `'Width',$,$,${fmt(el.extrusion.depthMeters * scaleOut)}`
      );
      const qPerim = b.add('IFCQUANTITYLENGTH', `'Perimeter',$,$,${fmt(perim * scaleOut)}`);
      const qGross = b.add('IFCQUANTITYAREA', `'GrossArea',$,$,${fmt(grossArea)}`);
      const qNet = b.add('IFCQUANTITYAREA', `'NetArea',$,$,${fmt(netArea)}`);
      const qtoId = b.add(
        'IFCELEMENTQUANTITY',
        `'${deterministicIfcGuid(`QTO:SLAB:${elemOutId}`)}',#${ownerHistoryId},'Qto_SlabBaseQuantities',$,'BaseQuantities',(#${qWidth},#${qPerim},#${qGross},#${qNet})`
      );
      b.add(
        'IFCRELDEFINESBYPROPERTIES',
        `'${deterministicIfcGuid(`QTOREL:SLAB:${elemOutId}`)}',#${ownerHistoryId},$,$,(#${elemOutId}),#${qtoId}`
      );
    }

    if (options.preserveTqsPropertySets) {
      const emitPreservedPset = (
        psetName: string,
        props: Record<string, string | number | boolean | null>,
        scaleLengthKeys: string[]
      ) => {
        const entries = Object.entries(props);
        if (entries.length === 0) return;
        const propIds: number[] = [];
        for (const [k, v] of entries) {
          if (v === null) continue;
          let valToken = '';
          if (typeof v === 'boolean') {
            valToken = `IFCBOOLEAN(${v ? '.T.' : '.F.'})`;
          } else if (typeof v === 'number') {
            if (scaleLengthKeys.includes(k)) {
              // TQS length props are in model input length units -> normalize to output units
              const metersVal = v * model.units.lengthFactorToMeters;
              valToken = `IFCLENGTHMEASURE(${fmt(metersVal * scaleOut)})`;
            } else if (Number.isInteger(v)) {
              valToken = `IFCINTEGER(${v})`;
            } else {
              valToken = `IFCREAL(${fmt(v)})`;
            }
          } else {
            valToken = `IFCLABEL('${encodeStepString(String(v))}')`;
          }
          propIds.push(
            b.add('IFCPROPERTYSINGLEVALUE', `'${encodeStepString(k)}',$,${valToken},$`)
          );
        }
        if (propIds.length > 0) {
          const psId = b.add(
            'IFCPROPERTYSET',
            `'${deterministicIfcGuid(`TQS:${psetName}:${elemOutId}`)}',#${ownerHistoryId},'${encodeStepString(
              psetName
            )}',$,(${propIds.map((id) => `#${id}`).join(',')})`
          );
          b.add(
            'IFCRELDEFINESBYPROPERTIES',
            `'${deterministicIfcGuid(`TQSREL:${psetName}:${elemOutId}`)}',#${ownerHistoryId},$,$,(#${elemOutId}),#${psId}`
          );
        }
      };

      emitPreservedPset('Pset_TQS_Padrao', el.tqsPadrao, []);
      emitPreservedPset('Pset_TQS_Geometria', el.tqsGeometria, [
        'Dimensao_b1',
        'Dimensao_h1',
        'Perimetro',
        'Largura',
        'Altura',
        'Excentricidade',
        'Rebaixo',
      ]);
    }

    if (parentStoreyOutId !== undefined) {
      const list = elementsByOutStorey.get(parentStoreyOutId) ?? [];
      list.push(elemOutId);
      elementsByOutStorey.set(parentStoreyOutId, list);
    }

    allMaterialNames.add(el.materialName);
    if (el.role === 'SLAB') {
      const thickRoundedM = Math.max(0.05, Number(el.extrusion.depthMeters.toFixed(3)));
      const key = `${el.materialName}|${thickRoundedM.toFixed(3)}`;
      const entry = slabsByMatThickness.get(key) ?? {
        matName: el.materialName,
        thicknessMeters: thickRoundedM,
        slabOutIds: [],
      };
      entry.slabOutIds.push(elemOutId);
      slabsByMatThickness.set(key, entry);
    } else {
      const matList = nonSlabElementsByMaterial.get(el.materialName) ?? [];
      matList.push(elemOutId);
      nonSlabElementsByMaterial.set(el.materialName, matList);
    }
  }

  // Containment relations
  for (const [stId, eIds] of elementsByOutStorey.entries()) {
    b.add(
      'IFCRELCONTAINEDINSPATIALSTRUCTURE',
      `'${deterministicIfcGuid(`CONTAINED:${stId}`)}',#${ownerHistoryId},$,$,(${eIds
        .map((id) => `#${id}`)
        .join(',')}),#${stId}`
    );
  }

  // Material definitions
  const matIdMap = new Map<string, number>();
  for (const matName of allMaterialNames) {
    matIdMap.set(matName, b.add('IFCMATERIAL', `'${encodeStepString(matName)}'`));
  }

  // Direct material associations for Columns / Beams
  for (const [matName, eIds] of nonSlabElementsByMaterial.entries()) {
    const matId = matIdMap.get(matName)!;
    b.add(
      'IFCRELASSOCIATESMATERIAL',
      `'${deterministicIfcGuid(`MAT:${matName}`)}',#${ownerHistoryId},$,$,(${eIds
        .map((id) => `#${id}`)
        .join(',')}),#${matId}`
    );
  }

  // MaterialLayerSetUsage for Slabs so CYPECAD Lajes detects exact thickness (Espessura)
  for (const [key, group] of slabsByMatThickness.entries()) {
    const matId = matIdMap.get(group.matName)!;
    const thickOut = group.thicknessMeters * scaleOut;
    const thickCm = Math.round(group.thicknessMeters * 100);
    const layerId = b.add('IFCMATERIALLAYER', `#${matId},${fmt(thickOut)},$`);
    const layerSetId = b.add(
      'IFCMATERIALLAYERSET',
      `(#${layerId}),'${encodeStepString(`Laje ${thickCm}cm`)}'`
    );
    const usageId = b.add(
      'IFCMATERIALLAYERSETUSAGE',
      `#${layerSetId},.AXIS3.,.POSITIVE.,0.`
    );
    b.add(
      'IFCRELASSOCIATESMATERIAL',
      `'${deterministicIfcGuid(`MATLAYER:${key}`)}',#${ownerHistoryId},$,$,(${group.slabOutIds
        .map((id) => `#${id}`)
        .join(',')}),#${usageId}`
    );
  }

  const isoTime = new Date().toISOString().replace(/\.\d+Z$/, '');
  const headerLines = [
    'ISO-10303-21;',
    'HEADER;',
    `FILE_DESCRIPTION(('ViewDefinition [CoordinationView_V2.0]'),'2;1');`,
    `FILE_NAME('${encodeStepString(model.fileName.replace(/\.txt$/i, '_CYPECAD.ifc'))}','${isoTime}',('Engenharia Estrutural'),(''),'BIM Structural Interoperability Converter','TQS to CYPECAD SweptSolid Pipeline','');`,
    `FILE_SCHEMA(('${options.targetSchema}'));`,
    'ENDSEC;',
    'DATA;',
  ];

  const ifcContent = [...headerLines, ...b.getLines(), 'ENDSEC;', 'END-ISO-10303-21;', ''].join('\n');
  return { ifcContent, elementStepPreviews };
}
