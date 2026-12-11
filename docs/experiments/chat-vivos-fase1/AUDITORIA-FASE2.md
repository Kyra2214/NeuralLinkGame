# Auditoria independente — Fase 2: sensor tipado, marcos compartilhados

Data: 2026-12-11 (madrugada). Auditor: agente independente (somente
leitura; nenhum código de produção nem teste alterado, nenhum push/merge/PR,
`individual_memory` NÃO ligada, Fases 3/4/5 NÃO implementadas).
Branch auditada: `fix/chat-vivos-2026-12-10`, HEAD `582927ce` (confirmado
por `git log`/`git rev-parse` no início da auditoria; worktree
`~/workspace/nlg-chat-vivos-worktree`, limpo — `git status` vazio).
Base de comparação: `6213d331` (Fase 1 validada: 2.997 passed, 1 skipped).
Nota: durante a auditoria foi commitado `abaf8bf9` (só docs —
`RELATORIO-FASE2.md`, 144 linhas); `git diff 582927ce..HEAD -- src tests`
é vazio, ou seja, o código auditado não mudou.
Relatório da implementação:
`docs/experiments/chat-vivos-fase1/RELATORIO-FASE2.md`.
Plano: `~/workspace/experimento-12x12-flags-ligadas-2026-12-10/PLANO-CORRECOES.md`.

Método: revisão do diff por commit, leitura do código real nos caminhos de
produção (não só dos testes), verificação aritmética independente dos
valores do sensor, sonda própria em `/tmp/fase2-sensibilidade.py`
(varredura de sensibilidade seeds 0–7, sem tocar no repo), reprodução
dos testes da Fase 2 e dos subconjuntos vizinhos, e suíte completa (§6).

Atenção ao escopo do diff: o intervalo `6213d331..HEAD` contém, além da
Fase 2, o trabalho do mapa navegável/rota própria (commits `b28c373a` …
`be3a288f`, já auditado separadamente na memória do projeto). A Fase 2
em si é exatamente o intervalo `fb9c02a3^..582927ce`: **6 arquivos,
1.130 inserções, 66 remoções** — `domain/scoring_table.py` (+4),
`engine/episode.py` (+256/−12), `memory/collective_memory.py` (+236/−54),
`tests/test_fase2_brain_perceives_shared_landmarks.py` (+291, novo),
`tests/test_shared_locations.py` (+408, novo),
`tests/test_fase_b_pontuacao_selecao.py` (+1).

## Veredicto geral

**PARCIAL — a fiação existe, está correta e foi provada até o cérebro,
mas está DORMENTE na configuração do experimento, e há 3 gaps reais de
desenho (nenhum deles um bug de implementação).** A Fase 2 NÃO pode ser
declarada concluída sem a decisão da §7 (ligar `route_planning` no
runner da Fase 5), porque sem ela nada do que foi construído aqui chega
ao cérebro no experimento — o que a Fase 2 promete medir (o cérebro
usar marcos compartilhados tipados) não aconteceria no re-run como ele
está scriptado hoje.

| item | veredicto |
|---|---|
| 1. Leitores coletivos fiéis ao re-run; produtores só após validação de 2 fontes | CONFIRMADO |
| 2. Fiação ao sensor tipado (KEY/ENEMY/TRAP/TELEPORT/GOAL; porta fora) | CONFIRMADO |
| 3. B protegido (nenhuma pista antes de descoberta legítima validada) | CONFIRMADO (com a ressalva estrutural da §7.2) |
| 4. Os 4 testes novos provam coletivo → leitura → sensor → cérebro | CONFIRMADO (com 2 atenuações, §4) |
| 5. Achados da revisão prévia (a)–(f) | (a)–(e) CONFIRMADOS; (f) CONFIRMADO como herança não medida |
| 6. Herança, pontuação, seleção e relógio | CONFIRMADO — nada tocado nem quebrado pela Fase 2 |
| 7. Suíte completa | CONFIRMADO — 3.037 passed, 1 skipped, 0 falhas (ver §6) |

