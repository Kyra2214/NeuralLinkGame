# Módulo 01 (A) — Sanitização unificada da memória coletiva

**Data:** 2026-12-08
**Branch de trabalho:** `fix/key-door-chat-stall-audit-2026-12-07` (HEAD destacado `004c4e9a`)
**Base:** auditoria comparativa de 2026-12-08, §3.1/§6/§11 itens 4–6; frente 01 (F4, F5, F6, F7, F11)
**Commit correspondente:** `2746e354378a81285de04bb6f7c41196441d5ea2` (push do módulo 01, 2026-12-08; módulos 02–08 no push único final)

## Problema original

A auditoria comparativa executou sondas que provaram a divergência entre os
dois sanitizadores da memória coletiva:

- **F5 (PENDENTE):** `CollectiveMemory._agent_safe_payload`
  (`src/neural_link_game/memory/collective_memory.py`) tinha denylist
  byte-idêntica à `main`. Publicar
  `{"goal_distance": 5, "bearing": 1.2, "destination": {"x": 3, "y": 4}}` e ler
  via `query_for_agent` devolvia os aliases intactos.
- **F4 (PARCIAL):** o sanitizador do chat
  (`WorldKnowledgeMemory._sanitize_collective_payload`) foi ampliado no módulo
  00-01 para os 14 aliases conhecidos, mas apelidos novos continuavam a
  passar: `goal` escalar, `hint: [3.0, 0.0]`, `target_location`/`destino`/
  `objective` com coordenadas, texto livre `"vá para (3,4)"`.
- **F7 (PENDENTE):** a `phase-solution` guarda `next_observation` na
  `consequence` (`engine/episode.py:821-828`, inalterado), e `query_for_agent`
  a entregava junto com `goal_distance` — a impressão digital sensorial do
  momento de B chegava ao agente por um caminho "sanitizado".
- **F11 (PARCIAL):** a política positiva por classe de acesso existia como
  rótulo (`AccessClass`), mas nenhum consumidor filtrava por ela.

Ou seja: corrigir um sanitizador não corrigia o outro, e um produtor que
escrevesse no acervo coletivo (`classify_and_record`) em vez do chat
contornava a correção do módulo 00-01 por completo.

## Causa técnica

Dois sanitizadores independentes, cada um com sua própria lista literal de
nomes proibidos, sem ponto único de decisão; e um mecanismo puramente por
denylist de nomes exatos (default-permitir): qualquer chave não listada —
qualquer que fosse sua forma — atravessava. Não havia classificação do
conteúdo (coordenada, vetor, observação, texto com coordenadas) nem uso do
`AccessClass` existente em `engine/events.py` na hora de decidir o que pode
ser entregue a um agente.

## Solução implementada

### 1. Ponto único de decisão — `src/neural_link_game/memory/access_policy.py` (novo)

- `sanitize_for_agent(value)`: única função de sanitização. Os dois
  sanitizadores antigos viraram aliases dela (ver abaixo) — a duplicação de
  listas foi removida; existe uma só lista, num só lugar.
- `PRIVATE_KEYS`: denylist unificada = união das duas listas antigas +
  aliases confirmados pela auditoria: `goal` (escalar), `next_observation`,
  `target_location`, `objective`, `destino`, `objetivo`, `alvo`, `lat`/`lon`/
  `latitude`/`longitude`.
- `PUBLIC_SCALAR_KEYS`: allowlist explícito de chaves públicas seguras
  identificadas no código e nos testes (`lesson`, `result`, `moved`, `count`,
  `event`, `outcome`, `effect`, `classification`, `tool`, `target_id`,
  `subject`, `topic`, `response`, `npc_id`, `note`, `status`, `phase_state`,
  `success`, `steps`, `reason`, `source`, `value`, entre outras). Sob essas
  chaves, escalares seguros sobrevivem por garantia.
- `classify_field(key, value)` / `classify_payload(value)`: classificam cada
  campo/valor por `AccessClass` (`PUBLIC`, `INDIVIDUAL`, `RESTRICTED`,
  `MISSION_SECRET`, `DEBUG`, o enum existente em `engine/events.py`):
  chaves de objetivo/espaço e formas espaciais → `MISSION_SECRET`;
  dados de execução individual (`state`/`action`/`observation`/...) →
  `RESTRICTED`; escalares seguros → `PUBLIC`.

### 2. Regras para dados sem classificação (registros antigos)

Aplicam-se as mesmas regras a todos os payloads, com ou sem classificação:

1. Chave na denylist unificada é removida em qualquer profundidade.
2. Valor com forma sensível é removido mesmo sob chave desconhecida:
   dicionário composto só de componentes de coordenada (`{"x","y"}`,
   `{"target_x","target_y"}`, `{"dx","dy"}`, `{"latitude","longitude"}`/
   `{"lat","lon"}`), vetor numérico (lista de 2+ números) e coleções só
   compostas deles (lista de vetores, lista de coordenadas).
