# -*- coding: utf-8 -*-
"""
pyRevit command: Import CYPE 3D structural bars (JSON) into Revit 2026.2.

Compatible with both IronPython 2.7/3.4 and CPython 3 (no f-strings, no type hints).
Design rules:
  - Vertical columns: instantiated by point (X, Y, Z_base) with base/top level & offset params.
  - Slanted columns & beams: instantiated by curve Line.CreateBound(p0, p1).
  - ZERO silent fallback: never grabs an arbitrary FamilySymbol containing 'Column'/'Framing'.
    Unmapped/missing families emit explicit [WARNING] logs, pyRevit alert dialog, and JSON log entries.
  - All lengths converted explicitly from SI meters to Revit internal feet (1 m = 3.280839895013123 ft).
"""

import io
import json
import math
import os
import sys

METERS_TO_FEET = 3.280839895013123


def meters_to_feet(val_m):
    return float(val_m) * METERS_TO_FEET


def normalize_profile_key(name):
    if not name:
        return u""
    return u" ".join(unicode_safe(name).strip().lower().split())


def unicode_safe(val):
    if val is None:
        return u""
    if sys.version_info[0] >= 3:
        return str(val)
    if isinstance(val, unicode):  # noqa: F821
        return val
    try:
        return val.decode("utf-8")
    except Exception:
        return unicode(str(val), "latin-1", "replace")  # noqa: F821


def load_json_utf8(path):
    with io.open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json_utf8(path, data):
    with io.open(path, "w", encoding="utf-8") as f:
        txt = json.dumps(data, ensure_ascii=False, indent=2)
        if sys.version_info[0] < 3 and isinstance(txt, str):
            txt = txt.decode("utf-8")
        f.write(txt)


def lookup_mapping_entry(mapping, profile_name):
    """Exact or whitespace/case-normalized profile lookup in family_mapping.json."""
    profiles = (mapping or {}).get("profiles") or {}
    if not profile_name:
        return None
    if profile_name in profiles:
        return profiles[profile_name]
    target = normalize_profile_key(profile_name)
    for k, v in profiles.items():
        if normalize_profile_key(k) == target:
            return v
    return None


def resolve_symbol_plan(mapping, category, profile_name, dimensions_m, warnings_list):
    """
    Pure helper (testable outside Revit) describing which FamilySymbol to resolve.
    Returns dict:
      {
        'status': 'MAPPED' | 'EXPLICIT_DEFAULT_FALLBACK' | 'UNMAPPED',
        'family_name': ...,
        'type_name': ...,
        'rfa_path': ...,
        'auto_duplicate': bool,
        'warning': str or None,
      }
    """
    defaults = (mapping or {}).get("defaults") or {}
    entry = lookup_mapping_entry(mapping, profile_name)
    auto_dup = bool(defaults.get("auto_duplicate_parametric_types", True))

    if entry is not None:
        return {
            "status": "MAPPED",
            "family_name": entry.get("family_name") or "",
            "type_name": entry.get("type_name") or "",
            "rfa_path": entry.get("rfa_path") or "",
            "auto_duplicate": auto_dup,
            "warning": None,
        }

    allow_default = bool(defaults.get("allow_default_fallback", False))
    if category == "COLUMN":
        def_fam = defaults.get("default_column_family_name") or ""
        def_type = defaults.get("default_column_base_type") or ""
        def_rfa = defaults.get("default_column_family_rfa") or ""
        cat_label = "Structural Columns"
    else:
        def_fam = defaults.get("default_beam_family_name") or ""
        def_type = defaults.get("default_beam_base_type") or ""
        def_rfa = defaults.get("default_beam_family_rfa") or ""
        cat_label = "Structural Framing"

    placeholder = def_fam.startswith("SUBSTITUIR_") or not def_fam
    label = unicode_safe(profile_name or "<sem perfil>")

    if allow_default and not placeholder and def_type and not def_type.startswith("SUBSTITUIR_"):
        msg = (
            u"[WARNING] Perfil '{0}' nao mapeado em family_mapping.json. "
            u"Tentando familia padrao configurada '{1} : {2}' ({3})."
        ).format(label, def_fam, def_type, cat_label)
        warnings_list.append(msg)
        return {
            "status": "EXPLICIT_DEFAULT_FALLBACK",
            "family_name": def_fam,
            "type_name": def_type,
            "rfa_path": def_rfa,
            "auto_duplicate": auto_dup,
            "warning": msg,
        }

    msg = (
        u"[WARNING] Perfil '{0}' nao encontrado no mapeamento nem na biblioteca do Revit ({1}). "
        u"Elemento ignorado (sem fallback silencioso)."
    ).format(label, cat_label)
    warnings_list.append(msg)
    return {
        "status": "UNMAPPED",
        "family_name": "",
        "type_name": "",
        "rfa_path": "",
        "auto_duplicate": False,
        "warning": msg,
    }


