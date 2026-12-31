# Plano — Plugin pyRevit para Importação de Barras CYPE 3D → Revit 2026.2

Status: **AGUARDANDO APROVAÇÃO**. Nenhum código criado ou alterado.

## 1. Objetivo

Importar barras estruturais do **CYPE 3D** (`Estrutura.ifc`, IFC4: `151 IfcBeam` + `39 IfcColumn`, 100% `IfcExtrudedAreaSolid`, sem `IfcStructuralCurveMember`) como elementos nativos no **Revit 2026.2**:

- `IfcBeam` → **Structural Framing** (`OST_StructuralFraming`)
- `IfcColumn` → **Structural Columns** (`OST_StructuralColumns`)

A estratégia desacopla leitura IFC e criação no Revit via **JSON intermediário**, eliminando dependências pesadas (`ifcopenshell` / `numpy`) dentro do pyRevit.

---

## 2. Premissas e Fatos Ainda Não Verificados

**Confirmado pelo usuário:**
- Entrada de referência: `Estrutura.ifc` (IFC4, `151 IFCBEAM` + `39 IFCCOLUMN`, 100% `IFCEXTRUDEDAREASOLID`).
- Destino: **Revit 2026.2** (pyRevit).
- Escopo v1: somente **Structural Framing** e **Structural Columns** com mapeamento para famílias `.rfa`.

**Não verificado neste ambiente (precisa de evidência antes da execução no Revit):**
- `Estrutura.ifc` **não está** neste workspace — nomes reais de perfis (`IfcProfileDef`), materiais, unidades originais, pavimentos e eventual inclinação das barras ainda não foram inspecionados.
- Os caminhos/nomes das famílias `.rfa` e dos parâmetros de seção (`b`, `h`, `d`, `bf`, `tf`, `tw`, etc.) do template Revit 2026.2 do usuário ainda não foram informados.
- O Revit 2026.2 não está disponível neste ambiente; o plugin só poderá receber `native_element_creation_verified=true` após teste manual no Revit.
- Confirmar qual engine o pyRevit do usuário está usando (**CPython 3** vs. **IronPython 2.7/3.4**) para compatibilidade de sintaxe e `json`/encoding UTF-8.

---

## 3. Estrutura de Arquivos Planejada

```text
tools/cype3d_to_revit/
├── extract_cype3d_ifc.py         # CLI extrator IFC4 → JSON (somente leitura no IFC original)
├── family_mapping.example.json   # Mapeamento explícito perfil/classe → .rfa, Família, Tipo e parâmetros
├── tests/
│   └── test_extract_cype3d.py    # Testes unitários com fixture IFC4 sintética (m, mm, extrusão, rotação)
└── README.md                     # Instruções de uso (Windows/PowerShell + instalação no pyRevit)

Cype3DImport.extension/
└── Cype3D.tab/
    └── Import.panel/
        └── ImportarBarras.pushbutton/
            ├── bundle.yaml       # Metadados do botão pyRevit (título, tooltip, engine)
            └── script.py         # Plugin Revit API (lê JSON + mapping → cria barras nativas + log)
```

---

## 4. Contrato JSON Intermediário (`schema_version: "1.0.0"`)

O extrator **não modifica** o IFC original e normaliza tudo internamente para **SI (metros e radianos)**, mantendo unidade original, fator de escala e proveniência (`PROJECT_DIRECTIVES.md`):

```json
{
  "schema_version": "1.0.0",
  "source": {
    "file_name": "Estrutura.ifc",
    "sha256": "...",
    "ifc_schema": "IFC4",
    "original_length_unit": "METRE",
    "length_factor_to_meters": 1.0,
    "extracted_at": "2026-12-31T00:00:00Z"
  },
  "levels": [
    { "name": "Nivel 0", "elevation_m": 0.0, "global_id": "..." }
  ],
  "bars": [
    {
      "global_id": "...",
      "express_id": 123,
      "ifc_class": "IFCBEAM",
      "category": "BEAM",
      "name": "...",
      "object_type": "...",
      "storey_name": "Nivel 0",
      "material_name": "...",
      "start_m": [0.0, 0.0, 3.0],
      "end_m": [5.0, 0.0, 3.0],
      "length_m": 5.0,
      "local_x_axis": [1.0, 0.0, 0.0],
      "local_z_axis": [0.0, 0.0, 1.0],
      "cross_section_rotation_rad": 0.0,
      "profile": {
        "ifc_type": "IfcRectangleProfileDef",
        "name": "15x40",
        "dimensions_m": { "width": 0.15, "depth": 0.40 },
        "provenance": "declared_ifc"
      },
      "is_slanted": false,
      "warnings": []
    }
  ],
  "skipped": [],
  "summary": {
    "total_beams": 151,
    "total_columns": 39,
    "unparsed_count": 0
  }
}
```

