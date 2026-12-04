# EPIC — BIM Structural Interoperability: analisador, modelo estrutural universal e conversão IFC

## Resumo

Construir uma plataforma modular de interoperabilidade estrutural, baseada em IFC e independente dos aplicativos nativos de autoria. O sistema deverá ler IFCs exportados por TQS, AltoQi Eberick, Revit e outros programas, normalizar as informações em um modelo intermediário próprio e preparar perfis de saída para CYPECAD e CYPE 3D. A arquitetura deverá permitir, futuramente, fluxos bidirecionais entre os quatro softwares estruturais principais: TQS, Eberick, CYPECAD e CYPE 3D.

## Problema

Modelos IFC de softwares diferentes podem transportar geometria, classificações, propriedades e estruturas analíticas de formas distintas. Um elemento que visualmente parece um pilar pode estar exportado como `IfcBuildingElementProxy`, possuir representação geométrica complexa ou não conter as propriedades que o importador de destino utiliza. A simples troca da classe IFC não garante a reconstrução de um elemento nativo editável nem a equivalência do modelo de cálculo.

## Visão do produto

Desenvolver um núcleo independente de software, que:

1. Analise IFCs sem modificar o original.
2. Identifique elementos físicos e analíticos, classificações, geometrias, propriedades, materiais, unidades e relações espaciais.
3. Registre a origem e a rastreabilidade de cada informação.
4. Normalize os dados em um **Structural Intermediate Model (SIM)**.
5. Mantenha uma matriz de compatibilidade versionada por origem, destino, entidade, geometria e finalidade.
6. Gere IFCs de destino somente quando houver regras implementadas e testadas.
7. Informe explicitamente informações preservadas, reconstruídas, ausentes, aproximadas ou não suportadas.

## Softwares e direções contempladas

- Origens prioritárias: TQS e AltoQi Eberick.
- Outras origens futuras: Revit e IFC genérico.
- Destinos prioritários: CYPECAD (modelo físico) e CYPE 3D (modelo analítico).
- Expansão futura: fluxos de ida e volta entre TQS, Eberick, CYPECAD e CYPE 3D.

A matriz contém até 12 fluxos direcionais entre quatro produtos, mas **12 fluxos planejados não significam 12 conversões já possíveis**. Cada rota terá status próprio: não avaliada, em investigação, protótipo, parcialmente suportada, validada ou não suportada.

## Arquitetura-alvo

```text
IFC Source Adapters
  ├── TQS IFC
  ├── Eberick IFC
  ├── Revit IFC (futuro)
  └── Generic IFC
          │
          ▼
IFC Reader + Analyzer
          │
          ▼
Classification / Property / Geometry Extraction
          │
          ▼
Structural Intermediate Model (SIM)
          │
          ├── Compatibility Matrix Engine
          ├── Physical Model Engine
          └── Analytical Model Engine
                    │
                    ▼
            Target Export Profiles
              ├── CYPECAD IFC
              ├── CYPE 3D Analytical IFC
              └── outros destinos futuros
```

Implementação inicial recomendada:
- Python e IfcOpenShell para leitura/análise IFC.
- Pydantic para esquemas e validação dos dados internos.
- pytest para testes automatizados.
- JSON como formato inicial de relatório.
- CLI para execução inicial; API e interfaces web/desktop ficam para fases posteriores.
- OpenCASCADE/IfcOpenShell Geometry Engine para tarefas geométricas que exigirem avaliação geométrica real.

## Entrega inicial — IFC Analyzer 1.1

A primeira entrega deverá:
- Ler IFC2X3 e IFC4 nos casos cobertos pelos testes.
- Identificar esquema, unidades, projeto, edifício, pavimentos e contexto espacial.
- Inventariar elementos físicos e analíticos sem duplicação.
- Extrair classes, GlobalIds, nomes, tags, propriedades, quantidades e materiais.
- Analisar tipos de representação sem confundir BRep com malha triangulada.
- Extrair dimensões somente quando a representação permitir determiná-las com segurança.
- Classificar elementos com evidências e nível de confiança.
- Separar fato observado de inferência heurística.
- Emitir relatório JSON versionado e diagnóstico por destino.
- Preservar o IFC original: nenhuma escrita ou alteração nesta fase.

## Roadmap e issues

### Marco M0 — Governança e corpus de referência
- [ ] Criar estrutura do repositório, ferramentas e convenções — `01-repository-foundation.md`
- [ ] Criar corpus de IFCs de teste e política de dados — `02-ifc-test-corpus.md`

