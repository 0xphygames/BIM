import {
  BoundingBox3D,
  ExtrusionParameters,
  ParametricProfile,
  Point2D,
  Point3D,
  ReconstructionMetrics,
  StructuralRole,
} from './types';
import {
  StepEntity,
  StepFile,
  parseNumberList,
  parseRef,
  parseRefList,
  splitStepArgs,
} from './step-parser';

interface ExtractedFace {
  outer: Point3D[];
  voids: Point3D[][];
  normal: Point3D;
  area: number;
  avgZ: number;
}

interface PlacementMatrix {
  origin: Point3D;
  xAxis: Point3D;
  yAxis: Point3D;
  zAxis: Point3D;
}

function add3(a: Point3D, b: Point3D): Point3D {
  return { x: a.x + b.x, y: a.y + b.y, z: a.z + b.z };
}

function sub3(a: Point3D, b: Point3D): Point3D {
  return { x: a.x - b.x, y: a.y - b.y, z: a.z - b.z };
}

function cross3(a: Point3D, b: Point3D): Point3D {
  return {
    x: a.y * b.z - a.z * b.y,
    y: a.z * b.x - a.x * b.z,
    z: a.x * b.y - a.y * b.x,
  };
}

function norm3(v: Point3D): Point3D {
  const len = Math.hypot(v.x, v.y, v.z);
  if (len < 1e-12) return { x: 0, y: 0, z: 1 };
  return { x: v.x / len, y: v.y / len, z: v.z / len };
}

function transformPoint(m: PlacementMatrix, p: Point3D): Point3D {
  return {
    x: m.origin.x + p.x * m.xAxis.x + p.y * m.yAxis.x + p.z * m.zAxis.x,
    y: m.origin.y + p.x * m.xAxis.y + p.y * m.yAxis.y + p.z * m.zAxis.y,
    z: m.origin.z + p.x * m.xAxis.z + p.y * m.yAxis.z + p.z * m.zAxis.z,
  };
}

function identityMatrix(): PlacementMatrix {
  return {
    origin: { x: 0, y: 0, z: 0 },
    xAxis: { x: 1, y: 0, z: 0 },
    yAxis: { x: 0, y: 1, z: 0 },
    zAxis: { x: 0, y: 0, z: 1 },
  };
}

function getCartesianPoint(step: StepFile, id: number | null, scale: number): Point3D {
  if (id === null) return { x: 0, y: 0, z: 0 };
  const ent = step.entities.get(id);
  if (!ent || ent.type !== 'IFCCARTESIANPOINT') return { x: 0, y: 0, z: 0 };
  const args = splitStepArgs(ent.rawArgs);
  const nums = parseNumberList(args[0]);
  return {
    x: (nums[0] ?? 0) * scale,
    y: (nums[1] ?? 0) * scale,
    z: (nums[2] ?? 0) * scale,
  };
}

function getDirection(step: StepFile, id: number | null, fallback: Point3D): Point3D {
  if (id === null) return fallback;
  const ent = step.entities.get(id);
  if (!ent || ent.type !== 'IFCDIRECTION') return fallback;
  const args = splitStepArgs(ent.rawArgs);
  const nums = parseNumberList(args[0]);
  return norm3({ x: nums[0] ?? fallback.x, y: nums[1] ?? fallback.y, z: nums[2] ?? fallback.z });
}

function getAxis2Placement3D(step: StepFile, id: number | null, scale: number): PlacementMatrix {
  if (id === null) return identityMatrix();
  const ent = step.entities.get(id);
  if (!ent || ent.type !== 'IFCAXIS2PLACEMENT3D') return identityMatrix();
  const args = splitStepArgs(ent.rawArgs);
  const origin = getCartesianPoint(step, parseRef(args[0]), scale);
  const zAxis = getDirection(step, parseRef(args[1]), { x: 0, y: 0, z: 1 });
  let xAxis = getDirection(step, parseRef(args[2]), { x: 1, y: 0, z: 0 });
  // Ensure orthogonality
  const dotXZ = xAxis.x * zAxis.x + xAxis.y * zAxis.y + xAxis.z * zAxis.z;
  xAxis = norm3({
    x: xAxis.x - dotXZ * zAxis.x,
    y: xAxis.y - dotXZ * zAxis.y,
    z: xAxis.z - dotXZ * zAxis.z,
  });
  const yAxis = norm3(cross3(zAxis, xAxis));
  return { origin, xAxis, yAxis, zAxis };
}

