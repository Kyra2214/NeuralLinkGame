# CP-107: alinhamento e distribuição no editor

**Data:** 2026-12-04  
**Branch:** `main`  
**Base:** CP-106

## Implementação

- `EditorDraft.alignBlocks()` alinha dois ou mais blocos por esquerda, centro X, direita, topo, centro Y ou base, usando as caixas físicas e rotações reais.
- `EditorDraft.distributeBlocks()` distribui três ou mais blocos horizontal ou verticalmente, preservando os limites externos e espaçando uniformemente os intervalos.
- Ambas as operações respeitam visibilidade/bloqueio de camadas, limites da grade, pontos A/B e colisões entre blocos/elementos não selecionados. Em caso de conflito, o rascunho original é preservado.
- O inspetor exibe os comandos apenas em seleção múltipla; distribuição exige pelo menos três blocos.
- Removido argumento nomeado duplicado `targetEntityId` no `GridBlock.copy()` do inspetor, evitando chamada duplicada na construção do bloco.

## Cobertura adicionada

- Testes JUnit para alinhamento, rejeição de sobreposição, distribuição uniforme e mínimo de itens.
- Contrato Python para presença dos controles e ligação aos métodos.
- Nenhum teste ou build foi executado nesta etapa.

## Limites

- As operações de grupo ainda são baseadas na seleção transitória. Grupos persistentes e prefabs reutilizáveis ainda precisam ser modelados.
- Alinhamento/distribuição ainda não têm ferramenta visual de guias/snap; as operações são comandos explícitos do inspetor.

**Próximo submódulo:** grupos persistentes e prefabs/modelos reutilizáveis.