## 1. Leitores coletivos e produtores

### 1.1 Leitores — CONFIRMADO

`validated_discovery_location()` e `validated_teleporter_links()`
(`memory/collective_memory.py`, commit `fb9c02a3`) leem só a coluna
dedicada `spatial_cell_json`, nunca o payload, e só retornam quando o
registro está com `status = 'validated'` — ou seja, após **duas fontes
individuais distintas** (`COUNT(DISTINCT individual_id) … >= 2` em
`classify_and_record`, sem atalho). Verificado no código:

- A identidade dos registros de localização é **global por fase**
  (`_record_identity`: `item-collected:`, `enemy-found:`,
  `trap-found:`, `teleporter-link:` juntam-se a `spatial-cell:` e
  `final-point-found:` no contexto `"spatial-global"`): dois
  descobridores em contextos de decisão diferentes validam o MESMO
  registro. O teste `test_location_records_are_global_across_decision_contexts`
  prova isso. Consequência correta e documentada: o mesmo item só paga
  pontos uma vez, ao primeiro descobridor.
- `validated_final_point()` agora **delega** ao leitor geral (o cache
  em memória foi removido — correto, porque a célula do inimigo muda;
  o leitor re-verifica o status e relê a célula a cada chamada, sem
  cache). Nenhum outro chamador do cache existia.
- `spatial_cell` e `spatial_link` não podem ser combinados
  (`ValueError`); ambos são validados como inteiros não negativos
  (`_is_cell_int`, já existia na Fase 1, não duplicado).
- A célula **não vaza** por `search()` / `export_json()` /
  `query_for_agent()`: `spatial_cell_json` é removida (`pop`) nesses
  caminhos (linhas 1744 e 1845) e os leitores exigem a capability do
  avaliador (`ValueError` sem `authorization`) — provado pelo teste
  `test_shared_locations_never_leak_in_agent_views`.
- `validated_spatial_offers()` (chat, Fase 1) continua restrito a
  `discovery_id LIKE 'spatial-cell:%'` — B nunca é oferta por ali.

Precisão sobre a pergunta "produtores só após validação de 2 fontes":
os produtores **relatam** na primeira observação (é assim que as duas
fontes se acumulam — não há como validar sem relatar), mas **nada é
semeado, lido ou entregue antes da validação**: `_seed_validated_shared_locations()`
só recebe o que os leitores devolvem como validado, e a semeadura
imediata após o próprio relato (`_seed_validated_shared_locations()`
logo após cada `report_discovery`) só entrega a célula quando o relato
foi a segunda fonte — antes disso o leitor devolve `None`. Provado
pelo teste `test_key_location_not_shared_before_validation` (uma fonte:
recém-nascido não sabe onde está a chave).

### 1.2 Produtores — CONFIRMADO

Commit `b66161e4`, `engine/episode.py`. Todos reportam **só a célula**,
sem rota, direção, vetor ou comando, e todos passam a célula fora do
`metadata` (nunca no payload/evento — ver `report_discovery`, que
repassa `spatial_cell`/`spatial_link` só como parâmetro dedicado ao
classificador):

| produtor | gatilho | célula |
|---|---|---|
| `enemy-found` | inimigo a ≤ `ENEMY_FOUND_DISTANCE`, 1× por vida e por inimigo (`_enemies_seen`) | posição do **inimigo** (não do agente) |
| `item-collected` (chave) | evento `item.collected` do próprio agente | célula da **entidade-chave** (`_semantic_cell_of_entity`); `None` para item que não é chave |
| `trap-found` (novo) | evento `trap.triggered` do próprio agente, 1× por vida e por armadilha (`_traps_seen`) | célula da entidade-armadilha |
| `teleporter-link` | evento `entity.teleported` do próprio agente | par `(origem, destino)` via `spatial_link`; `None` se algum pad for desconhecido |
| `door-opened` | evento `door.opened` | **sem** `spatial_cell` — correto, ver §2 |