export function resolveLocalPlacement(
  step: StepFile,
  placementId: number | null,
  scale: number,
  visited = new Set<number>()
): PlacementMatrix {
  if (placementId === null || visited.has(placementId)) return identityMatrix();
  visited.add(placementId);
  const ent = step.entities.get(placementId);
  if (!ent || ent.type !== 'IFCLOCALPLACEMENT') return identityMatrix();
  const args = splitStepArgs(ent.rawArgs);
  const parentId = parseRef(args[0]);
  const relId = parseRef(args[1]);
  const local = getAxis2Placement3D(step, relId, scale);
  if (parentId === null) return local;

  const parent = resolveLocalPlacement(step, parentId, scale, visited);
  return {
    origin: transformPoint(parent, local.origin),
    xAxis: norm3({
      x: local.xAxis.x * parent.xAxis.x + local.xAxis.y * parent.yAxis.x + local.xAxis.z * parent.zAxis.x,
      y: local.xAxis.x * parent.xAxis.y + local.xAxis.y * parent.yAxis.y + local.xAxis.z * parent.zAxis.y,
      z: local.xAxis.x * parent.xAxis.z + local.xAxis.y * parent.yAxis.z + local.xAxis.z * parent.zAxis.z,
    }),
    yAxis: norm3({
      x: local.yAxis.x * parent.xAxis.x + local.yAxis.y * parent.yAxis.x + local.yAxis.z * parent.zAxis.x,
      y: local.yAxis.x * parent.xAxis.y + local.yAxis.y * parent.yAxis.y + local.yAxis.z * parent.zAxis.y,
      z: local.yAxis.x * parent.xAxis.z + local.yAxis.y * parent.yAxis.z + local.yAxis.z * parent.zAxis.z,
    }),
    zAxis: norm3({
      x: local.zAxis.x * parent.xAxis.x + local.zAxis.y * parent.yAxis.x + local.zAxis.z * parent.zAxis.x,
      y: local.zAxis.x * parent.xAxis.y + local.zAxis.y * parent.yAxis.y + local.zAxis.z * parent.zAxis.y,
      z: local.zAxis.x * parent.xAxis.z + local.zAxis.y * parent.yAxis.z + local.zAxis.z * parent.zAxis.z,
    }),
  };
}

function computePolygonNormalAndArea(pts: Point3D[]): { normal: Point3D; area: number } {
  if (pts.length < 3) return { normal: { x: 0, y: 0, z: 1 }, area: 0 };
  let nx = 0;
  let ny = 0;
  let nz = 0;
  for (let i = 0; i < pts.length; i++) {
    const a = pts[i];
    const b = pts[(i + 1) % pts.length];
    nx += (a.y - b.y) * (a.z + b.z);
    ny += (a.z - b.z) * (a.x + b.x);
    nz += (a.x - b.x) * (a.y + b.y);
  }
  const mag = Math.hypot(nx, ny, nz);
  if (mag < 1e-12) return { normal: { x: 0, y: 0, z: 1 }, area: 0 };
  return {
    normal: { x: nx / mag, y: ny / mag, z: nz / mag },
    area: mag / 2,
  };
}

function deduplicateLoop2D(pts: Point2D[], tol = 1e-5): Point2D[] {
  const out: Point2D[] = [];
  for (const p of pts) {
    const prev = out[out.length - 1];
    if (!prev || Math.hypot(p.x - prev.x, p.y - prev.y) > tol) {
      out.push(p);
    }
  }
  if (out.length > 2 && Math.hypot(out[0].x - out[out.length - 1].x, out[0].y - out[out.length - 1].y) <= tol) {
    out.pop();
  }
  return out;
}

function signedArea2D(poly: Point2D[]): number {
  let area = 0;
  for (let i = 0; i < poly.length; i++) {
    const a = poly[i];
    const b = poly[(i + 1) % poly.length];
    area += a.x * b.y - b.x * a.y;
  }
  return area / 2;
}

function ensureCCW(poly: Point2D[]): Point2D[] {
  return signedArea2D(poly) < 0 ? [...poly].reverse() : poly;
}

function convexHull2D(points: Point2D[]): Point2D[] {
  if (points.length <= 3) return deduplicateLoop2D(points);
  const sorted = [...points].sort((a, b) => (a.x === b.x ? a.y - b.y : a.x - b.x));
  const unique: Point2D[] = [];
  for (const p of sorted) {
    const last = unique[unique.length - 1];
    if (!last || Math.hypot(p.x - last.x, p.y - last.y) > 1e-6) {
      unique.push(p);
    }
  }
  if (unique.length <= 2) return unique;

  const cross = (o: Point2D, a: Point2D, b: Point2D) =>
    (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x);

  const lower: Point2D[] = [];
  for (const p of unique) {
    while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], p) <= 0) {
      lower.pop();
    }
    lower.push(p);
  }
  const upper: Point2D[] = [];
  for (let i = unique.length - 1; i >= 0; i--) {
    const p = unique[i];
    while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], p) <= 0) {
      upper.pop();
    }
    upper.push(p);
  }
  lower.pop();
  upper.pop();
  return lower.concat(upper);
}

interface OBB2D {
  center: Point2D;
  uAxis: Point2D;
  vAxis: Point2D;
  uLen: number;
  vLen: number;
  area: number;
}

/**
 * Compute minimum-area Oriented Bounding Box of a 2D point cloud using Rotating Calipers over its convex hull.
 */
