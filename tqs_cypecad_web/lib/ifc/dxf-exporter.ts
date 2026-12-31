import { AnalyzedIfcModel } from './analyzer';
import { GeneratedDxfFile, Point2D, SIMElement } from './types';

function dxfNum(n: number): string {
  return Number(n.toFixed(4)).toString();
}

function sanitizeLayerText(text: string): string {
  return text.replace(/[^\x20-\x7E]/g, (ch) => {
    const map: Record<string, string> = {
      É: 'E',
      Á: 'A',
      Ó: 'O',
      Ç: 'C',
      Ã: 'A',
      Õ: 'O',
      Ú: 'U',
      Í: 'I',
    };
    return map[ch.toUpperCase()] ?? '_';
  });
}

function buildLayerTable(layers: { name: string; color: number }[]): string {
  const out: string[] = [
    '0',
    'TABLE',
    '2',
    'LAYER',
    '70',
    String(layers.length),
  ];
  for (const l of layers) {
    out.push(
      '0',
      'LAYER',
      '2',
      l.name,
      '70',
      '0',
      '62',
      String(l.color),
      '6',
      'CONTINUOUS'
    );
  }
  out.push('0', 'ENDTAB');
  return out.join('\n');
}

function dxfLwPolyline(layer: string, pts: Point2D[], closed = true): string {
  if (pts.length < 2) return '';
  const lines = [
    '0',
    'LWPOLYLINE',
    '8',
    layer,
    '90',
    String(pts.length),
    '70',
    closed ? '1' : '0',
  ];
  for (const p of pts) {
    lines.push('10', dxfNum(p.x), '20', dxfNum(p.y));
  }
  return lines.join('\n');
}

function dxfLine(layer: string, x1: number, y1: number, x2: number, y2: number): string {
  return [
    '0',
    'LINE',
    '8',
    layer,
    '10',
    dxfNum(x1),
    '20',
    dxfNum(y1),
    '30',
    '0.0',
    '11',
    dxfNum(x2),
    '21',
    dxfNum(y2),
    '31',
    '0.0',
  ].join('\n');
}

function dxfCircle(layer: string, cx: number, cy: number, radius: number): string {
  return [
    '0',
    'CIRCLE',
    '8',
    layer,
    '10',
    dxfNum(cx),
    '20',
    dxfNum(cy),
    '30',
    '0.0',
    '40',
    dxfNum(radius),
  ].join('\n');
}

function dxfText(
  layer: string,
  x: number,
  y: number,
  height: number,
  angleDeg: number,
  text: string
): string {
  return [
    '0',
    'TEXT',
    '8',
    layer,
    '10',
    dxfNum(x),
    '20',
    dxfNum(y),
    '30',
    '0.0',
    '40',
    dxfNum(height),
    '50',
    dxfNum(angleDeg),
    '1',
    sanitizeLayerText(text),
  ].join('\n');
}

function getWorldPolygon(el: SIMElement): Point2D[] {
  const ox = el.extrusion.localOriginMeters.x;
  const oy = el.extrusion.localOriginMeters.y;
  const ux = el.extrusion.localRefDirection.x;
  const uy = el.extrusion.localRefDirection.y;
  const vx = -uy;
  const vy = ux;

  if (el.role === 'COLUMN' && el.profile.kind === 'RECTANGLE') {
    const hx = (el.profile.xDimMeters ?? 0.2) / 2;
    const hy = (el.profile.yDimMeters ?? 0.2) / 2;
    return [
      { x: ox - hx * ux - hy * vx, y: oy - hx * uy - hy * vy },
      { x: ox + hx * ux - hy * vx, y: oy + hx * uy - hy * vy },
      { x: ox + hx * ux + hy * vx, y: oy + hx * uy + hy * vy },
      { x: ox - hx * ux + hy * vx, y: oy - hx * uy + hy * vy },
    ];
  }

  if (el.role === 'BEAM' && el.profile.kind === 'RECTANGLE') {
    const len = el.extrusion.depthMeters;
    const hw = (el.profile.xDimMeters ?? 0.14) / 2;
    return [
      { x: ox - hw * vx, y: oy - hw * vy },
      { x: ox + len * ux - hw * vx, y: oy + len * uy - hw * vy },
      { x: ox + len * ux + hw * vx, y: oy + len * uy + hw * vy },
      { x: ox + hw * vx, y: oy + hw * vy },
    ];
  }

  if (el.profile.outerPolygonMeters) {
    return el.profile.outerPolygonMeters.map((p) => ({
      x: ox + p.x * ux + p.y * vx,
      y: oy + p.x * uy + p.y * vy,
    }));
  }

  return el.originalPlanPolygonMeters;
}