`link_id` do teleporte é `"-".join(sorted((source, destination)))` —
`block-0009-block-0010` no mapa 12×12, igual ao usado nos testes.

### 1.3 Correção a um item do RELATORIO-FASE2.md

O item 6 de "Aberto" do relatório da implementação ("`enemy-found`
sem semeadura imediata, só no re-check periódico") está **errado como
escrito**: a semeadura imediata existe para o inimigo como para os
demais — após o `report_discovery` de `enemy-found` há o mesmo
`self._seed_validated_shared_locations()` (episode.py, bloco do
inimigo). O que existe de verdade é uma assimetria diferente, de
latência: cada indivíduo relata cada inimigo **no máximo 1× por vida**
(`_enemies_seen`), então, dentro de uma vida, o movimento posterior
do inimigo **não é re-relatado por quem já o viu** — a "última
localização conhecida" só avança quando outro indivíduo (que ainda
não viu aquele inimigo nesta vida) o relata, ou numa vida seguinte.
O re-check de 25 ticks (`FINAL_POINT_RECHECK_TICKS`) re-semeia o que
já está validado, mas não cria relato novo. É latência, não vazamento,
e vale registrar com o enunciado correto.

## 2. Fiação ao sensor tipado — CONFIRMADO

`_seed_validated_shared_locations()` (episode.py) semeia a célula
(100 minicélulas, origem `"memory"`) **e** registra o marco tipado via
`register_validated_landmark()`:

- chave → `KEY`, inimigo → `ENEMY`, armadilha → `TRAP`, pads →
  `TELEPORT`, B → `GOAL` (este último já vinha de
  `_seed_validated_final_point`, refatorado para usar
  `_seed_semantic_cell`).
- **Porta fora, com justificativa verificada**: `door-opened` não
  carrega célula validada (nenhum `spatial_cell` no relato, §1.2) e
  `_shared_location_discovery_ids()` não inclui a porta — só chave,
  inimigo e armadilha por entidade da fase; B e teleporte têm leitores
  próprios. O marco de porta continua só por experiência própria
  (quem está ao lado dela / quem a abriu). A justificativa é sólida
  neste mapa: a porta (10, 0) no quadro do motor é a única entrada do
  quartinho de B e é ortogonalmente vizinha de B (11, 0); semeá-la
  revelaria B por adjacência.
- A semeadura acontece no nascimento (`_ensure_individual_map_seeded`)
  e é re-verificada no máximo 1× a cada 25 ticks durante a vida
  (`_individual_map_features`), o que mantém o inimigo atualizado.
- `report_discovery()` aceita e repassa `spatial_link` nas mesmas
  condições que `spatial_cell`.

Verificação aritmética independente dos valores do sensor (agente no
spawn, célula (0, 11) no quadro do motor; `max_dist` = √(12²+12²) ≈
16,97; atenuação = 1 − dist/max_dist):

- chave (6, 5): dist √72 ≈ 8,49 → 0,6 × 0,5 = **+0,30** no setor SE
  (índice 7) ✓ (teste afirma `≈0,3`)
- inimigo (6, 7): dist √52 ≈ 7,21 → −1,0 × 0,575 = **−0,575** ✓
- armadilha (8, 7): dist √80 ≈ 8,94 → −0,6 × 0,473 = **−0,284** ✓
  (valor citado no RELATORIO-FASE2.md, mas não fixado no teste — ver §4)
- pads (10, 7) e (1, 3): +0,15 × 0,365 = **+0,055** e +0,15 × 0,525 =
  **+0,079** ✓ (idem, citados no relatório, não fixados no teste)

Os hardcodes dos testes conferem com o mapa: chave (6, 5), inimigo
`block-0011` em (6, 7), armadilha `block-0014` em (8, 7), pads (10, 7)
e (1, 3), link `block-0009-block-0010` — todos conferidos contra
`key_door_teleport_12x12.py` (ASCII + conversão de quadro). São
hardcodes frágeis a mudança de mapa (a armadilha usa `_semantic_cell`,
a chave/inimigo/teleporte não), mas corretos hoje.

