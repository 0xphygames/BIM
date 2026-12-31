import sys
import os
import json
import argparse
import logging
from ifc_analyzer.reporter.json_reporter import IFCAnalyzerEngine

def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

def main():
    parser = argparse.ArgumentParser(
        description="IFC Analyzer Engine - Structural OpenBIM Diagnostic Tool (TQS, Eberick, Revit, CYPECAD)"
    )
    parser.add_argument("ifc_file", help="Path to the .ifc file to analyze")
    parser.add_argument("-o", "--output", help="Output JSON report path (default: <ifc_name>_diagnostic.json)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")
    
    args = parser.parse_args()
    setup_logging(args.verbose)
    
    ifc_path = args.ifc_file
    if not os.path.exists(ifc_path):
        print(f"Error: File '{ifc_path}' not found.", file=sys.stderr)
        sys.exit(1)
        
    out_path = args.output
    if not out_path:
        base_name = os.path.splitext(os.path.basename(ifc_path))[0]
        out_path = f"{base_name}_diagnostic.json"
        
    print(f"🔍 Analyzing IFC file: {ifc_path}...")
    engine = IFCAnalyzerEngine(ifc_path)
    report = engine.analyze()
    
    # Export JSON
    json_data = report.model_dump(mode="json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(json_data, f, indent=2, ensure_ascii=False)
        
    print(f"✅ Diagnostic JSON report successfully generated: {out_path}\n")
    
    # Print Console Summary
    print("=" * 70)
    print(" 📊 IFC STRUCTURAL INTEROPERABILITY DIAGNOSTIC SUMMARY")
    print("=" * 70)
    print(f"📄 Arquivo:                 {report.file_name}")
    print(f"📌 Esquema IFC:            {report.schema_version.value}")
    print(f"⚙️  Software Emissor:       {report.generator_software.value}")
    print(f"🏢 Pavimentos Detectados:   {len(report.storeys)}")
    print(f"📦 Total de Elementos:      {report.total_elements}")
    print(f"🔹 Pilares / Vigas / Lajes: {report.count_by_class.get('IFCCOLUMN', 0)} / {report.count_by_class.get('IFCBEAM', 0)} / {report.count_by_class.get('IFCSLAB', 0)}")
    print(f"⚠️  Proxies / Indefinidos:  {report.total_proxies}")
    print(f"🔷 Geometrias B-Rep/Brep:  {report.total_breps}")
    print(f"⚡ Armaduras 3D (Reinf):   {report.total_reinforcements}")
    print(f"📍 Off-set Origem:          {report.coordinate_origin_offset_m}m")
    print("-" * 70)
    print(f"🎯 Rating Compatibilidade CYPECAD:  {report.overall_compatibility_rating_cypecad}%")
    print(f"🎯 Rating Compatibilidade CYPE 3D:  {report.overall_compatibility_rating_cype3d}%")
    print("=" * 70)
    
    if report.cypecad_incompatibilities:
        print("\n❌ INCOMPATIBILIDADES DETECTADAS PARA CYPECAD:")
        for idx, issue in enumerate(report.cypecad_incompatibilities, 1):
            print(f"  [{idx}] [{issue.severity.value}] {issue.issue_code}")
            print(f"      Descrição: {issue.description}")
            print(f"      Impacto:   {issue.impact}")
            print(f"      Solução:   {issue.corrective_action}\n")
            
    if report.cype3d_incompatibilities:
        print("⚠️ INCOMPATIBILIDADES DETECTADAS PARA CYPE 3D:")
        for idx, issue in enumerate(report.cype3d_incompatibilities, 1):
            print(f"  [{idx}] [{issue.severity.value}] {issue.issue_code}")
            print(f"      Descrição: {issue.description}")
            print(f"      Impacto:   {issue.impact}")
            print(f"      Solução:   {issue.corrective_action}\n")

if __name__ == "__main__":
    main()