### Marco M1 — IFC Analyzer 1.1 (não destrutivo)
- [ ] Auditar e corrigir a implementação inicial — `03-analyzer-audit.md`
- [ ] Robustecer leitura de metadados, unidades e estrutura espacial — `04-reader-spatial-metadata.md`
- [ ] Robustecer extração geométrica — `05-geometry-extractor.md`
- [ ] Robustecer extração de propriedades e materiais — `06-property-extractor.md`
- [ ] Revisar classificador estrutural e confiança — `07-structural-classifier.md`
- [ ] Construir validador por perfil de destino e evidências — `08-compatibility-validator.md`
- [ ] Padronizar relatório e CLI — `09-report-and-cli.md`
- [ ] Criar testes sintéticos, regressão e CI — `10-tests-and-ci.md`

### Marco M2 — Modelo estrutural intermediário
- [ ] Definir e implementar o Structural Intermediate Model — `11-structural-intermediate-model.md`

### Marco M3 — Primeiro perfil físico de destino
- [ ] Investigar e implementar perfil de importação física do CYPECAD — `12-cypecad-physical-profile.md`

### Marco M4 — Primeiro perfil analítico de destino
- [ ] Investigar e implementar perfil analítico do CYPE 3D — `13-cype3d-analytical-profile.md`

### Marco M5 — Matriz e adaptadores de origem
- [ ] Criar adaptadores TQS e Eberick baseados em IFC — `14-source-adapters-tqs-eberick.md`
- [ ] Criar matriz de compatibilidade versionada e 12 rotas direcionais — `15-compatibility-matrix-roadmap.md`
- [ ] Implementar pipeline de conversão e exportação não destrutiva — `16-ifc-conversion-pipeline.md`
- [ ] Validar rotas reversas e registrar perdas — `17-reverse-routes-and-roundtrip.md`

### Marco M6 — Produto e distribuição
- [ ] Definir API e execução assíncrona para interfaces web/cloud — `18-api-and-product-delivery.md`

## Critérios de sucesso da Epic

- Um IFC original pode ser analisado sem ser alterado.
- O relatório identifica corretamente esquema, unidades, pavimentos e contagens em fixtures de referência.
- A extração geométrica distingue representação, perfil, curva e tesselação sem inferências indevidas.
- Classificações heurísticas informam evidências e confiança e podem resultar em revisão manual.
- Cada diagnóstico de compatibilidade aponta a regra e a versão do perfil que o produziu.
- O SIM mantém GUID de origem, proveniência e informação sobre dados ausentes ou reconstruídos.
- Nenhuma rota é marcada como validada sem teste documentado no software e versão de destino.
- Os testes de regressão são executados automaticamente em CI.

## Fora do escopo da primeira entrega

- Alterar ou reescrever IFCs de origem.
- Garantir que qualquer objeto genérico se torne elemento nativo editável.
- Reproduzir automaticamente todo o modelo de cálculo, armaduras, combinações, esforços ou resultados de análise.
- Garantir equivalência entre os resultados de cálculo de dois softwares.
- Executar cálculo ou dimensionamento estrutural.
- Integrar APIs proprietárias ou automatizar interfaces nativas sem avaliação/licença específica.
- Lançar SaaS, cobrança, autenticação e aplicativo desktop antes de estabilizar o núcleo.

## Riscos e controles

| Risco | Controle |
|---|---|
| Elemento classificado incorretamente | Evidências, confiança e revisão manual |
| Unidade ou escala errada | Normalização explícita e testes de unidade |
| Geometria perdida | Comparação geométrica e preservação da origem |
| IFC contém apenas geometria física | Não inferir modelo analítico inexistente |
| Destino não cria elemento nativo | Teste no importador e status de compatibilidade honesto |
| IFC confidencial em repositório | Corpus privado/anonimizado, hashes e fixtures sintéticas |
| Versões incompatíveis | Perfis de compatibilidade versionados |

## Regras de execução

- Trabalhar uma issue por vez, com PR pequeno e escopo claro.
- Não misturar análise, normalização e exportação na mesma camada.
- Não alterar fixtures reais sem preservar a versão original e seu hash.
- Toda regra de conversão deve ter teste positivo, negativo e de regressão.
- Mudanças de escopo ou de arquitetura devem ser registradas na issue e aprovadas antes de implementação.
- Não declarar compatibilidade nativa por inferência apenas a partir da classe IFC.
