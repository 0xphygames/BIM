# CYPE 3D → Revit 2026.2 (Extrator JSON + Plugin pyRevit)

Pipeline desacoplado para importar barras estruturais do **CYPE 3D** (`IfcBeam`, `IfcColumn` e `IfcStructuralCurveMember`) como elementos nativos no **Revit 2026.2** sem depender de `ifcopenshell` dentro do pyRevit.

## 1. Extrair barras para JSON (somente leitura)

No PowerShell (na raiz do repositório):

```powershell
python tools/cype3d_to_revit/extract_cype3d_ifc.py "C:\CAMINHO\Estrutura.ifc" -o "C:\CAMINHO\Estrutura_cype3d_bars.json"
```

- Preserva o IFC original intacto (verifica SHA-256 antes e depois).
- Normaliza coordenadas para metros (SI) **sem assumir unidade**: se `LENGTHUNIT` não estiver declarado, os elementos vão para `skipped[]`.
- Resolve `IfcLocalPlacement` acumulado, `IfcExtrudedAreaSolid`, `IfcMappedItem`, `IfcPolyline`/`IfcEdge`/`IfcTrimmedCurve`.
- Prioridade de nome de perfil (nunca usa `IfcRoot.Name`):
  1. `IfcElement.ObjectType`
  2. Entidade de perfil (`IfcIShapeProfileDef`, `IfcRectangleProfileDef`, `IfcCompositeProfileDef`, `IfcCircleProfileDef`, etc.)
  3. PropertySets (`Pset_BeamCommon`, `Pset_ColumnCommon`, `Pset_TQS_Geometria`)

## 2. Configurar `family_mapping.json`

Copie `family_mapping.example.json` para `family_mapping.json` na mesma pasta do JSON gerado e preencha:
- Caminhos reais das famílias `.rfa`, `family_name` e `type_name` do seu Revit 2026.2.
- `allow_default_fallback`: `false` (padrão) impede qualquer substituição automática; se `true`, só usa o par `default_*_family_name` / `default_*_base_type` explicitamente configurado e registra `[WARNING]` no console e no log.

## 3. Instalar e rodar no pyRevit (Revit 2026.2)

1. Copie ou adicione a pasta `Cype3DImport.extension/` nas *Custom Extension Directories* do pyRevit.
2. Recarregue o pyRevit (**pyRevit → Reload**).
3. Na aba **Cype3D → Import → Importar Barras CYPE 3D**:
   - Selecione `Estrutura_cype3d_bars.json`.
   - Rode primeiro em modo **DRY-RUN** para conferir todos os perfis mapeados/avisos.
   - Depois execute a criação:
     - **Pilares verticais** são criados por **ponto** `(X, Y, Z_base)` com `FAMILY_BASE_LEVEL_PARAM`, `FAMILY_TOP_LEVEL_PARAM` e *offsets*.
     - **Vigas e pilares inclinados** são criados por **curva** `Line.CreateBound(p0, p1)`.
   - Confira o resumo e o arquivo `*_revit_import_log.json` gerado ao lado do JSON (`native_element_creation_verified` permanece `false` até validação visual no Revit).

## 4. Rodar testes unitários do extrator

```bash
python3 -m unittest discover -s tools/cype3d_to_revit/tests -v
```
