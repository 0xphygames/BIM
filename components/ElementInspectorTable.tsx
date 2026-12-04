'use client';

import { useMemo, useState } from 'react';
import { Search, X } from 'lucide-react';
import { ConversionReport, SIMElement, StructuralRole } from '@/lib/ifc/types';

interface ElementInspectorTableProps {
  report: ConversionReport;
  selectedElement: SIMElement | null;
  onSelectElement: (el: SIMElement | null) => void;
}

function formatProfileSummary(el: SIMElement): string {
  const p = el.profile;
  if (p.kind === 'RECTANGLE') {
    const b = ((p.xDimMeters ?? 0) * 100).toFixed(1);
    const h = ((p.yDimMeters ?? 0) * 100).toFixed(1);
    return `Retangular ${b} × ${h} cm`;
  }
  if (p.kind === 'CIRCLE') {
    const d = ((p.radiusMeters ?? 0) * 200).toFixed(1);
    return `Circular Ø ${d} cm`;
  }
  const pts = p.outerPolygonMeters?.length ?? 0;
  const voids = p.voidPolygonsMeters?.length ?? 0;
  return voids > 0
    ? `Poligonal (${pts} vért., ${voids} abert.)`
    : `Poligonal (${pts} vértices)`;
}

export function ElementInspectorTable({
  report,
  selectedElement,
  onSelectElement,
}: ElementInspectorTableProps) {
  const [query, setQuery] = useState('');
  const [roleFilter, setRoleFilter] = useState<'ALL' | StructuralRole>('ALL');
  const [storeyFilter, setStoreyFilter] = useState<string>('ALL');

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return report.elements.filter((el) => {
      if (roleFilter !== 'ALL' && el.role !== roleFilter) return false;
      if (storeyFilter !== 'ALL' && el.storeyName !== storeyFilter) return false;
      if (q) {
        return (
          el.name.toLowerCase().includes(q) ||
          el.globalId.toLowerCase().includes(q) ||
          el.ifcClass.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [report.elements, query, roleFilter, storeyFilter]);

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h2 className="font-display text-lg font-semibold text-slate-900">
            Inspeção de Elementos Reconstruídos
          </h2>
          <p className="text-xs text-slate-500 tabular-nums">
            Exibindo {filtered.length} de {report.elements.length} elementos estruturais
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Segmented Filter Control */}
          <div className="flex items-center gap-1 p-1 bg-slate-100 rounded-md">
            {(
              [
                ['ALL', 'Todos'],
                ['COLUMN', 'Pilares'],
                ['BEAM', 'Vigas'],
                ['SLAB', 'Lajes'],
              ] as const
            ).map(([val, label]) => (
              <button
                key={val}
                type="button"
                onClick={() => setRoleFilter(val)}
                className={`px-3 py-1.5 text-xs font-medium rounded transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  roleFilter === val
                    ? 'bg-white text-slate-900 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <select
            value={storeyFilter}
            onChange={(e) => setStoreyFilter(e.target.value)}
            className="px-3 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            <option value="ALL">Todos os pavimentos</option>
            {report.storeys.map((st) => (
              <option key={st.expressId} value={st.name}>
                {st.name}
              </option>
            ))}
          </select>

          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Buscar nome ou GlobalId..."
              className="pl-8 pr-3 py-2 text-xs bg-white border border-slate-300 rounded-md w-56 focus:outline-none focus:ring-2 focus:ring-blue-600"
            />
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        <div
          className={`bg-white border border-slate-200 rounded-lg overflow-hidden ${
            selectedElement ? 'xl:col-span-7' : 'xl:col-span-12'
          }`}
        >
          <div className="overflow-x-auto max-h-[640px]">
            <table className="w-full text-left border-collapse">
              <thead className="sticky top-0 bg-slate-50 border-b border-slate-200 text-xs font-medium text-slate-600">
                <tr>
                  <th className="py-2.5 px-4">Elemento</th>
                  <th className="py-2.5 px-3">Classe IFC</th>
                  <th className="py-2.5 px-3">Pavimento</th>
                  <th className="py-2.5 px-3">Perfil Paramétrico</th>
                  <th className="py-2.5 px-3 text-right">Extrusão (m)</th>
                  <th className="py-2.5 px-4 text-right">Delta (mm)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs">
                {filtered.map((el) => {
                  const active = selectedElement?.expressId === el.expressId;
                  return (
                    <tr
                      key={el.expressId}
                      onClick={() => onSelectElement(el)}
                      className={`cursor-pointer transition-colors ${
                        active ? 'bg-blue-50/70' : 'hover:bg-slate-50'
                      }`}
                    >
                      <td className="py-2.5 px-4 font-medium text-slate-900 whitespace-nowrap">
                        {el.name}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-slate-600 whitespace-nowrap">
                        {el.ifcClass}
                      </td>
                      <td className="py-2.5 px-3 text-slate-700 whitespace-nowrap">
                        {el.storeyName}
                      </td>
                      <td className="py-2.5 px-3 text-slate-700 whitespace-nowrap">
                        {formatProfileSummary(el)}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono tabular-nums text-slate-700">
                        {el.extrusion.depthMeters.toFixed(3)}
                      </td>
                      <td className="py-2.5 px-4 text-right font-mono tabular-nums text-slate-700">
                        {(el.reconstruction.bboxDeltaMeters * 1000).toFixed(2)}
                      </td>
                    </tr>
                  );
                })}
                {filtered.length === 0 && (
                  <tr>
                    <td colSpan={6} className="py-12 text-center text-sm text-slate-500">
                      Nenhum elemento corresponde aos filtros selecionados.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {selectedElement && (
          <aside className="xl:col-span-5 bg-white border border-slate-200 rounded-lg p-5 space-y-4">
            <div className="flex items-start justify-between border-b border-slate-100 pb-3">
              <div>
                <div className="text-xs text-slate-500">
                  #{selectedElement.expressId} · {selectedElement.globalId}
                </div>
                <h3 className="font-display text-base font-semibold text-slate-900">
                  {selectedElement.name} — {selectedElement.ifcClass}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => onSelectElement(null)}
                className="p-1 text-slate-400 hover:text-slate-700 cursor-pointer"
                aria-label="Fechar detalhes"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <dl className="grid grid-cols-2 gap-x-4 gap-y-2.5 text-xs">
              <div>
                <dt className="text-slate-500">Pavimento</dt>
                <dd className="font-medium text-slate-900">{selectedElement.storeyName}</dd>
              </div>
              <div>
                <dt className="text-slate-500">Material</dt>
                <dd className="font-medium text-slate-900">{selectedElement.materialName}</dd>
              </div>
              <div>
                <dt className="text-slate-500">Representação Original</dt>
                <dd className="font-mono text-slate-800">
                  {selectedElement.reconstruction.originalRepresentationType} (
                  {selectedElement.reconstruction.originalFaceCount} faces)
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Representação Saída</dt>
                <dd className="font-mono text-emerald-700 font-medium">
                  SweptSolid ({selectedElement.profile.kind})
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Origem Local (m)</dt>
                <dd className="font-mono tabular-nums text-slate-800">
                  ({selectedElement.extrusion.localOriginMeters.x.toFixed(3)},{' '}
                  {selectedElement.extrusion.localOriginMeters.y.toFixed(3)},{' '}
                  {selectedElement.extrusion.localOriginMeters.z.toFixed(3)})
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Comprimento / Altura</dt>
                <dd className="font-mono tabular-nums text-slate-800">
                  {selectedElement.extrusion.depthMeters.toFixed(3)} m
                </dd>
              </div>
            </dl>

            <div className="space-y-1.5">
              <div className="text-xs font-medium text-slate-700">STEP Original (TQS B-Rep)</div>
              <pre className="p-3 bg-slate-900 text-slate-200 rounded-md text-[11px] font-mono overflow-x-auto leading-relaxed">
                {selectedElement.stepPreviewBefore}
              </pre>
            </div>

            {selectedElement.stepPreviewAfter && (
              <div className="space-y-1.5">
                <div className="text-xs font-medium text-slate-700">
                  STEP Convertido (CYPECAD SweptSolid)
                </div>
                <pre className="p-3 bg-slate-900 text-emerald-300 rounded-md text-[11px] font-mono overflow-x-auto leading-relaxed">
                  {selectedElement.stepPreviewAfter}
                </pre>
              </div>
            )}
          </aside>
        )}
      </div>
    </div>
  );
}
