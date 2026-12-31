from __future__ import annotations

import argparse
import json
from pathlib import Path

from .converter import TQS2CYPEConverter


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="tqs2cype",
        description="Converte e normaliza IFC exportado pelo TQS para o perfil físico de importação automática do CYPECAD.",
    )
    parser.add_argument("source_ifc", help="IFC de origem exportado pelo TQS")
    parser.add_argument("-o", "--output", default="modelo_cypecad.ifc", help="IFC convertido")
    parser.add_argument("--mapping", help="JSON com overrides de classificação por GlobalId")
    parser.add_argument("--report", default="tqs2cype_report.json", help="Relatório JSON")
    parser.add_argument("--min-confidence", type=float, default=0.90, help="Confiança mínima para reclassificação automática")
    parser.add_argument("--no-rebuild-columns", action="store_true", help="Não reconstruir colunas BRep como extrusões paramétricas")
    parser.add_argument("--allow-candidates", action="store_true", help="Permitir também candidatos geométricos não confirmados (não recomendado para produção)")
    args = parser.parse_args()

    if not 0.0 <= args.min_confidence <= 1.0:
        parser.error("--min-confidence deve estar entre 0 e 1")

    converter = TQS2CYPEConverter(
        source_path=args.source_ifc,
        output_path=args.output,
        mapping_path=args.mapping,
        minimum_confidence=args.min_confidence,
        reconstruct_columns=not args.no_rebuild_columns,
        only_confirmed_geometry=not args.allow_candidates,
    )
    report = converter.run()
    Path(args.report).write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"IFC convertido: {Path(args.output).resolve()}")
    print(f"Relatório: {Path(args.report).resolve()}")
    print(f"Schema: {report.source_schema} -> {report.target_schema}")
    print(f"Status: {report.summary_by_status}")
    print("O arquivo IFC original não foi modificado.")
    if report.validation_errors:
        print(f"ERROS: {len(report.validation_errors)}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
