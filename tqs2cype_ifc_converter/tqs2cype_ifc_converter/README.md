# TQS2CYPE IFC Converter — 0.1.0

Conversor não destrutivo para normalizar IFC exportado pelo TQS em direção ao perfil de entidades físicas lidas pela opção **Introdução automática IFC** do CYPECAD.

> **Estado:** protótipo técnico. Não é certificado pela CYPE e ainda não foi validado com o IFC real do projeto nem dentro da versão de CYPECAD do usuário.

## O que a versão 0.1 faz

- Abre IFC2x3/IFC4 usando IfcOpenShell e preserva o schema de origem.
- Mantém o IFC original sem alterações e escreve um novo IFC de saída.
- Identifica elementos físicos já classificados (`IfcColumn`, `IfcSlab`, `IfcFooting`, `IfcWall`, `IfcRoof`, `IfcBeam`).
- Classifica `IfcBuildingElementProxy` apenas quando nome/propriedades indicam uma classe com confiança suficiente.
- Permite overrides manuais por `GlobalId` em `config/mapping.example.json`.
- Usa o motor M2 para analisar produtos com `IfcFaceBasedSurfaceModel`.
- Para colunas com extrusão confirmada, seção circular/retangular e sem vazios internos, substitui a representação `Body` por `IfcExtrudedAreaSolid` paramétrico.
- Preserva a geometria original quando a inferência não for segura.
- Adiciona `Pset_TQS2CYPE_Conversion` com rastreabilidade da conversão.
- Reabre o IFC escrito, conta classes e gera relatório JSON.

## Limitações deliberadas

1. **Vigas comuns:** a lista oficial de entidades importadas pelo CYPECAD inclui `IfcBeam` em condição específica de viga de fundação sobreposta a sapatas. Ela não documenta importação genérica de todas as vigas convencionais como vigas nativas. O conversor mantém a semântica `IfcBeam`, mas avisa que a criação nativa não está garantida.
2. **Pilares:** a documentação da CYPE indica que colunas representadas por faces só são interpretadas quando a seção é circular ou retangular. Por isso, o reconstruidor inicial é limitado a esses perfis, prismas de seção constante e malhas aprovadas pelo M2.
3. **Lajes:** `IfcSlab` é reconhecido, mas esta versão não reconstrói automaticamente lajes a partir de BRep complexo, porque inferir contorno, vazios, inclinação e espessura com segurança requer um algoritmo específico.
4. **Fundações:** sapatas e vigas de fundação precisam ter `PredefinedType` coerente; classificação por nome genérico não substitui revisão de engenharia.
5. A conversão IFC não transfere o cálculo TQS, armaduras, combinações, esforços ou resultados para o CYPECAD.
6. A aceitação final depende de abrir o arquivo no assistente de Introdução automática IFC do CYPECAD e verificar o modelo gerado.

## Instalação — Windows PowerShell

Python 3.10+ recomendado.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[test]"
```

## Execução básica

```powershell
tqs2cype "C:\projetos\modelo_tqs.ifc" `
  --output "C:\projetos\modelo_cypecad.ifc" `
  --report "C:\projetos\tqs2cype_report.json"
```

Com mapeamento explícito de elementos genéricos:

```powershell
tqs2cype "C:\projetos\modelo_tqs.ifc" `
  --mapping "config\mapping.example.json" `
  --output "C:\projetos\modelo_cypecad.ifc" `
  --report "C:\projetos\tqs2cype_report.json"
```

Para diagnosticar sem reconstruir colunas:

```powershell
tqs2cype "C:\projetos\modelo_tqs.ifc" --no-rebuild-columns -o "C:\projetos\diagnostico_normalizado.ifc"
```

## Testes

```powershell
pytest -q
```

Os testes unitários geométricos do pacote M2 são sintéticos. Os testes de integração IFC são executados quando IfcOpenShell estiver instalado.

## Fluxo de validação CYPECAD

1. Fazer backup do IFC original.
2. Executar o conversor para gerar um IFC novo e o JSON de relatório.
3. Conferir `NEEDS_MANUAL_CLASSIFICATION`, `REVIEW_REQUIRED` e `GEOMETRY_REBUILD_FAILED`.
4. Abrir CYPECAD > Nova obra > Introdução automática IFC.
5. Conferir pavimentos, pilares, lajes, fundações e cargas de paredes.
6. Comparar quantidades, eixos, dimensões, posições e aberturas com o original.
7. Só então considerar a rota validada para aquela versão CYPECAD e aquele perfil de IFC TQS.

## Fontes técnicas

- CYPECAD: https://info.cype.com/pt/produto/cypecad-inicio/
- IfcOpenShell: https://docs.ifcopenshell.org/
- Reassign class: https://docs.ifcopenshell.org/autoapi/ifcopenshell/api/root/reassign_class/index.html
- Add profile representation: https://docs.ifcopenshell.org/autoapi/ifcopenshell/api/geometry/add_profile_representation/index.html
