# Plano de correção — auditoria de D:\IA\BIM

Status: **AGUARDANDO APROVAÇÃO**. Nenhum código foi alterado.

## Escopo

Corrigir os problemas encontrados na análise do `ifc_analyzer_engine`, do conversor `TQS2CYPE 0.1.0` e na auditoria da pasta. Não inclui conversão IFC nova nem validação em CYPECAD/CYPE 3D (depende de teste manual no software).

## Fase 1 — Unidades e geometria (P0)

Base: `PROJECT_DIRECTIVES.md` §5 (não assumir mm/m; manter unidade original e fator).

1. `ifc_analyzer/extractors/geometry_extractor.py` — `_extract_section_profile`: remover o limiar `< 200 → ×10`. Converter usando `units.length_unit` do relatório e registrar o fator aplicado.
2. `geometry_extractor.py` — `_check_coordinate_offset`: remover a divisão fixa por 100. Calcular o offset em metros a partir da unidade declarada. Se a unidade não estiver declarada, marcar como `UNKNOWN` em vez de reportar 0.0.
3. `geometry_extractor.py` — `_check_coordinate_offset` ignora `express_id` e é chamado por elemento. Calcular uma vez por arquivo.
4. Unificar o formato do nome de perfil (`b=…mm x h=…mm`) nos dois caminhos (TQS e Pset_BeamCommon).

**Testes (DIRECTIVES §7):** caso normal; unidade em mm; unidade em m; unidade ausente; seção de 170 mm (regressão do limiar 200).

## Fase 2 — Ratings e relatório (P0)

1. `ifc_analyzer/reporter/json_reporter.py` — a fórmula `100 − 15×crit − 5×aviso` satura em 0% com 7 críticos. Substituir por uma métrica que não sature (ex.: % de elementos sem bloqueio por destino) ou manter a fórmula e expor também a contagem de críticos.
2. Decidir e documentar se INFO entra no rating do CYPE 3D (hoje ignorado: 84 perfis faltando não reduzem o 95%).
3. Incluir no JSON a versão da regra e o destino, conforme `PROJECT_DIRECTIVES.md` §6.

**Decisão necessária do usuário:** qual métrica de rating usar (ver pergunta final).

## Fase 3 — Desempenho (P1)

1. `geometry_extractor.py` — `_check_openings`: indexar `IFCRELVOIDSELEMENT` por host uma vez, em vez de varrer para cada elemento.
2. Confirmar que o parser de STEP não é O(N²) em arquivos grandes (medir com `tqs_diagnostic_report.json`, 513 elementos).

## Fase 4 — Código duplicado (P1)

1. Comparar as três árvores: `ifc_analyzer_engine/`, `tqs2cypecad_converter_engine.zip` (`ifc_analyzer/`) e `TQS2CYPE-IFC-Converter-0.1.0.zip` (`src/tqs2cype` + `src/structural_mapping`).
2. Eleger um pacote canônico e marcar os outros como legados (ou removê-los após aprovação).
3. Não remover nada sem sua aprovação explícita.

## Fase 5 — Regras de classificação (P1)

1. Localizar a regra de tag curta (`P12`, `V03`) no código dos conversores e confirmar se viola `CONVERSION_RULES.md` ("não reclassificar proxy só por tag curta").
2. Se violar, remover a reclassificação ou exigir confiança ≥ 0.90 com evidência além do nome.

## Fase 6 — Conversor TQS2CYPE 0.1.0 (P0)

Arquivo: `TQS2CYPE-IFC-Converter-0.1.0.zip` → `src/tqs2cype/converter.py` e `src/tqs2cype/classification.py`.

1. **Crash em toda execução** (`converter.py`, linha 240): `target_schema` é usada dentro do `try` antes de ser atribuída (linha 259). Mover a leitura do schema para antes do uso, ou calcular a partir de `temp_model`.
2. **Overrides e regras ignorados** (`converter.py`, linhas 50–51): `_load_mapping()` já retorna o conteúdo de `element_overrides`, então `self.overrides` e `self.class_rules` ficam vazios. Ajustar para ler `overrides` e `rules` do JSON completo e falhar se o arquivo tiver chaves desconhecidas.
3. `source_modified=False` fixo (linha 265): calcular o hash SHA-256 do IFC de origem antes e depois da execução e reportar o resultado real.
4. Adicionar testes que executam `TQS2CYPEConverter.run()` com um IFC sintético (DIRECTIVES §7): caminho normal, override por GlobalId, regra de projeto aplicada, e origem não modificada. Hoje só a classificação é testada.

**Testes:** o teste de regressão do crash deve falhar antes da correção e passar depois.

## Fase 7 — Testes e validação (P2)

1. Executar `pytest` nos pacotes afetados (somente após aprovação; o comando será limitado com `-q` e saída truncada). Isso inclui a suíte do conversor, cujos "8 aprovados" do texto colado ainda não foram verificados.
2. Registrar no relatório que a compatibilidade com CYPECAD/CYPE 3D **não está validada** até haver importação real (ROADMAP M3/M4). Não marcar rota como `VALIDATED`.

## Fora do escopo

- Gerar novo IFC convertido.
- Alterar arquivos de cliente (`tqs_diagnostic_report.json`, `cypecad_harmonized_diagnostic.json`, `CYPECAD\TESTE 1`).
- Publicar ou enviar arquivos para serviços externos.

## Perguntas para aprovação

1. Qual pacote deve ser o canônico na Fase 4?
2. Qual métrica de rating prefere na Fase 2?
3. Posso executar `pytest` na Fase 7?

## Ordem de execução após aprovação

Fase 6 (conversor, crash primeiro) → Fase 1 → Fase 2 → Fase 3 → Fase 5 → Fase 4 (depende da decisão 1) → Fase 7.
