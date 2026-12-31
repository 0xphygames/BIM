from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .config import InferenceConfig
from .ifc_adapter import analyze_ifc_file


def main() -> int:
    parser = argparse.ArgumentParser(description="M2 Structural Mapping Engine — diagnóstico de extrudabilidade BRep")
    parser.add_argument("ifc_file", help="Caminho do IFC de origem")
    parser.add_argument("-o", "--output", default="m2_mapping_report.json", help="JSON de saída")
    parser.add_argument("--weld-tolerance", type=float, default=1e-5, help="Tolerância de soldagem em metros")
    parser.add_argument("--max-triangles", type=int, default=2_000_000, help="Limite de triângulos por elemento")
    args = parser.parse_args()

    source = Path(args.ifc_file)
    if not source.is_file():
        parser.error(f"Arquivo não encontrado: {source}")

    config = InferenceConfig(weld_tolerance_m=args.weld_tolerance, maximum_triangles=args.max_triangles)
    report = analyze_ifc_file(str(source), config)
    output = Path(args.output)
    output.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Análise M2 concluída: {report.inspected_elements} elementos analisados.")
    print(f"Relatório: {output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