function computeOBB2D(points: Point2D[], preferredWidth?: number): OBB2D {
  const hull = convexHull2D(points);
  if (hull.length < 2) {
    const p = hull[0] ?? { x: 0, y: 0 };
    return {
      center: p,
      uAxis: { x: 1, y: 0 },
      vAxis: { x: 0, y: 1 },
      uLen: 0,
      vLen: 0,
      area: 0,
    };
  }

  let best: OBB2D | null = null;
  let bestScore = Infinity;

  for (let i = 0; i < hull.length; i++) {
    const a = hull[i];
    const b = hull[(i + 1) % hull.length];
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const edgeLen = Math.hypot(dx, dy);
    if (edgeLen < 1e-8) continue;

    const ux = dx / edgeLen;
    const uy = dy / edgeLen;
    const vx = -uy;
    const vy = ux;

    let minU = Infinity;
    let maxU = -Infinity;
    let minV = Infinity;
    let maxV = -Infinity;

    for (const p of hull) {
      const u = p.x * ux + p.y * uy;
      const v = p.x * vx + p.y * vy;
      if (u < minU) minU = u;
      if (u > maxU) maxU = u;
      if (v < minV) minV = v;
      if (v > maxV) maxV = v;
    }

    const uLen = maxU - minU;
    const vLen = maxV - minV;
    const area = uLen * vLen;

    // If preferredWidth is known (e.g., beam Largura), strongly prefer boxes whose width matches preferredWidth
    let score = area;
    if (preferredWidth && preferredWidth > 0) {
      const widthDiff = Math.min(Math.abs(vLen - preferredWidth), Math.abs(uLen - preferredWidth));
      score = area + widthDiff * widthDiff * 10;
    }

    if (score < bestScore) {
      bestScore = score;
      const midU = (minU + maxU) / 2;
      const midV = (minV + maxV) / 2;
      best = {
        center: {
          x: midU * ux + midV * vx,
          y: midU * uy + midV * vy,
        },
        uAxis: { x: ux, y: uy },
        vAxis: { x: vx, y: vy },
        uLen,
        vLen,
        area,
      };
    }
  }

  return (
    best ?? {
      center: hull[0],
      uAxis: { x: 1, y: 0 },
      vAxis: { x: 0, y: 1 },
      uLen: 0,
      vLen: 0,
      area: 0,
    }
  );
}

function extractBRepFaces(
  step: StepFile,
  itemId: number,
  placement: PlacementMatrix,
  scale: number
): ExtractedFace[] {
  const faces: ExtractedFace[] = [];
  const item = step.entities.get(itemId);
  if (!item) return faces;

  const faceSetIds: number[] = [];
  const collectFaceSets = (ent: StepEntity) => {
    const args = splitStepArgs(ent.rawArgs);
    if (ent.type === 'IFCFACEBASEDSURFACEMODEL') {
      faceSetIds.push(...parseRefList(args[0]));
    } else if (ent.type === 'IFCFACETEDBREP') {
      const shellId = parseRef(args[0]);
      if (shellId !== null) faceSetIds.push(shellId);
    } else if (ent.type === 'IFCSHELLBASEDSURFACEMODEL') {
      faceSetIds.push(...parseRefList(args[0]));
    }
  };
  collectFaceSets(item);

  for (const fsId of faceSetIds) {
    const fsEnt = step.entities.get(fsId);
    if (!fsEnt) continue;
    const fsArgs = splitStepArgs(fsEnt.rawArgs);
    const faceIds = parseRefList(fsArgs[0]);

    for (const faceId of faceIds) {
      const faceEnt = step.entities.get(faceId);
      if (!faceEnt || faceEnt.type !== 'IFCFACE') continue;
      const faceArgs = splitStepArgs(faceEnt.rawArgs);
      const boundIds = parseRefList(faceArgs[0]);

      let outer: Point3D[] = [];
      const voids: Point3D[][] = [];

      for (const boundId of boundIds) {
        const boundEnt = step.entities.get(boundId);
        if (!boundEnt) continue;
        const boundArgs = splitStepArgs(boundEnt.rawArgs);
        const loopId = parseRef(boundArgs[0]);
        if (loopId === null) continue;
        const loopEnt = step.entities.get(loopId);
        if (!loopEnt || loopEnt.type !== 'IFCPOLYLOOP') continue;
        const loopArgs = splitStepArgs(loopEnt.rawArgs);
        const ptIds = parseRefList(loopArgs[0]);
        const pts = ptIds.map((pid) => transformPoint(placement, getCartesianPoint(step, pid, scale)));
        if (boundEnt.type === 'IFCFACEOUTERBOUND' && outer.length === 0) {
          outer = pts;
        } else {
          voids.push(pts);
        }
      }

      if (outer.length === 0 && voids.length > 0) {
        outer = voids.shift()!;
      }
      if (outer.length >= 3) {
        const { normal, area } = computePolygonNormalAndArea(outer);
        const avgZ = outer.reduce((acc, p) => acc + p.z, 0) / outer.length;
        faces.push({ outer, voids, normal, area, avgZ });
      }
    }
  }

  return faces;
}

function bboxFromPoints(pts: Point3D[]): BoundingBox3D {
  let minX = Infinity;
  let maxX = -Infinity;
  let minY = Infinity;
  let maxY = -Infinity;
  let minZ = Infinity;
  let maxZ = -Infinity;

  for (const p of pts) {
    if (p.x < minX) minX = p.x;
    if (p.x > maxX) maxX = p.x;
    if (p.y < minY) minY = p.y;
    if (p.y > maxY) maxY = p.y;
    if (p.z < minZ) minZ = p.z;
    if (p.z > maxZ) maxZ = p.z;
  }

  if (!Number.isFinite(minX)) {
    return { minX: 0, maxX: 0, minY: 0, maxY: 0, minZ: 0, maxZ: 0 };
  }
  return { minX, maxX, minY, maxY, minZ, maxZ };
}

