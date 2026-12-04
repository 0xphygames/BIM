# GitHub Issues — BIM Structural Interoperability
> Cada seção abaixo deve ser criada como uma issue separada.

---

# [M0] Criar a fundação do repositório e padrões de desenvolvimento

**Tipo:** `type:feature` / `type:docs`  
**Prioridade:** Alta  
**Área:** Engenharia de plataforma  
**Marco:** M0 — Fundação  
**Dependências:** Nenhuma

## Objetivo

Criar uma base reproduzível para desenvolver o BIM Structural Interoperability, com estrutura de pacotes, configuração de ambiente, qualidade de código e CI.

## Escopo

- Criar estrutura `src/ifc_analyzer/` com separação entre `core`, `extractors`, `classifiers`, `models`, `validators`, `reporting` e `utils`.
- Configurar `pyproject.toml` como fonte principal de dependências e ferramentas.
- Definir versão mínima de Python a partir da matriz efetivamente suportada pelo IfcOpenShell escolhido.
- Configurar pytest, Ruff (lint/format) e type checking compatível com o projeto.
- Criar workflow GitHub Actions para instalar dependências e executar testes.
- Criar CLI inicial e instruções Windows/Linux.
- Definir estratégia de versionamento semântico para pacote e relatório JSON.

## Fora do escopo

- Interface web ou desktop.
- API REST.
- Conversão ou escrita de IFC.

## Critérios de aceite

- [ ] Projeto instala em ambiente limpo seguindo README.
- [ ] `pytest` executa no CI.
- [ ] Lint/format são executáveis localmente e no CI.
- [ ] Importações do pacote funcionam sem configurar `PYTHONPATH` manualmente, preferencialmente via instalação editável.
- [ ] Versões de Python e IfcOpenShell testadas estão documentadas.
- [ ] Nenhuma credencial ou arquivo IFC de cliente é necessário para rodar os testes básicos.

---

# [M0] Criar corpus de IFCs de referência e política de dados

**Tipo:** `type:research` / `type:test`  
**Prioridade:** Alta  
**Área:** Testes / Segurança  
**Marco:** M0 — Fundação  
**Dependências:** `01-repository-foundation.md`

## Objetivo

Montar um conjunto controlado de IFCs que cubra esquemas, exportadores, elementos, propriedades e representações geométricas necessários ao desenvolvimento e à regressão.

## Escopo

- Criar fixtures sintéticas por código: coluna retangular/circular, viga, laje com abertura, sapata, parede, proxy, perfil metálico e elementos analíticos.
- Reunir IFCs reais TQS e Eberick somente com autorização de uso e sem dados confidenciais.
- Registrar por fixture: origem declarada, versão do software quando conhecida, schema IFC, unidade, entidades esperadas, hash SHA-256 e restrições de uso.
- Criar manifesto JSON do corpus.
- Definir fixtures privadas externas ao Git para projetos protegidos.
- Definir processo de anonimização e validação dos arquivos anonimizados.

## Critérios de aceite

- [ ] Existe manifesto de fixtures com hash e metadados.
- [ ] Fixtures sintéticas cobrem IFC2X3 e IFC4 nos casos escolhidos.
- [ ] Não há IFC de cliente publicado sem autorização explícita.
- [ ] A suíte de CI usa somente fixtures publicáveis/sintéticas.
- [ ] Ao menos um IFC real TQS e um Eberick podem ser usados localmente para validação, se disponíveis e autorizados.
- [ ] Os resultados esperados de cada fixture estão documentados.

---

# [M1] Auditar e corrigir a implementação inicial do IFC Analyzer

**Tipo:** `type:bug` / `type:refactor`  
**Prioridade:** Crítica  
**Área:** `area:ifc-reader`, `area:geometry`, `area:properties`  
**Marco:** M1 — Analyzer 1.1  
**Dependências:** `01-repository-foundation.md`, `02-ifc-test-corpus.md`

## Objetivo

Revisar a implementação inicial fornecida para o IFC Analyzer e corrigir erros de contrato, cobertura, unidades, relações e extração antes de ampliar funcionalidades.

## Pontos identificados para auditoria

