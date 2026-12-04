'use client';

import { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { ConversionReport } from '@/lib/ifc/types';

interface StepDiffViewerProps {
  rawInputIfc: string;
  convertedOutputIfc: string;
  report: ConversionReport;
}

export function StepDiffViewer({
  rawInputIfc,
  convertedOutputIfc,
  report,
}: StepDiffViewerProps) {
  const [copied, setCopied] = useState(false);

  const inputExcerpt = rawInputIfc.split('\n').slice(0, 85).join('\n');
  const outputExcerpt = convertedOutputIfc.split('\n').slice(0, 85).join('\n');

  const handleCopy = async () => {
    await navigator.clipboard.writeText(convertedOutputIfc);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="font-display text-lg font-semibold text-slate-900">
            Inspeção STEP ISO 10303-21 (Cabeçalho & Hierarquia)
          </h2>
          <p className="text-xs text-slate-500">
            Comparação estrutural entre o arquivo original TQS ({report.schemaInput},{' '}
            {report.units.originalLengthUnit}) e a saída CYPECAD ({report.schemaOutput},{' '}
            {report.outputUnitLabel}).
          </p>
        </div>

        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
        >
          {copied ? (
            <>
              <Check className="w-3.5 h-3.5 text-emerald-600" />
              STEP Copiado
            </>
          ) : (
            <>
              <Copy className="w-3.5 h-3.5 text-slate-500" />
              Copiar IFC Completo
            </>
          )}
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
          <div className="px-4 py-2.5 border-b border-slate-200 bg-slate-50 flex items-center justify-between text-xs">
            <span className="font-semibold text-slate-800">Entrada TQS ({report.sourceFileName})</span>
            <span className="font-mono text-slate-500 tabular-nums">
              {(rawInputIfc.length / 1024).toFixed(0)} KB
            </span>
          </div>
          <pre className="p-4 bg-slate-950 text-slate-300 text-[11px] font-mono overflow-x-auto max-h-[560px] leading-relaxed">
            {inputExcerpt}
          </pre>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
          <div className="px-4 py-2.5 border-b border-slate-200 bg-slate-50 flex items-center justify-between text-xs">
            <span className="font-semibold text-slate-800">
              Saída CYPECAD ({report.outputFileName})
            </span>
            <span className="font-mono text-emerald-700 tabular-nums">
              {(convertedOutputIfc.length / 1024).toFixed(0)} KB
            </span>
          </div>
          <pre className="p-4 bg-slate-950 text-emerald-300 text-[11px] font-mono overflow-x-auto max-h-[560px] leading-relaxed">
            {outputExcerpt}
          </pre>
        </div>
      </div>
    </div>
  );
}
