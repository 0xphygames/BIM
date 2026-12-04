# Como publicar este pacote no GitHub

## 1. Criar o repositório

Sugestão: `bim-structural-interoperability` (privado durante o desenvolvimento, especialmente enquanto o corpus contiver modelos reais).

## 2. Subir os arquivos de governança

Enviar para a raiz:
- `README.md`
- `EPIC.md`
- `ROADMAP.md`
- `PROJECT_DIRECTIVES.md`
- `CONTRIBUTING.md`
- `GITHUB_LABELS.md`
- `GITHUB_IMPORT_GUIDE.md`
- pasta `issues/`

## 3. Criar a Epic

No GitHub, abrir **Issues → New issue**, copiar o conteúdo de `EPIC.md` e aplicar `type:epic`.

## 4. Criar as issues filhas

Criar uma issue para cada arquivo em `issues/`, copiando o conteúdo completo. Aplicar as labels indicadas no cabeçalho de cada arquivo. Depois, voltar à Epic e marcar os itens concluídos conforme forem entregues.

## 5. Criar milestones

Criar os milestones M0 a M6 conforme `ROADMAP.md` e associar cada issue ao milestone correspondente.

## 6. Regras de publicação

- Não publicar IFCs confidenciais.
- Não criar issues de conversão como se a compatibilidade já estivesse comprovada.
- Não misturar issues de M0/M1 com implementação de SaaS ou cobrança.
- Manter a Epic como visão e roadmap; os detalhes de execução permanecem nas issues filhas.

> Este pacote não cria issues automaticamente. Ele contém os corpos Markdown prontos para você publicar no repositório escolhido.