Regras obrigatórias do extrator:
- Reutilizar o parser STEP existente em `ifc_analyzer_engine/ifc_analyzer/parsers/step_reader.py` como fallback sem dependência C++, com suporte opcional a `ifcopenshell` quando instalado.
- Resolver cadeia completa de `IfcLocalPlacement` (relativo → absoluto), `IfcExtrudedAreaSolid.Position`, `ExtrudedDirection` e `Depth` para obter `start_m`, `end_m` e vetor de orientação da seção transversal.
- Calcular `cross_section_rotation_rad` a partir da direção de referência da seção em relação ao plano vertical de referência do Revit (para pilares e vigas).
- Nunca descartar elementos silenciosamente: qualquer entidade fora de `IfcExtrudedAreaSolid` ou com atributo ausente vai para `skipped[]` com motivo explícito.

---

## 5. Funcionamento do Plugin pyRevit (`script.py`)

1. **Seleção de arquivos** via `pyrevit.forms.pick_file`:
   - JSON gerado pelo extrator (`*_cype3d_bars.json`).
   - JSON de mapeamento de famílias (opcional, ou padrão `family_mapping.json` na mesma pasta).
2. **Validação pré-transação:**
   - Verifica `schema_version`, contagem de barras, unidades e presença das famílias `.rfa` / `FamilySymbol` no projeto ativo ou caminho `.rfa` indicado.
   - Modo **dry-run** opcional (exibe lista de perfis não mapeados antes de criar qualquer elemento).
3. **Carregamento e ativação de tipos (`FamilySymbol`):**
   - Tenta localizar `FamilyName` + `TypeName` já carregados no documento; caso não exista, tenta `doc.LoadFamily(rfa_path)`.
   - Se o tipo exato não existir para um perfil paramétrico (retangular/circular), duplica um tipo base (`symbol.Duplicate(new_name)`) e aplica os parâmetros mapeados (convertidos de metros para **pés internos do Revit**: `1 m = 3.280839895013123 ft`).
   - Garante `symbol.Activate()` e `doc.Regenerate()` antes de instanciar.
4. **Criação das barras dentro de `TransactionGroup` / `Transaction`:**
   - **Vigas (`BEAM`):** `Line.CreateBound(p0_ft, p1_ft)` + `doc.Create.NewFamilyInstance(line, symbol, ref_level, StructuralType.Beam)`.
     - Desativar *joins* automáticos apenas se configurado (evita deslocamento acidental do eixo analítico).
     - Aplicar rotação da seção (`STRUCTURAL_BEND_DIR_ANGLE` / `Cross-Section Rotation`) quando diferente de zero.
   - **Pilares (`COLUMN`):**
     - Vertical: `NewFamilyInstance(base_pt_ft, symbol, base_level, StructuralType.Column)` + ajuste de `FAMILY_BASE_LEVEL_PARAM`, `FAMILY_TOP_LEVEL_PARAM`, `FAMILY_BASE_LEVEL_OFFSET_PARAM` e `FAMILY_TOP_LEVEL_OFFSET_PARAM`.
     - Inclinado (`is_slanted: true`): `NewFamilyInstance(line, symbol, base_level, StructuralType.Column)`.
     - Aplicar rotação da seção em torno de Z vertical quando necessário.
5. **Rastreabilidade:**
   - Gravar em `ALL_MODEL_INSTANCE_COMMENTS` (ou parâmetro compartilhado configurável) `CYPE3D|{global_id}|{ifc_class}|{profile.name}` e em `ALL_MODEL_MARK` o nome original.
