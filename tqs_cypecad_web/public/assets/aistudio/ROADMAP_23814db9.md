# Roadmap do produto

## Visão geral

O desenvolvimento será orientado por evidências. O primeiro objetivo não é converter, mas conhecer e medir os dados IFC reais. As fases posteriores só começam quando seus gates de saída forem atingidos.

| Marco | Objetivo | Saída principal | Gate de conclusão |
|---|---|---|---|
| M0 | Fundação e corpus | Repositório, padrões e amostras controladas | Build/testes básicos funcionando e dados de teste governados |
| M1 | Analyzer 1.1 | Diagnóstico IFC não destrutivo | Relatórios consistentes em fixtures sintéticas e IFCs de referência |
| M2 | SIM | Modelo intermediário físico e analítico | Esquema documentado, versionado e validado |
| M3 | Perfil CYPECAD | Perfil físico para importação | Teste real de importação e edição de elementos suportados |
| M4 | Perfil CYPE 3D | Perfil analítico | Teste real de barras, nós, seções e condições de contorno |
| M5 | Matriz bidirecional | Adaptadores e rotas versionadas | Cada rota tem evidência, limitações e testes próprios |
| M6 | Produto | API, Browser, Cloud e Desktop conforme decisão comercial | Núcleo estável, segurança, observabilidade e testes de carga |

## M0 — Fundação e corpus

1. Criar o repositório e configurar Python, lint, formatação, testes e CI.
2. Registrar versões suportadas e política de dependências.
3. Reunir fixtures sintéticas geradas por código e amostras reais autorizadas.
4. Criar manifesto do corpus com nome lógico, origem declarada, esquema IFC, unidades, hash e autorização de uso.
5. Não publicar modelos de clientes ou projetos confidenciais no GitHub.

**Gate:** uma pessoa nova consegue clonar, instalar e rodar os testes; as amostras têm origem e direitos de uso registrados.

## M1 — IFC Analyzer 1.1

1. Corrigir o pipeline atual e garantir que o original seja somente leitura.
2. Inventariar produtos físicos e itens analíticos sem duplicação.
3. Ler unidades, posicionamentos, relações espaciais e propriedades.
4. Analisar as representações geométricas e dimensões com rastreabilidade.
5. Classificar elementos com confiança, evidências e estado de revisão.
6. Emitir relatório JSON estável e CLI.
7. Cobrir casos positivos, negativos e IFCs malformados.

**Gate:** resultados esperados definidos em fixtures e verificados automaticamente; nenhuma dimensão é reportada sem unidade e método de extração.

## M2 — Structural Intermediate Model (SIM)

Criar um esquema canônico que separe:
- Identidade e proveniência de origem.
- Elemento físico (geometria, perfil, dimensões e pavimento).
- Elemento analítico (nó, membro, conectividade, liberações, apoios e excentricidades).
- Materiais e propriedades.
- Dados ausentes, inferidos, reconstruídos ou confirmados.
- Relações entre objeto físico e representação analítica, quando existentes.

**Gate:** round-trip interno JSON/SIM sem perda dos campos obrigatórios e testes de validação de esquema.

## M3 — CYPECAD físico

Investigar, por versão do CYPECAD, quais entidades e representações são aceitas no fluxo de introdução automática/importação. Começar por pavimentos, pilares, lajes, aberturas e fundações conforme capacidades documentadas e verificadas. Tratar vigas comuns separadamente, sem presumir suporte genérico.

**Gate:** cada tipo suportado foi importado em versão identificada e verificado como elemento editável; relatório identifica o que não foi criado.

## M4 — CYPE 3D analítico

Investigar estrutura analítica IFC, conectividade de nós e barras, seções, materiais, condições de contorno, excentricidades e liberações. Não converter sólidos físicos em barras analíticas sem regra explícita e dados suficientes.

**Gate:** teste no importador CYPE 3D com modelo analítico de referência e comparação de nós, barras, seções e vínculos.

## M5 — Adaptadores, matriz e rotas reversas

Desenvolver adaptadores de entrada TQS e Eberick e perfis de saída para destinos. Registrar 12 rotas direcionais possíveis entre TQS, Eberick, CYPECAD e CYPE 3D. Cada rota tem seu próprio estado e evidência. A conversão de volta deve preservar proveniência e gerar relatório de perdas; não pressupor round-trip sem perdas.

Estados permitidos por rota:
- `NOT_ASSESSED`
- `RESEARCHING`
- `PROTOTYPE`
- `PARTIALLY_SUPPORTED`
- `VALIDATED`
- `UNSUPPORTED`

## M6 — Interface e distribuição

Só depois da estabilização do núcleo:
- CLI e biblioteca Python primeiro.
- API REST local ou serviço opcional.
- Browser/WebAssembly para o subconjunto viável.
- Cloud Worker para arquivos grandes ou geometrias que excedam o navegador.
- Desktop para processamento avançado local.
- Autenticação, licenciamento, gestão de equipe e planos comerciais.

**Gate:** arquitetura de execução definida por tamanho/complexidade, proteção de arquivos, logs, limites e recuperação de falhas testados.