function mergeCollinearBeamAxes(
  beams: SIMElement[],
  columns: SIMElement[]
): { p0: Point2D; p1: Point2D }[] {
  interface BeamSeg {
    ux: number;
    uy: number;
    v: number;
    t0: number;
    t1: number;
  }

  const segs: BeamSeg[] = [];
  for (const b of beams) {
    const ax = b.extrusion.axisWorldMeters;
    if (!ax) continue;
    const [a, c] = ax;
    const dx = c.x - a.x;
    const dy = c.y - a.y;
    const len = Math.hypot(dx, dy);
    if (len < 1e-4) continue;
    let ux = dx / len;
    let uy = dy / len;
    if (ux < -1e-6 || (Math.abs(ux) <= 1e-6 && uy < 0)) {
      ux = -ux;
      uy = -uy;
    }
    const nx = -uy;
    const ny = ux;
    const tA = a.x * ux + a.y * uy;
    const tC = c.x * ux + c.y * uy;
    const v = ((a.x + c.x) / 2) * nx + ((a.y + c.y) / 2) * ny;
    segs.push({
      ux,
      uy,
      v,
      t0: Math.min(tA, tC),
      t1: Math.max(tA, tC),
    });
  }

  // Group collinear segments
  const groups: { ux: number; uy: number; vAvg: number; items: BeamSeg[] }[] = [];
  for (const seg of segs) {
    let matched: (typeof groups)[number] | null = null;
    for (const g of groups) {
      const dot = g.ux * seg.ux + g.uy * seg.uy;
      if (dot > 0.999 && Math.abs(g.vAvg - seg.v) < 0.06) {
        matched = g;
        break;
      }
    }
    if (matched) {
      matched.items.push(seg);
      matched.vAvg =
        matched.items.reduce((acc, s) => acc + s.v, 0) / matched.items.length;
    } else {
      groups.push({ ux: seg.ux, uy: seg.uy, vAvg: seg.v, items: [seg] });
    }
  }

  const colCenters = columns.map((col) => ({
    x: col.extrusion.localOriginMeters.x,
    y: col.extrusion.localOriginMeters.y,
  }));

  const mergedLines: { p0: Point2D; p1: Point2D }[] = [];

  for (const g of groups) {
    const nx = -g.uy;
    const ny = g.ux;
    const colsOnLine = colCenters
      .map((c) => ({
        u: c.x * g.ux + c.y * g.uy,
        v: c.x * nx + c.y * ny,
      }))
      .filter((c) => Math.abs(c.v - g.vAvg) < 0.45)
      .map((c) => c.u);

    const sorted = [...g.items].sort((a, b) => a.t0 - b.t0);
    const intervals: { t0: number; t1: number }[] = [];

    for (const s of sorted) {
      let s0 = s.t0;
      let s1 = s.t1;
      // Snap ends to nearby column centers along the beam axis so CYPECAD Captura nodes meet pillars
      for (const uCol of colsOnLine) {
        if (Math.abs(uCol - s0) < 0.45 && uCol < s0) s0 = uCol;
        if (Math.abs(uCol - s1) < 0.45 && uCol > s1) s1 = uCol;
      }

      const last = intervals[intervals.length - 1];
      if (!last) {
        intervals.push({ t0: s0, t1: s1 });
        continue;
      }
      const gap = s0 - last.t1;
      const bridgedByColumn =
        gap <= 1.6 &&
        colsOnLine.some((uCol) => uCol >= last.t1 - 0.15 && uCol <= s0 + 0.15);

      if (gap <= 0.18 || bridgedByColumn) {
        last.t1 = Math.max(last.t1, s1);
      } else {
        intervals.push({ t0: s0, t1: s1 });
      }
    }

    for (const iv of intervals) {
      if (iv.t1 - iv.t0 < 0.05) continue;
      mergedLines.push({
        p0: { x: iv.t0 * g.ux + g.vAvg * nx, y: iv.t0 * g.uy + g.vAvg * ny },
        p1: { x: iv.t1 * g.ux + g.vAvg * nx, y: iv.t1 * g.uy + g.vAvg * ny },
      });
    }
  }

  return mergedLines;
}

