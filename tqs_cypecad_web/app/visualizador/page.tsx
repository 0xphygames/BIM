// Rota /visualizador: abre o visualizador IFC (public/visualizador/index.html).
// A leitura do IFC acontece só no navegador do usuário; nenhum arquivo é enviado ao servidor.
export default function VisualizadorPage() {
  return (
    <iframe
      src="/visualizador/index.html"
      title="Visualizador IFC"
      style={{ position: 'fixed', inset: 0, width: '100%', height: '100%', border: 0 }}
    />
  );
}