## 3. B protegido — CONFIRMADO (com ressalva estrutural)

Quatro camadas verificadas no código, nenhuma furada pela Fase 2:

1. **Nada antes da validação**: o marco GOAL só é registrado por
   `_seed_validated_final_point()` após `validated_final_point()`
   devolver a célula — o que exige registro validado por duas fontes.
   O teste negativo do mapa-branch (sem B validado: sem marco, sem
   rota) continua passando.
2. **Porta fora** (§2): semeá-la revelaria B por adjacência.
3. **Visitas secretas nunca registradas**: `_record_spatial_visit`
   retorna sem registrar quando a célula está em `_secret_cells()`
   (células dos alvos dos objetivos — B, chave, porta); a herança
   filtra as secretas de novo (`build_inherited_map_records`).
4. **Chat não oferece B**: `validated_spatial_offers()` só devolve
   `spatial-cell:%` (ver §1.1).

Ressalva estrutural (a mesma da revisão prévia, §5.d): a proteção é
**por tipo, não por geometria** — não existe guarda de adjacência a B
em `_seed_validated_shared_locations()` nem em
`register_validated_landmark()`. Neste mapa nenhum marco compartilhável
é vizinho de B (chave (6, 5), inimigo (6, 7), armadilhas (8, 7)/(4, 3),
pads (10, 7)/(1, 3); B em (11, 0), vizinhos (10, 0)=porta e
(11, 1)=parede), então a ausência do guarda não tem efeito observável
aqui. Noutra fase, um marco compartilhável adjacente a B estreitaria B
à vizinhança. Guarda de adjacência continua opcional, não exigido para
declarar a Fase 2.

## 4. Os 4 testes novos — CONFIRMADO (com 2 atenuações)

`tests/test_fase2_brain_perceives_shared_landmarks.py` (commit
`582927ce`). Reproduzido: **4/4 passed**; junto com
`test_shared_locations.py` (10 portados): **14 passed em 118s**; com
`test_route_planning.py`: **40 passed em 83s**. Nenhum truque
encontrado; asserções conferem com a aritmética da §2. O isolamento
causal é válido e foi verificado:

- **Mesmo cérebro, mesmas células conhecidas**: o controle usa a mesma
  seed e semeia a mesma célula **sem** o marco
  (`_seed_semantic_cell`, 100 minicélulas, sem identidade). A
  observação difere **só** no bloco de rota (índices 54–65), e o teste
  afirma isso explicitamente (`diff` não vazio e todo dentro de
  54–65). Minha sonda reproduziu o isolamento para chave, inimigo e
  armadilha+teleporte (diffs `[61, 62, 63, 65]`, `[61]` e
  `[54, 60, 61]`, respectivamente — todos dentro do bloco).
- **`decide()` real é exercitado**: `episode.decide(observation)` com
  o cérebro da factory, não `brain.forward` direto. (O teste portado
  já provava `decide() == brain.forward`, mas sem o bloco de rota.)
- **A varredura de seeds não é cherry-pick**: o teste da chave varre
  seeds 0–7 até o primeiro cérebro sensível. Minha sonda mediu a
  sensibilidade em **todas** as seeds 0–7: chave **8/8**, inimigo
  **8/8**, armadilha+teleporte **8/8** mudam `decide()`. A varredura
  é conservadora; o resultado não depende de escolher a seed certa.

Atenuações (honestidade, não falha):

1. **"Decide muda" prova percepção, não utilização.** Com cérebros
   aleatórios não treinados, qualquer perturbação de entrada tende a
   mudar a ação — o que torna a prova válida é o **isolamento** (a
   única diferença é o sensor tipado), não o fato bruto de mudar. O
   teste prova que o tipo do marco **chega** ao `decide()`; não prova
   que o cérebro **usa** o marco de forma adaptativa (ex.: ir até a
   chave, fugir do inimigo). Isso só o experimento da Fase 5 pode
   mostrar — e ele depende da §7.1.
