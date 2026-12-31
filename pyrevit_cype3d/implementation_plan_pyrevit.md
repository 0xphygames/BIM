# 📌 Plano de Implementação: CYPE 3D x Revit via pyRevit (Marco M4.1)

## 1. Visão Geral
Este módulo viabiliza a conversão de estruturas físicas e analíticas exportadas pelo **CYPE 3D** em elementos nativos e editáveis no **Autodesk Revit** (`.rvt` / `.rfa`), contornando a limitação de importação como `DirectShape` não paramétrico.

---

## 2. Arquitetura em Duas Camadas

```
[ CYPE 3D IFC ] 
       │
       ▼ (Camada 1: CPython 3 + IfcOpenShell / STEP Parser)
[ cype3d_extractor.py ]
       │
       ▼
[ cype3d_to_revit.json + family_mapping.json ]
       │
       ▼ (Camada 2: IronPython 2.7 / CPython 3 dentro do Revit API)
[ pyRevit Plugin: ImportCype3D.pushbutton/script.py ]
       │
       ▼
[ Revit: Structural Framing & Columns Nativos (.rvt) ]
```

---

## 3. Decisões Técnicas Confirmadas (Seção 9)

1. **Compatibilidade Dual (IronPython 2.7 & CPython 3.x)**:
   - O código do plugin pyRevit (`script.py`) é escrito respeitando as limitações do IronPython 2.7 (sem f-strings avançadas de Python 3.12, uso de `.format()`, tipos nativos da Revit API `Autodesk.Revit.DB`).
   - O extrator (`cype3d_extractor.py`) roda em CPython 3 no backend/CLI.

2. **Fixtures IFC Sintéticas para Testes**:
   - Como arquivos reais do CYPE 3D variam por projeto, a suíte de testes utiliza gerador de fixtures IFC2x3/IFC4 sintéticas em formato STEP (criando `IfcStructuralCurveMember`, `IfcBeam`, `IfcColumn` e `IfcCartesianPoint`).

3. **Mapeamento de Famílias Desacoplado (`family_mapping.json`)**:
   - O mapeamento entre a nomenclatura de perfis do CYPE 3D (ex: `W200x22.5`, `R20x40`) e as Famílias `.rfa` / Tipos (`FamilySymbol`) do Revit é feito via arquivo JSON configurável, permitindo substituição sem alterar o código-fonte.

---

## 4. Estrutura da Extensão pyRevit (`Cype3DImport.extension`)

- `Cype3D.tab/BIMInterop.panel/ImportCype3D.pushbutton/bundle.yaml`: Configuração do botão no painel pyRevit.
- `Cype3D.tab/BIMInterop.panel/ImportCype3D.pushbutton/script.py`: Script de execução no Revit API que:
  1. Solicita a seleção do `cype3d_to_revit.json` e do `family_mapping.json`.
  2. Inicia uma `Transaction` no documento ativo do Revit.
  3. Garante o carregamento/localização do `FamilySymbol` de vigas (`Structural Framing`) ou pilares (`Structural Columns`).
  4. Invoca `doc.Create.NewFamilyInstance(curve, familySymbol, level, structuralType)`.
  5. Ajusta rotações da seção (`STRUCTURAL_BEND_DIR_ANGLE` / `STRUCTURAL_CAMBER_ANGLE`) e atribui o `GlobalId` original nos comentários do elemento.