- `get_decomposition(storey)` não deve ser a única estratégia de associação de produto ao pavimento; considerar relações espaciais de contenção e decomposição e registrar ambiguidades.
- Evitar duplicação entre produtos físicos e itens analíticos.
- Não assumir que toda entidade lida tem `GlobalId`, `Name`, `ObjectPlacement` ou `Representation`.
- O WCS não equivale, por si só, a georreferenciamento completo.
- `IfcCircleProfileDef` representa seção circular, não necessariamente eixo/barra curva.
- BRep não deve ser marcado automaticamente como malha complexa.
- Resolver todos os itens de `IfcMappedItem` e operações booleanas sem abandonar operandos relevantes.
- Verificar a compatibilidade real da API IfcOpenShell utilizada e fixar versão testada.
- Rever regra de propriedades comuns: ausência de um Pset opcional não pode ser tratada automaticamente como incompatibilidade de importação.
- Reavaliar diagnóstico `IfcFooting` para CYPECAD; não presumir incompatibilidade geral.
- Melhorar saída para entidades sem geometria e IFCs parcialmente válidos.

## Critérios de aceite

- [ ] Auditoria técnica registrada com problema, evidência, correção e teste.
- [ ] Nenhum crash em entidade com atributos opcionais ausentes coberta por teste.
- [ ] Elementos físicos e analíticos não são duplicados.
- [ ] Regras incorretas identificadas são corrigidas por testes.
- [ ] IFC original continua sem alteração.
- [ ] Versões de bibliotecas e comportamento testado documentados.

---

# [M1] Robustecer leitura de metadados, unidades e estrutura espacial

**Tipo:** `type:feature`  
**Prioridade:** Alta  
**Área:** `area:ifc-reader`  
**Marco:** M1 — Analyzer 1.1  
**Dependências:** `03-analyzer-audit.md`

## Objetivo

Produzir metadados consistentes do projeto e associar elementos a edifícios, pavimentos e espaços sem assumir uma única forma de organização IFC.

## Escopo

- Extrair schema, `IfcProject`, `IfcSite`, `IfcBuilding`, `IfcBuildingStorey`, `IfcApplication` e contextos geométricos.
- Extrair unidades de comprimento, área, volume, massa e ângulo quando declaradas.
- Registrar unidade original, fator de escala e unidade normalizada SI.
- Analisar relações `IfcRelContainedInSpatialStructure` e decomposição espacial.
- Resolver contenção direta e casos com relacionamentos indiretos, registrando ambiguidades.
- Extrair placement local e transformação espacial acumulada quando aplicável.
- Identificar dados de georreferenciamento (`IfcMapConversion`, `IfcProjectedCRS`, `TrueNorth`) quando presentes, sem inventar origem.

## Critérios de aceite

- [ ] Pavimentos são listados e ordenados por elevação normalizada.
- [ ] Elementos são associados ao pavimento com origem da relação registrada.
- [ ] Unidades ausentes/indeterminadas geram aviso, não valor presumido.
- [ ] Testes cobrem metros, milímetros e unidade desconhecida.
- [ ] Testes cobrem elemento diretamente contido e elemento com relação espacial diferente.
- [ ] Metadados e transformações são serializáveis no relatório.

---

# [M1] Robustecer extração e diagnóstico de geometrias IFC

**Tipo:** `type:feature`  
**Prioridade:** Alta  
**Área:** `area:geometry`  
**Marco:** M1 — Analyzer 1.1  
**Dependências:** `03-analyzer-audit.md`, `04-reader-spatial-metadata.md`

## Objetivo

Analisar representações físicas e eixos, extrair dimensões quando possível e classificar limitações geométricas sem confundir perfil, eixo, BRep e tesselação.

## Escopo