2. **O 4º teste (armadilha+teleporte) não exercita `decide()` nem
   fixa os valores.** Ele afirma `landmark_kind`, `route is None` e
   apenas `any(v < 0)` / `any(0 < v < 0.2)` — não fixa −0,284 nem
   +0,055/+0,079 (que o relatório cita), nem qual setor carrega qual
   valor, e não compara `decide()` com o controle. Minha sonda
   preencheu a lacuna: com os três marcos semeados, `decide()` muda
   em 8/8 seeds e o diff fica só no bloco de rota — o código faz o
   que o teste sugere, mas o teste em si não o prova. Recomendo
   endurecer o teste (fixar os valores e o `decide()`), sem que isso
   bloqueie a Fase 2.

## 5. Achados da revisão prévia — verificação independente

- **(a) Tipo do marco só chega com `route_planning_enabled` (opt-in,
  default `False`) — CONFIRMADO, e é o ponto central.** `landmark_features()`
  é lido **só** por `_route_features()` (único chamador no código),
  que só entra na observação com `route_planning_enabled`
  (`_compute_observation`, episode.py:826; `route_planning_enabled =
  False` no `__init__`, episode.py:611; `route_planning=False` default
  na `PopulationFactory`). O sensor de mapa de 20 entradas não contém
  nenhuma informação de marco. **Implicação para o re-run da Fase 5:
  o runner atual (`scripts/run_key_door_teleport_12x12.py`, worktree
  `nlg-12x12-flags-ligadas-worktree`) liga só `individual_learning=True`
  e `spatial_chat_decision=True` — `route_planning` não aparece em
  nenhum arquivo do experimento. Nessa configuração a fiação da Fase 2
  existe mas está DORMENTE: as células compartilhadas chegam ao cérebro
  só como forma do território conhecido (sensor de 20, pré-existente
  desde a Fase E), sem tipo, sem rota. O runner da Fase 5 precisa ligar
  `route_planning=True` explicitamente — o que muda a interface neural
  de 54 para 66 entradas, ou seja, não é só virar uma flag num run em
  andamento: cérebros/checkpoints sem o bloco não aceitam a interface
  nova sem expansão (`enable_route_planning()` existe para isso, com
  pesos zero nas 12 entradas novas). Decisão de Alexandre, fora do
  escopo desta auditoria — mas sem ela a Fase 2 não tem efeito
  mensurável no experimento. O default `False` deve continuar `False`
  (mudar o default alteraria a interface de todos os runs).**
- **(b) Inimigo/armadilha/teleporte nunca são alvo de rota; chegam só
  como peso direcional com perdas — CONFIRMADO.**
  `ROUTE_TARGET_PRIORITY = (GOAL, DOOR, KEY)`; `_route_candidates()`
  só inclui esses três. Perdas verificadas em `landmark_features()`:
  só o marco **mais próximo por setor** (8 setores) sobrevive; o valor
  é um escalar peso × atenuação — um GOAL distante (+1,0 × 0,3) é
  indistinguível de uma KEY próxima (+0,6 × 0,5); um marco sob o agente
  (distância ~0) é descartado. É o desenho documentado, não um bug.
- **(c) As 4 features da rota não codificam o tipo do alvo —
  CONFIRMADO, com nuance.** São `(existe, dx, dy, restante)` — nenhum
  campo de tipo. Nuance: o tipo **é** inferível da combinação 8+4 na
  maioria dos casos (a direção do waypoint aponta para o setor cujo
  valor tem a magnitude do tipo — ex.: rota existe + setor SE com
  +0,3 → alvo é a chave), porque os pesos são fixos e documentados.
  Isso é consequência do desenho do sensor, não vazamento.
- **(d) Proteção da porta por tipo, não por geometria — CONFIRMADO.**
  Ver §3. Sem guarda de adjacência a B em nenhum ponto da semeadura;
  seguro neste mapa, frágil noutra fase.
