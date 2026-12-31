# Checklist de validação com IFC TQS real

Esta versão ainda precisa ser calibrada com o IFC original do usuário. O relatório antigo com contagens não substitui o arquivo IFC para teste geométrico.

## Antes de converter

- [ ] Guardar uma cópia imutável do IFC TQS original.
- [ ] Registrar versão do TQS que exportou o arquivo, se conhecida.
- [ ] Registrar schema IFC, unidades e ferramenta de exportação.
- [ ] Inspecionar as 513 ocorrências mencionadas no diagnóstico M1 e confirmar se são produtos distintos ou representações/itens repetidos.
- [ ] Exportar inventário com `GlobalId`, classe IFC, nome, `ObjectType`, `Tag`, pavimento, tipo de representação e conjuntos de propriedades.
- [ ] Revisar regras por nome/tipo e os overrides por `GlobalId`.

## Elementos-piloto

Selecionar pelo menos:

- [ ] Pilar retangular simples.
- [ ] Pilar circular simples, se existir.
- [ ] Pilar com seção variável ou inclinado (deve ir para revisão se não for suportado).
- [ ] Viga comum (não presumir importação nativa pelo IFC do CYPECAD).
- [ ] Laje maciça sem abertura.
- [ ] Laje com abertura.
- [ ] Sapata isolada.
- [ ] Viga de fundação/baldrame.

## Depois da conversão

- [ ] Confirmar que o IFC de origem não foi alterado.
- [ ] Comparar quantidade de `IfcBuildingStorey`, nomes e elevações.
- [ ] Comparar `GlobalId` de todos os elementos convertidos.
- [ ] Comparar seção, altura/comprimento, orientação e posição dos pilares paramétricos.
- [ ] Comparar volume antes/depois e conferir tolerância.
- [ ] Conferir aberturas, vazios e relações espaciais.
- [ ] Abrir o IFC no CYPECAD > Nova obra > Introdução automática IFC.
- [ ] Conferir quais elementos foram efetivamente criados no modelo nativo.
- [ ] Registrar versão exata do CYPECAD e capturas/relatório do resultado.

## Critério para liberar uma rota

Uma rota TQS → CYPECAD só poderá ser marcada como validada quando houver:

1. IFC de origem identificado e arquivado.
2. IFC convertido reaberto sem erro.
3. Validação geométrica antes/depois dentro das tolerâncias acordadas.
4. Importação efetiva no CYPECAD.
5. Conferência de elementos, pavimentos e posições.
6. Registro das limitações e elementos não convertidos.