- Distinguir `Body`, `Axis`, `Profile` e `Reference` por `RepresentationIdentifier`.
- Percorrer todos os itens da representação.
- Resolver `IfcMappedItem` recursivamente com proteção contra ciclos.
- Inspecionar `IfcExtrudedAreaSolid`, `IfcRevolvedAreaSolid`, varreduras, perfis e resultados booleanos.
- Diferenciar `IfcFacetedBrep`, `IfcAdvancedBrep`, `IfcTriangulatedFaceSet`, `IfcPolygonalFaceSet` e outras tesselações.
- Extrair perfil retangular, circular, I, U, L e perfil arbitrário quando possível.
- Calcular bounding box/unidades por geometria real quando o método paramétrico não for suficiente.
- Separar seção circular de curvatura do eixo.
- Detectar aberturas relacionais e indicar se o vazio geométrico foi aplicado à representação.
- Registrar método, unidade, precisão e limitações de cada dimensão.

## Critérios de aceite

- [ ] Todos os itens relevantes de uma representação são analisados.
- [ ] Perfil circular não gera, sozinho, alerta de eixo curvo.
- [ ] BRep e tesselação são distinguidos.
- [ ] Mapped representations e booleanos possuem testes.
- [ ] Dimensões são reportadas em SI com método de extração.
- [ ] Geometria não calculável retorna estado explícito e mensagem diagnóstica.

---

# [M1] Robustecer extração de PropertySets, quantidades e materiais

**Tipo:** `type:feature`  
**Prioridade:** Alta  
**Área:** `area:properties`  
**Marco:** M1 — Analyzer 1.1  
**Dependências:** `03-analyzer-audit.md`, `04-reader-spatial-metadata.md`

## Objetivo

Extrair dados declarados pelo IFC preservando estrutura, tipo de valor, unidade e proveniência.

## Escopo

- Extrair Psets e Qto sets sem eliminar informação relevante.
- Tratar propriedades simples, enumeradas, listas, tabelas e referências quando suportadas.
- Extrair materiais e associações: material simples, camadas, perfis, constituintes e conjuntos relacionados.
- Distinguir ausência de propriedade, valor nulo e valor zero.
- Preservar unidade e tipo de dado quando disponíveis.
- Evitar exigir `Pset_*Common` de forma universal sem regra específica de perfil.
- Criar catálogo de propriedades críticas por tipo de elemento e destino, versionado e configurável.

## Critérios de aceite

- [ ] Psets e quantidades são extraídos sem perda de nomes e valores suportados.
- [ ] Materiais são extraídos dos tipos de associação cobertos pelos testes.
- [ ] Valores não numéricos de quantidades não provocam exceção silenciosa.
- [ ] Ausência e valor zero são diferenciados.
- [ ] Propriedades críticas são avaliadas por regra específica, não por suposição global.
- [ ] Testes cobrem elemento com múltiplos materiais e elemento sem material.

---

# [M1] Revisar classificador estrutural com evidências e revisão manual

**Tipo:** `type:feature`  
**Prioridade:** Alta  
**Área:** `area:classification`  
**Marco:** M1 — Analyzer 1.1  
**Dependências:** `05-geometry-extractor.md`, `06-property-extractor.md`

## Objetivo

Classificar elementos físicos e analíticos com base em múltiplas evidências, reduzindo falsos positivos e tornando a incerteza explícita.

## Escopo

- Priorizar classe IFC, `PredefinedType`, tipo associado e relacionamentos.
- Usar `Name`, `Tag`, `ObjectType`, Psets, materiais e geometria como evidências complementares.
- Substituir palavras-chave curtas/ambíguas por regras configuráveis e normalização textual.
- Não inferir viga ou pilar apenas pela proporção de uma caixa sem registrar baixa confiança.
- Separar `classified_role` de `source_ifc_class` e de `target_candidate_class`.
- Emitir método, razões, score, limiar e `manual_review_required`.
- Tratar analítico como classificação independente da classificação física.

## Critérios de aceite

- [ ] Classe IFC declarada tem prioridade sobre heurística textual.
- [ ] Proxy ambíguo permanece genérico ou vai para revisão manual.
- [ ] Toda inferência possui evidências registradas.
- [ ] Score não é apresentado como probabilidade estatística calibrada sem calibração.
- [ ] Testes cobrem nomes ambíguos, classes diretas e proxy sem dados suficientes.

---

# [M1] Construir validador por perfil de destino e evidências

