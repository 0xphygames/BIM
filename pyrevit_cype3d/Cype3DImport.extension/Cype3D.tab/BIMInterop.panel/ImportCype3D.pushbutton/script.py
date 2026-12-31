# -*- coding: utf-8 -*-
"""
pyRevit Command Script: Import CYPE 3D Bars to Native Revit Structural Elements (.rvt)
--------------------------------------------------------------------------------------
Este script executa dentro do Autodesk Revit (via pyRevit) e cria instâncias
nativas de Structural Framing (Vigas) e Structural Columns (Pilares) a partir
do JSON gerado pelo cype3d_extractor.py.

Compatível com IronPython 2.7 e CPython 3.
"""

from __future__ import print_function
import sys
import os
import json

# Tenta importar bibliotecas da Revit API e pyRevit
try:
    import clr
    clr.AddReference('RevitAPI')
    clr.AddReference('RevitAPIUI')
    from Autodesk.Revit.DB import (
        Transaction, XYZ, Line, XYZ, StructuralType,
        FilteredElementCollector, FamilySymbol, Level, BuiltInParameter
    )
    from pyrevit import forms, script
    REVIT_AVAILABLE = True
except Exception:
    REVIT_AVAILABLE = False


def load_json_file(file_path):
    with open(file_path, 'r') as f:
        return json.load(f)


def find_level_below(doc, z_m):
    """Retorna o nível com maior cota que não passa de z (em metros). Usa o primeiro nível se nenhum couber."""
    levels = list(FilteredElementCollector(doc).OfClass(Level).ToElements())
    if not levels:
        return None
    levels.sort(key=lambda lv: lv.Elevation)
    z_ft = z_m * 3.28084
    chosen = levels[0]
    for lv in levels:
        if lv.Elevation <= z_ft + 0.001:
            chosen = lv
    return chosen


def get_family_symbol(doc, family_name, symbol_name, is_column=False):
    """
    Localiza o FamilySymbol no documento ativo do Revit.
    """
    target_class = FamilySymbol
    collector = FilteredElementCollector(doc).OfClass(target_class)
    
    for symbol in collector.ToElements():
        fam = symbol.Family
        if fam.Name == family_name and (symbol.Name == symbol_name or not symbol_name):
            if not symbol.IsActive:
                symbol.Activate()
            return symbol
            
    return None


def get_default_symbol(doc, is_column):
    """Família padrão da categoria. Só é usada com aviso explícito no log."""
    for symbol in FilteredElementCollector(doc).OfClass(FamilySymbol).ToElements():
        fam_name = symbol.Family.Name
        if is_column and "Column" in fam_name:
            if not symbol.IsActive:
                symbol.Activate()
            return symbol
        if not is_column and ("Framing" in fam_name or "Beam" in fam_name):
            if not symbol.IsActive:
                symbol.Activate()
            return symbol
    return None