3. Texto livre com coordenadas inequívocas é redigido para
   `"[coordenadas removidas]"`. **Cobre:** par numérico entre parênteses ou
   colchetes (`"(3, 4)"`, `"[3.0, 0.0]"`); par rotulado `x=3, y=4` (também
   `lon`/`lat`); par precedido a curta distância por rótulo de
   destino/objetivo (`destino`, `objetivo`, `goal`, `target`, `alvo`,
   `destination`, `objective`, `chegada`, `meta`). **Não cobre** (limitação
   documentada): coordenadas por extenso; coordenadas sem delimitadores nem
   rótulo (`"vá para 3 4"` — fixado por teste como limite); coordenadas
   repartidas entre campos; um único número escalar sob chave desconhecida.
4. Um dicionário com marcador `access_class` restrito
   (`restricted`/`mission_secret`/`debug`) é descartado inteiro; o marcador
   em si nunca é entregue como conteúdo (é metadado de envelope).
5. Uma lista de um único número não é vetor e sobrevive como escalar
   (fronteira documentada; um teste de cache existente publica
   `{"items": [1]}` como payload legítimo).

**Desvio deliberado documentado:** a leitura estrita de "manter apenas o
allowlist" como conjunto de permissão é incompatível com a suíte existente —
`test_collective_chat.py` afirma que chaves desconhecidas com valores de
forma segura sobrevivem (`tool`, `classification`, `target_id`, `subject`,
`opaque_fact`/`{"value": 42}`). Por isso o allowlist é o conjunto de chaves
*comprovadamente* públicas (garantia de preservação de escalares seguros) e
o lado de negação é dado pela denylist + regras de forma: chaves
desconhecidas com valores de forma segura sobrevivem; com forma sensível,
são removidas. Nenhum teste existente foi alterado para acomodar a nova
política.

### 3. Delegação dos sanitizadores antigos

- `src/neural_link_game/memory/world_knowledge.py`:
  `_COLLECTIVE_PRIVATE_KEYS` (literal) e o corpo de
  `_sanitize_collective_payload` foram removidos;
  `_sanitize_collective_payload = sanitize_for_agent`. Todos os caminhos de
  leitura do chat (`read_messages`, `read_all_messages`, validação de
  publicação) e o depósito de experiências (que importa o sanitizador do
  chat) passam a usar a política única sem nenhuma outra alteração.
- `src/neural_link_game/memory/collective_memory.py`:
  `_AGENT_PRIVATE_KEYS` (literal) e o corpo de `_agent_safe_payload` foram
  removidos; `_agent_safe_payload = sanitize_for_agent`. `query_for_agent`
  passa a sanitizar com a política unificada.

### 4. Decisões de escopo (documentadas)

- **`pending_rewards()` NÃO sanitizado neste módulo.** É caminho de
  contabilidade de recompensa do avaliador/coordenador
  (`evolution/coordinator.py:216`, `examples/run_a_to_b_population.py:171`),
  não de entrega ao cérebro — e o teste existente
  `tests/test_integration_consolidation.py:157` afirma
  `payload["consequence"]["cell"] == {"x": 7, "y": 200}` via esse caminho,
  ou seja, a exposição é comportamento consagrado por teste. Sanitizá-lo
  aqui mudaria a semântica da recompensa sem a decisão do módulo B.
  **Dependência do módulo B** (F6).
- **`export_json()`/`import_json()` NÃO sanitizados.** São o acervo de
  auditoria de fidelidade total, com namespace de experimento verificado e
  restrito ao mesmo experimento; a entrega a agentes é fechada em
  `query_for_agent`. Sanitizar a exportação quebraria a validação de
  importação (registros validados exigem `state`/`action`/`consequence`) e
  o fingerprint `knowledge_version`. O armazenamento mantém a evidência
  completa; a entrega sanitiza — o mesmo princípio do desenho anterior.
- **`search()` NÃO sanitizado.** É caminho de auditoria/administração, usado
  só por testes; não entrega nada a agentes.
- **Fonte do vazamento F7 (`next_observation` na `phase-solution`) NÃO
  alterada.** A remoção na origem (em `episode.py`) e o `next_observation`
  da vitória pertencem aos módulos B/C. Neste módulo, `next_observation`
  deixa de atravessar `query_for_agent` (denylist + regra de observação).
- **Replay não alterado.** O replay lê `query_for_agent` (já sanitizado
  antes) e os testes de replay passam sem alteração; a contradição
  replay-coletivo-inerte (F11/Frente 2) continua sendo decisão arquitetural
  dos módulos futuros.
- **Aresta F20 preservada:** publicar só aliases continua levantando
  `ValueError("A mensagem ficou vazia…")` (agora também para vetores
  desconhecidos, ex.: `{"hint": [3.0, 0.0]}`), com teste de regressão.
