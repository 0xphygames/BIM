# [M2] Implementar inferência conservadora de BRep para candidato `IfcExtrudedAreaSolid`

## Objetivo

Implementar o primeiro submódulo do Structural Mapping Engine para analisar representações `IfcFaceBasedSurfaceModel` exportadas pelo TQS/Eberick e identificar quais delas podem ser descritas como perfis de seção constante extrudidos ao longo de um eixo reto.

## Escopo

- Tesselação via IfcOpenShell em coordenadas globais SI.
- Soldagem de vértices por tolerância configurável.
- Diagnóstico de fechamento e manifold da malha.
- Estimativa de eixo longitudinal por PCA como fallback.
- Extração de seções em pelo menos três estações ao longo do eixo.
- Comparação de topologia, dimensões, área, perímetro e forma dos contornos.
- Validação volumétrica entre a malha e `área da seção × comprimento`.
- Classificação dos resultados em `EXTRUSION_CONFIRMED`, `EXTRUSION_CANDIDATE`, `REVIEW_REQUIRED`, `NOT_SUPPORTED` ou `GEOMETRY_EXTRACTION_FAILED`.
- Relatório JSON com evidências, score, eixo, perfil e dimensões candidatos.

## Fora do escopo

- Alterar ou sobrescrever o IFC original.
- Criar diretamente o IFC final do CYPECAD.
- Converter automaticamente qualquer BRep em extrusão.
- Declarar compatibilidade nativa com CYPECAD sem teste de importação.
- Reconstruir cálculo, armaduras, cargas ou vínculos analíticos.

## Critérios de aceite

- [ ] IFC de origem permanece inalterado.
- [ ] Malha aberta ou não-manifold nunca é automaticamente confirmada como extrusão.
- [ ] Prisma retangular sintético é reconhecido com dimensões e comprimento dentro da tolerância.
- [ ] Prisma circular sintético é reconhecido como perfil circular ou candidato revisável.
- [ ] Seção variável é encaminhada para revisão.
- [ ] Elemento com eixo não dominante é encaminhado para revisão.
- [ ] Unidade, tolerância, versão de IfcOpenShell e parâmetros usados aparecem no relatório.
- [ ] Testes IFC2x3 e IFC4 adicionados quando disponíveis.
- [ ] Amostra real do IFC TQS analisada e resultados revisados visualmente.

## Notas técnicas

`IfcFaceBasedSurfaceModel` descreve conjuntos conectados de faces 2D em espaço 3D; isso não garante que o conjunto forme um sólido fechado. A confirmação requer validação topológica e geométrica. O eixo PCA é apenas uma hipótese e deve ser substituído por `Axis`/eixo estrutural explícito sempre que disponível.