function computeReconstructedWorldBBox(
  profile: ParametricProfile,
  extrusion: ExtrusionParameters,
  storeyElevationMeters: number
): BoundingBox3D {
  const originW: Point3D = {
    x: extrusion.localOriginMeters.x,
    y: extrusion.localOriginMeters.y,
    z: extrusion.localOriginMeters.z + storeyElevationMeters,
  };
  const xLocal = extrusion.localRefDirection;
  const zLocal = extrusion.localAxis;
  const yLocal = norm3(cross3(zLocal, xLocal));

  const localToWorld = (p: Point3D): Point3D => ({
    x: originW.x + p.x * xLocal.x + p.y * yLocal.x + p.z * zLocal.x,
    y: originW.y + p.x * xLocal.y + p.y * yLocal.y + p.z * zLocal.y,
    z: originW.z + p.x * xLocal.z + p.y * yLocal.z + p.z * zLocal.z,
  });

  // Solid frame inside local frame
  const sZ = extrusion.solidAxis;
  const sX = extrusion.solidRefDirection;
  const sY = norm3(cross3(sZ, sX));

  let pts2D: Point2D[] = [];
  if (profile.kind === 'RECTANGLE') {
    const hx = (profile.xDimMeters ?? 0) / 2;
    const hy = (profile.yDimMeters ?? 0) / 2;
    pts2D = [
      { x: -hx, y: -hy },
      { x: hx, y: -hy },
      { x: hx, y: hy },
      { x: -hx, y: hy },
    ];
  } else if (profile.kind === 'CIRCLE') {
    const r = profile.radiusMeters ?? 0;
    pts2D = [
      { x: -r, y: -r },
      { x: r, y: -r },
      { x: r, y: r },
      { x: -r, y: r },
    ];
  } else if (profile.outerPolygonMeters) {
    pts2D = profile.outerPolygonMeters;
  }

  const worldPts: Point3D[] = [];
  for (const depth of [0, extrusion.depthMeters]) {
    for (const p2 of pts2D) {
      const pLocal: Point3D = {
        x: p2.x * sX.x + p2.y * sY.x + depth * sZ.x,
        y: p2.x * sX.y + p2.y * sY.y + depth * sZ.y,
        z: p2.x * sX.z + p2.y * sY.z + depth * sZ.z,
      };
      worldPts.push(localToWorld(pLocal));
    }
  }
  return bboxFromPoints(worldPts);
}

function maxBBoxDelta(a: BoundingBox3D, b: BoundingBox3D): number {
  return Math.max(
    Math.abs(a.minX - b.minX),
    Math.abs(a.maxX - b.maxX),
    Math.abs(a.minY - b.minY),
    Math.abs(a.maxY - b.maxY),
    Math.abs(a.minZ - b.minZ),
    Math.abs(a.maxZ - b.maxZ)
  );
}

export interface GeometryCleanupConfig {
  slabMinEdgeMeters?: number;
  slabMinVoidAreaM2?: number;
  deduplicateCoincidentSlabVoids?: boolean;
}

function removeCollinear2D(poly: Point2D[]): Point2D[] {
  let pts = deduplicateLoop2D(poly, 1e-4);
  let changed = true;
  let guard = 0;
  while (changed && pts.length > 3 && guard < 20) {
    guard++;
    changed = false;
    const next: Point2D[] = [];
    for (let i = 0; i < pts.length; i++) {
      const prev = pts[(i - 1 + pts.length) % pts.length];
      const curr = pts[i];
      const nxt = pts[(i + 1) % pts.length];
      const v1x = curr.x - prev.x;
      const v1y = curr.y - prev.y;
      const v2x = nxt.x - curr.x;
      const v2y = nxt.y - curr.y;
      const l1 = Math.hypot(v1x, v1y);
      const l2 = Math.hypot(v2x, v2y);
      if (l1 < 1e-5 || l2 < 1e-5) {
        changed = true;
        continue;
      }
      const sinTheta = Math.abs(v1x * v2y - v1y * v2x) / (l1 * l2);
      const dot = (v1x * v2x + v1y * v2y) / (l1 * l2);
      // Collinear straight continuation OR immediate 180-degree spike backtrack
      if ((sinTheta < 0.015 && dot > 0) || (sinTheta < 0.015 && dot < -0.95)) {
        changed = true;
        continue;
      }
      next.push(curr);
    }
    pts = next;
  }
  return pts;
}

function collapseMicroEdges2D(poly: Point2D[], minEdgeMeters: number): Point2D[] {
  let pts = removeCollinear2D(poly);
  if (minEdgeMeters <= 0 || pts.length <= 4) return pts;

  let changed = true;
  let guard = 0;
  while (changed && pts.length > 4 && guard < 50) {
    guard++;
    changed = false;
    for (let i = 0; i < pts.length; i++) {
      const iPrev = (i - 1 + pts.length) % pts.length;
      const iNext = (i + 1) % pts.length;
      const iAfter = (i + 2) % pts.length;
      const a = pts[i];
      const b = pts[iNext];
      const len = Math.hypot(b.x - a.x, b.y - a.y);
      if (len < minEdgeMeters) {
        const pPrev = pts[iPrev];
        const pAfter = pts[iAfter];
        // Intersect line(pPrev -> a) with line(b -> pAfter) to preserve orthogonal corners
        const d1x = a.x - pPrev.x;
        const d1y = a.y - pPrev.y;
        const d2x = pAfter.x - b.x;
        const d2y = pAfter.y - b.y;
        const denom = d1x * d2y - d1y * d2x;
        let replacement: Point2D;
        if (Math.abs(denom) > 1e-6 * Math.hypot(d1x, d1y) * Math.hypot(d2x, d2y)) {
          const t = ((b.x - pPrev.x) * d2y - (b.y - pPrev.y) * d2x) / denom;
          const ix = pPrev.x + t * d1x;
          const iy = pPrev.y + t * d1y;
          if (Math.hypot(ix - a.x, iy - a.y) < minEdgeMeters * 3) {
            replacement = { x: ix, y: iy };
          } else {
            replacement = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
          }
        } else {
          replacement = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
        }
        const nextPts: Point2D[] = [];
        for (let k = 0; k < pts.length; k++) {
          if (k === i) nextPts.push(replacement);
          else if (k !== iNext) nextPts.push(pts[k]);
        }
        pts = removeCollinear2D(nextPts);
        changed = true;
        break;
      }
    }
  }
  return pts;
}