- Nenhuma regra específica para uma única missão; nenhuma recompensa de
  proximidade, vetor de direção ou rota introduzida; nenhum banco histórico
  ou experimento alterado; nenhum arquivo deletado; nenhum commit/push feito
  nesta worktree.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/memory/access_policy.py` | **criado** — ponto único de decisão (denylist unificada, allowlist público, classificação por `AccessClass`, sanitização de texto) |
| `src/neural_link_game/memory/world_knowledge.py` | removidas a lista `_COLLECTIVE_PRIVATE_KEYS` e a implementação de `_sanitize_collective_payload`; agora delega a `sanitize_for_agent` |
| `src/neural_link_game/memory/collective_memory.py` | removidas a lista `_AGENT_PRIVATE_KEYS` e a implementação de `_agent_safe_payload`; agora delega a `sanitize_for_agent` |
| `tests/test_musa_collective_sanitization.py` | **criado** — 25 testes de regressão (ver abaixo) |
| `audit-notes/musa-comparative-findings-2026-12-08/module-01-collective-sanitization.md` | **criado** — este documento |

Nenhum teste existente foi alterado.

## Testes novos

`tests/test_musa_collective_sanitization.py` — 25 testes:

1. Aliases conhecidos não atravessam `query_for_agent` (sonda P2).
2. Campos desconhecidos com coordenadas/vetores não atravessam.
3. Estruturas aninhadas e listas numéricas não atravessam.
4. `next_observation`/`state`/`action` não atravessam via caminho coletivo
   (forma da `phase-solution`; `phase_state`/`tick` sobrevivem).
5. Conhecimento público válido sobrevive (`lesson`/`result`/`count`/`moved`/
   contagens numéricas) + presença das chaves no allowlist.
6. Concordância dos dois sanitizadores nos mesmos payloads (5 payloads
   parametrizados, comparação direta das funções e ponta-a-ponta
   chat × coletivo).
7. Registros antigos sem classificação sanitizados da mesma forma (linha
   legada inserida direto no SQLite do chat e da memória coletiva).
8. Classificação por `AccessClass` (`classify_field`/`classify_payload`),
   marcador `access_class` restrito descartando a subárvore inteira.
9. Texto livre com coordenadas redigido; limite documentado (coordenadas sem
   delimitadores nem rótulo passam — teste fixa o limite).
10. Publicação só-de-aliases continua fail-closed (`ValueError`).
11. Fronteira: lista de um único número não é vetor e sobrevive.

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree, bancos temporários.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_collective_sanitization.py \
    tests/test_collective_memory_boundaries.py tests/test_collective_chat.py \
    tests/test_world_knowledge_round.py tests/test_integration_consolidation.py \
    tests/test_episode_collective_queries.py \
    tests/test_collective_discovery_two_source_validation.py \
    tests/test_collective_memory_import_validation.py
# 119 passed nesse run (95 baseline + 24 novos; o 25º teste, de fronteira,
# foi acrescentado depois, junto com a correção da regra de vetor — ver §"Limitações")

PYTHONPATH=src python -m pytest -q tests/
# 2367 passed, 33 subtests passed in 65.83s
```

Suíte completa verde: 2.367 passed (baseline da branch: 2.342; +25 testes
novos deste módulo), 33 subtests passed, 0 falhas. Durante o trabalho, a
primeira versão da regra de vetor numérico (qualquer lista só de números)
quebrou 1 teste existente (`test_chat_round_cache.py::
test_readers_get_independent_payload_copies`, payload legítimo
`{"items": [1]}`); a regra foi corrigida para vetores de 2+ números (ver
§"Solução", item 5) em vez de alterar o teste.

Também executados: `python -m compileall -q` nos arquivos tocados e
`git diff --check` — aprovados.

## Limitações restantes

1. **F6 — `pending_rewards()` continua devolvendo payload bruto**
   (`state`/`action`/`cell`/`goal_distance`/`next_observation`). Dependência
   do módulo B; o teste `test_integration_consolidation.py:157` consagra a
   exposição e precisará ser atualizado lá como correção pretendida, não
   como mascaramento.
2. **F7 (origem) — `episode.py:821-828` continua guardando
   `next_observation` na `consequence` da `phase-solution`.** A entrega ao
   agente está fechada neste módulo; a remoção na origem é dos módulos B/C.
3. **Texto livre:** coordenadas por extenso, sem delimitadores nem rótulo,
   repartidas entre campos ou codificadas em floats de vetores (fora das
   regras de forma) não são redigidas. Um único escalar sob chave
   desconhecida também não é tratado como segredo.
4. **F8 — célula-objetivo herdada** (acervo espacial/mapa individual) não
   foi tocada; fora do escopo deste módulo.
5. **`AccessClass` como controle de acesso:** a classificação agora é
   aplicada no ponto de entrega da memória coletiva, mas o `EventBus`
   continua sem filtrar por classe e o modo estrito continua opt-in por
   `experiment_id` (F11, itens 1–2) — fora do escopo deste módulo.
6. **Payload cooperativo opaco (F13)** e `ChatMemory` legado (F17) não foram
   tocados; sem uso em `src/` no segundo caso.