**Tipo:** `type:feature` / `type:research`  
**Prioridade:** Alta  
**Área:** `area:compatibility`  
**Marco:** M1 — Analyzer 1.1  
**Dependências:** `05-geometry-extractor.md`, `06-property-extractor.md`, `07-structural-classifier.md`

## Objetivo

Substituir avisos genéricos por diagnóstico versionado, específico para rota e importador, distinguindo referência visual de geração de elemento nativo.

## Escopo

- Definir estados: `SUPPORTED`, `CONDITIONALLY_SUPPORTED`, `REFERENCE_ONLY`, `REQUIRES_RECONSTRUCTION`, `UNSUPPORTED`, `UNKNOWN`.
- Criar perfis independentes para CYPECAD físico e CYPE 3D analítico.
- Cada regra contém software, versão, fluxo/importador, entidade, representação, propriedades exigidas, limitações e evidência.
- Diagnosticar ausência de `IfcStructuralAnalysisModel`, nós, membros, seções e condições analíticas no perfil CYPE 3D.
- Diagnosticar elementos físicos por classe/representação no perfil CYPECAD.
- Não classificar `IfcFooting` como incompatível de forma geral.
- Não classificar perfil circular como eixo curvo.
- Não afirmar que `IfcBeam` genérico gera viga convencional nativa no CYPECAD sem teste.
- Incluir campo `native_element_creation_verified` separado de `ifc_entity_recognized`.

## Critérios de aceite

- [ ] Todo alerta aponta a regra e versão que o originou.
- [ ] Classe reconhecida e elemento nativo criado são indicadores distintos.
- [ ] Estados `UNKNOWN` e `REQUIRES_RECONSTRUCTION` são usados quando não há evidência suficiente.
- [ ] Regras iniciais são documentadas como preliminares até validação no aplicativo de destino.
- [ ] Testes cobrem sapata, pilar circular, proxy, laje e membro analítico.

---

# [M1] Padronizar relatório JSON e interface CLI do Analyzer

**Tipo:** `type:feature`  
**Prioridade:** Média  
**Área:** `area:ifc-reader`, `area:docs`  
**Marco:** M1 — Analyzer 1.1  
**Dependências:** `04-reader-spatial-metadata.md`, `05-geometry-extractor.md`, `06-property-extractor.md`, `07-structural-classifier.md`, `08-compatibility-validator.md`

## Objetivo

Entregar diagnóstico consistente, legível por máquina e reproduzível pela linha de comando.

## Escopo

- Versionar schema do relatório JSON.
- Incluir resumo do projeto, unidades, pavimentos, classes, funções, materiais e seções.
- Incluir por elemento: GlobalId, classe original, classificação, confiança, método, pavimento, propriedades e geometria.
- Incluir diagnóstico por destino, regra aplicada e evidência.
- Criar códigos de erro e severidade.
- Criar CLI com validação de extensão/arquivo, diretório de saída, código de saída e tratamento de exceções.
- Oferecer opção para resumo em terminal e JSON completo.

## Critérios de aceite

- [ ] JSON valida contra schema publicado.
- [ ] O relatório pode ser reproduzido para a mesma fixture e versão do Analyzer.
- [ ] Erros de arquivo inválido resultam em mensagem clara e código de saída não zero.
- [ ] Não são serializados objetos internos IfcOpenShell diretamente.
- [ ] O relatório registra versão do Analyzer, IfcOpenShell e data de execução.

---

# [M1] Criar suíte de testes, regressão IFC e CI

**Tipo:** `type:test`  
**Prioridade:** Crítica  
**Área:** Testes / CI  
**Marco:** M1 — Analyzer 1.1  
**Dependências:** `02-ifc-test-corpus.md`, `03-analyzer-audit.md`

## Objetivo

Garantir que o Analyzer opere de forma previsível em fixtures sintéticas e arquivos de referência autorizados.

## Escopo

- Criar fixtures IFC completas, com representação geométrica real, não apenas entidades sem Body.
- Cobrir IFC2X3 e IFC4 conforme suporte testado.
- Cobrir unidade m/mm, placement, pavimentos, contenção, materiais, Psets/Qtos, aberturas, MappedItem, BRep, tesselação e geometrias curvas.
- Criar testes para dados opcionais ausentes e arquivos inválidos.
- Criar snapshots/expected results com tolerâncias geométricas explícitas.
- Executar testes e lint em GitHub Actions.
- Criar relatório de cobertura e testes de regressão do corpus.

