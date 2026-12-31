# Diretrizes técnicas e de engenharia

Estas diretrizes são obrigatórias para todas as issues e pull requests do projeto.

## 1. Princípios

1. **IFC original é somente leitura no Analyzer.** Nunca sobrescrever o arquivo recebido.
2. **Evidência antes de inferência.** Registrar se a informação veio diretamente do IFC, foi calculada da geometria ou inferida por heurística.
3. **Sem falsas garantias.** Classe IFC não garante elemento nativo editável no programa de destino.
4. **Físico e analítico são modelos distintos.** Não gerar um modelo analítico completo apenas a partir de sólidos físicos sem regras e dados suficientes.
5. **Rastreabilidade.** Preservar GlobalId, classe original, nome/tag, origem, método de extração e versão da regra.
6. **Unidades explícitas.** Normalizar internamente para SI, mantendo unidade original e fator de conversão.
7. **Compatibilidade versionada.** Toda regra deve identificar software, versão, importador, entidade, representação e limitações.
8. **Incerteza explícita.** Usar revisão manual quando a classificação ou geometria não tiver confiança suficiente.
9. **Segurança dos arquivos.** IFCs podem conter informações confidenciais; não enviar para serviços externos sem opção explícita e política de retenção.
10. **Resultados de cálculo não são transferidos por presunção.** Armaduras, cargas, combinações, esforços e resultados exigem tratamento e validação próprios.

## 2. Camadas obrigatórias

- `reader`: leitura e acesso a entidades IFC.
- `extractors`: metadados, espacial, geometria, propriedades, materiais e análise.
- `classifiers`: identificação de função estrutural com evidências.
- `domain`: modelos canônicos e regras independentes do IfcOpenShell.
- `profiles`: capacidades de origem/destino e versão.
- `validators`: validação de esquema, geometria, propriedades e destino.
- `reporting`: JSON e saídas de diagnóstico.
- `application`: orquestração, CLI e, futuramente, API.

Não misturar chamada de UI, acesso ao banco ou exportação IFC dentro do classificador.

## 3. Classificação

- Priorizar classe IFC declarada e tipo associado.
- Considerar `ObjectType`, `PredefinedType`, `Name`, `Tag`, PropertySets, QuantitySets, materiais, relações espaciais e geometria.
- Evitar palavras-chave curtas e ambíguas como evidência única.
- Nunca converter proxy automaticamente se a confiança não atingir o limiar configurado.
- Guardar `classification_reasons`, `confidence_score`, `classification_method` e `manual_review_required`.

## 4. Geometria

- Não tratar todo BRep como malha complexa.
- Não tratar perfil circular como barra curva: perfil e eixo são conceitos diferentes.
- Percorrer todos os itens de representação e resolver `IfcMappedItem` sem ignorar itens adicionais.
- Analisar booleanos considerando operandos e resultado.
- Distinguir representação `Body`, `Axis`, `Profile` e `Reference`.
- Computar dimensões e bounding boxes usando unidades normalizadas e transformação espacial completa.
- Distinguir placement local, placement relativo e coordenadas globais.
- Registrar quando uma dimensão é declarada no perfil e quando foi inferida por bounding box.
- Detectar aberturas por relações IFC, sem confundir abertura declarada com vazio geométrico efetivamente aplicado.

## 5. Dados e unidades

- Normalização SI: comprimento em m, área em m², volume em m³, massa em kg, ângulo em radianos internamente.
- Manter unidade original e fator de conversão no relatório.
- Não assumir milímetros ou metros por padrão quando a unidade não estiver declarada.
- Não tratar origem do WorldCoordinateSystem como georreferenciamento completo.
- Considerar `IfcMapConversion`, `IfcProjectedCRS` e `TrueNorth` quando presentes e relevantes.
- Tratar valores nulos explicitamente; nunca substituir ausência por zero sem marcar a origem da substituição.

## 6. Compatibilidade

- Cada diagnóstico deve indicar destino, versão do destino, rota, perfil de importação e fonte da regra.
- Separar `SUPPORTED`, `CONDITIONALLY_SUPPORTED`, `REFERENCE_ONLY`, `REQUIRES_RECONSTRUCTION`, `UNSUPPORTED` e `UNKNOWN`.
- Uma rota só recebe `VALIDATED` após importação real na versão registrada e verificação do elemento nativo resultante.
- O relatório deve separar geometria reconhecida de elemento nativo criado.
- Para CYPECAD, testar por categoria e fluxo de importação específicos; não assumir importação universal de `IfcBeam`.
- Para CYPE 3D, validar nós, membros, seções, materiais e condições analíticas.

## 7. Testes

Todo recurso deve ter:
- Teste unitário do caso normal.
- Teste de dado ausente.
- Teste de unidade diferente.
- Teste de geometria alternativa ou complexa aplicável.
- Teste negativo de classe ou propriedade incompatível.
- Teste de regressão com fixture identificada.

## 8. Segurança e privacidade

- Nunca incluir IFC de cliente no repositório sem autorização explícita.
- Usar fixtures sintéticas ou anonimizadas para CI.
- Registrar hash SHA-256 das amostras de referência.
- Remover caminhos locais, nomes pessoais e metadados sensíveis dos logs compartilhados.
- Não enviar arquivos para API externa sem consentimento e documentação.

## 9. Definition of Done

Uma issue só pode ser concluída quando:
- Critérios de aceite estão atendidos.
- Testes relevantes passam.
- Logs e mensagens de erro são úteis.
- Documentação foi atualizada.
- O comportamento com informação ausente está definido.
- Não há regressão nas fixtures existentes.
- As afirmações de compatibilidade têm evidência vinculada.