def _find_nearest_level(levels, target_z_ft):
    best = None
    best_dist = None
    for lv in levels:
        d = abs(lv.Elevation - target_z_ft)
        if best is None or d < best_dist:
            best = lv
            best_dist = d
    return best


def _find_base_and_top_levels(levels, z_base_ft, z_top_ft):
    """Pick highest level <= z_base (or nearest) and nearest level to z_top."""
    if not levels:
        return None, None
    sorted_lvs = sorted(levels, key=lambda l: l.Elevation)
    base_lv = None
    for lv in sorted_lvs:
        if lv.Elevation <= z_base_ft + 0.01:
            base_lv = lv
    if base_lv is None:
        base_lv = sorted_lvs[0]

    top_lv = _find_nearest_level(sorted_lvs, z_top_ft)
    if top_lv.Id == base_lv.Id:
        # Prefer a higher level if one exists above base
        higher = [lv for lv in sorted_lvs if lv.Elevation > base_lv.Elevation + 0.01]
        if higher:
            top_lv = higher[0]
    return base_lv, top_lv


def _collect_existing_global_ids(doc, DB):
    existing = set()
    for bic in (DB.BuiltInCategory.OST_StructuralFraming, DB.BuiltInCategory.OST_StructuralColumns):
        col = DB.FilteredElementCollector(doc).OfCategory(bic).WhereElementIsNotElementType()
        for el in col:
            p = el.get_Parameter(DB.BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS)
            if p and p.HasValue:
                txt = unicode_safe(p.AsString())
                if txt.startswith(u"CYPE3D|"):
                    parts = txt.split(u"|")
                    if len(parts) >= 2 and parts[1]:
                        existing.add(parts[1])
    return existing


def _build_symbol_index(doc, DB):
    """Return dict[(bic, family_name_lower, type_name_lower)] -> FamilySymbol."""
    index = {}
    for bic in (DB.BuiltInCategory.OST_StructuralFraming, DB.BuiltInCategory.OST_StructuralColumns):
        col = DB.FilteredElementCollector(doc).OfCategory(bic).OfClass(DB.FamilySymbol)
        for sym in col:
            fam_name = sym.Family.Name if sym.Family else u""
            type_name = DB.Element.Name.__get__(sym)
            index[(bic, fam_name.strip().lower(), type_name.strip().lower())] = sym
    return index


def _apply_parametric_dims(symbol, dimensions_m, param_map, DB):
    if not dimensions_m or not param_map:
        return
    for dim_key, param_name in param_map.items():
        val_m = dimensions_m.get(dim_key)
        if val_m is None or not param_name:
            continue
        p = symbol.LookupParameter(param_name)
        if p and not p.IsReadOnly and p.StorageType == DB.StorageType.Double:
            p.Set(meters_to_feet(val_m))