## Critérios de aceite

- [ ] Testes cobrem as camadas principais do Analyzer.
- [ ] Testes geométricos verificam dimensões/unidades, não apenas classe IFC.
- [ ] Testes não dependem de arquivos confidenciais.
- [ ] CI passa em ambiente limpo.
- [ ] Alteração que muda saída JSON exige atualização explícita do schema e snapshots.

---

# [M2] Definir e implementar o Structural Intermediate Model (SIM)

**Tipo:** `type:feature` / `type:design`  
**Prioridade:** Alta  
**Área:** `area:sim`  
**Marco:** M2 — Modelo intermediário  
**Dependências:** Marco M1 concluído

## Objetivo

Criar um modelo canônico independente do software de origem e do destino, separando informação física, analítica, propriedades e proveniência.

## Escopo

- Definir entidades para projeto, edifício, pavimento, elemento físico, elemento analítico, nó, membro, seção, material, propriedade e relação.
- Separar geometria física de eixo/representação analítica.
- Preservar GlobalId de origem, classe, nome/tag, arquivo/hash e método de extração.
- Registrar valores confirmados, declarados, inferidos, reconstruídos e ausentes.
- Normalizar unidades SI, mantendo unidade/fator de origem.
- Versionar o schema SIM e criar conversão Analyzer Report → SIM.
- Implementar validação Pydantic e serialização JSON.

## Critérios de aceite

- [ ] SIM está documentado e versionado.
- [ ] Elemento físico pode existir sem elemento analítico e vice-versa.
- [ ] Relação físico-analítica só existe quando há evidência ou regra explícita.
- [ ] Proveniência e identificadores originais são preservados.
- [ ] Dados ausentes/inferidos são representados explicitamente.
- [ ] Testes de serialização e validação passam.

---

# [M3] Investigar e implementar perfil físico IFC para CYPECAD

**Tipo:** `type:research` / `type:feature`  
**Prioridade:** Alta  
**Área:** `area:compatibility`, `area:exporter`  
**Marco:** M3 — CYPECAD físico  
**Dependências:** `11-structural-intermediate-model.md`

## Objetivo

Definir e testar um perfil de IFC físico destinado ao fluxo documentado de importação/introdução automática do CYPECAD, com distinção entre entidade reconhecida e elemento nativo efetivamente criado.

## Escopo

- Registrar versões do CYPECAD e módulos/importadores usados no teste.
- Criar matriz por tipo: pavimentos, pilares, lajes, aberturas, fundações, paredes e vigas.
- Investigar limitações de seção, geometria, classificação, pavimento e propriedades.
- Criar modelos sintéticos mínimos por categoria.
- Implementar exportador físico apenas para classes/representações verificadas.
- Verificar o resultado no CYPECAD e registrar evidência visual/procedimento.
- Tratar vigas convencionais como investigação separada; não prometer importação nativa por mera classificação `IfcBeam`.

## Critérios de aceite

- [ ] Perfil identifica versão e fluxo do CYPECAD.
- [ ] Cada tipo tem estado de suporte e evidência.
- [ ] Pelo menos um caso positivo e um negativo por categoria implementada.
- [ ] Elemento só recebe `native_element_creation_verified=true` após inspeção no CYPECAD.
- [ ] Geometrias não suportadas são reportadas, não descartadas silenciosamente.
- [ ] IFC original permanece inalterado e saída é um arquivo novo.

---

# [M4] Investigar e implementar perfil analítico IFC para CYPE 3D

**Tipo:** `type:research` / `type:feature`  
**Prioridade:** Alta  
**Área:** `area:compatibility`, `area:exporter`  
**Marco:** M4 — CYPE 3D analítico  
**Dependências:** `11-structural-intermediate-model.md`

## Objetivo

Definir o modelo estrutural analítico IFC necessário ao fluxo de importação do CYPE 3D e implementar a geração apenas quando os dados forem suficientes.

