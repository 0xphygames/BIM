import Link from 'next/link';

// Rota /visualizador: visualizador IFC (public/visualizador/index.html) dentro do layout do sistema.
// A leitura do IFC acontece só no navegador do usuário; nenhum arquivo é enviado ao servidor.
export default function VisualizadorPage() {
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
      <iframe
        src="/visualizador/index.html"
        title="Visualizador IFC"
        className="flex-1 w-full border-0"
      />
    </div>
  );
}
