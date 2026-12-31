import type { AnalyzedIfcModel } from './analyzer';

// D1 — Une segmentos de pilar empilhados na mesma posição em planta.
// O TQS exporta um IfcColumn por pavimento; o Revit mostra cada trecho separado.
// Cada prumada contínua (mesma posição, mesma seção, mesmo material, trechos contíguos)
// vira um único pilar da base ao topo. Mantém o GlobalId e o nome do trecho inferior.
// Opera apenas sobre o modelo em memória: o IFC de entrada não é alterado.
// Só trata pilares verticais (eixo local = +Z e extrusão = +Z); os demais ficam intactos.

export interface ColumnStackReport {
  segmentsBefore: number;
  columnsAfter: number;
  mergedGroups: number;
  removedGlobalIds: string[];
  volumeBeforeM3: number;
  volumeAfterM3: number;
}

const CONTIGUITY_TOL_M = 0.01;

function sectionArea(p: AnalyzedIfcModel['elements'][number]['profile']): number {
  if (p.kind === 'RECTANGLE') return (p.xDimMeters ?? 0) * (p.yDimMeters ?? 0);
  if (p.kind === 'CIRCLE') return Math.PI * (p.radiusMeters ?? 0) ** 2;
  return 0;
}

function sectionKey(p: AnalyzedIfcModel['elements'][number]['profile']): string {
  const f = (v: number | undefined) => (v ?? 0).toFixed(3);
  return `${p.kind}:${f(p.xDimMeters)}:${f(p.yDimMeters)}:${f(p.radiusMeters)}`;
}

export function mergeColumnStacks(model: AnalyzedIfcModel): ColumnStackReport {
  const storeyZ = new Map<number, number>();
  for (const s of model.storeys) storeyZ.set(s.expressId, s.elevationMeters);
  const zOfStorey = (id: number | null) => (id !== null ? storeyZ.get(id) ?? 0 : 0);

  const columns = model.elements.filter((e) => e.role === 'COLUMN');
  const volumeBefore = columns.reduce((acc, c) => acc + sectionArea(c.profile) * c.extrusion.depthMeters, 0);

  type Seg = {
    el: (typeof columns)[number];
    baseAbs: number;
    topAbs: number;
    x: number;
    y: number;
  };

  const groups = new Map<string, Seg[]>();
  for (const el of columns) {
    const vertical =
      el.extrusion.localAxis.z > 1 - 1e-6 && el.extrusion.solidAxis.z > 1 - 1e-6;
    if (!vertical) continue;
    const o = el.extrusion.localOriginMeters;
    const baseAbs = zOfStorey(el.storeyExpressId) + o.z;
    const seg: Seg = {
      el,
      baseAbs,
      topAbs: baseAbs + el.extrusion.depthMeters,
      x: o.x,
      y: o.y,
    };
    const key = `${o.x.toFixed(2)}|${o.y.toFixed(2)}|${sectionKey(el.profile)}|${el.materialName}`;
    groups.set(key, [...(groups.get(key) ?? []), seg]);
  }

  const removed = new Set<number>();
  const removedGlobalIds: string[] = [];
  let mergedGroups = 0;

  const flush = (chain: Seg[]) => {
    if (chain.length < 2) return;
    const first = chain[0];
    const last = chain[chain.length - 1];
    const sz = zOfStorey(first.el.storeyExpressId);
    first.el.extrusion.depthMeters = last.topAbs - first.baseAbs;
    first.el.extrusion.localOriginMeters = { x: first.x, y: first.y, z: first.baseAbs - sz };
    for (const s of chain.slice(1)) {
      removed.add(s.el.expressId);
      removedGlobalIds.push(s.el.globalId);
    }
    mergedGroups++;
  };

  for (const g of groups.values()) {
    if (g.length < 2) continue;
    g.sort((a, b) => a.baseAbs - b.baseAbs);
    let chain: Seg[] = [g[0]];
    for (let i = 1; i < g.length; i++) {
      const prev = chain[chain.length - 1];
      if (Math.abs(g[i].baseAbs - prev.topAbs) <= CONTIGUITY_TOL_M) {
        chain.push(g[i]);
      } else {
        flush(chain);
        chain = [g[i]];
      }
    }
    flush(chain);
  }

  model.elements = model.elements.filter((e) => !removed.has(e.expressId));

  const remaining = model.elements.filter((e) => e.role === 'COLUMN');
  const volumeAfter = remaining.reduce((acc, c) => acc + sectionArea(c.profile) * c.extrusion.depthMeters, 0);
  return {
    segmentsBefore: columns.length,
    columnsAfter: remaining.length,
    mergedGroups,
    removedGlobalIds,
    volumeBeforeM3: volumeBefore,
    volumeAfterM3: volumeAfter,
  };
}
