# Módulo 26 — Vitória e herança por eliminação

- **Branch:** `fix/musa-comparative-findings-2026-12-08`
- **Commit:** `56796c2e2386fd4c338b085343767e3b491fdf62`
- **Data:** 2026-12-08
- **Escopo:** E2, E3 do relatório `consolidacao-04-adversarial-def.md`
- **Suíte após o módulo:** 2.708 passed (2.695 + 13 novos), 66 subtests, 0 falhas

## Problema original

- **E2 — o sinal de vitória é herdável.** Uma `phase-solution` validada
  devolvia, via `query_for_agent`, a consequência
  `{"phase_state": "won", "tick": 7}` — o rótulo da vitória E o tick em que
  aconteceu — duplicada em `payload` e em `payload.metadata` (o sanitizador
  mantinha o `metadata` aninhado e `tick` é um escalar PUBLIC por desenho).
  E `pending_rewards()` devolvia o claim +2 com o mesmo `discovery_id` da
  solução de fase (`phase-solution:single-individual-a-to-b-400:1`) — a
  ligação que permite correlacionar a vitória à descoberta. Sozinho, o bit
  "houve vitória" não localiza B; combinado com E1/E3, é o bit da
  triangulação.
- **E3 — triangulação por eliminação em mapa pequeno.** Num mapa 3×3 com B
  em (2, 2), `get_known_cells(map_id="tiny-3x3")` — sem parâmetro de
  leitor/autorização — devolvia as 8 células visitadas; `{(0..2, 0..2)} −
  conhecidas == [(2, 2)]` ⇒ B = (2, 2). E o mapa individual do herdeiro
  (semeado com as células conhecidas da linhagem) entrava na observação
  neural como 20 floats — as 9 configurações de "uma célula falta" num
  3×3 produziam 9 vetores distintos, ou seja, o cérebro distinguia a
  célula restante sem nunca ter visto B.

## Causa raiz

- **E2:** o sanitizador coletivo (`sanitize_for_agent`, módulo 01) removia
  conteúdo espacial (state/action/célula/goal_distance/next_observation)
  mas tratava `tick` como escalar público inocente — e a consequência de
  uma descoberta carrega o instante do episódio do relator. O claim de
  recompensa, por sua vez, devolvia o `discovery_id` legível junto com a
  contabilidade — a identidade que o herdeiro também vê em
  `query_for_agent` — embora nenhum consumidor de produção o usasse.
- **E3:** `get_known_cells` enumerava o conjunto conhecido partilhado sem
  identidade nem autorização (a enumeração do conjunto É a informação que
  permite a eliminação), e as features do mapa individual expunham a forma
  exata do conjunto conhecido (extensões contíguas e densidades setoriais
  com resolução de 1/16 e frações exatas).

## Reprodução (antes de corrigir)

Sonda `/tmp/m26_probe.py`. Todas as verificações de ataque REPRODUZIDO:

- E2: `query_for_agent` devolve `consequence.tick == 7` (topo e
  `metadata`); `pending_rewards()` devolve o claim +2 com
  `discovery_id == "phase-solution:single-individual-a-to-b-400:1"` e o
  mesmo `record_id` da descoberta; o payload do claim também carrega o
  tick da vitória na consequência.
- E3: `get_known_cells` sem leitor devolve as 8 células; a eliminação dá
  B = (2, 2); as 20 features brutas distinguem as 9 configurações
  (9 vetores distintos).

Depois da correção, todas FECHADO. A sonda também mediu o efeito da
quantização antes de a implementar: com 4 níveis, as 9 configurações de
um 3×3 produzem 1 vetor.

## Solução

### E2a — o tick sai da consequência (regra genérica)

Em `sanitize_for_agent` (`memory/access_policy.py`): um dicionário sob a
chave `"consequence"` é sanitizado sem a entrada `"tick"`. A regra é
genérica — vale para qualquer consequência, não só para a de
fase-solution — porque a consequência de uma descoberta diz O QUE
aconteceu, não QUANDO no episódio do relator; o tick é granularidade
temporal do avaliador, que alimenta correlação temporal sem ensinar
estratégia. A recursão alcança também a consequência aninhada em
`"metadata"`. O rótulo do resultado (`phase_state: "won"`) sobrevive —
é o booleano genérico de "fase resolvida" que a auditoria manda manter.

### E2b — o claim não carrega o discovery_id