export function reconstructElementGeometry(
  step: StepFile,
  productEnt: StepEntity,
  role: StructuralRole,
  tqsGeometria: Record<string, string | number | boolean | null>,
  storeyElevationMeters: number,
  scale: number,
  cleanup: GeometryCleanupConfig = {}
): {
  worldBBoxMeters: BoundingBox3D;
  originalPlanPolygonMeters: Point2D[];
  profile: ParametricProfile;
  extrusion: ExtrusionParameters;
  reconstruction: ReconstructionMetrics;
  stepPreviewBefore: string;
} {
  const slabMinEdge = cleanup.slabMinEdgeMeters ?? 0.22;
  const slabMinVoidArea = cleanup.slabMinVoidAreaM2 ?? 0.15;

  const args = splitStepArgs(productEnt.rawArgs);
  const placementId = parseRef(args[5]);
  const shapeId = parseRef(args[6]);
  const placement = resolveLocalPlacement(step, placementId, scale);

  const faces: ExtractedFace[] = [];
  let reprType = 'Unknown';
  const stepLinesBefore: string[] = [productEnt.rawLine];

  if (shapeId !== null) {
    const shapeEnt = step.entities.get(shapeId);
    if (shapeEnt) {
      const shapeArgs = splitStepArgs(shapeEnt.rawArgs);
      const reprIds = parseRefList(shapeArgs[2]);
      for (const rId of reprIds) {
        const reprEnt = step.entities.get(rId);
        if (!reprEnt) continue;
        const reprArgs = splitStepArgs(reprEnt.rawArgs);
        const reprIdStr = reprArgs[1]?.replace(/'/g, '') ?? '';
        const reprTypeStr = reprArgs[2]?.replace(/'/g, '') ?? '';
        if (reprIdStr === 'Body' || reprType === 'Unknown') {
          reprType = reprTypeStr || reprType;
        }
        stepLinesBefore.push(reprEnt.rawLine);
        const itemIds = parseRefList(reprArgs[3]);
        for (const itemId of itemIds) {
          const itemEnt = step.entities.get(itemId);
          if (itemEnt) stepLinesBefore.push(itemEnt.rawLine);
          faces.push(...extractBRepFaces(step, itemId, placement, scale));
        }
      }
    }
  }

  const allPts: Point3D[] = [];
  for (const f of faces) {
    allPts.push(...f.outer);
  }
  const worldBBox = bboxFromPoints(allPts);
  const zMin = worldBBox.minZ;
  const zMax = worldBBox.maxZ;
  const heightZ = Math.max(0.001, zMax - zMin);

  // Pick top or bottom horizontal face(s) for crisp 2D plan polygon
  const horizontalFaces = faces.filter((f) => Math.abs(f.normal.z) > 0.85);
  horizontalFaces.sort((a, b) => b.area - a.area || b.avgZ - a.avgZ);
  const topFaces = horizontalFaces.filter((f) => f.normal.z > 0.85 && Math.abs(f.avgZ - zMax) < 0.05);
  const bestHorizFace = topFaces[0] ?? horizontalFaces[0];

  const extractLoopsFromTopFaces = (
    patchFaces: ExtractedFace[]
  ): { outer: Point2D[]; voids: Point2D[][] } | null => {
    if (patchFaces.length <= 1) return null;
    const snap = (v: number) => Math.round(v * 2000) / 2000; // 0.5mm grid
    const keyPt = (p: Point2D) => `${snap(p.x).toFixed(4)},${snap(p.y).toFixed(4)}`;

    // 1. Collect all unique snapped vertices to split T-junction edges cleanly
    const uniqueVertsMap = new Map<string, Point2D>();
    const rawLoops: Point2D[][] = [];
    for (const f of patchFaces) {
      const loop2d = deduplicateLoop2D(
        ensureCCW(f.outer.map((p) => ({ x: snap(p.x), y: snap(p.y) })))
      );
      if (loop2d.length < 3) continue;
      rawLoops.push(loop2d);
      for (const p of loop2d) {
        uniqueVertsMap.set(keyPt(p), p);
      }
    }
    const allVerts = Array.from(uniqueVertsMap.values());

    // 2. Split edges at any collinear interior vertex (eliminates T-junction spikes)
    const edgeCounts = new Map<string, { a: Point2D; b: Point2D; count: number }>();
    const pushSegment = (a: Point2D, b: Point2D) => {
      const ka = keyPt(a);
      const kb = keyPt(b);
      if (ka === kb) return;
      const revKey = `${kb}|${ka}`;
      const rev = edgeCounts.get(revKey);
      if (rev && rev.count > 0) {
        rev.count--;
        if (rev.count === 0) edgeCounts.delete(revKey);
      } else {
        const fwdKey = `${ka}|${kb}`;
        const existing = edgeCounts.get(fwdKey);
        if (existing) existing.count++;
        else edgeCounts.set(fwdKey, { a, b, count: 1 });
      }
    };

    for (const loop2d of rawLoops) {
      for (let i = 0; i < loop2d.length; i++) {
        const a = loop2d[i];
        const b = loop2d[(i + 1) % loop2d.length];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const len = Math.hypot(dx, dy);
        if (len < 1e-5) continue;
        const lenSq = len * len;
        const splits: { t: number; p: Point2D }[] = [];

        for (const v of allVerts) {
          const t = ((v.x - a.x) * dx + (v.y - a.y) * dy) / lenSq;
          if (t > 1e-4 && t < 1 - 1e-4) {
            const perp = Math.abs((v.x - a.x) * dy - (v.y - a.y) * dx) / len;
            if (perp < 0.001) {
              splits.push({ t, p: v });
            }
          }
        }

        if (splits.length === 0) {
          pushSegment(a, b);
        } else {
          splits.sort((s1, s2) => s1.t - s2.t);
          let curr = a;
          for (const s of splits) {
            pushSegment(curr, s.p);
            curr = s.p;
          }
          pushSegment(curr, b);
        }
      }
    }

    // 3. Build adjacency map and chain closed non-self-intersecting loops
    const nextMap = new Map<string, { a: Point2D; b: Point2D; used: boolean }[]>();
    for (const e of edgeCounts.values()) {
      for (let c = 0; c < e.count; c++) {
        const ka = keyPt(e.a);
        const arr = nextMap.get(ka) ?? [];
        arr.push({ a: e.a, b: e.b, used: false });
        nextMap.set(ka, arr);
      }
    }

    const pickNextEdge = (
      prevPt: Point2D | null,
      currPt: Point2D,
      candidates: { a: Point2D; b: Point2D; used: boolean }[]
    ) => {
      const avail = candidates.filter((c) => !c.used);
      if (avail.length === 0) return null;
      if (avail.length === 1 || !prevPt) {
        avail[0].used = true;
        return avail[0];
      }
      const inAngle = Math.atan2(currPt.y - prevPt.y, currPt.x - prevPt.x);
      let best = avail[0];
      let bestTurn = Infinity;
      for (const cand of avail) {
        const outAngle = Math.atan2(cand.b.y - cand.a.y, cand.b.x - cand.a.x);
        // Rightmost turn relative to incoming direction keeps boundary loops separated cleanly
        let turn = outAngle - inAngle;
        while (turn <= -Math.PI) turn += 2 * Math.PI;
        while (turn > Math.PI) turn -= 2 * Math.PI;
        if (turn < bestTurn) {
          bestTurn = turn;
          best = cand;
        }
      }
      best.used = true;
      return best;
    };

    const loops: Point2D[][] = [];
    for (const [startKey, list] of nextMap.entries()) {
      for (const startEdge of list) {
        if (startEdge.used) continue;
        startEdge.used = true;
        const chain: Point2D[] = [startEdge.a];
        let prevPt = startEdge.a;
        let curr = startEdge.b;
        let guard = 0;
        while (keyPt(curr) !== startKey && guard < 10000) {
          guard++;
          chain.push(curr);
          const ck = keyPt(curr);
          const candidates = nextMap.get(ck);
          if (!candidates) break;
          const nextEdge = pickNextEdge(prevPt, curr, candidates);
          if (!nextEdge) break;
          prevPt = curr;
          curr = nextEdge.b;
        }
        const clean = collapseMicroEdges2D(chain, slabMinEdge);
        if (clean.length >= 3 && Math.abs(signedArea2D(clean)) > 0.01) {
          loops.push(clean);
        }
      }
    }

    if (loops.length === 0) return null;
    loops.sort((a, b) => Math.abs(signedArea2D(b)) - Math.abs(signedArea2D(a)));
    const outer = ensureCCW(loops[0]);
    const voids = loops
      .slice(1)
      .filter((l) => {
        const area = Math.abs(signedArea2D(l));
        if (area < slabMinVoidArea) return false;
        const xs = l.map((p) => p.x);
        const ys = l.map((p) => p.y);
        const w = Math.max(...xs) - Math.min(...xs);
        const h = Math.max(...ys) - Math.min(...ys);
        // Discard thin sliver/pocket notches < 25cm
        return w >= 0.25 && h >= 0.25;
      })
      .map(ensureCCW);
    return { outer, voids };
  };

  const stitched = role === 'SLAB' ? extractLoopsFromTopFaces(topFaces) : null;

  const rawSingleXY: Point2D[] =
    bestHorizFace && bestHorizFace.outer.length >= 3
      ? deduplicateLoop2D(bestHorizFace.outer.map((p) => ({ x: p.x, y: p.y })))
      : convexHull2D(allPts.map((p) => ({ x: p.x, y: p.y })));

  const xyPoints: Point2D[] =
    stitched?.outer ??
    (role === 'SLAB' ? collapseMicroEdges2D(rawSingleXY, slabMinEdge) : rawSingleXY);

  const warnings: string[] = [];
  let profile: ParametricProfile;
  let extrusion: ExtrusionParameters;
  let method = 'OBB_EXTRUDED_SOLID';

  if (role === 'COLUMN') {
    const secao = String(tqsGeometria['Secao'] ?? '').toUpperCase();
    const b1Raw = typeof tqsGeometria['Dimensao_b1'] === 'number' ? tqsGeometria['Dimensao_b1'] * scale : undefined;
    const h1Raw = typeof tqsGeometria['Dimensao_h1'] === 'number' ? tqsGeometria['Dimensao_h1'] * scale : undefined;

    if (secao === 'C' || (xyPoints.length >= 10 && Math.abs((worldBBox.maxX - worldBBox.minX) - (worldBBox.maxY - worldBBox.minY)) < 0.015)) {
      const cx = (worldBBox.minX + worldBBox.maxX) / 2;
      const cy = (worldBBox.minY + worldBBox.maxY) / 2;
      const diameter = b1Raw ?? ((worldBBox.maxX - worldBBox.minX) + (worldBBox.maxY - worldBBox.minY)) / 2;
      const radius = diameter / 2;
      method = 'CIRCULAR_COLUMN_SWEPT_SOLID';
      profile = {
        kind: 'CIRCLE',
        radiusMeters: radius,
      };
      extrusion = {
        localOriginMeters: { x: cx, y: cy, z: zMin - storeyElevationMeters },
        localRefDirection: { x: 1, y: 0, z: 0 },
        localAxis: { x: 0, y: 0, z: 1 },
        solidAxis: { x: 0, y: 0, z: 1 },
        solidRefDirection: { x: 1, y: 0, z: 0 },
        depthMeters: heightZ,
      };
    } else if (secao === 'R' || xyPoints.length <= 6) {
      const obb = computeOBB2D(xyPoints, b1Raw);
      let xDim = obb.uLen;
      let yDim = obb.vLen;
      let refDir = obb.uAxis;

      if (b1Raw && h1Raw) {
        // Align b1/h1 cleanly with OBB axes
        const diffNormal = Math.abs(obb.uLen - b1Raw) + Math.abs(obb.vLen - h1Raw);
        const diffSwapped = Math.abs(obb.uLen - h1Raw) + Math.abs(obb.vLen - b1Raw);
        if (diffSwapped < diffNormal) {
          xDim = h1Raw;
          yDim = b1Raw;
        } else {
          xDim = b1Raw;
          yDim = h1Raw;
        }
      }
      method = 'RECTANGULAR_COLUMN_SWEPT_SOLID';
      profile = {
        kind: 'RECTANGLE',
        xDimMeters: xDim,
        yDimMeters: yDim,
      };
      extrusion = {
        localOriginMeters: { x: obb.center.x, y: obb.center.y, z: zMin - storeyElevationMeters },
        localRefDirection: { x: refDir.x, y: refDir.y, z: 0 },
        localAxis: { x: 0, y: 0, z: 1 },
        solidAxis: { x: 0, y: 0, z: 1 },
        solidRefDirection: { x: 1, y: 0, z: 0 },
        depthMeters: heightZ,
      };
    } else {
      // Arbitrary polygon column (L, T, U, etc.)
      const cx = (worldBBox.minX + worldBBox.maxX) / 2;
      const cy = (worldBBox.minY + worldBBox.maxY) / 2;
      const ccw = ensureCCW(xyPoints).map((p) => ({ x: p.x - cx, y: p.y - cy }));
      method = 'ARBITRARY_COLUMN_SWEPT_SOLID';
      profile = {
        kind: 'ARBITRARY_POLYGON',
        outerPolygonMeters: ccw,
      };
      extrusion = {
        localOriginMeters: { x: cx, y: cy, z: zMin - storeyElevationMeters },
        localRefDirection: { x: 1, y: 0, z: 0 },
        localAxis: { x: 0, y: 0, z: 1 },
        solidAxis: { x: 0, y: 0, z: 1 },
        solidRefDirection: { x: 1, y: 0, z: 0 },
        depthMeters: heightZ,
      };
    }
  } else if (role === 'BEAM') {
    const larguraRaw =
      typeof tqsGeometria['Largura'] === 'number' ? tqsGeometria['Largura'] * scale : undefined;
    const alturaRaw =
      typeof tqsGeometria['Altura'] === 'number' ? tqsGeometria['Altura'] * scale : undefined;

    const allXY = allPts.map((p) => ({ x: p.x, y: p.y }));
    const obb = computeOBB2D(allXY, larguraRaw);

    // Ensure uAxis is the longitudinal beam axis (longer span, or matching perpendicular to Largura)
    let longAxis = obb.uAxis;
    let transAxis = obb.vAxis;
    let lengthL = obb.uLen;
    let widthB = obb.vLen;

    if (larguraRaw && larguraRaw > 0) {
      const diffU = Math.abs(obb.uLen - larguraRaw);
      const diffV = Math.abs(obb.vLen - larguraRaw);
      if (diffU < diffV && obb.vLen >= obb.uLen * 0.9) {
        // uLen is width, vLen is length
        longAxis = obb.vAxis;
        transAxis = { x: -obb.vAxis.y, y: obb.vAxis.x };
        lengthL = obb.vLen;
        widthB = larguraRaw;
      } else {
        widthB = Math.abs(obb.vLen - larguraRaw) < 0.05 ? larguraRaw : obb.vLen;
      }
    } else if (obb.vLen > obb.uLen) {
      longAxis = obb.vAxis;
      transAxis = { x: -obb.vAxis.y, y: obb.vAxis.x };
      lengthL = obb.vLen;
      widthB = obb.uLen;
    }

    // Keep canonical direction (+X or +Y positive) for clean deterministic orientation
    if (longAxis.x < -1e-6 || (Math.abs(longAxis.x) <= 1e-6 && longAxis.y < 0)) {
      longAxis = { x: -longAxis.x, y: -longAxis.y };
      transAxis = { x: -longAxis.y, y: longAxis.x };
    }

    const beamHeight = alturaRaw && Math.abs(alturaRaw - heightZ) < 0.02 ? alturaRaw : heightZ;
    const zCenter = (zMin + zMax) / 2;

    const startWorld: Point3D = {
      x: obb.center.x - (lengthL / 2) * longAxis.x,
      y: obb.center.y - (lengthL / 2) * longAxis.y,
      z: zCenter,
    };
    const endWorld: Point3D = {
      x: obb.center.x + (lengthL / 2) * longAxis.x,
      y: obb.center.y + (lengthL / 2) * longAxis.y,
      z: zCenter,
    };

    if (faces.length > 6) {
      warnings.push(
        `Viga com ${faces.length} faces B-Rep (extremidade poligonal/chanfrada) normalizada para seção retangular paramétrica.`
      );
    }

    method = 'LONGITUDINAL_BEAM_SWEPT_SOLID';
    profile = {
      kind: 'RECTANGLE',
      xDimMeters: widthB,
      yDimMeters: beamHeight,
    };
    extrusion = {
      localOriginMeters: {
        x: startWorld.x,
        y: startWorld.y,
        z: zCenter - storeyElevationMeters,
      },
      localRefDirection: { x: longAxis.x, y: longAxis.y, z: 0 },
      localAxis: { x: 0, y: 0, z: 1 },
      // Inside beam local placement: X = longitudinal, Y = transverse, Z = vertical.
      // Solid extruded along local X (1,0,0) with profile X=transverse(0,1,0) & Y=vertical(0,0,1).
      solidAxis: { x: 1, y: 0, z: 0 },
      solidRefDirection: { x: 0, y: 1, z: 0 },
      depthMeters: Math.max(0.01, lengthL),
      axisWorldMeters: [startWorld, endWorld],
    };
  } else {
    // SLAB or other horizontal planar element -> ArbitraryClosedProfileDef / WithVoids
    const cx = (worldBBox.minX + worldBBox.maxX) / 2;
    const cy = (worldBBox.minY + worldBBox.maxY) / 2;
    const outerCCW = ensureCCW(xyPoints).map((p) => ({ x: p.x - cx, y: p.y - cy }));
    const rawVoids: Point2D[][] =
      stitched?.voids && stitched.voids.length > 0
        ? stitched.voids
        : bestHorizFace?.voids.map((v) =>
            ensureCCW(deduplicateLoop2D(v.map((p) => ({ x: p.x, y: p.y }))))
          ) ?? [];
    const voidsLocal: Point2D[][] = rawVoids.map((v) =>
      v.map((p) => ({ x: p.x - cx, y: p.y - cy }))
    );

    const thicknessRaw =
      typeof tqsGeometria['Altura'] === 'number' ? tqsGeometria['Altura'] * scale : undefined;
    const thickness = thicknessRaw && Math.abs(thicknessRaw - heightZ) < 0.02 ? thicknessRaw : heightZ;

    method = voidsLocal.length > 0 ? 'SLAB_POLYGON_WITH_VOIDS_SWEPT_SOLID' : 'SLAB_POLYGON_SWEPT_SOLID';
    profile = {
      kind: 'ARBITRARY_POLYGON',
      outerPolygonMeters: outerCCW,
      voidPolygonsMeters: voidsLocal.length > 0 ? voidsLocal : undefined,
    };
    extrusion = {
      localOriginMeters: { x: cx, y: cy, z: zMin - storeyElevationMeters },
      localRefDirection: { x: 1, y: 0, z: 0 },
      localAxis: { x: 0, y: 0, z: 1 },
      solidAxis: { x: 0, y: 0, z: 1 },
      solidRefDirection: { x: 1, y: 0, z: 0 },
      depthMeters: thickness,
    };
  }

  const reconstructedBBox = computeReconstructedWorldBBox(profile, extrusion, storeyElevationMeters);
  const delta = maxBBoxDelta(worldBBox, reconstructedBBox);

  const origArea = Math.max(1e-6, (worldBBox.maxX - worldBBox.minX) * (worldBBox.maxY - worldBBox.minY));
  const recArea = Math.max(
    1e-6,
    (reconstructedBBox.maxX - reconstructedBBox.minX) * (reconstructedBBox.maxY - reconstructedBBox.minY)
  );

  return {
    worldBBoxMeters: worldBBox,
    originalPlanPolygonMeters: xyPoints,
    profile,
    extrusion,
    reconstruction: {
      method,
      provenance: Object.keys(tqsGeometria).length > 0 ? 'reconstructed' : 'computed_from_geometry',
      originalFaceCount: faces.length,
      originalRepresentationType: reprType,
      targetRepresentationType: 'SweptSolid',
      bboxDeltaMeters: Number(delta.toFixed(6)),
      areaRatio: Number((recArea / origArea).toFixed(4)),
      warnings,
    },
    stepPreviewBefore: stepLinesBefore.slice(0, 4).join('\n'),
  };
}
