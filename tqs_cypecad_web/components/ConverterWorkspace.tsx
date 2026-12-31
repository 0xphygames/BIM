'use client';

import { useCallback, useRef, useState } from 'react';
import Link from 'next/link';
import { motion } from 'motion/react';
import {
  ArrowRight,
  Code2,
  Download,
  FileUp,
  LayoutGrid,
  Map as MapIcon,
  RefreshCw,
  SlidersHorizontal,
  Table2,
} from 'lucide-react';
import { DEFAULT_CONVERSION_OPTIONS, runTqsToCypecadPipeline } from '@/lib/ifc/pipeline';
import { setLoadedModel } from '@/lib/ifc/loaded-model-store';
import {
  ConversionOptions,
  ConversionResult,
  GeneratedDxfFile,
  SIMElement,
} from '@/lib/ifc/types';
import { DiagnosticOverview } from './DiagnosticOverview';
import { ElementInspectorTable } from './ElementInspectorTable';
import { PlanViewport2D } from './PlanViewport2D';
import { StepDiffViewer } from './StepDiffViewer';

type ActiveTab = 'overview' | 'elements' | 'plan' | 'step';

export function ConverterWorkspace() {
  const [rawIfc, setRawIfc] = useState<string | null>(null);
  const [fileName, setFileName] = useState<string>('');
  const [options, setOptions] = useState<ConversionOptions>(DEFAULT_CONVERSION_OPTIONS);
  const [result, setResult] = useState<ConversionResult | null>(null);
  const [activeTab, setActiveTab] = useState<ActiveTab>('overview');
  const [selectedElement, setSelectedElement] = useState<SIMElement | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const executeConversion = useCallback(
    (content: string, name: string, opts: ConversionOptions) => {
      setError(null);
      setLoading(true);
      // Defer 1 tick so loading state paints cleanly before heavy STEP parse
      setTimeout(() => {
        try {
          const converted = runTqsToCypecadPipeline(content, name, opts);
          setLoadedModel({
            fileName: name,
            content,
            summary: {
              totalElements: converted.report.totalElements,
              pillars: converted.report.countsByRole.COLUMN ?? 0,
              beams: converted.report.countsByRole.BEAM ?? 0,
              slabs: converted.report.countsByRole.SLAB ?? 0,
              compatibilityAfterPercent: converted.report.compatibilityAfterPercent,
              maxBBoxDeltaMm: converted.report.maxBBoxDeltaMm,
            },
          });
          setRawIfc(content);
          setFileName(name);
          setResult(converted);
          setSelectedElement(null);
        } catch (err) {
          setError(
            err instanceof Error ? err.message : 'Falha ao processar o arquivo IFC informado.'
          );
        } finally {
          setLoading(false);
        }
      }, 20);
    },
    []
  );

  const handleLoadSample = async () => {
    setError(null);
    setLoading(true);
    try {
      const res = await fetch('/api/sample');
      if (!res.ok) throw new Error('Não foi possível carregar o modelo TQS de referência.');
      const data: { fileName: string; content: string } = await res.json();
      executeConversion(data.content, data.fileName, options);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao carregar modelo de amostra.');
      setLoading(false);
    }
  };

  const handleFile = async (file: File) => {
    if (!file) return;
    const text = await file.text();
    if (!text.includes('ISO-10303-21')) {
      setError('O arquivo selecionado não contém cabeçalho válido ISO-10303-21 (STEP/IFC).');
      return;
    }
    executeConversion(text, file.name, options);
  };

  const handleOptionChange = <K extends keyof ConversionOptions>(
    key: K,
    value: ConversionOptions[K]
  ) => {
    const next = { ...options, [key]: value };
    setOptions(next);
    if (rawIfc && fileName) {
      executeConversion(rawIfc, fileName, next);
    }
  };

  const downloadBlob = (content: string, outName: string, mime: string) => {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = outName;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  const handleDownloadIfc = () => {
    if (!result) return;
    downloadBlob(result.ifcContent, result.report.outputFileName, 'application/x-step');
  };

  const handleDownloadReport = () => {
    if (!result) return;
    const jsonName = result.report.outputFileName.replace(/\.ifc$/i, '_report.json');
    downloadBlob(JSON.stringify(result.report, null, 2), jsonName, 'application/json');
  };

  const handleDownloadDxf = (dxf: GeneratedDxfFile) => {
    downloadBlob(dxf.content, dxf.fileName, 'application/dxf');
  };

  const handleReset = () => {
    setRawIfc(null);
    setFileName('');
    setResult(null);
    setSelectedElement(null);
    setError(null);
    setActiveTab('overview');
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      {/* Top Bar (Strict 3-Zone Contract) */}
      <header className="sticky top-0 z-30 bg-white border-b border-slate-200 px-6 py-3.5 flex items-center justify-between gap-8">
        <a
          href="#"
          onClick={(e) => {
            e.preventDefault();
            if (result) setActiveTab('overview');
          }}
          className="font-display text-base font-bold tracking-tight text-slate-900 whitespace-nowrap shrink-0"
        >
          TQS → CYPECAD
        </a>

        <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-slate-600">
          <button
            type="button"
            disabled={!result}
            onClick={() => setActiveTab('overview')}
            className={`whitespace-nowrap shrink-0 transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed ${
              activeTab === 'overview' && result
                ? 'text-blue-700'
                : 'hover:text-slate-900'
            }`}
          >
            Diagnóstico
          </button>
          <button
            type="button"
            disabled={!result}
            onClick={() => setActiveTab('elements')}
            className={`whitespace-nowrap shrink-0 transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed ${
              activeTab === 'elements' ? 'text-blue-700' : 'hover:text-slate-900'
            }`}
          >
            Elementos
          </button>
          <button
            type="button"
            disabled={!result}
            onClick={() => setActiveTab('plan')}
            className={`whitespace-nowrap shrink-0 transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed ${
              activeTab === 'plan' ? 'text-blue-700' : 'hover:text-slate-900'
            }`}
          >
            Planta 2D
          </button>
          <button
            type="button"
            disabled={!result}
            onClick={() => setActiveTab('step')}
            className={`whitespace-nowrap shrink-0 transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed ${
              activeTab === 'step' ? 'text-blue-700' : 'hover:text-slate-900'
            }`}
          >
            STEP Diff
          </button>
          <Link
            href="/visualizador"
            className="whitespace-nowrap shrink-0 transition-colors hover:text-slate-900"
          >
            Visualizador IFC
          </Link>
        </nav>

        <div className="shrink-0">
          {result ? (
            <button
              type="button"
              onClick={handleDownloadIfc}
              className="inline-flex items-center gap-2 px-4 py-2 text-xs font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              Baixar IFC CYPECAD
            </button>
          ) : (
            <button
              type="button"
              onClick={handleLoadSample}
              disabled={loading}
              className="inline-flex items-center gap-2 px-4 py-2 text-xs font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 transition-colors whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-60"
            >
              Carregar Modelo TQS
            </button>
          )}
        </div>
      </header>

      <input
        ref={fileInputRef}
        type="file"
        accept=".ifc,.txt"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) handleFile(f);
          e.target.value = '';
        }}
      />

      {error && (
        <div className="mx-auto max-w-5xl mt-4 px-4 py-3 bg-red-50 border border-red-200 rounded-md text-sm text-red-800">
          {error}
        </div>
      )}

      {/* Empty / Upload Landing View */}
      {!result && (
        <main className="flex-1 mx-auto w-full max-w-6xl px-6 py-12 lg:py-16">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-stretch">
            <div className="lg:col-span-7 flex flex-col justify-between space-y-6">
              <div className="space-y-4">
                <p className="text-xs font-medium text-slate-500">
                  OpenBIM · Reconstrução Paramétrica B-Rep → SweptSolid · Processamento Local
                </p>
                <h1 className="font-display text-3xl sm:text-4xl font-semibold tracking-tight text-slate-900 text-balance leading-tight">
                  Conversor de IFC Padrão TQS para Importação Automática no CYPECAD
                </h1>
                <p className="text-base text-slate-600 leading-relaxed max-w-2xl">
                  Arquivos exportados pelo TQS utilizam geometria de contorno B-Rep (
                  <span className="font-mono text-sm text-slate-800">IfcFaceBasedSurfaceModel</span>
                  ), impedindo a leitura paramétrica na Introdução Automática do CYPECAD. Este
                  sistema analisa o modelo original sem alterá-lo e reconstrói pilares, vigas e lajes
                  como sólidos extrudados (
                  <span className="font-mono text-sm text-slate-800">IfcExtrudedAreaSolid</span>).
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2 border-t border-slate-200">
                <div>
                  <div className="text-xs font-medium text-slate-500">Pilares e Vigas</div>
                  <div className="mt-1 text-sm font-medium text-slate-900">
                    Perfis Retangulares, Circulares e Eixos Axis
                  </div>
                </div>
                <div>
                  <div className="text-xs font-medium text-slate-500">Lajes e Aberturas</div>
                  <div className="mt-1 text-sm font-medium text-slate-900">
                    Contornos Poligonais com Recortes
                  </div>
                </div>
                <div>
                  <div className="text-xs font-medium text-slate-500">Hierarquia Espacial</div>
                  <div className="mt-1 text-sm font-medium text-slate-900">
                    Normalização SI (m) e IfcSite
                  </div>
                </div>
              </div>
            </div>

            <div className="lg:col-span-5 flex flex-col justify-between bg-white border border-slate-200 rounded-lg p-6 space-y-5">
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragActive(true);
                }}
                onDragLeave={() => setDragActive(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragActive(false);
                  const f = e.dataTransfer.files?.[0];
                  if (f) handleFile(f);
                }}
                onClick={() => fileInputRef.current?.click()}
                className={`flex-1 flex flex-col items-center justify-center text-center border-2 border-dashed rounded-md p-8 transition-colors cursor-pointer ${
                  dragActive
                    ? 'border-blue-600 bg-blue-50/50'
                    : 'border-slate-300 hover:border-slate-400 bg-slate-50/50'
                }`}
              >
                <FileUp className="w-8 h-8 text-slate-500 mb-3" />
                <div className="text-sm font-semibold text-slate-900">
                  {loading
                    ? 'Processando geometrias e reconstruindo sólidos...'
                    : 'Arraste seu arquivo IFC (.ifc ou .txt) do TQS'}
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  O arquivo é processado localmente no navegador e nunca é sobrescrito.
                </p>
              </div>

              <div className="pt-2 border-t border-slate-100 space-y-3">
                <button
                  type="button"
                  onClick={handleLoadSample}
                  disabled={loading}
                  className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 text-sm font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 transition-colors cursor-pointer disabled:opacity-60"
                >
                  {loading ? (
                    <>
                      <RefreshCw className="w-4 h-4 animate-spin" />
                      Convertendo 513 elementos...
                    </>
                  ) : (
                    <>
                      Converter Modelo Real TQS (642B · 513 elementos)
                      <ArrowRight className="w-4 h-4" />
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>
        </main>
      )}

      {/* Active Workspace View */}
      {result && (
        <div className="flex-1 flex flex-col lg:flex-row">
          {/* Left Workspace Sidebar */}
          <aside className="w-full lg:w-64 bg-white border-b lg:border-b-0 lg:border-r border-slate-200 p-5 space-y-6 shrink-0">
            <div className="space-y-1">
              <div className="text-xs font-medium text-slate-500 px-2 pb-1">Visualizações</div>
              {(
                [
                  ['overview', 'Diagnóstico & Exportação', LayoutGrid],
                  ['elements', 'Inspeção de Elementos', Table2],
                  ['plan', 'Planta Estrutural 2D', MapIcon],
                  ['step', 'Código STEP (Diff)', Code2],
                ] as const
              ).map(([tabId, label, Icon]) => (
                <button
                  key={tabId}
                  type="button"
                  onClick={() => setActiveTab(tabId)}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 text-xs font-medium rounded-md transition-colors cursor-pointer whitespace-nowrap ${
                    activeTab === tabId
                      ? 'bg-blue-50 text-blue-800'
                      : 'text-slate-700 hover:bg-slate-100'
                  }`}
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  <span className="truncate">{label}</span>
                </button>
              ))}
            </div>

            <div className="border-t border-slate-200 pt-5 space-y-3.5">
              <div className="flex items-center gap-2 text-xs font-semibold text-slate-800">
                <SlidersHorizontal className="w-3.5 h-3.5 text-slate-500" />
                Parâmetros CYPECAD
              </div>

              <div className="space-y-1">
                <label className="block text-[11px] font-medium text-slate-600">
                  Esquema IFC de Saída
                </label>
                <select
                  value={options.targetSchema}
                  onChange={(e) =>
                    handleOptionChange('targetSchema', e.target.value as 'IFC2X3' | 'IFC4')
                  }
                  className="w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md"
                >
                  <option value="IFC2X3">IFC2X3 (Recomendado CYPECAD)</option>
                  <option value="IFC4">IFC4 (ReferenceView)</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="block text-[11px] font-medium text-slate-600">
                  Unidade de Comprimento
                </label>
                <select
                  value={options.outputLengthUnit}
                  onChange={(e) =>
                    handleOptionChange(
                      'outputLengthUnit',
                      e.target.value as 'METRE' | 'CENTIMETRE'
                    )
                  }
                  className="w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md"
                >
                  <option value="METRE">Metros (SI — Recomendado)</option>
                  <option value="CENTIMETRE">Centímetros (Original TQS)</option>
                </select>
              </div>

              <div className="space-y-2 pt-1 text-xs text-slate-700">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={options.insertIfcSite}
                    onChange={(e) => handleOptionChange('insertIfcSite', e.target.checked)}
                    className="rounded border-slate-300 text-blue-700"
                  />
                  Inserir IfcSite intermediário
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={options.relativeStoreyPlacement}
                    onChange={(e) =>
                      handleOptionChange('relativeStoreyPlacement', e.target.checked)
                    }
                    className="rounded border-slate-300 text-blue-700"
                  />
                  Placement relativo ao piso
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={options.includeBeamAxisRepresentation}
                    onChange={(e) =>
                      handleOptionChange('includeBeamAxisRepresentation', e.target.checked)
                    }
                    className="rounded border-slate-300 text-blue-700"
                  />
                  Incluir eixo Axis em vigas
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={options.emitCommonPropertySets}
                    onChange={(e) =>
                      handleOptionChange('emitCommonPropertySets', e.target.checked)
                    }
                    className="rounded border-slate-300 text-blue-700"
                  />
                  Gerar Pset_*Common
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={options.emitSlabQuantities}
                    onChange={(e) => handleOptionChange('emitSlabQuantities', e.target.checked)}
                    className="rounded border-slate-300 text-blue-700"
                  />
                  Gerar Qto_SlabBaseQuantities
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={options.preserveTqsPropertySets}
                    onChange={(e) =>
                      handleOptionChange('preserveTqsPropertySets', e.target.checked)
                    }
                    className="rounded border-slate-300 text-blue-700"
                  />
                  Preservar Pset_TQS_*
                </label>
              </div>

              <div className="space-y-1 pt-2 border-t border-slate-100">
                <label className="block text-[11px] font-medium text-slate-600">
                  Colapsar micro-arestas em Lajes
                </label>
                <select
                  value={String(options.slabMinEdgeMeters)}
                  onChange={(e) =>
                    handleOptionChange('slabMinEdgeMeters', parseFloat(e.target.value))
                  }
                  className="w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md"
                >
                  <option value="0">Desativado (0 cm)</option>
                  <option value="0.05">5 cm</option>
                  <option value="0.1">10 cm</option>
                  <option value="0.15">15 cm</option>
                  <option value="0.22">22 cm (Recomendado CYPECAD)</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="block text-[11px] font-medium text-slate-600">
                  Filtrar aberturas mínimas em Lajes
                </label>
                <select
                  value={String(options.slabMinVoidAreaM2)}
                  onChange={(e) =>
                    handleOptionChange('slabMinVoidAreaM2', parseFloat(e.target.value))
                  }
                  className="w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-md"
                >
                  <option value="0.05">0,05 m²</option>
                  <option value="0.15">0,15 m² (Remove encaixes de pilar)</option>
                  <option value="0.4">0,40 m² (Somente vãos grandes)</option>
                </select>
              </div>

              <label className="flex items-start gap-2 text-xs text-slate-700 cursor-pointer pt-1">
                <input
                  type="checkbox"
                  checked={options.deduplicateCoincidentSlabVoids}
                  onChange={(e) =>
                    handleOptionChange('deduplicateCoincidentSlabVoids', e.target.checked)
                  }
                  className="mt-0.5 rounded border-slate-300 text-blue-700"
                />
                <span>Remover furos coincidentes com outras lajes do piso</span>
              </label>
            </div>

            <div className="border-t border-slate-200 pt-4 space-y-2">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="w-full px-3 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50 transition-colors cursor-pointer"
              >
                Abrir Outro Arquivo IFC
              </button>
              <button
                type="button"
                onClick={handleReset}
                className="w-full px-3 py-2 text-xs font-medium text-slate-500 hover:text-slate-900 transition-colors cursor-pointer"
              >
                Voltar ao Início
              </button>
            </div>
          </aside>

          {/* Main Viewport */}
          <main className="flex-1 p-6 lg:p-8 max-w-[1360px] w-full mx-auto">
            <motion.div
              key={activeTab}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.16, ease: [0.16, 1, 0.3, 1] }}
            >
              {activeTab === 'overview' && (
                <DiagnosticOverview
                  report={result.report}
                  dxfFiles={result.dxfFiles}
                  onDownloadIfc={handleDownloadIfc}
                  onDownloadReport={handleDownloadReport}
                  onDownloadDxf={handleDownloadDxf}
                  onSelectElement={(el) => {
                    setSelectedElement(el);
                    setActiveTab('elements');
                  }}
                />
              )}

              {activeTab === 'elements' && (
                <ElementInspectorTable
                  report={result.report}
                  selectedElement={selectedElement}
                  onSelectElement={setSelectedElement}
                />
              )}

              {activeTab === 'plan' && (
                <PlanViewport2D
                  report={result.report}
                  selectedElement={selectedElement}
                  onSelectElement={(el) => setSelectedElement(el)}
                />
              )}

              {activeTab === 'step' && rawIfc && (
                <StepDiffViewer
                  rawInputIfc={rawIfc}
                  convertedOutputIfc={result.ifcContent}
                  report={result.report}
                />
              )}
            </motion.div>
          </main>
        </div>
      )}
    </div>
  );
}
