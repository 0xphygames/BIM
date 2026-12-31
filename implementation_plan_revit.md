# Plano — IFC TQS importável como elementos nativos no Revit

Status: **AGUARDANDO APROVAÇÃO**. Nenhum código alterado.

## Objetivo

Gerar um IFC a partir do TQS que, ao ser importado no Revit, resulte em:
- Pilares estruturais (IfcColumn → Structural Column)
- Vigas estruturais (IfcBeam → Structural Framing)
- Lajes estruturais (IfcSlab → Structural Floor)

## Situação atual (fatos verificados)

- Interface web (`tqs_cypecad_web`): 513 `IFCEXTRUDEDAREASOLID`, 0 `IFCFACEBASEDSURFACEMODEL`, 163 pilares, 327 vigas, 23 lajes (contagem direta no IFC gerado).
- CLI Python (`tqs2cype`): só 119 pilares reconstruídos; vigas e lajes não reconstruídas.
- Imagem enviada mostra lajes com aspecto triangulado (faces em leque). **Não sei se é o IFC original ou o convertido.**

## Fatos ainda não verificados

- Revit não está disponível neste ambiente. Nenhum teste de importação foi feito.
- Esperado (a confirmar no Revit): IfcSlab só vira Structural Floor se tiver `Pset_SlabCommon.LoadBearing = TRUE`. Caso contrário, vira Floor arquitetônico.
- Esperado: geometria B-Rep/FaceBasedSurfaceModel é importada como massa genérica ou falha, não como elemento estrutural.

## Fases

1. **Identificar o arquivo da imagem.** Confirmar se é original ou convertido, e qual versão do Revit será usada.
2. **Auditar a saída da interface** para lajes: tipo de representação (`IfcExtrudedAreaSolid` vs faces), contorno, aberturas, e presença de `Pset_SlabCommon.LoadBearing`.
3. **Garantir propriedades de elemento estrutural:** `Pset_ColumnCommon`, `Pset_BeamCommon`, `Pset_SlabCommon` com `LoadBearing=TRUE` em todos os 513 elementos. Hoje a interface diz que emite isso para 186 elementos; confirmar a cobertura.
4. **Vigas:** confirmar que os 327 `IfcBeam` têm `IfcExtrudedAreaSolid` (ou `Axis` + perfil). Vigas com 7 faces listadas no diagnóstico precisam de verificação.
5. **Teste no Revit (manual, pelo usuário):** importar o IFC, contar por categoria (Structural Columns / Structural Framing / Structural Floors) e enviar o log de importação do Revit.
6. **Iterar** conforme o log do Revit.

## Resultado do teste no Revit 2026.2 (arquivo `642B-EST-EPR-IFC-R02_REVIT.ifc`)

Observado nas capturas:
- **Pilares:** entram como elementos nativos, mas aparecem seccionados, sem continuidade entre níveis.
- **Vigas:** não entram como Structural Framing de viga. Aparecem como "Quadro estrutural (Outro)", com "Uso estrutural: Outro".
- **Lajes:** entram como Piso (Floor), não como laje estrutural de família. O checkbox "Estrutural" varia entre lajes (marcado em FUNDAÇÃO, desmarcado em COBERTURA).

Causa verificada no IFC gerado:
- `IFCCOLUMN`: 163 de 163 com `PredefinedType = $` (não definido).
- `IFCBEAM`: 327 de 327 com `PredefinedType = $` (não definido).
- `IFCSLAB`: 23 de 23 com `.FLOOR.`.

Hipóteses ainda não verificadas:
- A falta de `PredefinedType` explica a categoria "Outro" das vigas. Vou testar com `BEAM` e `COLUMN`.
- A continuidade dos pilares pode depender da altura da extrusão e das cotas dos pavimentos. Precisa ser medida.

## Fases de correção propostas (aguardando aprovação)

