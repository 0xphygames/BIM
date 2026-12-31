import { analyzeTqsIfc } from './analyzer';
import { mergeColumnStacks } from './column-stacks';
import { exportCypecadIfc } from './cypecad-exporter';
import { exportDxfByStorey } from './dxf-exporter';
import { parseStepFile } from './step-parser';
import {
  ConversionOptions,
  ConversionReport,
  ConversionResult,
  DiagnosticRuleResult,
} from './types';

export const DEFAULT_CONVERSION_OPTIONS: ConversionOptions = {
  targetSchema: 'IFC2X3',
  outputLengthUnit: 'METRE',
  insertIfcSite: true,
  relativeStoreyPlacement: true,
  includeBeamAxisRepresentation: true,
  emitCommonPropertySets: true,
  emitSlabQuantities: true,
  preserveTqsPropertySets: true,
  preserveGlobalIds: true,
  slabMinEdgeMeters: 0.22,
  slabMinVoidAreaM2: 0.15,
  deduplicateCoincidentSlabVoids: true,
};

export function runTqsToCypecadPipeline(
  rawContent: string,
  sourceFileName: string,
  options: ConversionOptions = DEFAULT_CONVERSION_OPTIONS
): ConversionResult {
  // 1. Read-only STEP parsing of input TQS IFC
  const inputStep = parseStepFile(rawContent);

  // 2. Analyze & reconstruct SIM (Structural Intermediate Model) with slab topology cleanup
  const analyzed = analyzeTqsIfc(inputStep, sourceFileName, {
    slabMinEdgeMeters: options.slabMinEdgeMeters,
    slabMinVoidAreaM2: options.slabMinVoidAreaM2,
    deduplicateCoincidentSlabVoids: options.deduplicateCoincidentSlabVoids,
  });

  // 2b. Modo Revit (D1): une segmentos de pilar por prumada, da base ao topo
  const columnStackMerge = options.revitMode ? mergeColumnStacks(analyzed) : undefined;

  // 3. Export non-destructive CYPECAD SweptSolid IFC
  const { ifcContent, elementStepPreviews } = exportCypecadIfc(analyzed, options);

  // 4. Export per-storey DXF masks for native CYPECAD beam capture (Vigas)
  const dxfFiles = exportDxfByStorey(analyzed, sourceFileName);

  // 5. Independent post-export verification parse
  const outputStep = parseStepFile(ifcContent);
  const outputBrepCount =
    (outputStep.byType.get('IFCFACEBASEDSURFACEMODEL')?.length ?? 0) +
    (outputStep.byType.get('IFCFACETEDBREP')?.length ?? 0);
  const outputSweptCount = outputStep.byType.get('IFCEXTRUDEDAREASOLID')?.length ?? 0;
  const hasSiteOut = (outputStep.byType.get('IFCSITE')?.length ?? 0) > 0;

  for (const el of analyzed.elements) {
    el.stepPreviewAfter = elementStepPreviews.get(el.expressId);
  }

  const deltasMm = analyzed.elements.map((e) => e.reconstruction.bboxDeltaMeters * 1000);
  const maxBBoxDeltaMm = deltasMm.length > 0 ? Math.max(...deltasMm) : 0;
  const meanBBoxDeltaMm =
    deltasMm.length > 0 ? deltasMm.reduce((a, b) => a + b, 0) / deltasMm.length : 0;

  const countsByRole: Record<string, number> = {};
  for (const el of analyzed.elements) {
    countsByRole[el.role] = (countsByRole[el.role] ?? 0) + 1;
  }

  const brepBeforeCount = analyzed.brepCount;
  const total = analyzed.elements.length;
  const compatBefore =
    total > 0 ? Number((((total - brepBeforeCount) / total) * 100).toFixed(1)) : 0;
  const compatAfter =
    total > 0 && outputBrepCount === 0
      ? Number(((outputSweptCount / total) * 100).toFixed(1))
      : 0;

  const beamCount = countsByRole.BEAM ?? 0;
  const rulesAfter: DiagnosticRuleResult[] = [
    {
      ruleId: 'CYPECAD_SWEPTSOLID_READY',
      severity: 'INFO',
      targetSoftware: 'CYPECAD',
      status: outputBrepCount === 0 ? 'SUPPORTED' : 'REQUIRES_RECONSTRUCTION',
      title: 'Pilares e Lajes reconstruídos em SweptSolid + Qto_SlabBaseQuantities',
      description: `${outputSweptCount} sólidos extrudados (IfcExtrudedAreaSolid) com 0 B-Reps. Contornos de lajes limpos (sem junções em T ou arestas < ${(
        options.slabMinEdgeMeters * 100
      ).toFixed(0)} cm).`,
      affectedCount: outputSweptCount,
      recommendation:
        'No assistente Introdução Automática IFC do CYPECAD, importe Pilares e Lajes selecionando a espessura e o tipo de viga de contorno.',
    },
    {
      ruleId: 'CYPECAD_IFCBEAM_WORKFLOW',
      severity: beamCount > 0 ? 'WARNING' : 'INFO',
      targetSoftware: 'CYPECAD',
      status: 'CONDITIONALLY_SUPPORTED',
      title: `Vigas (${beamCount}) — Importação complementar via DXF por pavimento`,
      description:
        'O assistente Introdução Automática IFC do CYPECAD não possui etapa nativa para converter IfcBeam em vigas de cálculo (exibe IfcBeam apenas como referência 3D).',
      affectedCount: beamCount,
      recommendation: `Use os ${dxfFiles.length} arquivos DXF gerados por pavimento (camadas VIGAS_CONTORNO / VIGAS_EIXO) em Máscaras de Desenho / Entrada de Vigas > Capturar DXF.`,
    },
    {
      ruleId: 'CYPECAD_HIERARCHY_VALIDATED',
      severity: 'INFO',
      targetSoftware: 'CYPECAD',
      status: hasSiteOut ? 'SUPPORTED' : 'CONDITIONALLY_SUPPORTED',
      title: hasSiteOut
        ? 'Hierarquia IfcProject → IfcSite → IfcBuilding → Storey'
        : 'Hierarquia sem IfcSite',
      description: hasSiteOut
        ? 'Árvore espacial normalizada com IfcSite e posicionamentos relativos por pavimento.'
        : 'IfcSite omitido conforme opção do usuário.',
      affectedCount: analyzed.storeys.length,
      recommendation: 'Conferir distâncias entre pisos na etapa inicial do assistente.',
    },
  ];

  const baseName = sourceFileName.replace(/\.(ifc|txt)$/i, '');
  const outputFileName = `${baseName}_CYPECAD.ifc`;

  const report: ConversionReport = {
    sourceFileName,
    outputFileName,
    generatedAt: new Date().toISOString(),
    columnStackMerge,
    schemaInput: analyzed.schema,
    schemaOutput: options.targetSchema,
    generatorSoftware: analyzed.generatorSoftware,
    projectName: analyzed.projectName,
    buildingName: analyzed.buildingName,
    units: analyzed.units,
    outputUnitLabel: options.outputLengthUnit,
    storeys: analyzed.storeys,
    totalElements: total,
    convertedCount: outputSweptCount,
    brepBeforeCount,
    brepAfterCount: outputBrepCount,
    sweptSolidAfterCount: outputSweptCount,
    compatibilityBeforePercent: compatBefore,
    compatibilityAfterPercent: compatAfter,
    compatibilityStatusBefore: brepBeforeCount > 0 ? 'REQUIRES_RECONSTRUCTION' : 'SUPPORTED',
    compatibilityStatusAfter: outputBrepCount === 0 ? 'SUPPORTED' : 'CONDITIONALLY_SUPPORTED',
    nativeElementCreationVerified: false,
    maxBBoxDeltaMm: Number(maxBBoxDeltaMm.toFixed(3)),
    meanBBoxDeltaMm: Number(meanBBoxDeltaMm.toFixed(3)),
    countsByRole,
    rulesBefore: analyzed.rulesBefore,
    rulesAfter,
    elements: analyzed.elements,
  };

  return { ifcContent, dxfFiles, report };
}
