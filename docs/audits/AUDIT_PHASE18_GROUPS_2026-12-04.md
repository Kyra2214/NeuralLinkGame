# CP-108/109: grupos persistentes e rotação de grupos

**Data:** 2026-12-04  
**Branch:** `main`  
**Base:** CP-107

## Implementação

- `GridBlock.groupId` mantém a identidade do grupo no rascunho Android.
- A lista de entidades e o toque no canvas selecionam todos os membros visíveis/editáveis do mesmo grupo.
- `groupBlocks()` cria um identificador persistente; `ungroupBlocks()` remove a associação dos selecionados.
- A duplicação de um conjunto gera IDs novos para os grupos copiados, preservando a associação interna sem fundir cópia e original.
- `EditorDraft.toParams()/fromParams()` preservam `group_id`.
- `grid_phase.py` valida o identificador, mantém-no no rascunho canônico `metadata.grid_editor` e associa `PhaseEntity.group_id`; o codec de fase já serializa/restaura esse campo.
- `rotateBlocks()` gira uma seleção de dois ou mais blocos em 90 graus ao redor do centro do conjunto, recalculando âncoras/offsets e validando colisões, grade e A/B.
- A interface expõe Agrupar, Desagrupar e Girar grupo 90°.

## Cobertura adicionada

- Testes JUnit para criação/remoção de grupos, duplicação com identidade independente, round-trip e rotação.
- Testes Python para persistência em entidades e metadados, além de rejeição de IDs inválidos.
- Contratos Python para os controles Android.
- Nenhum teste/build foi executado nesta etapa.

## Limites

- Grupos são identidades planas; não há hierarquia de grupos aninhados.
- Prefabs/modelos reutilizáveis ainda não estão implementados. O próximo incremento será salvar e inserir modelos reutilizáveis a partir de grupos.
- O modelo de grupo é visual/editorial; não altera física, regras ou comportamento do runtime.

**Próximo submódulo:** biblioteca de prefabs/modelos reutilizáveis.