A. Definir `PredefinedType` explícito: `COLUMN` para pilares, `BEAM` para vigas, e confirmar o tipo da laje.
B. Medir base e topo de cada pilar em relação às cotas dos pavimentos e corrigir a extrusão para que pilares contínuos fiquem alinhados.
C. Garantir `Pset_SlabCommon.LoadBearing = TRUE` em todas as lajes e revisar o tipo de laje para o Revit importar como estrutural.
D. Regerar o IFC e repetir o teste no Revit.

## Execução (resultados)

- **A (PredefinedType):** IFC2X3 não tem o atributo `PredefinedType` em `IfcColumn` nem em `IfcBeam`. Por isso a correção foi feita para **IFC4**: `cypecad-exporter.ts` agora grava `.COLUMN.` e `.BEAM.` quando o schema é IFC4. O saída IFC2X3 (CYPECAD) não muda.
  - Saída gerada: `D:\IA\BIM\saida_revit\642B-EST-EPR-IFC-R02_REVIT_IFC4.ifc`, schema IFC4, 163 `.COLUMN.`, 327 `.BEAM.`, 23 `.FLOOR.`, 513 extrusões, 0 B-Rep, 513 `LoadBearing`.
- **B (cotas dos pilares):** medido no modelo. Cada pilar vai do pavimento inferior até o seu pavimento (ex.: P13 de −3,40 a −0,10). Não encontrei erro de altura. O "seccionado" pode ser o comportamento do Revit com colunas por nível. Não confirmado no Revit.
- **C (LoadBearing):** todas as 513 peças já têm `LoadBearing = TRUE`. O checkbox "Estrutural" diferente entre lajes não é explicado pelo IFC; precisa de teste no Revit.
- Código: `D:\IA\BIM\tqs_cypecad_web` (cópia de trabalho). Lint passou. Build passou na cópia do scratchpad, com o mesmo arquivo alterado. O build direto na cópia de trabalho falhou por causa do link de `node_modules`, que é problema de ambiente.

## Ciclo 3 — resultado do reimport IFC4 e nova causa

Observado no Revit 2026.2 com `_REVIT_IFC4.ifc`:
- Vigas: `Tipo IFC predefinido = BEAM` (correto), mas continuam na família "Quadro estrutural (Outro)".
- Lajes: `Tipo IFC predefinido = FLOOR`, `Pset_SlabCommon.LoadBearing` marcado, mas "Estrutural" desmarcado na COBERTURA. Entram como Piso.
- Pilares: entram como "Pilares estruturais", mas cada pavimento é um elemento separado (ex.: P134 com base n200 e deslocamento −2,90 m). Por isso aparecem seccionados.

Causa verificada no modelo (script read-only sobre o TQS):
- Os 163 pilares são **163 segmentos** de **68 posições** em planta. Em 49 posições o pilar atravessa vários pavimentos, e cada trecho é um `IfcColumn` separado com base e topo contíguos. Ex.: P8 = SUBSOLO (−4,80…−3,40) + TÉRREO (−3,40…−0,10) + n200 (−0,10…2,50) + COBERTURA (2,50…4,05).
- Ou seja: o TQS exporta um segmento por pavimento. O Revit mostra exatamente isso.

Fases propostas (aguardando aprovação):
- **D1 — Unir prumadas:** fundir segmentos contíguos com mesma posição em planta, mesma seção e mesmo material em um único `IfcColumn` que vai da base ao topo. Teste: nenhuma prumada perde volume; contagem de pilares cai de 163 para 68 posições, com o volume total preservado.
- **D2 — Auditar famílias do Revit:** comparar o IFC gerado com um IFC **exportado pelo próprio Revit** (mesmo tipo de elemento). Verificar: classe IFC usada, `PredefinedType`, `ObjectType`, Psets, representação, e como o Revit nomeia família e tipo. Sem esse arquivo de referência, não há como garantir a categoria certa.
- **D3 — Lajes:** definir o que o Revit exige para um Floor estrutural (provavelmente via Pset/flag que o Revit lê na importação). Só alterar depois de comparar com D2.
- **D4 — Vigas:** mesmo critério de D3; definir família/tipo que o Revit reconhece como viga estrutural.
- **D5 — Teste no Revit:** reimportar e contar por categoria.