6. **Prevenção de duplicatas (idempotência básica):**
   - Antes de criar, checar se já existe elemento com o mesmo `GlobalId` registrado em `Comments`, pulando ou reportando conforme escolha do usuário.
7. **Relatório final (`*_revit_import_log.json` + resumo no console pyRevit):**
   - Separa `created_beams`, `created_columns`, `skipped_existing`, `unmapped_profiles` e `failed_elements` com exceção detalhada.
   - Respeita `native_element_creation_verified: false` até revisão visual no Revit 2026.2.

---

## 6. Mapeamento `.rfa` (`family_mapping.example.json`)

```json
{
  "defaults": {
    "auto_duplicate_parametric_types": true,
    "skip_existing_global_ids": true,
    "default_beam_family_rfa": "C:/CAMINHO/FAMILIAS/Viga_Retangular.rfa",
    "default_beam_family_name": "SUBSTITUIR_NOME_FAMILIA_VIGA",
    "default_beam_base_type": "SUBSTITUIR_TIPO_BASE_VIGA",
    "default_column_family_rfa": "C:/CAMINHO/FAMILIAS/Pilar_Retangular.rfa",
    "default_column_family_name": "SUBSTITUIR_NOME_FAMILIA_PILAR",
    "default_column_base_type": "SUBSTITUIR_TIPO_BASE_PILAR",
    "param_map": {
      "width": "b",
      "depth": "h",
      "diameter": "d"
    }
  },
  "profiles": {
    "IPE 200": {
      "category": "BEAM",
      "rfa_path": "C:/CAMINHO/FAMILIAS/IPE.rfa",
      "family_name": "IPE",
      "type_name": "IPE 200"
    }
  }
}
```

*(Valores de exemplo deverão ser substituídos pelos nomes reais de perfis do `Estrutura.ifc` e das famílias `.rfa` do seu Revit 2026.2.)*

---

## 7. Fora do Escopo (v1)

- Lajes (`IfcSlab`), fundações (`IfcFooting`), paredes (`IfcWall`).
- Vínculos/apoios analíticos, rótulas, liberações de extremidade, cargas e combinações (`PROJECT_DIRECTIVES.md` §1.10).
- Conversão de geometria B-Rep/malha arbitrária (apenas `IfcExtrudedAreaSolid`).
- Execução de `ifcopenshell` dentro do pyRevit.

---

## 8. Verificação Planejada

1. **Testes automatizados (neste ambiente, Python):**
   - Criar fixtures IFC4 sintéticas cobrindo: viga horizontal, viga inclinada, pilar vertical, pilar inclinado, perfil retangular/circular/nomeado (ex.: `IPE 200`), unidade em metros e milímetros, atributo ausente e entidade não-extrusão (`IfcFacetedBrep` → vai para `skipped[]`).
   - Executar `pytest` validando coordenadas em metros, comprimentos, rotações e integridade do JSON.
2. **Validação manual no Revit 2026.2 (pelo usuário):**
   - Rodar `extract_cype3d_ifc.py` sobre o `Estrutura.ifc` real e conferir contagens (`151` vigas + `39` pilares).
   - Preencher `family_mapping.json` com as famílias `.rfa` reais.
   - Executar o botão **Importar Barras** no pyRevit em um projeto limpo (primeiro em dry-run, depois efetivo).
   - Conferir no Revit: contagem em *Structural Framing* e *Structural Columns*, alinhamento/rotação das seções e log `*_revit_import_log.json`.

---

## 9. Decisões para Confirmar Antes de Implementar

1. **Engine do pyRevit:** seu ambiente usa **IronPython** ou **CPython 3**? (Por padrão posso escrever código compatível com ambos — Python 2.7/3 sem f-strings nem type hints em `script.py`.)
2. **Estrutura de pastas:** aprova `tools/cype3d_to_revit/` + `Cype3DImport.extension/` na raiz do repositório?
3. **Nomes reais dos perfis e `.rfa`:** se quiser que eu já preencha o `family_mapping.json`, envie o relatório de perfis do `Estrutura.ifc` (ou o próprio arquivo) e os nomes das famílias `.rfa` que pretende usar no Revit 2026.2.
