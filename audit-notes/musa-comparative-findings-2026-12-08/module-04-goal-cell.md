# Módulo 04 (D) — A célula-objetivo não é herdada

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** auditoria comparativa de 2026-12-08, §3.1 (F8), §6, §11 item 5; frente 01 (F8, F18)
**Commit correspondente:** `f9b3c97a9e09a410995fcb6de72110065d78f0b8` (push único final, módulos 02–08, 2026-12-08)

## Problema original

Ao vencer, o agente registrava a célula de B como visita espacial comum
— sem exclusão e sem marca de proveniência de vitória — e a herança
semeava o mapa individual dos descendentes com ela
(`_record_spatial_visit`, `spatial_map_knowledge`,
`_ensure_individual_map_seeded`). O cérebro recebia extents/densidades
direcionais do mapa que apontavam para o território conhecido — que
incluía B. Além disso, entrar numa célula nova publicava uma descoberta
coletiva `spatial-cell:{x}:{y}` com a célula, e ofertas de chat podiam
incorporar qualquer célula ao mapa.

## Causa técnica

Não existia o conceito de "célula secreta" no código: toda célula
atravessada era conhecimento espacial legítimo por definição, e a
célula do objetivo era indistinguível das demais em todos os caminhos
(visita, descoberta, oferta, herança).

## Solução implementada

### 1. Células secretas, definidas genericamente

`EpisodeRunner._secret_cells()` (cacheado): as células ocupadas pelas
entidades-alvo dos objetivos da fase (`phase.objectives.objectives[].target_entity_id`
→ posição → `world_to_cell`). Genérico — qualquer célula que contenha o
alvo de um objetivo é secreta, qualquer que seja a missão. Não há regra
para A→B nem para uma fase específica. Mover B move a célula secreta
junto (coberto por teste).

### 2. Fonte: a visita não é registrada

`_record_spatial_visit`: se a célula atual é secreta, retorna sem
registrar nada — nem no mapa individual, nem na memória coletiva do
mundo, nem na memória individual. A visita em si continua na
experiência do próprio indivíduo (ExperienceStep/learning_memory).

### 3. Fonte: entrar em B não publica descoberta coletiva

No passo, a descoberta `spatial-cell:{x}:{y}` não é reportada quando a
célula é secreta.

### 4. Entrega: registros antigos são filtrados na visão espacial

`spatial_map_knowledge` descarta registros cujo payload aponte para uma
célula secreta (via o auxiliar `_payload_cell_is_secret`). Isso cobre
herança de registros de antes desta correção e registros importados: o
filho não semeia o mapa com B, e `query_world_cell_knowledge` não a
devolve. O semeamento (`_ensure_individual_map_seeded`) itera a visão
já filtrada.

### 5. Fronteiras explícitas

- `record_world_observation`: recusa a célula secreta com
  `ValueError` (chamada explícita para compartilhar B é erro do
  chamador).
- `accept_collective_map_message`: devolve `False` para oferta da
  célula secreta — a oferta fica pendente e pode ser descartada com
  `ignore_*`; a decisão do indivíduo não legitima incorporar B.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/engine/episode.py` | `_secret_cells()` + `_payload_cell_is_secret()`; filtro na visita, na descoberta espacial, na visão espacial, em `record_world_observation` e no aceite de oferta de mapa |
| `tests/test_musa_goal_cell.py` | **criado** — 5 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-04-goal-cell.md` | **criado** — este documento |

Nenhum teste existente foi alterado.

## Testes novos

`tests/test_musa_goal_cell.py` — 5 testes:

1. Células secretas vêm dos alvos dos objetivos (e movem-se com B).
2. Vitória real: o mapa individual não conhece a célula de B; a visão
   espacial não a contém; a consulta por célula devolve `None`; não
   existe descoberta coletiva `spatial-cell` de B — e uma célula
   atravessada no caminho continua conhecida, com a experiência intacta.
3. Registro herdado legado com a célula de B é filtrado no semeamento
   (o filho conhece a célula legítima herdada, não B).
4. `record_world_observation` recusa a célula de B e aceita célula
   legítima.
5. Oferta de chat da célula de B não pode ser aceita; oferta legítima
   continua aceitável.

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_goal_cell.py \
    tests/test_integration_consolidation.py tests/test_musa_phase_solution.py \
    tests/test_world_knowledge_memory.py tests/test_world_knowledge_round.py
# 54 passed
```

Suíte completa será rodada ao final de todos os módulos (plano de push
único). Durante este módulo, o teste de vitória falhou primeiro porque
o agente vence a 1,5 unidades de B (raio do objetivo) e nunca atravessa
a célula (290, 2000) — erro do teste, corrigido para uma célula
certamente atravessada, sem tocar no código de produção.

## Limitações restantes

1. **Linhas legadas no banco compartilhado.** O banco de
   `WorldKnowledgeMemory` pode conter observações da célula de B
   registradas antes desta correção; elas não foram reescritas (e não
   devem ser — bancos históricos não se alteram). Nenhum caminho de
   produção as entrega a agentes: indivíduos nunca consultam o mapa
   global (`test_hidden_goal_position_never_reaches_the_neural_inputs`
   continua passando), e a visão espacial filtra. As APIs de leitura
   direta do banco (`get_cell_knowledge`, `get_known_cells`) continuam
   existindo para auditoria/pesquisa — são caminhos de administração,
   não de entrega ao cérebro.
2. **Condições de objetivo não entram no cálculo.** Só os alvos
   diretos dos objetivos definem células secretas; entidades
   referenciadas apenas em condições não são tratadas. Nenhuma fase
   atual depende disso.
3. **A recompensa +2 da vitória e o `phase_state: "won"`** continuam
   informando *que* houve sucesso (módulos 02/03); o que foi fechado
   aqui é *onde* B está.
