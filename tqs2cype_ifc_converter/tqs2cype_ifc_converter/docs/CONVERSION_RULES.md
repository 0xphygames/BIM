# Regras de conversão 0.1

## Política de segurança

- Não sobrescrever o IFC original.
- Não reclassificar um proxy com base apenas em uma tag curta como `P12`, `V03`, `L1` ou `S2`.
- Classificação automática somente com confiança >= 0.90.
- Overrides por `GlobalId` são explícitos e registrados.
- Reconstrução geométrica automática limitada a colunas com extrusão confirmada, perfil circular/retangular e sem vazios.
- Qualquer geometria não confirmada preserva a representação de origem e gera aviso.

## Mapeamentos iniciais

| Classe/indício de origem | Classe de destino | Condição |
|---|---|---|
| `IfcColumn` | `IfcColumn` | Preservar |
| `IfcSlab` | `IfcSlab` | Preservar |
| `IfcFooting` | `IfcFooting` | Preservar/definir tipo aceito |
| `IfcWall` / `IfcWallStandardCase` | `IfcWall` | Preservar semântica |
| `IfcRoof` | `IfcRoof` | Preservar |
| `IfcBeam` comum | `IfcBeam` | Não garantir importação nativa como viga comum |
| Proxy com “pilar/coluna” inequívoco | `IfcColumn` | Confiança alta |
| Proxy com “laje/slab” inequívoco | `IfcSlab` | Confiança alta |
| Proxy com “sapata” inequívoca | `IfcFooting` | `PAD_FOOTING` |
| Proxy com “viga de fundação/baldrame” inequívoco | `IfcFooting` | `FOOTING_BEAM` |
| Proxy com “viga/beam” inequívoco | `IfcBeam` | Aviso de limite do CYPECAD |
| Proxy com “parede/muro/wall” inequívoco | `IfcWall` | Carga de parede, não pilar/viga |

## Reconstrução de coluna

Para substituir o `Body` por `IfcExtrudedAreaSolid`, todos os critérios a seguir devem ser atendidos:

1. Malha fechada/manifold.
2. Eixo longitudinal dominante.
3. Três ou mais seções fechadas válidas.
4. Seção estável ao longo do eixo.
5. Erro de volume dentro da tolerância configurada.
6. Perfil circular ou retangular.
7. Sem vazios internos não representados pelo perfil paramétrico usado.

A reconstrução utiliza as unidades SI do motor de geometria e converte dimensões de perfis para as unidades do projeto IFC. O eixo inferido é aplicado ao `ObjectPlacement` do produto.