## Escopo

- Investigar entidades e relações analíticas aceitas pela versão testada do CYPE 3D.
- Cobrir modelo de análise, nós, membros lineares, seções, materiais e condições de contorno.
- Tratar conectividade, eixos, orientação de seção, excentricidades e liberações quando suportadas.
- Não inferir apoio, rótula ou conectividade apenas por proximidade geométrica sem regra explícita.
- Criar modelos analíticos mínimos e testar importação no CYPE 3D.
- Separar análise física de modelo analítico no SIM.

## Critérios de aceite

- [ ] Perfil documenta versão e procedimento de importação.
- [ ] Nós e membros mantêm IDs e conectividade verificáveis.
- [ ] Seções e materiais são mapeados com rastreabilidade.
- [ ] Condições de apoio/liberações ausentes são reportadas.
- [ ] Importação é validada no CYPE 3D com modelo de referência.
- [ ] Não há declaração de equivalência de cálculo entre programas.

---

# [M5] Criar adaptadores IFC de origem para TQS e Eberick

**Tipo:** `type:feature` / `type:research`  
**Prioridade:** Alta  
**Área:** `area:ifc-reader`  
**Marco:** M5 — Adaptadores de origem  
**Dependências:** `02-ifc-test-corpus.md`, `11-structural-intermediate-model.md`

## Objetivo

Criar perfis de leitura e interpretação para padrões recorrentes observados em IFCs exportados por TQS e AltoQi Eberick, sem dependência de suas APIs proprietárias.

## Escopo

- Analisar IFCs reais autorizados de cada exportador.
- Registrar versões dos exportadores quando conhecidas.
- Identificar convenções de nome, tipo, classes, Psets, Qto, materiais, placement e representações.
- Criar regras de interpretação versionadas por exportador.
- Manter fallback genérico para IFC que não corresponda ao perfil esperado.
- Não afirmar suporte a uma versão/exportador sem fixture e teste.

## Critérios de aceite

- [ ] Há ao menos uma fixture real ou amostra autorizada por adaptador.
- [ ] Regras têm evidência ligada a entidades e propriedades observadas.
- [ ] O adaptador não depende de TQS/Eberick instalados.
- [ ] IFC genérico continua sendo analisado pelo fluxo padrão.
- [ ] Diferenças entre versões são documentadas.

---

# [M5] Criar matriz bidirecional versionada de compatibilidade

**Tipo:** `type:feature` / `type:research`  
**Prioridade:** Alta  
**Área:** `area:compatibility`  
**Marco:** M5 — Matriz  
**Dependências:** `11-structural-intermediate-model.md`, `12-cypecad-physical-profile.md`, `13-cype3d-analytical-profile.md`, `14-source-adapters-tqs-eberick.md`

## Objetivo

Representar sistematicamente os 12 fluxos direcionais entre TQS, Eberick, CYPECAD e CYPE 3D, sem assumir que os fluxos são equivalentes ou reversíveis.

## Escopo

- Definir os seis pares de software e suas 12 direções.
- Registrar perfil físico e analítico separadamente.
- Definir status por rota: `NOT_ASSESSED`, `RESEARCHING`, `PROTOTYPE`, `PARTIALLY_SUPPORTED`, `VALIDATED`, `UNSUPPORTED`.
- Registrar tipos de elementos, propriedades transferíveis, reconstrução necessária, limitações e perdas.
- Versionar matriz por versão de origem, destino e importador.
- Expor consulta da matriz para CLI e relatórios.

## Critérios de aceite

- [ ] Todas as 12 rotas estão registradas, ainda que como `NOT_ASSESSED`.
- [ ] Cada rota tem campos de modelo (físico/analítico), versão e evidência.
- [ ] Nenhuma rota vira `VALIDATED` sem teste real no destino.
- [ ] Fluxo reverso é tratado como uma rota independente.
- [ ] Perdas e transformações são documentadas.

---

# [M5] Implementar pipeline não destrutivo de conversão e exportação IFC

**Tipo:** `type:feature`  
**Prioridade:** Alta  
**Área:** `area:exporter`  
**Marco:** M5 — Conversão  
**Dependências:** `11-structural-intermediate-model.md`, `15-compatibility-matrix-roadmap.md`

