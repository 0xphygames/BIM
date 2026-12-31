'use client';

import Link from 'next/link';
import { useRef, useState } from 'react';
import { getLoadedModel, LoadedModel } from '@/lib/ifc/loaded-model-store';

// Rota /visualizador: visualizador IFC (public/visualizador/index.html) dentro do layout do sistema.
// Se o conversor já carregou um modelo nesta sessão, ele é enviado ao visualizador via postMessage.
// A leitura do IFC acontece só no navegador do usuário; nenhum arquivo é enviado ao servidor.
export default function VisualizadorPage() {
  // Lido na montagem: em carregamento completo da página a store está vazia (null) no servidor e no cliente.
  const [model] = useState<LoadedModel | null>(() => getLoadedModel());
  const iframeRef = useRef<HTMLIFrameElement>(null);

  const sendModel = () => {
    const win = iframeRef.current?.contentWindow;
    if (!model || !win) return;
    win.postMessage({ type: 'ifc-load', name: model.fileName, content: model.content }, window.location.origin);
  };

  return (
    <div className="flex flex-col h-screen overflow-hidden bg-white">
      <header className="flex items-center justify-between gap-8 bg-white border-b border-slate-200 px-6 py-3.5 shrink-0">
        <Link
          href="/"
          className="font-display text-base font-bold tracking-tight text-slate-900 whitespace-nowrap"
        >
          TQS → CYPECAD
        </Link>
        <nav className="flex items-center gap-6 text-sm font-medium text-slate-600">
          <Link href="/" className="whitespace-nowrap hover:text-slate-900">
            Conversor
          </Link>
          <span className="whitespace-nowrap text-blue-700">Visualizador IFC</span>
        </nav>
      </header>

      {model ? (
        <div className="flex flex-wrap items-center gap-x-6 gap-y-1 bg-slate-50 border-b border-slate-200 px-6 py-2 text-xs text-slate-700">
          <span className="font-medium text-slate-900">{model.fileName}</span>
          <span className="tabular-nums">
            {model.summary.totalElements} elementos · {model.summary.pillars}P · {model.summary.beams}V ·{' '}
            {model.summary.slabs}L
          </span>
          <span className="tabular-nums">
            Compatibilidade: {model.summary.compatibilityAfterPercent}% · Desvio máx. BBox:{' '}
            {model.summary.maxBBoxDeltaMm} mm
          </span>
          <span className="text-slate-500">Modelo do conversor nesta sessão</span>
        </div>
      ) : (
        <div className="bg-slate-50 border-b border-slate-200 px-6 py-2 text-xs text-slate-600">
          Nenhum modelo carregado no conversor nesta sessão. Escolha um arquivo IFC no visualizador ou{' '}
          <Link href="/" className="text-blue-700 hover:underline">
            carregue o modelo no conversor
          </Link>
          .
        </div>
      )}

      <iframe
        ref={iframeRef}
        src="/visualizador/index.html"
        title="Visualizador IFC"
        onLoad={sendModel}
        className="flex-1 w-full border-0"
      />
    </div>
  );
}
