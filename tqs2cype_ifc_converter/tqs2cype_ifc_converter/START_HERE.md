# Começar em Windows

1. Extraia o ZIP para uma pasta local.
2. Abra o PowerShell nessa pasta.
3. Instale o Python 3.10+ (3.11 recomendado).
4. Execute:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\run_windows.ps1 -InputIfc "C:\CAMINHO\MODELO_TQS.ifc" -OutputIfc "C:\CAMINHO\MODELO_CYPECAD.ifc"
```

5. Abra `tqs2cype_report.json` e revise todos os elementos com status `NEEDS_MANUAL_CLASSIFICATION`, `BELOW_CONFIDENCE_THRESHOLD`, `REVIEW_REQUIRED` e `GEOMETRY_REBUILD_FAILED`.
6. Importe o IFC convertido em CYPECAD > Nova obra > Introdução automática IFC.

**Antes de usar `config/mapping.example.json`:** substitua os identificadores de exemplo pelos `GlobalId` reais, ou remova os overrides fictícios. As regras regex devem corresponder à convenção de nomenclatura realmente verificada no IFC. Nunca habilite uma regra para tags curtas como `P12` sem confirmar que, nesse export, essa convenção identifica pilares e não outros elementos.