## Objetivo

Implementar o pipeline de conversão entre IFC de origem, SIM e perfil IFC de destino, com validação e relatório de perdas.

## Escopo

- Ler IFC de origem e construir SIM.
- Aplicar regras do perfil de destino selecionado.
- Gerar um novo IFC, nunca sobrescrever o original.
- Preservar GlobalId quando válido e necessário; quando recriar entidade, registrar mapeamento de IDs.
- Preservar propriedades não transformadas quando tecnicamente seguro.
- Gerar relatório de elementos convertidos, ignorados, reconstruídos e pendentes.
- Validar schema IFC, relações espaciais, geometrias e consistência dos dados de saída.
- Implementar operação idempotente ou registrar diferenças de saída entre execuções.

## Critérios de aceite

- [ ] Arquivo original permanece byte a byte inalterado.
- [ ] Saída valida no schema escolhido.
- [ ] Relatório contém mapeamento origem → destino por elemento.
- [ ] Perdas, inferências e reconstruções são explícitas.
- [ ] Testes de regressão verificam entidades e geometria da saída.
- [ ] Nenhuma entidade é descartada silenciosamente.

---

# [M5] Validar rotas reversas, round-trip e perdas de informação

**Tipo:** `type:test` / `type:research`  
**Prioridade:** Média  
**Área:** `area:compatibility`  
**Marco:** M5 — Matriz  
**Dependências:** `15-compatibility-matrix-roadmap.md`, `16-ifc-conversion-pipeline.md`

## Objetivo

Avaliar cada rota de retorno como fluxo independente e quantificar o que é preservado, reconstruído, modificado ou perdido após uma conversão de ida e volta.

## Escopo

- Selecionar rotas com estado `PARTIALLY_SUPPORTED` ou `VALIDATED` para teste reverso.
- Comparar GUIDs, classes, geometria, seções, materiais, pavimentos e propriedades.
- Separar equivalência geométrica de equivalência analítica.
- Criar relatório de round-trip com tolerâncias explícitas.
- Não prometer round-trip sem perdas.

## Critérios de aceite

- [ ] Cada rota reversa é testada separadamente.
- [ ] Tolerâncias geométricas e unidades são documentadas.
- [ ] Perdas e reconstruções aparecem no relatório.
- [ ] Dados não recuperáveis permanecem marcados como ausentes, sem criação artificial.
- [ ] Status da matriz é atualizado apenas mediante evidência.

---

# [M6] Definir API e formas de execução Browser, Cloud e Desktop

**Tipo:** `type:feature` / `type:research`  
**Prioridade:** Média  
**Área:** `area:api`, `area:web`, `area:desktop`, `area:security`  
**Marco:** M6 — Produto  
**Dependências:** M1 concluído; SIM e contratos de conversão definidos antes de execução avançada

## Objetivo

Disponibilizar o motor estabilizado em diferentes modalidades sem duplicar regras de domínio.

## Escopo

- Definir API local/REST com contratos versionados.
- Avaliar Browser Engine com WebAssembly para subset compatível de IFC.
- Avaliar Cloud Worker para processamento de modelos maiores, com fila, limites e retenção configurável.
- Avaliar Desktop Engine para IfcOpenShell/OpenCASCADE e execução offline.
- Compartilhar o mesmo SIM e perfis de compatibilidade entre as modalidades.
- Definir autenticação, licenciamento, isolamento por tenant e segurança somente quando o modelo SaaS for aprovado.
- Documentar quais modalidades enviam arquivos para servidor e exigir consentimento explícito.

## Critérios de aceite

- [ ] Contratos de entrada e saída independem da interface.
- [ ] Capacidades e limites de Browser, Cloud e Desktop estão documentados.
- [ ] Nenhum IFC é enviado à nuvem sem consentimento e política de retenção.
- [ ] Jobs possuem estado, logs e tratamento de falhas.
- [ ] A interface não declara uma conversão concluída antes da validação do worker.
- [ ] Um mesmo conjunto de testes de domínio pode ser executado nas modalidades suportadas.
