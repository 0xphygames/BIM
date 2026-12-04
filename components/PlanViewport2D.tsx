'use client';

import { useMemo, useState } from 'react';
import { Maximize2, ZoomIn, ZoomOut } from 'lucide-react';
import { ConversionReport, Point2D, SIMElement } from '@/lib/ifc/types';

interface PlanViewport2DProps {
  report: ConversionReport;
  selectedElement: SIMElement | null;
  onSelectElement: (el: SIMElement) => void;
}

function getReconstructedPlanPolygon(el: SIMElement): Point2D[] {
  const ox = el.extrusion.localOriginMeters.x;
  const oy = el.extrusion.localOriginMeters.y;
  const ux = el.extrusion.localRefDirection.x;
  const uy = el.extrusion.localRefDirection.y;
  const vx = -uy;
  const vy = ux;

  if (el.role === 'COLUMN') {
    if (el.profile.kind === 'CIRCLE') {
      const r = el.profile.radiusMeters ?? 0.2;
      const pts: Point2D[] = [];
      for (let i = 0; i < 16; i++) {
        const a = (i / 16) * Math.PI * 2;
        pts.push({ x: ox + Math.cos(a) * r, y: oy + Math.sin(a) * r });
      }
      return pts;
    }
    if (el.profile.kind === 'RECTANGLE') {
      const hx = (el.profile.xDimMeters ?? 0.2) / 2;
      const hy = (el.profile.yDimMeters ?? 0.2) / 2;
      return [
        { x: ox - hx * ux - hy * vx, y: oy - hx * uy - hy * vy },
        { x: ox + hx * ux - hy * vx, y: oy + hx * uy - hy * vy },
        { x: ox + hx * ux + hy * vx, y: oy + hx * uy + hy * vy },
        { x: ox - hx * ux + hy * vx, y: oy - hx * uy + hy * vy },
      ];
    }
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

export function PlanViewport2D({
  report,
  selectedElement,
  onSelectElement,
}: PlanViewport2DProps) {
  const defaultStorey =
    report.storeys.find((s) => s.elementIds.length > 0)?.name ?? report.storeys[0]?.name ?? '';
  const [activeStorey, setActiveStorey] = useState(defaultStorey);
  const [showAxes, setShowAxes] = useState(true);
  const [showOriginalOverlay, setShowOriginalOverlay] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState<{ startX: number; startY: number } | null>(null);

  const storeyElements = useMemo(
    () => report.elements.filter((e) => e.storeyName === activeStorey),
    [report.elements, activeStorey]
  );

  const bounds = useMemo(() => {
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const el of storeyElements) {
      minX = Math.min(minX, el.worldBBoxMeters.minX);
      maxX = Math.max(maxX, el.worldBBoxMeters.maxX);
      minY = Math.min(minY, el.worldBBoxMeters.minY);
      maxY = Math.max(maxY, el.worldBBoxMeters.maxY);
    }
    if (!Number.isFinite(minX)) {
      return { minX: -10, maxX: 10, minY: -10, maxY: 10, width: 20, height: 20 };
    }
    const pad = 1.5;
    return {
      minX: minX - pad,
      maxX: maxX + pad,
      minY: minY - pad,
      maxY: maxY + pad,
      width: Math.max(2, maxX - minX + pad * 2),
      height: Math.max(2, maxY - minY + pad * 2),
    };
  }, [storeyElements]);

  const viewWidth = bounds.width / zoom;
  const viewHeight = bounds.height / zoom;
  const cx = (bounds.minX + bounds.maxX) / 2 - pan.x;
  const cy = (bounds.minY + bounds.maxY) / 2 - pan.y;
  const vbX = cx - viewWidth / 2;
  const vbY = -cy - viewHeight / 2; // SVG Y is flipped vs CAD Y

  const slabs = storeyElements.filter((e) => e.role === 'SLAB');
  const beams = storeyElements.filter((e) => e.role === 'BEAM');
  const columns = storeyElements.filter((e) => e.role === 'COLUMN');

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-1 p-1 bg-slate-100 rounded-md">
          {report.storeys.map((st) => (
            <button
              key={st.expressId}
              type="button"
              onClick={() => {
                setActiveStorey(st.name);
                setZoom(1);
                setPan({ x: 0, y: 0 });
              }}
              className={`px-3 py-1.5 text-xs font-medium rounded transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                activeStorey === st.name
                  ? 'bg-white text-slate-900 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {st.name} ({st.elementIds.length})
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={showAxes}
              onChange={(e) => setShowAxes(e.target.checked)}
              className="rounded border-slate-300 text-blue-700"
            />
            Eixos Analíticos
          </label>
          <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={showOriginalOverlay}
              onChange={(e) => setShowOriginalOverlay(e.target.checked)}
              className="rounded border-slate-300 text-blue-700"
            />
            Sobreposição B-Rep Original
          </label>

          <div className="flex items-center gap-1 border border-slate-300 bg-white rounded-md p-0.5">
            <button
              type="button"
              onClick={() => setZoom((z) => Math.min(8, z * 1.35))}
              className="p-1.5 text-slate-600 hover:text-slate-900 cursor-pointer"
              title="Aproximar"
            >
              <ZoomIn className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => setZoom((z) => Math.max(0.5, z / 1.35))}
              className="p-1.5 text-slate-600 hover:text-slate-900 cursor-pointer"
              title="Afastar"
            >
              <ZoomOut className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => {
                setZoom(1);
                setPan({ x: 0, y: 0 });
              }}
              className="p-1.5 text-slate-600 hover:text-slate-900 cursor-pointer"
              title="Ajustar planta"
            >
              <Maximize2 className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
        <div
          className="relative w-full h-[560px] bg-slate-950 select-none cursor-grab active:cursor-grabbing"
          onMouseDown={(e) => setDragging({ startX: e.clientX, startY: e.clientY })}
          onMouseMove={(e) => {
            if (!dragging) return;
            const dx = ((e.clientX - dragging.startX) / 800) * viewWidth;
            const dy = ((e.clientY - dragging.startY) / 560) * viewHeight;
            setPan((p) => ({ x: p.x + dx, y: p.y - dy }));
            setDragging({ startX: e.clientX, startY: e.clientY });
          }}
          onMouseUp={() => setDragging(null)}
          onMouseLeave={() => setDragging(null)}
        >
          <svg
            viewBox={`${vbX} ${vbY} ${viewWidth} ${viewHeight}`}
            className="w-full h-full"
            preserveAspectRatio="xMidYMid meet"
          >
            {/* Slabs */}
            {slabs.map((el) => {
              const pts = getReconstructedPlanPolygon(el)
                .map((p) => `${p.x},${-p.y}`)
                .join(' ');
              const isSelected = selectedElement?.expressId === el.expressId;
              return (
                <polygon
                  key={el.expressId}
                  points={pts}
                  fill={isSelected ? 'rgba(56, 189, 248, 0.25)' : 'rgba(148, 163, 184, 0.14)'}
                  stroke={isSelected ? '#38bdf8' : '#64748b'}
                  strokeWidth={viewWidth * 0.0018}
                  className="cursor-pointer"
                  onClick={(e) => {
                    e.stopPropagation();
                    onSelectElement(el);
                  }}
                />
              );
            })}

            {/* Beams */}
            {beams.map((el) => {
              const pts = getReconstructedPlanPolygon(el)
                .map((p) => `${p.x},${-p.y}`)
                .join(' ');
              const isSelected = selectedElement?.expressId === el.expressId;
              return (
                <g
                  key={el.expressId}
                  className="cursor-pointer"
                  onClick={(e) => {
                    e.stopPropagation();
                    onSelectElement(el);
                  }}
                >
                  <polygon
                    points={pts}
                    fill={isSelected ? 'rgba(59, 130, 246, 0.55)' : 'rgba(59, 130, 246, 0.28)'}
                    stroke={isSelected ? '#93c5fd' : '#60a5fa'}
                    strokeWidth={viewWidth * 0.0016}
                  />
                  {showAxes && el.extrusion.axisWorldMeters && (
                    <line
                      x1={el.extrusion.axisWorldMeters[0].x}
                      y1={-el.extrusion.axisWorldMeters[0].y}
                      x2={el.extrusion.axisWorldMeters[1].x}
                      y2={-el.extrusion.axisWorldMeters[1].y}
                      stroke="#f59e0b"
                      strokeWidth={viewWidth * 0.0014}
                      strokeDasharray={`${viewWidth * 0.006} ${viewWidth * 0.004}`}
                    />
                  )}
                </g>
              );
            })}

            {/* Columns */}
            {columns.map((el) => {
              const pts = getReconstructedPlanPolygon(el)
                .map((p) => `${p.x},${-p.y}`)
                .join(' ');
              const isSelected = selectedElement?.expressId === el.expressId;
              return (
                <polygon
                  key={el.expressId}
                  points={pts}
                  fill={isSelected ? '#f87171' : '#ef4444'}
                  stroke={isSelected ? '#ffffff' : '#fca5a5'}
                  strokeWidth={viewWidth * 0.002}
                  className="cursor-pointer"
                  onClick={(e) => {
                    e.stopPropagation();
                    onSelectElement(el);
                  }}
                />
              );
            })}

            {/* Optional original B-Rep footprint overlay */}
            {showOriginalOverlay &&
              storeyElements.map((el) => {
                const pts = el.originalPlanPolygonMeters
                  .map((p) => `${p.x},${-p.y}`)
                  .join(' ');
                return (
                  <polygon
                    key={`orig-${el.expressId}`}
                    points={pts}
                    fill="none"
                    stroke="#22c55e"
                    strokeWidth={viewWidth * 0.0012}
                    strokeDasharray={`${viewWidth * 0.003} ${viewWidth * 0.003}`}
                  />
                );
              })}
          </svg>

          {/* Compact Legend & Selected Overlay */}
          <div className="absolute bottom-3 left-3 right-3 flex flex-wrap items-center justify-between gap-3 pointer-events-none">
            <div className="bg-slate-900/90 border border-slate-700 rounded-md px-3 py-1.5 text-[11px] text-slate-200 flex items-center gap-4">
              <span>Pilares ({columns.length}): Vermelho</span>
              <span>Vigas ({beams.length}): Azul</span>
              <span>Lajes ({slabs.length}): Cinza</span>
              {showAxes && <span>Eixos: Âmbar</span>}
            </div>
            {selectedElement && selectedElement.storeyName === activeStorey && (
              <div className="bg-slate-900/95 border border-slate-700 rounded-md px-3 py-1.5 text-xs text-white font-mono tabular-nums">
                {selectedElement.name} · {selectedElement.profile.kind} · L/H{' '}
                {selectedElement.extrusion.depthMeters.toFixed(2)}m · Δ{' '}
                {(selectedElement.reconstruction.bboxDeltaMeters * 1000).toFixed(1)}mm
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