export function exportDxfByStorey(
  model: AnalyzedIfcModel,
  sourceFileName: string
): GeneratedDxfFile[] {
  const baseName = sourceFileName.replace(/\.(ifc|txt)$/i, '');
  const dxfFiles: GeneratedDxfFile[] = [];

  const layers = [
    { name: 'VIGAS_EIXO_CONTINUO', color: 3 },
    { name: 'VIGAS_CONTORNO', color: 5 },
    { name: 'VIGAS_EIXO', color: 2 },
    { name: 'VIGAS_TEXTO', color: 7 },
    { name: 'PILARES', color: 1 },
    { name: 'LAJES_CONTORNO', color: 8 },
  ];

  for (const st of model.storeys) {
    const elems = model.elements.filter((e) => e.storeyName === st.name);
    if (elems.length === 0) continue;

    const entities: string[] = [];
    let beamCount = 0;
    let columnCount = 0;
    let slabCount = 0;

    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;

    const storeyBeams = elems.filter((e) => e.role === 'BEAM');
    const storeyCols = elems.filter((e) => e.role === 'COLUMN');
    const continuousAxes = mergeCollinearBeamAxes(storeyBeams, storeyCols);
    for (const ax of continuousAxes) {
      entities.push(dxfLine('VIGAS_EIXO_CONTINUO', ax.p0.x, ax.p0.y, ax.p1.x, ax.p1.y));
    }

    for (const el of elems) {
      minX = Math.min(minX, el.worldBBoxMeters.minX);
      minY = Math.min(minY, el.worldBBoxMeters.minY);
      maxX = Math.max(maxX, el.worldBBoxMeters.maxX);
      maxY = Math.max(maxY, el.worldBBoxMeters.maxY);

      if (el.role === 'BEAM') {
        beamCount++;
        const poly = getWorldPolygon(el);
        entities.push(dxfLwPolyline('VIGAS_CONTORNO', poly, true));

        if (el.extrusion.axisWorldMeters) {
          const [p0, p1] = el.extrusion.axisWorldMeters;
          entities.push(dxfLine('VIGAS_EIXO', p0.x, p0.y, p1.x, p1.y));
          const mx = (p0.x + p1.x) / 2;
          const my = (p0.y + p1.y) / 2;
          let angleDeg = (Math.atan2(p1.y - p0.y, p1.x - p0.x) * 180) / Math.PI;
          if (angleDeg > 90 || angleDeg <= -90) angleDeg += 180;
          const bCm = Math.round((el.profile.xDimMeters ?? 0.14) * 100);
          const hCm = Math.round((el.profile.yDimMeters ?? 0.4) * 100);
          entities.push(dxfText('VIGAS_TEXTO', mx, my, 0.12, angleDeg, `${el.name} (${bCm}x${hCm})`));
        }
      } else if (el.role === 'COLUMN') {
        columnCount++;
        if (el.profile.kind === 'CIRCLE') {
          entities.push(
            dxfCircle(
              'PILARES',
              el.extrusion.localOriginMeters.x,
              el.extrusion.localOriginMeters.y,
              el.profile.radiusMeters ?? 0.2
            )
          );
        } else {
          entities.push(dxfLwPolyline('PILARES', getWorldPolygon(el), true));
        }
      } else if (el.role === 'SLAB') {
        slabCount++;
        const ox = el.extrusion.localOriginMeters.x;
        const oy = el.extrusion.localOriginMeters.y;
        const outer = (el.profile.outerPolygonMeters ?? []).map((p) => ({
          x: ox + p.x,
          y: oy + p.y,
        }));
        entities.push(dxfLwPolyline('LAJES_CONTORNO', outer, true));
        for (const vp of el.profile.voidPolygonsMeters ?? []) {
          entities.push(
            dxfLwPolyline(
              'LAJES_CONTORNO',
              vp.map((p) => ({ x: ox + p.x, y: oy + p.y })),
              true
            )
          );
        }
      }
    }

    const header = [
      '0',
      'SECTION',
      '2',
      'HEADER',
      '9',
      '$ACADVER',
      '1',
      'AC1015',
      '9',
      '$INSUNITS',
      '70',
      '6', // Metres
      '9',
      '$EXTMIN',
      '10',
      dxfNum(Number.isFinite(minX) ? minX : 0),
      '20',
      dxfNum(Number.isFinite(minY) ? minY : 0),
      '30',
      '0.0',
      '9',
      '$EXTMAX',
      '10',
      dxfNum(Number.isFinite(maxX) ? maxX : 0),
      '20',
      dxfNum(Number.isFinite(maxY) ? maxY : 0),
      '30',
      '0.0',
      '0',
      'ENDSEC',
    ].join('\n');

    const tables = ['0', 'SECTION', '2', 'TABLES', buildLayerTable(layers), '0', 'ENDSEC'].join(
      '\n'
    );
    const entitiesSection = ['0', 'SECTION', '2', 'ENTITIES', ...entities, '0', 'ENDSEC'].join(
      '\n'
    );
    const content = [header, tables, entitiesSection, '0', 'EOF', ''].join('\n');

    const safeStorey = sanitizeLayerText(st.name).replace(/\s+/g, '_');
    dxfFiles.push({
      storeyName: st.name,
      fileName: `${baseName}_${safeStorey}_VIGAS_CYPECAD.dxf`,
      content,
      beamCount,
      columnCount,
      slabCount,
    });
  }

  return dxfFiles;
}
