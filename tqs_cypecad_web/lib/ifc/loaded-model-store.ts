// Modelo IFC carregado no conversor, compartilhado com a rota /visualizador.
// Fica só em memória do navegador: some ao recarregar a página. Nada é enviado a servidor.

export interface LoadedModelSummary {
  totalElements: number;
  pillars: number;
  beams: number;
  slabs: number;
  compatibilityAfterPercent: number;
  maxBBoxDeltaMm: number;
}

export interface LoadedModel {
  fileName: string;
  /** Conteúdo original (STEP/IFC) lido pelo conversor. */
  content: string;
  summary: LoadedModelSummary;
}

let current: LoadedModel | null = null;

export function setLoadedModel(model: LoadedModel): void {
  current = model;
}

export function getLoadedModel(): LoadedModel | null {
  return current;
}
