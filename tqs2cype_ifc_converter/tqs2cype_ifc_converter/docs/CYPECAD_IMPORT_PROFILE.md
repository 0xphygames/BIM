# Perfil-alvo CYPECAD — Introdução automática IFC

Este perfil foi elaborado com base na documentação pública da CYPE consultada em 03/12/2026.

| Informação | Entidade IFC de destino | Regra do conversor |
|---|---|---|
| Edifício | `IfcBuilding` | Preservar estrutura espacial existente |
| Pavimentos | `IfcBuildingStorey` | Preservar nomes e elevações; alertar se ausentes |
| Sapatas isoladas | `IfcFooting` | `PredefinedType=PAD_FOOTING` ou tipo aceito pela CYPE |
| Vigas de fundação | `IfcFooting` | `PredefinedType=FOOTING_BEAM`; `IfcBeam` apenas na condição descrita pela CYPE |
| Pilares de concreto | `IfcColumn` | Se representados por faces, seção circular ou retangular |
| Lajes | `IfcSlab` | Preservar classe; geometria complexa exige validação |
| Coberturas | `IfcRoof` | Preservar classe |
| Cargas de paredes | `IfcWall` / `IfcWallStandardCase` | Preservar classe e propriedades existentes |

## Limite importante: vigas convencionais

A página oficial lista `IfcBeam` em condição de vigas de fundação que se sobrepõem a sapatas, não como uma conversão genérica de todas as vigas estruturais. A documentação também cita geração de vigas de contorno exterior e de aberturas no fluxo de Introdução automática IFC.

Consequentemente, a versão 0.1 não promete que uma viga convencional exportada como `IfcBeam` será criada como viga nativa no CYPECAD.

## Referência

https://info.cype.com/pt/produto/cypecad-inicio/
https://info.cype.com/en/subject/cypecad-ifc-entities-imported-in-the-automatic-ifc-import-process/