Em `pending_rewards()` (`memory/collective_memory.py`): o `discovery_id`
saiu do SELECT (o JOIN continua, para o `payload_json`). Nenhum
consumidor de produção o usava (`Coordinator.apply_pending_discovery_rewards`
e `_apply_pending_discovery_rewards` usam só
record_id/individual_id/episode_id/tick/amount). O claim continua a ser
um escalar +2 com a contabilidade que o coordenador precisa para deduzir
e marcar como aplicado. O escritor do log de recompensas
(`examples/run_a_to_b_population.py::_apply_pending_discovery_rewards`)
também deixou de persistir `discovery_id` na linha JSONL — o log não
pode preservar a ligação que o claim já não carrega.

### E3a — get_known_cells com leitor e autorização

Em `get_known_cells` (`memory/world_knowledge.py`): `reader_id` passou a
ser obrigatório e sem default (quem esquece recebe TypeError, não uma
visão degradada; vazio levanta ValueError). Sem capacidade de avaliador,
a leitura devolve só as células que o próprio leitor observou
(`individual_id = reader_id`); o conjunto integral é só do avaliador,
com a capacidade do módulo 23 (`is_evaluator_authorization`). A string
`"operator"` sem capacidade NÃO abre o conjunto integral (lição do
módulo 23: papel não se autodeclara por string). O detalhe por célula
continua a vir de `get_cell_knowledge` (atributos de ambiente; células
secretas já são excluídas da visão espacial pelo módulo 04).

### E3b — features do mapa quantizadas em 4 níveis

Em `IndividualSpatialMap.features` (`engine/individual_map.py`): as 16
features de forma (8 extensões + 8 densidades) chegam ao cérebro
quantizadas em 4 níveis (0, 1/3, 2/3, 1) via `_quantize_feature`
(`FEATURE_QUANTIZATION_LEVELS = 4`). A orientação grossa sobrevive
("há território conhecido nessa direção") mas não a forma exata. Posição
própria, visitas à célula atual e fração conhecido/total não são forma
do conjunto e ficam precisas — a fração, sozinha, não localiza B (diz
quantas faltam, não qual falta). Os métodos privados `_direction_extents`
/ `_sector_densities` continuam a computar os valores brutos (o mapa
guarda os dados; só a entrega ao cérebro é quantizada).

## Arquivos alterados

Produção (5):

- `src/neural_link_game/memory/access_policy.py` — tick removido da
  consequência em `sanitize_for_agent`.
- `src/neural_link_game/memory/collective_memory.py` — `pending_rewards()`
  sem `discovery_id`.
- `src/neural_link_game/examples/run_a_to_b_population.py` — log de
  recompensa sem `discovery_id`.
- `src/neural_link_game/memory/world_knowledge.py` — `get_known_cells`
  com `reader_id` + capacidade.
- `src/neural_link_game/engine/individual_map.py` — quantização das 16
  features de forma em `features()`.

Testes (7 ficheiros, 13 novos + 6 migrações intencionais):

- `tests/test_musa_victory_elimination.py` (novo, 13 testes).
- `tests/test_musa_pending_rewards.py` — migração intencional: o claim
  não tem `discovery_id`; o log não tem `discovery_id` (docstring
  atualizada).
- `tests/test_example_run_a_to_b_helpers.py` — migração intencional: a
  linha de log esperada não tem `discovery_id`.
- `tests/test_musa_collective_sanitization.py` — migração intencional: a
  consequência esperada é `{"phase_state": "won"}` (sem tick).
- `tests/test_individual_map.py` — migração intencional: a extensão leste
  3/8 lê-se 1/3 quantizada.
- `tests/test_world_knowledge_memory.py` — migração intencional: a lista
  integral usa a capacidade do avaliador.
- `tests/test_world_knowledge_round.py` — migração intencional: leituras
  com `reader_id="a"` (o observador das duas células).
- `tests/test_musa_data_boundary_audit.py` — correção de flake
  pré-existente (não é mudança de produção do módulo 26, encontrada pela
  suíte completa): `_assert_no_secret` cobria o registro/mensagem inteiro,
  incluindo `last_seen_at`/`created_at` — relógios de parede cujos dígitos
  contêm "137"/"211"/"307" aleatoriamente (reproduzido: `created_at`
  1796769316.307589 reprovou o teste sem nenhum segredo no conteúdo; o
  teste falhava 2 em 8 execuções isoladas). A asserção passou a cobrir só
  o payload entregue — o conteúdo que não pode conter o segredo. A
  asserção sobre o snapshot (`:837`) não foi tocada: seus `to_dict()`s só
  têm ints/strings, sem relógio de parede.

## Testes novos (13, todos a passar)