- **(e) Célula do inimigo pós-validação pode ser de fonte única —
  CONFIRMADO, e é por desenho.** Em `classify_and_record`, o `UPDATE`
  de um registro existente sobrescreve `spatial_cell_json` com a
  última célula **em todo relato** de `enemy-found`, sem exigir que a
  nova célula tenha duas fontes — a validação de 2 fontes vale para o
  `discovery_id` (a existência do inimigo), não para o valor da célula.
  Depois de validado, qualquer indivíduo que veja o inimigo noutra
  célula (1× por vida, `_enemies_seen`) move sozinho a célula
  compartilhada. O próprio teste portado prova o comportamento:
  `test_enemy_location_updates_to_latest_observation` — uma terceira
  fonte sozinha move a célula de (6, 7) para (5, 7) e o registro segue
  validado. Consequência adicional: marcos ENEMY antigos **persistem**
  (`add_landmark` é primeiro-vence e o mapa nunca esquece) — um inimigo
  que se moveu deixa fantasmas que continuam repelindo via
  `landmark_features`. Documentado no código; sem medida de impacto.
- **(f) `trap-found: 2` é nova fonte de pontos herdada do re-run,
  ainda não medida — CONFIRMADO.** `scoring_table.py` ganha só
  `"trap-found": 2` (comentário diz explicitamente: herdado do re-run,
  sem ele o classificador não aceita o produtor). O pagamento segue a
  regra geral: uma única claim por registro, ao **primeiro**
  descobridor (`ORDER BY recorded_at LIMIT 1`, `INSERT OR IGNORE`),
  os demais ganham só a informação. Nada mais em pontuação foi tocado
  (§6). O efeito no sinal de pontos/seleção continua não medido —
  diagnóstico pendente na Fase 3 do plano, como o relatório registra.

## 6. Herança, pontuação, seleção e relógio

**CONFIRMADO — nada tocado nem quebrado pela Fase 2.** O diff da Fase 2
(`fb9c02a3^..582927ce`) toca só os 6 arquivos da tabela do cabeçalho;
nenhum `population.py`, `breeding.py`, `inheritance.py`, relógio ou
seleção. Busca no diff por `individual_memory`, `pressure`, `clock`,
`inactiv*`: zero ocorrências. Em particular:

- **Herança**: `transfer_inheritance`/`build_inherited_map_records`
  não foram tocados; marcos **não** viajam na herança (só células
  conhecidas viajam, com as secretas filtradas de novo contra
  `_secret_cells()`); o recém-nascido recebe os marcos validados pela
  **re-semeadura coletiva no nascimento** (`_ensure_individual_map_seeded`),
  não pela linhagem — coerente com o desenho (chat para os vivos,
  coletivo para os nascidos depois). O `reset` do episódio carrega o
  mesmo objeto de mapa dentro de uma vida, marcos incluídos — sem
  efeito entre gerações.
- **Pontuação**: só `trap-found: 2` (§5.f). Nenhum outro valor, nenhum
  claim duplicado (uma claim por `record_id`).
- **Seleção e relógio**: intocados. `FINAL_POINT_RECHECK_TICKS = 25`
  inalterado; o relógio de pressão/inatividade não foi alterado em
  nenhum commit da Fase 2 (o `PLANO-CORRECOES.md` já o reservava para
  a Fase 3, sem implementação aqui).
- **First-wins**: `add_landmark` mantém "a primeira identidade vence"
  (testado em `test_landmarks_have_identity_and_first_wins`). Sem
  teste de **interação** entre marco de experiência própria e marco
  validado posterior de outro tipo na mesma célula — um pode bloquear o
  outro silenciosamente. Gap de teste, não de código em produção
  (colisão improvável neste mapa: tipos diferentes raramente ocupam a
  mesma célula semântica).
- **Robustez (nit, não falha)**: `_seed_validated_shared_locations`
  não tem o guarda de formato que `_seed_validated_final_point` tem, e
  `register_validated_landmark` levanta `ValueError` para célula fora
  da grade — o leitor valida só inteiros ≥ 0, não os limites da grade.
  Em produção as células vêm só de posições de entidades (dentro da
  grade), então o caminho é inalcançável por produtores reais; um
  registro estrangeiro/corrompido no coletivo levantaria dentro de
  `observe()`. Vale um guarda, não bloqueia a Fase 2.
