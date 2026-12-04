'use client';

import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileCode2,
  Info,
  Layers,
  ShieldAlert,
} from 'lucide-react';
import { ConversionReport, GeneratedDxfFile, SIMElement } from '@/lib/ifc/types';

interface DiagnosticOverviewProps {
  report: ConversionReport;
  dxfFiles: GeneratedDxfFile[];
  onDownloadIfc: () => void;
  onDownloadReport: () => void;
  onDownloadDxf: (dxf: GeneratedDxfFile) => void;
  onSelectElement: (el: SIMElement) => void;
}

export function DiagnosticOverview({
  report,
  dxfFiles,
  onDownloadIfc,
  onDownloadReport,
  onDownloadDxf,
  onSelectElement,
}: DiagnosticOverviewProps) {
  const storeyBreakdown = report.storeys.map((st) => {
    const elems = report.elements.filter((e) => e.storeyName === st.name);
    const cols = elems.filter((e) => e.role === 'COLUMN').length;
    const beams = elems.filter((e) => e.role === 'BEAM').length;
    const slabs = elems.filter((e) => e.role === 'SLAB').length;
    return {
      ...st,
      cols,
      beams,
      slabs,
      total: elems.length,
    };
  });

  const warningElements = report.elements.filter((e) => e.reconstruction.warnings.length > 0);

  return (
    <div className="space-y-8">
      {/* Header & Download Actions */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between border-b border-slate-200 pb-6">
        <div className="space-y-1.5">
          <p className="text-xs font-medium text-slate-500">
            {report.generatorSoftware} · {report.schemaInput} → {report.schemaOutput} ·{' '}
            {report.units.originalLengthUnit} → {report.outputUnitLabel}
          </p>
          <h1 className="font-display text-2xl font-semibold tracking-tight text-slate-900 text-balance">
            {report.projectName || report.sourceFileName}
          </h1>
          <p className="text-sm text-slate-600">
            Arquivo original preservado em modo leitura. Saída gerada:{' '}
            <span className="font-mono text-slate-900">{report.outputFileName}</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 shrink-0">
          <button
            type="button"
            onClick={onDownloadReport}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <FileCode2 className="w-4 h-4 text-slate-500" />
            Baixar Relatório JSON
          </button>
          <button
            type="button"
            onClick={onDownloadIfc}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Download className="w-4 h-4" />
            Baixar IFC CYPECAD
          </button>
        </div>
      </div>

      {/* 4-Column Quantitative KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <div className="text-xs font-medium text-slate-500">Elementos Estruturais</div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="font-mono text-3xl font-semibold text-slate-900 tabular-nums">
              {report.totalElements}
            </span>
            <span className="text-xs text-slate-600 tabular-nums">
              {report.countsByRole.COLUMN ?? 0}P · {report.countsByRole.BEAM ?? 0}V ·{' '}
              {report.countsByRole.SLAB ?? 0}L
            </span>
          </div>
          <div className="mt-2 text-xs text-slate-500">
            {report.convertedCount} convertidos para SweptSolid
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <div className="text-xs font-medium text-slate-500">Compatibilidade Estrutural</div>
          <div className="mt-2 flex items-baseline gap-2 font-mono tabular-nums">
            <span className="text-2xl font-semibold text-red-600">
              {report.compatibilityBeforePercent}%
            </span>
            <span className="text-slate-400 text-sm">→</span>
            <span className="text-3xl font-semibold text-emerald-700">
              {report.compatibilityAfterPercent}%
            </span>
          </div>
          <div className="mt-2 text-xs text-slate-500">
            Introdução Automática IFC (CYPECAD)
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <div className="text-xs font-medium text-slate-500">Geometria B-Rep Remanescente</div>
          <div className="mt-2 flex items-baseline gap-2 font-mono tabular-nums">
            <span className="text-2xl font-semibold text-slate-700">
              {report.brepBeforeCount}
            </span>
            <span className="text-slate-400 text-sm">→</span>
            <span className="text-3xl font-semibold text-slate-900">
              {report.brepAfterCount}
            </span>
          </div>
          <div className="mt-2 text-xs text-slate-500">
            SurfaceModel substituído por IfcExtrudedAreaSolid
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <div className="text-xs font-medium text-slate-500">Fidelidade Dimensional (Delta)</div>
          <div className="mt-2 flex items-baseline gap-2 font-mono tabular-nums">
            <span className="text-3xl font-semibold text-slate-900">
              {report.meanBBoxDeltaMm}
            </span>
            <span className="text-xs text-slate-600">mm médio</span>
          </div>
          <div className="mt-2 text-xs text-slate-500 tabular-nums">
            Desvio máximo BBox: {report.maxBBoxDeltaMm} mm
          </div>
        </div>
      </div>

      {/* Diagnostic Rules Comparison (Before vs After) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="bg-white border border-slate-200 rounded-lg p-6">
          <div className="flex items-center justify-between border-b border-slate-100 pb-4 mb-4">
            <h2 className="font-display text-base font-semibold text-slate-900">
              Diagnóstico de Entrada (Padrão TQS)
            </h2>
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-red-700">
              <ShieldAlert className="w-3.5 h-3.5" />
              Requer Reconstrução
            </span>
          </div>
          <ul className="divide-y divide-slate-100">
            {report.rulesBefore.map((rule) => (
              <li key={rule.ruleId} className="py-3.5 first:pt-0 last:pb-0">
                <div className="flex items-start gap-3">
                  {rule.severity === 'CRITICAL' ? (
                    <AlertTriangle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
                  ) : (
                    <Info className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                  )}
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-slate-900">{rule.title}</span>
                      <span className="font-mono text-xs text-slate-500">{rule.ruleId}</span>
                    </div>
                    <p className="text-xs leading-relaxed text-slate-600">{rule.description}</p>
                    <p className="text-xs text-slate-700">
                      <span className="font-medium">Ação aplicada:</span> {rule.recommendation}
                    </p>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </section>

        <section className="bg-white border border-slate-200 rounded-lg p-6">
          <div className="flex items-center justify-between border-b border-slate-100 pb-4 mb-4">
            <h2 className="font-display text-base font-semibold text-slate-900">
              Validação Pós-Conversão (Padrão CYPECAD)
            </h2>
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700">
              <CheckCircle2 className="w-3.5 h-3.5" />
              SweptSolid Validado
            </span>
          </div>
          <ul className="divide-y divide-slate-100">
            {report.rulesAfter.map((rule) => (
              <li key={rule.ruleId} className="py-3.5 first:pt-0">
                <div className="flex items-start gap-3">
                  {rule.severity === 'WARNING' ? (
                    <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                  ) : (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                  )}
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-slate-900">{rule.title}</span>
                      <span className="font-mono text-xs text-slate-500">{rule.ruleId}</span>
                    </div>
                    <p className="text-xs leading-relaxed text-slate-600">{rule.description}</p>
                    <p className="text-xs text-slate-700">
                      <span className="font-medium">Procedimento:</span> {rule.recommendation}
                    </p>
                  </div>
                </div>
              </li>
            ))}
          </ul>

          <div className="mt-4 pt-4 border-t border-slate-100 text-xs text-slate-600 leading-relaxed">
            <span className="font-semibold text-slate-800">Nota técnica de rastreabilidade:</span> A
            reconstrução geométrica para <span className="font-mono">IfcExtrudedAreaSolid</span> foi
            validada no esquema STEP de saída. Como o assistente IFC do CYPECAD importa nativamente{' '}
            <span className="font-mono">IfcColumn</span> e <span className="font-mono">IfcSlab</span>{' '}
            (mas não possui importador direto de <span className="font-mono">IfcBeam</span>), use os
            arquivos DXF abaixo para capturar as vigas por pavimento em segundos.
          </div>
        </section>
      </div>

      {/* DXF Export Section for Beams per Storey */}
      {dxfFiles.length > 0 && (
        <section className="bg-white border border-slate-200 rounded-lg overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <div>
              <h2 className="font-display text-base font-semibold text-slate-900">
                Máscaras DXF por Pavimento para Vigas no CYPECAD
              </h2>
              <p className="text-xs text-slate-500">
                Camadas incluídas: <span className="font-mono">VIGAS_EIXO_CONTINUO</span>,{' '}
                <span className="font-mono">VIGAS_CONTORNO</span>,{' '}
                <span className="font-mono">VIGAS_EIXO</span>,{' '}
                <span className="font-mono">VIGAS_TEXTO</span>,{' '}
                <span className="font-mono">PILARES</span> e{' '}
                <span className="font-mono">LAJES_CONTORNO</span> (em metros, alinhamento 1:1 com o IFC)
              </p>
            </div>
            <button
              type="button"
              onClick={() => dxfFiles.forEach((d) => onDownloadDxf(d))}
              className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Download className="w-3.5 h-3.5 text-slate-500" />
              Baixar Todos os DXFs ({dxfFiles.length})
            </button>
          </div>
          <div className="px-6 py-3.5 bg-slate-50 border-b border-slate-200 grid grid-cols-1 md:grid-cols-2 gap-4 text-xs text-slate-700">
            <div>
              <div className="font-semibold text-slate-900">
                Passo 1 — Pilares e Lajes via IFC
              </div>
              <p className="mt-1 leading-relaxed text-slate-600">
                Em <span className="font-medium text-slate-800">Introdução automática IFC</span>,
                importe o arquivo <span className="font-mono text-slate-800">_CYPECAD.ifc</span>. O
                CYPECAD cria pilares, níveis e lajes automaticamente; na última etapa (
                <span className="font-medium text-slate-800">Máscaras de desenho</span>), já anexe
                os DXFs abaixo por pavimento.
              </p>
            </div>
            <div>
              <div className="font-semibold text-slate-900">
                Passo 2 — Vigas ({report.countsByRole.BEAM ?? 0}) via Modo Captura
              </div>
              <p className="mt-1 leading-relaxed text-slate-600">
                Na aba <span className="font-medium text-slate-800">Entrada de Vigas</span>, pressione{' '}
                <span className="font-mono text-slate-800">F4</span> para ativar a máscara do piso,
                abra <span className="font-medium text-slate-800">Vigas → Introduzir viga</span> e
                altere o modo para <span className="font-medium text-slate-800">Captura</span> para
                lançar alinhamentos inteiros pela camada{' '}
                <span className="font-mono text-slate-800">VIGAS_EIXO_CONTINUO</span>.
              </p>
            </div>
          </div>
          <div className="divide-y divide-slate-100">
            {dxfFiles.map((dxf) => (
              <div
                key={dxf.fileName}
                className="px-6 py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 hover:bg-slate-50/70 transition-colors"
              >
                <div className="space-y-0.5">
                  <div className="text-sm font-medium text-slate-900">
                    {dxf.storeyName}{' '}
                    <span className="font-mono text-xs text-slate-500 font-normal">
                      · {dxf.fileName}
                    </span>
                  </div>
                  <div className="text-xs text-slate-600 tabular-nums">
                    {dxf.beamCount} vigas · {dxf.columnCount} pilares · {dxf.slabCount} lajes
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onDownloadDxf(dxf)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-blue-700 bg-blue-50 border border-blue-200 rounded-md hover:bg-blue-100 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
                >
                  <Download className="w-3.5 h-3.5" />
                  Baixar DXF
                </button>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Storeys Breakdown Table */}
      <section className="bg-white border border-slate-200 rounded-lg overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Layers className="w-4 h-4 text-slate-500" />
            <h2 className="font-display text-base font-semibold text-slate-900">
              Distribuição Espacial por Pavimento ({storeyBreakdown.length})
            </h2>
          </div>
          <span className="text-xs text-slate-500">Ordenado por cota (m)</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-600">
                <th className="py-2.5 px-6">Pavimento</th>
                <th className="py-2.5 px-4">GlobalId</th>
                <th className="py-2.5 px-4 text-right">Cota (m)</th>
                <th className="py-2.5 px-4 text-right">Pilares</th>
                <th className="py-2.5 px-4 text-right">Vigas</th>
                <th className="py-2.5 px-4 text-right">Lajes</th>
                <th className="py-2.5 px-6 text-right">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {storeyBreakdown.map((st) => (
                <tr key={st.expressId} className="hover:bg-slate-50/80 transition-colors">
                  <td className="py-2.5 px-6 font-medium text-slate-900">{st.name}</td>
                  <td className="py-2.5 px-4 font-mono text-xs text-slate-500">{st.globalId}</td>
                  <td className="py-2.5 px-4 text-right font-mono tabular-nums text-slate-700">
                    {st.elevationMeters.toFixed(2)}
                  </td>
                  <td className="py-2.5 px-4 text-right font-mono tabular-nums text-slate-700">
                    {st.cols}
                  </td>
                  <td className="py-2.5 px-4 text-right font-mono tabular-nums text-slate-700">
                    {st.beams}
                  </td>
                  <td className="py-2.5 px-4 text-right font-mono tabular-nums text-slate-700">
                    {st.slabs}
                  </td>
                  <td className="py-2.5 px-6 text-right font-mono tabular-nums font-semibold text-slate-900">
                    {st.total}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Elements with reconstruction notices */}
      {warningElements.length > 0 && (
        <section className="bg-white border border-slate-200 rounded-lg overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
            <h2 className="font-display text-base font-semibold text-slate-900">
              Observações de Normalização Geométrica ({warningElements.length} elementos)
            </h2>
            <span className="text-xs text-slate-500">
              Clique em um elemento para inspecionar o código STEP
            </span>
          </div>
          <div className="divide-y divide-slate-100 max-h-72 overflow-y-auto">
            {warningElements.slice(0, 30).map((el) => (
              <button
                key={el.expressId}
                type="button"
                onClick={() => onSelectElement(el)}
                className="w-full text-left px-6 py-3 hover:bg-slate-50 transition-colors flex items-center justify-between gap-4 cursor-pointer"
              >
                <div className="min-w-0">
                  <div className="text-sm font-medium text-slate-900 truncate">
                    {el.name} · {el.storeyName} · {el.ifcClass}
                  </div>
                  <div className="text-xs text-slate-600 truncate">
                    {el.reconstruction.warnings[0]}
                  </div>
                </div>
                <span className="font-mono text-xs text-slate-500 tabular-nums shrink-0">
                  Δ {(el.reconstruction.bboxDeltaMeters * 1000).toFixed(1)} mm
                </span>
              </button>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