def import_cype3d_elements(json_file_path, mapping_file_path=None):
    if not REVIT_AVAILABLE:
        print("[ERRO] O script deve ser executado dentro do Autodesk Revit via pyRevit.")
        return

    doc = __revit__.ActiveUIDocument.Document
    data = load_json_file(json_file_path)
    
    mapping = {}
    if mapping_file_path and os.path.exists(mapping_file_path):
        mapping = load_json_file(mapping_file_path).get("profile_mappings", {})

    elements = data.get("elements", [])
    if not elements:
        print("[AVISO] Nenhum elemento encontrado no arquivo JSON.")
        return

    # Inicia a transação de criação de elementos no Revit
    t = Transaction(doc, "Importar Estrutura CYPE 3D")
    t.Start()

    created_count = 0
    errors_count = 0
    fallback_count = 0

    try:
        for elem in elements:
            try:
                sp = elem["start_point"]
                ep = elem["end_point"]

                # Conversão de metros para pés (1 m = 3,28084 ft; unidade interna da Revit API)
                ft_scale = 3.28084
                p1 = XYZ(sp["x"] * ft_scale, sp["y"] * ft_scale, sp["z"] * ft_scale)
                p2 = XYZ(ep["x"] * ft_scale, ep["y"] * ft_scale, ep["z"] * ft_scale)

                # Evita linhas de comprimento zero
                if p1.DistanceTo(p2) < 0.001:
                    errors_count += 1
                    print("[AVISO] Elemento %s com comprimento zero: ignorado." % elem.get("name", "N/A"))
                    continue

                is_column = elem.get("category") == "StructuralColumns"
                profile_name = elem.get("profile_name") or ""
                mapped_info = mapping.get(profile_name, {}) if profile_name else {}
                fam_name = mapped_info.get("revit_family")
                sym_name = mapped_info.get("revit_symbol", None)

                symbol = None
                if fam_name:
                    symbol = get_family_symbol(doc, fam_name, sym_name, is_column=is_column)
                if symbol is None:
                    symbol = get_default_symbol(doc, is_column)
                    fallback_count += 1
                    print("[WARNING] Perfil '%s' (%s) sem família mapeada/encontrada no projeto. "
                          "Usando família padrão '%s'." % (
                              profile_name or "?", elem.get("name", "N/A"),
                              symbol.Family.Name if symbol else "NENHUMA"))
                if symbol is None:
                    errors_count += 1
                    print("[ERRO] Sem família de %s disponível no projeto para %s." % (
                        "pilar" if is_column else "viga", elem.get("name", "N/A")))
                    continue

                if is_column:
                    # Pilar: instância por ponto de base; nível = cota mais próxima abaixo da base
                    base_level = find_level_below(doc, min(sp["z"], ep["z"]))
                    base_pt = p1 if sp["z"] <= ep["z"] else p2
                    instance = doc.Create.NewFamilyInstance(
                        base_pt, symbol, base_level, StructuralType.Column
                    )
                else:
                    # Viga: instância pela linha de eixo
                    base_level = find_level_below(doc, min(sp["z"], ep["z"]))
                    curve = Line.CreateBound(p1, p2)
                    instance = doc.Create.NewFamilyInstance(
                        curve, symbol, base_level, StructuralType.Beam
                    )
                
                # Armazena o GlobalId do CYPE 3D no parâmetro Comments
                param_comments = instance.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS)
                if param_comments and not param_comments.IsReadOnly:
                    param_comments.Set("CYPE3D_GlobalId:" + elem.get("global_id", ""))
                
                created_count += 1
                
            except Exception as ex:
                errors_count += 1
                print("[ERRO no elemento %s]: %s" % (elem.get("name", "N/A"), str(ex)))

        t.Commit()
        print("[SUCESSO] Importação finalizada!")
        print(" -> Elementos criados no Revit: %d" % created_count)
        print(" -> Elementos com erro/incompatíveis: %d" % errors_count)
        print(" -> Elementos com família padrão (sem mapeamento): %d" % fallback_count)
        skipped_n = len(data.get("skipped", []))
        if skipped_n:
            print(" -> Descartados na extração (ver 'skipped' no JSON): %d" % skipped_n)
        print(" -> Topo dos pilares não é vinculado a nível nesta versão: verificar no Revit.")

    except Exception as e:
        t.RollBack()
        print("[FALHA] Transação cancelada: %s" % str(e))


if __name__ == "__main__":
    if REVIT_AVAILABLE:
        # Interface pyRevit para seleção de arquivos
        json_path = forms.pick_file(file_ext="json", title="Selecione o cype3d_to_revit.json")
        if json_path:
            map_path = forms.pick_file(file_ext="json", title="Selecione o family_mapping.json (Opcional)")
            import_cype3d_elements(json_path, map_path)
    else:
        print("Módulo script.py pyRevit pronto para execução no Autodesk Revit.")