- **Doc nit**: o docstring de `report_discovery` diz "generalizado na
  Fase 1" — a generalização de `spatial_cell` para chave/inimigo/
  armadilha/teleporte é da Fase 2.

## 7. Suíte completa

**CONFIRMADO — verde, com os números exatos esperados.**

Comando (a partir do worktree):

```bash
TMPDIR=~/tmp-nlg PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest tests/ -q -p no:cacheprovider
```

Log: `~/tmp-nlg/full-suite-fase2-audit.log`.

- **Tentativa 1 MORTA por restart da VM/runtime** (~44%, log até 03:30 UTC
  de 2026-12-11, sem linha de EXIT, nenhum `pytest` restante; log
  preservado em
  `~/tmp-nlg/full-suite-fase2-audit-tentativa1-morta-vm-restart.log`).
- **Tentativa 2, do zero, concluída**: **3.037 passed, 1 skipped,
  68 subtests passed, 0 falhas, em 3.530,21s (0:58:50), EXIT=0**
  (2026-12-11 ~04:33 UTC). Exatamente o baseline corrigido abaixo —
  nenhum teste a mais, nenhum a menos, nenhuma falha, nenhum erro.

Comando (a partir do worktree):

```bash
TMPDIR=~/tmp-nlg PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest tests/ -q -p no:cacheprovider
```

Log: `~/tmp-nlg/full-suite-fase2-audit.log`.

Baseline esperado — **correção ao número do enunciado da auditoria**:
o enunciado esperava 2.997 + 14 = 3.011 passed, 1 skipped, mas esse
cálculo ignora os 26 testes do mapa navegável/rota própria
(`tests/test_route_planning.py`, 26 testes coletados, entre a base
`6213d331` e o HEAD). Coleta total medida antes da rodada: **3.038
testes** = 2.997 (Fase 1) + 1 skipped + 14 (Fase 2) + 26 (mapa/rota).
O esperado correto é, portanto, **3.037 passed, 1 skipped, 0 falhas**.

Subconjuntos reproduzidos nesta auditoria (antes da suíte completa):

- `test_fase2_brain_perceives_shared_landmarks.py` +
  `test_shared_locations.py`: **14 passed** (118s)
- + `test_route_planning.py`: **40 passed** (83s)
- Sonda de sensibilidade (`/tmp/fase2-sensibilidade.py`): chave,
  inimigo e armadilha+teleporte mudam `decide()` em **8/8 seeds**,
  com diff só no bloco de rota (índices 54–65).

## 8. O que falta para declarar a Fase 2 concluída

1. **Suíte completa verde** (§7) — **cumprido**: 3.037 passed, 1 skipped,
   0 falhas, EXIT=0, tentativa 2 do zero após a tentativa 1 ser morta
   por restart da VM.
2. **Decisão de Alexandre (§5.a)**: ligar `route_planning=True` no
   runner do experimento pós-Fase 2 (35×30, seed 7, saída
   `~/workspace/experimento-12x12-fase2-2026-12-10/`). Sem isso, a
   Fase 2 é código correto e provado em teste, mas sem efeito no
   experimento. Atenção adicional: o runner da Fase 5 vive noutro
   worktree (`nlg-12x12-flags-ligadas-worktree`) e a Fase 2 vive nesta
   branch — o caminho de integração (merge/porte) ainda não foi
   decidido.
3. **Opcional, não bloqueante**: endurecer o 4º teste (fixar −0,284 /
   +0,055 / +0,079 e o `decide()` de armadilha+teleporte); guarda de
   adjacência a B; guarda de formato/limites em
   `_seed_validated_shared_locations`; medir `trap-found: 2` (Fase 3);
   decidir sobre fantasmas ENEMY e sobre a validação da célula do
   inimigo (2 fontes por célula, não só por registro).