def _load_or_duplicate_symbol(
    doc, DB, bic, plan, dimensions_m, param_map, symbol_index, warnings_list, profile_label
):
    """
    Strictly resolve FamilySymbol without silent fallback to unrelated symbols.
    Returns (FamilySymbol or None, used_fallback_bool).
    """
    fam_name = unicode_safe(plan["family_name"]).strip()
    type_name = unicode_safe(plan["type_name"]).strip()
    rfa_path = unicode_safe(plan["rfa_path"]).strip()

    if not fam_name or not type_name:
        return None, False

    key = (bic, fam_name.lower(), type_name.lower())
    sym = symbol_index.get(key)

    if sym is None and rfa_path and os.path.exists(rfa_path):
        try:
            loaded_ref = doc.LoadFamily(rfa_path)
            if loaded_ref:
                doc.Regenerate()
                symbol_index.clear()
                symbol_index.update(_build_symbol_index(doc, DB))
                sym = symbol_index.get(key)
        except Exception as ex:
            warnings_list.append(
                u"[WARNING] Falha ao carregar RFA '{0}' para perfil '{1}': {2}".format(
                    rfa_path, profile_label, unicode_safe(ex)
                )
            )

    if sym is None and plan["auto_duplicate"]:
        # Only duplicate from the EXACT requested family name (never an unrelated family)
        base_sym = None
        for (s_bic, s_fam, _s_type), s_obj in symbol_index.items():
            if s_bic == bic and s_fam == fam_name.lower():
                base_sym = s_obj
                break
        if base_sym is not None:
            try:
                new_sym = base_sym.Duplicate(type_name)
                _apply_parametric_dims(new_sym, dimensions_m, param_map, DB)
                symbol_index[key] = new_sym
                sym = new_sym
            except Exception as ex:
                warnings_list.append(
                    u"[WARNING] Nao foi possivel duplicar tipo '{0}' na familia '{1}': {2}".format(
                        type_name, fam_name, unicode_safe(ex)
                    )
                )

    if sym is None:
        msg = (
            u"[WARNING] Familia/Tipo '{0} : {1}' (perfil '{2}') nao encontrado na biblioteca do Revit."
        ).format(fam_name, type_name, profile_label)
        warnings_list.append(msg)
        return None, False

    if not sym.IsActive:
        sym.Activate()
        doc.Regenerate()

    return sym, (plan["status"] == "EXPLICIT_DEFAULT_FALLBACK")