Pergunta para avançar: você pode exportar do Revit um IFC4 pequeno (por exemplo, um pilar, uma viga e uma laje criados como elementos estruturais nativos) e colocá-lo em `D:\IA\BIM`? Esse arquivo é a referência para D2–D4.

## D2 — Padrão Revit (referência real: `D:\IA\BIM\rvt ifc.ifc`)

Arquivo exportado pelo Revit 2026.2 (IFC2X3). Padrão observado:

| Item | Revit | Nosso IFC atual |
|---|---|---|
| Nome do elemento | `Família:Tipo:Id` (ex.: `Pilar retangular de concreto:15 x 30:2124825`) | `P8` (nome TQS) |
| ObjectType | `Família:Tipo` (ex.: `Pilar retangular de concreto:15 x 30`) | `Pilares` |
| Tipo IFC | entidade de tipo, `IfcColumnType` / `IfcBeamType` / `IfcSlabType`, ligada por `IfcRelDefinesByType` | nenhuma |
| Pilar | `Pset_ColumnCommon`: `LoadBearing`, `IsExternal`, `Reference = '15 x 30'` | `LoadBearing` apenas |
| Viga | `Pset_BeamCommon`: `Reference = '15 x 40'`, `Span`, `Slope`, `IsExternal`, `LoadBearing` | `LoadBearing` apenas |
| Laje | `Pset_SlabCommon`: `IsExternal`, `LoadBearing`, `Reference = 'Laje maciça (12 cm)'`; `PredefinedType .FLOOR.` | `LoadBearing`, `IsExternal`, `.FLOOR.` |
| Tag | Id do elemento Revit | ausente |
| Geometria | `IfcMappedItem` por tipo | extrusão direta por elemento |

Observações:
- Revit grava `IfcBeamType` com `PredefinedType = .NOTDEFINED.`, então o padrão de viga é o nome/tipo, não o `PredefinedType`.
- O `.rvt` não foi lido: é binário do Revit e só abre no Revit. Usei apenas o IFC.

Ajuste proposto ao D2 (com D1 já descrito):
- Nomear cada elemento como `Família:Tipo` a partir da seção do TQS: pilar `Pilar retangular de concreto:{b} x {h}` (cm), viga `Viga de concreto:{b} x {h}`, laje `Piso:Laje maciça ({e} cm)`.
- Criar `IfcColumnType`, `IfcBeamType` e `IfcSlabType` por família/tipo e ligar com `IfcRelDefinesByType`.
- Gravar `Reference` em `Pset_ColumnCommon`/`Pset_BeamCommon` e `IsExternal`/`Reference` em `Pset_SlabCommon`.
- Exportar em IFC2X3 para ser igual ao Revit, ou manter IFC4 e validar. Decisão a tomar.

## Ciclo 4 — D1 e D2 implementados (modo Revit)

Opção `revitMode` (padrão falso; CYPECAD não muda). Gerado com `run_revit.ts`:
`D:\IA\BIM\saida_revit\642B-EST-EPR-IFC-R02_REVIT_D1D2.ifc` (IFC4, original não alterado).

- **D1 (`lib/ifc/column-stacks.ts`):** segmentos com mesma posição, seção e material, contíguos, viram um pilar base→topo.
  - Pilares: 163 segmentos → 68 pilares, 49 prumadas unidas, 95 segmentos removidos (GlobalIds listados no relatório).
  - Volume: 20,374176 m³ antes e 20,374175 m³ depois (diferença de arredondamento).