- **E2 query:** consequência sem tick (topo e `metadata`), `phase_state`
  "won" mantido, nenhum `tick` em nenhuma chave do payload.
- **E2 genérico:** consequência de descoberta não-fase
  (`{"event": "door.opened", "tick": 3}`) também perde o tick.
- **E2 claim:** sem `discovery_id`; amount 2, record_id, individual_id,
  episode_id e tick de contabilidade mantidos; payload sem tick.
- **E2 aplicação:** `_apply_pending_discovery_rewards` aplica o +2
  (score 40 → 42), a linha de log não tem `discovery_id`, e não há mais
  claims pendentes.
- **E3 leitor:** sem `reader_id` → TypeError; vazio → ValueError; leitor
  vê só as suas células; terceiro vê `()`; avaliador vê as 8.
- **E3 string "operator":** sem capacidade, vê `()` (não se
  autodeclara).
- **E3 features 3×3/5×5:** as 9 (25) configurações produzem 1 vetor —
  a célula restante não é distinguível.
- **E3 quantização é o que fecha:** a forma bruta (métodos privados)
  ainda distingue as 9 configurações.
- **E3 residual 7×7:** 5 vetores distintos em 49 configurações, cada
  vetor partilhado por ≥ 2 células (ver "Limitações restantes").
- **E3 orientação sobrevive:** corredor de 8 células a leste lê-se 2/3
  a leste e 0 a oeste; 20 valores em [0, 1].
- **E3 fração:** `features[19] == 8/9` num 3×3 (precisa, não localiza).

## Testes executados

- Novos: 13 passed.
- Ficheiros afetados (coletivos, sanitização, mapa individual,
  world knowledge, helpers de exemplo, consolidação, phase-solution):
  todos a passar.
- Suíte completa: 2.708 passed, 66 subtests, 0 falhas.

## Limitações restantes

- **record_id continua partilhado.** O claim e a descoberta partilham o
  `record_id` (digest opaco de discovery_id + fase + revisão + contexto).
  Ele é necessário para a contabilidade (deduplicação e
  `mark_reward_applied`) e o herdeiro já o vê em `query_for_agent` e nos
  seus próprios eventos de score. A identidade LEGÍVEL (`discovery_id`) e
  a granularidade temporal (`tick` na consequência) sumiram — o join por
  `record_id` já não acrescenta informação localizadora, porque a
  descoberta agora só carrega o booleano genérico "fase resolvida". Se um
  dia o `record_id` deixar de ser necessário para deduzir, pode sair do
  claim também; hoje, removê-lo quebraria a aplicação da recompensa.
- **O bit "houve vitória" continua herdável, por desenho.** A auditoria
  manda manter só o booleano genérico de "fase resolvida", e é o que
  ficou: `phase_state: "won"` sem tick. Um herdeiro que saiba que a fase
  foi resolvida e conheça quase todo o mapa continua a poder inferir por
  eliminação — é por isso que E3 precisou da quantização e da autorização
  em `get_known_cells`, e não só de E2.
- **Residual medido em mapas ≥ 7×7.** Num 7×7 quase completo, as
  densidades quantizadas ainda distinguem o setor da célula que falta
  (5 grupos em 49 configurações) — o herdeiro sabe o setor, não a célula
  exata. Em 3×3 e 5×5 o fechamento é total (1 vetor). No mapa de
  produção (400×400) a eliminação por enumeração total continua inviável.
  Fechar o setor em mapas médios exigiria quantizar mais (p.ex. 2 níveis)
  ou esconder as densidades — o que degradaria a orientação legítima; não
  foi feito aqui.
- **A fração conhecido/total fica precisa.** Num mapa minúsculo ela diz
  "falta uma célula" — sem direção, não diz qual. Combinada com a
  quantização (que remove a direção exata em 3×3/5×5), não localiza B.
- **O mapa individual continua a guardar o conjunto exato.** A
  quantização é na entrega ao cérebro (`features()`); `knows()`,
  `visited_cell_set()` e os métodos privados continuam exatos — é o mapa
  do próprio indivíduo (fronteira do processo, como C3), não uma
  superfície de leitura alheia. A enumeração por terceiros foi fechada em
  `get_known_cells`; o objeto em memória não é uma API observável.
- **Perda de orientação fina (intencional).** Extensões abaixo de 4
  células contíguas lêem-se 0 e densidades abaixo de 1/4 lêem-se 0 — o
  cérebro perde o sinal fino de "1–3 células conhecidas nessa direção".
  É o preço da mitigação; a orientação grossa (corredores, setores
  densos) sobrevive e foi testada.
