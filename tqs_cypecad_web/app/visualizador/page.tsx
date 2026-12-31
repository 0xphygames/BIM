'use client';

import Link from 'next/link';
import { useState } from 'react';
import { ChevronRight } from 'lucide-react';
import { ElementDetail, IfcViewer, ViewerLoadInfo } from '@/components/IfcViewer';
import { getLoadedModel, LoadedModel } from '@/lib/ifc/loaded-model-store';

// Rota /visualizador: visualizador IFC integrado ao layout do sistema.
// Mostra o modelo carregado no conversor nesta sessão, ou um arquivo escolhido aqui.
// O IFC é lido só no navegador; nenhum arquivo é enviado ao servidor.
function PropRow({ label, value }: { label: string; value: string | null }) {
  return (
    <div className="flex justify-between gap-3">
      <dt className="text-slate-500 shrink-0">{label}</dt>
      <dd className="text-slate-900 text-right break-all">{value ?? '—'}</dd>
    </div>
  );
}

export default function VisualizadorPage() {
  // Lido na montagem: a store é preenchida pelo conversor na mesma sessão de navegação.
  const [model] = useState<LoadedModel | null>(() => getLoadedModel());
  // Último modelo aberto no visualizador (do conversor ou escolhido aqui).
  const [viewerLoad, setViewerLoad] = useState<ViewerLoadInfo | null>(null);
  // Elemento clicado no 3D: propriedades BIM mostradas no cartão lateral.
  const [selectedDetail, setSelectedDetail] = useState<ElementDetail | null>(null);

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="sticky top-0 z-30 bg-white border-b border-slate-200 px-6 py-3.5 flex items-center justify-between gap-8">
        <Link
          href="/"
          className="font-display text-base font-bold tracking-tight text-slate-900 whitespace-nowrap shrink-0"
        >
          TQS → CYPECAD
        </Link>
        <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-slate-600">
          <Link href="/" className="whitespace-nowrap hover:text-slate-900 transition-colors">
            Diagnóstico
          </Link>
          <Link href="/" className="whitespace-nowrap hover:text-slate-900 transition-colors">
            Elementos
          </Link>
          <Link href="/" className="whitespace-nowrap hover:text-slate-900 transition-colors">
            Planta 2D
          </Link>
          <Link href="/" className="whitespace-nowrap hover:text-slate-900 transition-colors">
            STEP Diff
          </Link>
          <Link href="/visualizador" className="whitespace-nowrap text-blue-700">
            Visualizador IFC
          </Link>
        </nav>
        <Link
          href="/"
          className="inline-flex items-center gap-2 px-4 py-2 text-xs font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 transition-colors whitespace-nowrap shrink-0"
        >
          Voltar ao conversor
        </Link>
      </header>

      <nav aria-label="Trilha de navegação" className="mx-auto w-full max-w-6xl px-6 pt-5">
        <ol className="flex items-center gap-1.5 text-xs text-slate-500">
          <li>
            <Link href="/" className="hover:text-slate-900 transition-colors">
              Conversor
            </Link>
          </li>
          <li aria-hidden="true">
            <ChevronRight className="w-3.5 h-3.5" />
          </li>
          <li className="text-slate-900 font-medium" aria-current="page">
            Visualizador IFC
          </li>
        </ol>
      </nav>

      <main className="flex-1 mx-auto w-full max-w-6xl px-6 py-8 lg:py-10">
        <section className="space-y-3 max-w-3xl">
          <p className="text-xs font-medium text-slate-500">
            Visualização 3D · Leitura local no navegador · Nenhum arquivo enviado
          </p>
          <h1 className="font-display text-3xl sm:text-4xl font-semibold tracking-tight text-slate-900 text-balance leading-tight">
            Visualizador IFC
          </h1>
          <p className="text-base text-slate-600 leading-relaxed">
            Veja o modelo estrutural em 3D, inspecione classes e elementos e confira os mesmos números do
            diagnóstico do conversor.
          </p>
        </section>

        <div className="mt-8 grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
          <section className="lg:col-span-8 bg-white border border-slate-200 rounded-lg overflow-hidden">
            <IfcViewer initialModel={model} onLoaded={setViewerLoad} onSelect={setSelectedDetail} />
          </section>

          <aside className="lg:col-span-4 bg-white border border-slate-200 rounded-lg p-6 space-y-5">
            {selectedDetail ? (
              <div className="space-y-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="space-y-1 min-w-0">
                    <div className="text-xs font-medium text-slate-500">{selectedDetail.ifcClass}</div>
                    <div className="font-display text-base font-semibold text-slate-900 break-words">
                      {selectedDetail.name ?? 'Sem nome'}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setSelectedDetail(null)}
                    className="text-xs font-medium text-blue-700 hover:underline whitespace-nowrap cursor-pointer"
                  >
                    Fechar
                  </button>
                </div>

                <dl className="grid grid-cols-1 gap-2 text-xs border-t border-slate-200 pt-4">
                  <PropRow label="expressID" value={String(selectedDetail.expressId)} />
                  <PropRow label="GlobalId" value={selectedDetail.globalId} />
                  <PropRow label="ObjectType" value={selectedDetail.objectType} />
                  <PropRow label="Tag" value={selectedDetail.tag} />
                  <PropRow label="Descrição" value={selectedDetail.description} />
                </dl>

                {selectedDetail.psets.length === 0 ? (
                  <div className="text-xs text-slate-500 border-t border-slate-200 pt-4">
                    Nenhum conjunto de propriedades (Pset) associado a este elemento.
                  </div>
                ) : (
                  selectedDetail.psets.map((pset) => (
                    <div key={pset.name} className="border-t border-slate-200 pt-4">
                      <div className="text-xs font-semibold text-slate-700 mb-2 font-mono">{pset.name}</div>
                      <table className="w-full text-xs">
                        <tbody>
                          {pset.props.map((p) => (
                            <tr key={p.name} className="border-t border-slate-100">
                              <td className="py-1 pr-2 text-slate-600 align-top">{p.name}</td>
                              <td className="py-1 text-right text-slate-900 break-words">{p.value}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ))
                )}
              </div>
            ) : viewerLoad?.source === 'file' ? (
              <div className="space-y-1">
                <div className="text-xs font-medium text-slate-500">Arquivo aberto no visualizador</div>
                <div className="font-mono text-sm text-slate-900 break-all">{viewerLoad.name}</div>
                <div className="text-xs text-slate-600 tabular-nums">
                  {viewerLoad.meshes} malhas · {viewerLoad.counts.length} classes
                </div>
              </div>
            ) : (
              <div className="space-y-1">
                <div className="text-xs font-medium text-slate-500">Modelo em exibição</div>
                {model ? (
                  <div className="font-mono text-sm text-slate-900 break-all">{model.fileName}</div>
                ) : (
                  <div className="text-sm text-slate-600">
                    Nenhum modelo do conversor nesta sessão.{' '}
                    <Link href="/" className="text-blue-700 hover:underline">
                      Converter um arquivo
                    </Link>{' '}
                    ou escolha um IFC no visualizador.
                  </div>
                )}
              </div>
            )}

            {viewerLoad?.source !== 'file' && model && (
              <dl className="grid grid-cols-2 gap-4 pt-4 border-t border-slate-200">
                <div>
                  <dt className="text-xs font-medium text-slate-500">Elementos</dt>
                  <dd className="mt-1 font-mono text-xl font-semibold text-slate-900 tabular-nums">
                    {model.summary.totalElements}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-slate-500">Pilares / Vigas / Lajes</dt>
                  <dd className="mt-1 font-mono text-sm text-slate-900 tabular-nums">
                    {model.summary.pillars}P · {model.summary.beams}V · {model.summary.slabs}L
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-slate-500">Compatibilidade</dt>
                  <dd className="mt-1 font-mono text-sm text-green-700 tabular-nums">
                    {model.summary.compatibilityAfterPercent}%
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-slate-500">Desvio máx. BBox</dt>
                  <dd className="mt-1 font-mono text-sm text-slate-900 tabular-nums">
                    {model.summary.maxBBoxDeltaMm} mm
                  </dd>
                </div>
              </dl>
            )}

            {viewerLoad && viewerLoad.counts.length > 0 && (
              <div className="pt-4 border-t border-slate-200">
                <div className="text-xs font-medium text-slate-500 mb-2">Elementos por classe (visualizador)</div>
                <table className="w-full text-sm">
                  <tbody>
                    {viewerLoad.counts.map((c) => (
                      <tr key={c.name} className="border-t border-slate-100">
                        <td className="py-1.5 font-mono text-xs text-slate-800">{c.name}</td>
                        <td className="py-1.5 text-right tabular-nums text-slate-900">{c.count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="pt-4 border-t border-slate-200 text-xs text-slate-500 leading-relaxed">
              Clique em um elemento no 3D para ver a classe IFC e o expressID. Use Arame e Arestas para mudar a
              exibição.
            </div>
          </aside>
        </div>
      </main>
    </div>
  );
}