- **D2 (`lib/ifc/revit-naming.ts` + exporter):**
  - Name `Família:Tipo:Id`, ObjectType `Família:Tipo`, Description `$`.
  - `IfcColumnType` (18), `IfcBeamType` (30), `IfcSlabType` (4), ligados por `IfcRelDefinesByType` (418).
  - Psets: `Pset_ColumnCommon` (LoadBearing, IsExternal, Reference); `Pset_BeamCommon` (LoadBearing, Span, IsExternal, Reference); `Pset_SlabCommon` (LoadBearing, IsExternal, Reference).
- **Verificação de estrutura:** 68 IfcColumn, 327 IfcBeam, 23 IfcSlab, 418 extrusões, 0 B-Rep, 0 referências pendentes, schema IFC4.
- **Lint e typecheck:** passaram na cópia do scratchpad.

**Não verificado:**
- Importação no Revit (depende do teste manual).
- Abertura com ifcopenshell (não instalado neste ambiente Python).
- Se o Revit classifica vigas e lajes nas famílias esperadas; isso só o teste no Revit confirma.
- Decisão de schema: IFC4 para o Revit; CYPECAD continua em IFC2X3.

## Ciclo 5 — diagnóstico após teste de D1/D2 (AGUARDANDO APROVAÇÃO)

Relato do usuário: vigas ainda fora do padrão; alguns pilares não nativos. Não foi informado qual arquivo foi importado nem quais pilares.

Fatos verificados (leitura do TQS original e do IFC de referência do Revit):
- Pilares do TQS: 163 verticais, 156 retangulares e 7 circulares (`IFCCIRCLEPROFILEDEF`). Todos com eixo +Z.
- Vigas do TQS: 327 retangulares, colocação idêntica à do Revit de referência (placement Z=global, X=eixo da viga, extrusão ao longo de X do sólido).
- Diferenças em relação ao IFC de referência do Revit (`rvt ifc.ifc`):
  - Revit usa `IFCARBITRARYCLOSEDPROFILEDEF` com nome da seção (`'15 x 40'`) para vigas; nós usamos `IFCRECTANGLEPROFILEDEF` sem nome.
  - Revit usa `IFCMAPPEDITEM` (tipo com `RepresentationMaps`) para elementos repetidos; nós emitimos geometria própria por elemento.
  - Revit grava `Tag` (Id do elemento) nas ocorrências; nós não gravamos.

Hipóteses (ordem de prioridade, nenhuma confirmada no Revit):
1. Viga: perfil retangular sem nome e sem `IfcMappedItem` faz o Revit não reconhecer a família estrutural. Testar perfil arbitrário nomeado.
2. Pilar: os 7 circulares podem ser os não nativos. Testar a geometria do circular separadamente.
3. Pilar: a união D1 cria pilares longos; se algum trecho tiver outra seção, pode sair como elemento separado.

Plano proposto:
- E1: gerar um IFC2X3 de teste com 1 viga, 1 pilar retangular e 1 pilar circular, com variações (perfil nomeado, tag, mapped item). Importar no Revit e comparar a categoria.
- E2: aplicar a variação que funcionar a todo o modelo.
- E3: reimportar e contar por categoria.

Perguntas para o usuário antes de E1:
- Quais pilares não ficaram nativos? (nomes, ou se são os circulares/Ø)
- Qual arquivo foi importado (IFC4 `_REVIT_D1D2` ou IFC2X3 `_REVIT_IFC2X3_D1D2`)?
- Se possível, o log de importação e um print da árvore de elementos.

## Ciclo 6 — CYPE 3D → Revit com perfis nativos (AGUARDANDO APROVAÇÃO)

Arquivo: `C:\Users\Philipy\Documents\Projetos\Eng Nélio\garagem\Estrutura.ifc` (confirmado pelo usuário como exportado pelo CYPE 3D).