def main():
    from pyrevit import revit, DB, forms, script

    output = script.get_output()
    doc = revit.doc

    json_path = forms.pick_file(
        file_ext="json",
        title="Selecione o JSON de barras gerado por extract_cype3d_ifc.py",
    )
    if not json_path:
        return

    mapping_path = os.path.join(os.path.dirname(json_path), "family_mapping.json")
    if not os.path.exists(mapping_path):
        picked_map = forms.pick_file(
            file_ext="json",
            title="Selecione family_mapping.json (Cancelar para exigir mapeamento manual depois)",
        )
        mapping_path = picked_map or ""

    payload = load_json_utf8(json_path)
    mapping = load_json_utf8(mapping_path) if mapping_path and os.path.exists(mapping_path) else {}

    schema_ver = payload.get("schema_version")
    if schema_ver != "1.0.0":
        forms.alert(
            u"Versao de schema inesperada: '{0}'. Esperado '1.0.0'.".format(unicode_safe(schema_ver)),
            title="CYPE 3D Import",
            warn_icon=True,
        )
        return

    bars = payload.get("bars") or []
    if not bars:
        forms.alert(u"O JSON nao contem barras para importar.", title="CYPE 3D Import", warn_icon=True)
        return

    defaults = mapping.get("defaults") or {}
    param_map = defaults.get("param_map") or {}
    skip_existing = bool(defaults.get("skip_existing_global_ids", True))

    dry_run = forms.alert(
        u"Encontradas {0} barras no JSON.\nExecutar primeiro em modo DRY-RUN (apenas validar perfis e avisos, sem criar elementos)?".format(len(bars)),
        title="CYPE 3D Import — Revit 2026.2",
        yes=True,
        no=True,
    )

    levels = list(DB.FilteredElementCollector(doc).OfClass(DB.Level))
    if not levels:
        forms.alert(u"Nenhum nivel (Level) encontrado no projeto Revit ativo.", title="CYPE 3D Import", warn_icon=True)
        return

    existing_gids = _collect_existing_global_ids(doc, DB) if skip_existing else set()
    symbol_index = _build_symbol_index(doc, DB)

    created_beams = 0
    created_cols_vertical = 0
    created_cols_slanted = 0
    skipped_existing = 0
    skipped_unmapped = 0
    fallback_used = 0
    failed = []
    warnings_log = []

    if dry_run:
        output.print_md("## Dry-Run — Validacao de Perfis e Mapeamento")
        for bar in bars:
            cat = bar.get("category") or "BEAM"
            prof = bar.get("profile") or {}
            pname = prof.get("name")
            plan = resolve_symbol_plan(mapping, cat, pname, prof.get("dimensions_m"), warnings_log)
            if plan["status"] == "UNMAPPED":
                skipped_unmapped += 1
                output.print_md("- **UNMAPPED**: `{0}` ({1}) — perfil `{2}`".format(
                    bar.get("name"), cat, unicode_safe(pname)
                ))
            elif plan["status"] == "EXPLICIT_DEFAULT_FALLBACK":
                fallback_used += 1
                output.print_md("- **WARNING (Fallback padrao)**: `{0}` ({1}) — perfil `{2}` -> `{3} : {4}`".format(
                    bar.get("name"), cat, unicode_safe(pname), plan["family_name"], plan["type_name"]
                ))
            else:
                output.print_md("- OK: `{0}` ({1}) — `{2}` -> `{3} : {4}`".format(
                    bar.get("name"), cat, unicode_safe(pname), plan["family_name"], plan["type_name"]
                ))
        forms.alert(
            u"Dry-run concluido.\nTotal: {0}\nNao mapeados: {1}\nCom fallback padrao: {2}".format(
                len(bars), skipped_unmapped, fallback_used
            ),
            title="CYPE 3D Dry-Run",
            warn_icon=(skipped_unmapped > 0 or fallback_used > 0),
        )
        return

    tg = DB.TransactionGroup(doc, "Importar Barras CYPE 3D")
    tg.Start()
    t = DB.Transaction(doc, "Criar Pilares e Vigas CYPE 3D")
    t.Start()

    try:
        for bar in bars:
            gid = unicode_safe(bar.get("global_id"))
            name = unicode_safe(bar.get("name"))
            cat = bar.get("category") or "BEAM"
            ifc_class = unicode_safe(bar.get("ifc_class"))
            is_slanted = bool(bar.get("is_slanted", False))
            prof = bar.get("profile") or {}
            pname = prof.get("name")
            dims = prof.get("dimensions_m") or {}
            rot_rad = float(bar.get("cross_section_rotation_rad") or 0.0)

            if skip_existing and gid in existing_gids:
                skipped_existing += 1
                continue

            bic = (
                DB.BuiltInCategory.OST_StructuralColumns
                if cat == "COLUMN"
                else DB.BuiltInCategory.OST_StructuralFraming
            )
            plan = resolve_symbol_plan(mapping, cat, pname, dims, warnings_log)
            if plan["status"] == "UNMAPPED":
                skipped_unmapped += 1
                continue

            sym, used_fb = _load_or_duplicate_symbol(
                doc, DB, bic, plan, dims, param_map, symbol_index, warnings_log, unicode_safe(pname)
            )
            if sym is None:
                skipped_unmapped += 1
                continue
            if used_fb:
                fallback_used += 1

            s_m = bar.get("start_m")
            e_m = bar.get("end_m")
            if not s_m or not e_m:
                failed.append({"global_id": gid, "name": name, "error": "MISSING_COORDINATES"})
                continue

            p0 = DB.XYZ(meters_to_feet(s_m[0]), meters_to_feet(s_m[1]), meters_to_feet(s_m[2]))
            p1 = DB.XYZ(meters_to_feet(e_m[0]), meters_to_feet(e_m[1]), meters_to_feet(e_m[2]))
            if p0.DistanceTo(p1) < 0.01:
                failed.append({"global_id": gid, "name": name, "error": "LENGTH_TOO_SHORT"})
                continue

            try:
                if cat == "COLUMN" and not is_slanted:
                    # Vertical column: instantiate by POINT + base/top level & offsets
                    base_pt = p0 if p0.Z <= p1.Z else p1
                    top_pt = p1 if p0.Z <= p1.Z else p0
                    base_lv, top_lv = _find_base_and_top_levels(levels, base_pt.Z, top_pt.Z)
                    inst = doc.Create.NewFamilyInstance(
                        base_pt, sym, base_lv, DB.Structure.StructuralType.Column
                    )
                    p_base_lv = inst.get_Parameter(DB.BuiltInParameter.FAMILY_BASE_LEVEL_PARAM)
                    p_top_lv = inst.get_Parameter(DB.BuiltInParameter.FAMILY_TOP_LEVEL_PARAM)
                    p_base_off = inst.get_Parameter(DB.BuiltInParameter.FAMILY_BASE_LEVEL_OFFSET_PARAM)
                    p_top_off = inst.get_Parameter(DB.BuiltInParameter.FAMILY_TOP_LEVEL_OFFSET_PARAM)
                    if p_base_lv and not p_base_lv.IsReadOnly:
                        p_base_lv.Set(base_lv.Id)
                    if p_top_lv and not p_top_lv.IsReadOnly:
                        p_top_lv.Set(top_lv.Id)
                    if p_base_off and not p_base_off.IsReadOnly:
                        p_base_off.Set(base_pt.Z - base_lv.Elevation)
                    if p_top_off and not p_top_off.IsReadOnly:
                        p_top_off.Set(top_pt.Z - top_lv.Elevation)
                    if abs(rot_rad) > 1e-4:
                        axis_line = DB.Line.CreateBound(base_pt, DB.XYZ(base_pt.X, base_pt.Y, base_pt.Z + 1.0))
                        DB.ElementTransformUtils.RotateElement(doc, inst.Id, axis_line, rot_rad)
                    created_cols_vertical += 1
                else:
                    # Beam or slanted column: instantiate by CURVE
                    line = DB.Line.CreateBound(p0, p1)
                    ref_lv = _find_nearest_level(levels, min(p0.Z, p1.Z))
                    st_type = (
                        DB.Structure.StructuralType.Column
                        if cat == "COLUMN"
                        else DB.Structure.StructuralType.Beam
                    )
                    inst = doc.Create.NewFamilyInstance(line, sym, ref_lv, st_type)
                    if abs(rot_rad) > 1e-4:
                        p_rot = inst.get_Parameter(DB.BuiltInParameter.STRUCTURAL_BEND_DIR_ANGLE)
                        if p_rot and not p_rot.IsReadOnly:
                            p_rot.Set(rot_rad)
                    if cat == "COLUMN":
                        created_cols_slanted += 1
                    else:
                        created_beams += 1

                # Traceability metadata
                p_comm = inst.get_Parameter(DB.BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS)
                if p_comm and not p_comm.IsReadOnly:
                    p_comm.Set(u"CYPE3D|{0}|{1}|{2}".format(gid, ifc_class, unicode_safe(pname)))
                p_mark = inst.get_Parameter(DB.BuiltInParameter.ALL_MODEL_MARK)
                if p_mark and not p_mark.IsReadOnly and name:
                    p_mark.Set(name)

            except Exception as ex:
                failed.append({
                    "global_id": gid,
                    "name": name,
                    "category": cat,
                    "profile": pname,
                    "error": unicode_safe(ex),
                })

        t.Commit()
        tg.Assimilate()
    except Exception:
        if t.HasStarted():
            t.RollBack()
        tg.RollBack()
        raise

    log_path = json_path.replace(".json", "_revit_import_log.json")
    log_payload = {
        "source_json": json_path,
        "mapping_json": mapping_path or None,
        "created_beams": created_beams,
        "created_columns_vertical": created_cols_vertical,
        "created_columns_slanted": created_cols_slanted,
        "skipped_existing": skipped_existing,
        "skipped_unmapped": skipped_unmapped,
        "fallback_used_count": fallback_used,
        "failed_count": len(failed),
        "warnings": warnings_log,
        "failed_elements": failed,
        "native_element_creation_verified": False,
    }
    save_json_utf8(log_path, log_payload)

    if warnings_log:
        output.print_md("## Avisos de Mapeamento / Biblioteca ({0})".format(len(warnings_log)))
        for w in warnings_log[:50]:
            output.print_md("- {0}".format(w))

    summary_msg = (
        u"Importacao concluida:\n"
        u"- Vigas criadas: {0}\n"
        u"- Pilares verticais criados: {1}\n"
        u"- Pilares inclinados criados: {2}\n"
        u"- Ignorados (ja existentes): {3}\n"
        u"- Ignorados (sem familia mapeada): {4}\n"
        u"- Fallback padrao explicito usado: {5}\n"
        u"- Falhas: {6}\n\n"
        u"Log salvo em: {7}"
    ).format(
        created_beams,
        created_cols_vertical,
        created_cols_slanted,
        skipped_existing,
        skipped_unmapped,
        fallback_used,
        len(failed),
        log_path,
    )
    forms.alert(
        summary_msg,
        title="CYPE 3D Import — Resultado",
        warn_icon=(len(warnings_log) > 0 or len(failed) > 0),
    )


if __name__ == "__main__":
    main()
