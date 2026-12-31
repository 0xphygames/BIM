# Diagnóstico dos Prints e Plano v4 — Espessura de Lajes (`IfcMaterialLayerSetUsage`) e Fluxo de Vigas

## 1. Por que as Vigas aparecem no Print 1, mas não são importadas (Prints 2 e 3)

Nos seus 3 prints fica comprovado que o arquivo `_CYPECAD.ifc` já está sendo lido corretamente pelo CYPECAD:
1. **Print 1 (*Seleção do arquivo IFC*):** Todas as vigas (`IfcBeam` em azul), pilares (`IfcColumn` em vermelho) e lajes (`IfcSlab` em cinza) são reconhecidos na visualização 3D.
2. **Print 2 (*Pilares*):** Todos os 163 pilares foram importados com seções exatas (`14x40`, `14x60`, `Ø40`, etc.).
3. **Print 3 (*Lajes*):** As lajes aparecem na etapa *Lajes*, porém com **`Espessura (m): 0.00`** e **`Tipo: Não definido`**.

**Por que não há etapa de *Vigas* no menu lateral?**
- O assistente **Introdução automática IFC** do CYPECAD **não possui importador de `IfcBeam` para vigas de pavimento** (observe no próprio menu esquerdo: só existem *Pilares*, *Lajes*, *Coberturas*, *Sapatas*, *Vigas de equilíbrio* [apenas fundação], *Elementos construtivos* e *Máscaras de desenho*).
- Portanto, vigas aéreas entram no CYPECAD apenas por duas vias nativas:
  1. **Vigas de contorno das lajes** (geradas na etapa *Lajes* ao redor de cada `IfcSlab`); e
  2. **Máscaras DXF + Modo Captura**, anexando os arquivos `*_VIGAS_CYPECAD.dxf` gerados pelo sistema na última etapa do assistente (**Máscaras de desenho**) e lançando os alinhamentos contínuos (`VIGAS_EIXO_CONTINUO`) na aba *Entrada de Vigas → Vigas → Introduzir viga → Modo Captura*.

---

## 2. Alteração Planejada v4 — Corrigir `Espessura (m): 0.00` na etapa *Lajes*

### Emitir `IfcMaterialLayerSetUsage` para Lajes (`lib/ifc/cypecad-exporter.ts`)
- Atualmente, todas as lajes são associadas apenas a um `IfcMaterial` simples (`'Concreto Estrutural'`), fazendo o CYPECAD exibir `Espessura (m): 0.00` na tabela da etapa *Lajes* (Print 3).
- Alteração: agrupar as lajes por `(materialName, espessura)` (ex.: `10 cm`, `15 cm`, `16 cm`, `20 cm`) e associar via `IfcMaterialLayerSetUsage` → `IfcMaterialLayerSet` → `IfcMaterialLayer(#mat, espessura, $)`, mantendo `IfcMaterial` simples para pilares e vigas.
- Isso faz o CYPECAD exibir cada espessura real (`0.10`, `0.15`, `0.16`, `0.20 m`) na etapa *Lajes* para mapeamento direto em lajes maciças.

---

## 3. Verificação Planejada
1. Executar o pipeline no modelo `642B-EST-EPR-IFC-R02.txt` e validar no IFC gerado as entidades `IFCMATERIALLAYER`, `IFCMATERIALLAYERSET` e `IFCMATERIALLAYERSETUSAGE` com espessuras em metros (`0.10`, `0.15`, `0.16`, `0.20`) e zero referências quebradas.
2. Rodar `compile_applet` e `lint_applet`.