Fatos verificados (leitura somente):
- IFC4. 151 `IfcBeam` e 39 `IfcColumn`, todos físicos (`SweptSolid`).
- Perfis: `2xC150X60X20X3.75([])` (108 vigas e 28 pilares) como `IfcCompositeProfileDef` de dois `IfcArbitraryClosedProfileDef`; perfis W como `IfcIShapeProfileDef` com dimensões reais (ex.: `W 250 x 38.5`: largura 0,147 m, altura 0,262 m, alma 0,0066 m, mesa 0,0112 m, raio 0,0098 m).
- Nenhum `IfcStructuralCurveMember`, `IfcStructuralAnalysisModel` ou `IfcStructuralPointConnection`. O modelo analítico não está no IFC.

Implicações:
- Os W têm dimensões explícitas, então podem ser mapeados para famílias de perfil W no Revit. Não testado.
- O 2xC é composto e não tem família padrão. Precisa de família customizada ou de outra solução.
- O M4 do roadmap (CYPE 3D analítico) não pode ser testado com este arquivo, porque ele não tem o modelo analítico.

Caminhos:
- **A (vendor):** plugin Open BIM Revit da CYPE, que cria elementos nativos a partir de IFC estrutural. Testar primeiro com este arquivo no Revit (com o template estrutural).
- **B (nosso conversor):** gerar IFC de Revit com mapeamento de perfil por seção (W → I-shape, 2xC → composto). Só faz sentido se A não atender. Exige teste de importação no Revit, como o E1.
- **C (API do Revit/pyRevit):** criar famílias de perfil e colocar as barras. Maior esforço, exige Revit instalado com a versão alvo.

### Plano do caminho B (escolhido pelo usuário; AGUARDANDO APROVAÇÃO DESTE PLANO)

1. **Adaptador de origem CYPE 3D (IFC4):** ler `IfcBeam`/`IfcColumn` com perfil nomeado, usando o parser existente em `tqs_cypecad_web/lib/ifc`. Não criar modelo analítico (regra do EPIC).
2. **Mapeamento de perfil:**
   - W → `IfcIShapeProfileDef` com as dimensões do IFC (sem recalcular).
   - 2xC → `IfcCompositeProfileDef` mantido como está, ou convertido em perfil arbitrário com o nome original. A escolha depende do teste E2. Não converter em retângulo (perde geometria).
   - Perfil sem dimensão explícita → não converte, marca como pendente.
3. **Saída IFC4:** `IfcBeam`/`IfcColumn` com `PredefinedType`, `ObjectType` no padrão `Família:Tipo`, `IfcBeamType`/`IfcColumnType` ligados por `IfcRelDefinesByType`, Psets de referência, `Tag`. GlobalIds preservados. Original somente leitura.
4. **Testes (regras do projeto):** caso normal (W e 2xC), dado ausente (perfil sem dimensão), unidade diferente, negativo (perfil não aço), regressão com `Estrutura.ifc` (hash SHA-256 registrado).
5. **Teste E2 no Revit (manual):** um arquivo com 1 W viga, 1 2xC viga, 1 W pilar, 1 2xC pilar. Verificar categoria (Structural Framing/Column) e se o perfil aparece com a seção correta.
6. **Conversão completa** só depois do E2 aprovado.

Limites já conhecidos: o resultado no Revit não é validado até o teste E2; o 2xC pode não ter família nativa; nenhuma informação analítica é gerada.

Pendente de verificação pelo usuário:
- Opção de exportação do CYPE 3D que inclui o modelo analítico (IFC). Se existir, o M4 pode ser testado com ela.

## Fora do escopo agora

- Alterar código do conversor ou da interface (depende de aprovação e do resultado da fase 2).
- Garantir compatibilidade com outras versões do Revit além da que você indicar.

## Perguntas

1. A imagem mostra o IFC original do TQS ou o gerado pela interface?
2. Qual versão do Revit você usa?
3. Você consegue rodar a importação no Revit e enviar o log, ou prefere que eu só audite o arquivo?
