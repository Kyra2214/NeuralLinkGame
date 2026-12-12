# RELATÓRIO — Etapa 2: B1 (D3: marco DOOR por contato sensorial próprio)

**Data:** 2026-12-11
**Branch:** `fix/chat-vivos-2026-12-10`
**HEAD inicial:** `22fc510e` (`fix(brain-upgrade): legacy expansion with stamped destination interface` — Etapa 1, Grupo C)
**HEAD final:** ver §8 (commit exclusivo desta etapa, abaixo)
**Estado do repositório:** limpo, exceto os dois docs de auditoria não commitados
(`AUDITORIA-COMPLETA-2026-12-11.md`, `AUDITORIA-GRUPOS-B-C-2026-12-11.md`) — intocados,
como ordenado. Nenhum push, merge, PR ou CI.

**Decisão executada:** D3 (REGRAS §10.2, aprovada por Alexandre 2026-12-11 19:27) —
marco DOOR SOMENTE a partir de contato sensorial próprio; a localização da porta
NUNCA é partilhada como conhecimento coletivo validado.

**Âmbito:** os 2 testes de `tests/test_musa_mediated_temporal_channel.py` que
falhavam em `domain/individual.py:151` (via `engine/episode.py:4704`, `attach_brain`):
B1-1 `test_honest_mediated_producer_pattern_is_identical_across_goals` e B1-2
`test_temporal_channel_capacity_with_injected_goal`. Execução conforme o checklist
de 10 passos de `docs/experiments/chat-vivos-fase1/PREPARACAO-B1-2026-12-11.md`.

## 1. D3 confirmada em REGRAS §10.2

O texto de §10.2 corresponde exatamente à variante escolhida (DOOR por contato
próprio): "Uma porta só se torna marco (landmark) quando o agente a encontra com
os seus próprios sensores" + "A localização da porta NUNCA é partilhada como
conhecimento coletivo validado: a porta é adjacente ao quartinho de B, e
partilhá-la poderia vazar B."

## 2. Correção dimensional (fixture — só teste, sem tocar em produção)

`_brain()` passou a derivar `input_size` do contrato vivo a partir de um
`EpisodeRunner` com as mesmas flags do teste (`collective_publish_enabled=False`,
`collective_publish_decision_enabled=True`): sensores (32) + `extra_input_size`
(13 = 1 collective_publish + 12 rota) + `cooperative_input_size` (0) = **45**.
Nenhum literal 45 fixado — a derivação sobrevive à próxima deriva de contrato.
Mantidos: `output_size=3`, `hidden_layers=(16, 12)`, `seed=11`,
`allow_legacy_interface=True`. `_TemporalAdversary` herda a correção
automaticamente (constrói-se de `original.config`/`interface` — confirmado por
leitura; nenhuma mudança na classe).

**Guarda de contrato dimensional** (teste novo
`test_contract_input_size_matches_live_runner`): afirma que o `input_size`
derivado é igual a `SensorSuite(default_agent_sensors()).input_size + 1 +
ROUTE_FEATURE_COUNT` e a `len(runner.observe())` — falha alto na próxima deriva,
localizando o bloco que mudou.

## 3. Resultado dos 2 testes B1 — PASSAM (asserções revalidadas, não presumidas)

```
test_honest_mediated_producer_pattern_is_identical_across_goals PASSED
test_temporal_channel_capacity_with_injected_goal                PASSED
2 passed in 2.50s
```

- **Teste 1 (B1-1): PASSOU.** O padrão do produtor honesto (cérebro real de 45
  entradas a decidir publicar/não por tick) é idêntico entre as 4 posições de B:
  `(0, 0, 0, 0, 0, 0, 0, 0, 0, 0)` em todas. **Não houve vazamento via rota** —
  o passo 6 do checklist (parar e investigar) não foi acionado.
- **Teste 2 (B1-2): PASSOU.** O adversário com B injectado decodifica 4/4
  posições com o cérebro de 45 entradas.

## 4. Teste negativo de vazamento via rota — com controlo positivo

Dois testes novos em `tests/test_musa_mediated_temporal_channel.py`, com o mesmo
setup de `_run_mediated` (runner fresco por posição, mesmas flags, `_CapturingMemory`):

- `test_route_features_do_not_leak_goal_position` — **PASSOU**: agente fresco,
  coletivo vazio, B nas 4 posições → as 12 features de rota são `(0.0,)×12` no
  tick 0 **e** após 30 ticks (uma janela de re-verificação de 25 ticks), idênticas
  entre posições (`len(set(...)) == 1`).
- `test_route_features_detect_seeded_validated_goal` — **PASSOU** (controlo
  positivo): com B validado semeado no coletivo via `validated_final_point` (a
  célula semântica de B, pelo caminho coletivo aprovado), as 12 features são
  **não-zero e diferentes entre as 4 posições**, no tick 0 e no tick 30
  (ex.: B (60,20) → `0.6645…` na direção SO; B (300,200) → `0.4696…` em E).
  O controlo positivo distingue as posições — o teste negativo **não é vacuo**.

## 5. Variante com ingestão contínua + B validado vindo de outros (sonda, /tmp)

Com `collective_receive_mode = "continuous"` **e** B validado semeado no coletivo,
o padrão do produtor honesto continua `(0,)*10` e **idêntico entre as 4 posições**
— a variante não muda o padrão. Controlo (ingestão contínua sem B): idêntico.
Interpretação: mesmo com B legitimamente conhecido via rota (partilha validada
por duas fontes, por desenho — H-G4), o produtor honesto não passa a sustentar o
canal; o cérebro de seed 11 não publica em 10 ticks em nenhum cenário. Não é
vazamento: B só entra depois de validado, nunca antes da descoberta legítima.

**Capacidade do adversário com o cérebro de 45 entradas:** 32/32 bits do codebook
decodificados (8 por posição × 4 posições), 4/4 — confirmação explícita em sonda.

**Nota:** a sonda original do módulo 32 (`probes-m30-38/m32_probe.py`) não existe
neste worktree/branch; os 2 testes B1 são a sua versão rápida, conforme a
docstring do próprio ficheiro de teste (4 posições × 10 ticks em vez de 8×17).

## 6. Verificação DOOR (D3) — código já conforme; nenhuma alteração funcional

Nenhum caminho partilha a localização da porta como conhecimento coletivo
validado. Evidência (grep + leitura):

| Caminho | Veredicto |
|---|---|
| `add_landmark(..., LANDMARK_DOOR)` | Só 2 sítios, ambos de experiência própria: `engine/episode.py:1978` (agente adjacente à porta) e `:2100` (porta aberta pelo próprio agente — evento `door.opened` com `actor_entity_id == agent_id`) |
| `register_validated_landmark` | Nunca chamado com DOOR: `:1293` GOAL, `:1428` só KEY/ENEMY/TRAP (via `_landmark_kind_for_discovery_id`), `:1444/:1447` TELEPORT |
| `_landmark_kind_for_discovery_id` (`:1359-1374`) | Sem tipo DOOR — "não existe descoberta validada de porta com localização" |
| `_shared_location_discovery_ids` (`:1332`) | Nenhuma descoberta de porta; docstring: "semear a sua localização compartilhada revelaria B por adjacência" |
| Relato `door-opened` (`:2104`) | Feito sem `spatial_cell` — nenhuma localização validada de porta existe no coletivo; `_cell_from_discovery_id("door-opened:...") is None` (guardado por `tests/test_musa_access_class.py:137`) |
| Aceite de oferta de mapa (chat) | Só semeia a célula como conhecida (`_seed_semantic_cell`, origem `"chat"`); nunca regista marco de nenhum tipo |

Por isso o passo 9 não mexeu no código de produção: registou-se a verificação
(aqui e em REGRAS §10.2) em vez de alterar o que já estava conforme.

## 7. Conjunto A+B+C — VERDE

```
tests/test_musa_mediated_temporal_channel.py
tests/test_musa_cooperative_semantic_secrecy.py
tests/test_example_run_a_to_b_make_life.py
tests/test_musa_interface_contracts.py
tests/test_chat_decision_compat.py
76 passed in 192.56s (0:03:12)
```

76 passed, 0 failed — inclui B1-1/B1-2, B2-1/B2-2, C-1 e os 3 testes novos
desta etapa (guarda de contrato + negativo de vazamento + controlo positivo).
Ficheiro mediado isolado: 6 passed em 25,45 s.

## 8. Ficheiros alterados e commits

| Ficheiro | Alteração |
|---|---|
| `tests/test_musa_mediated_temporal_channel.py` | Fixture `_brain()` deriva `input_size` do runner (45); `_contract_input_size()`; guarda de contrato; teste negativo de vazamento via rota + controlo positivo |
| `REGRAS_DO_PROJETO.md` (§10.2) | Só o registo do resultado da revalidação de D3 — nenhuma outra regra mudada |
| `docs/experiments/chat-vivos-fase1/RELATORIO-ONDA2-FINAL-2026-12-11.md` | Grupo B dividido em B1/B2; "byte-idêntica" emendada para "mesma lista de testes; valores do erro diferem (37→45)" (auditoria §3.8 item 4) |
| `docs/experiments/chat-vivos-fase1/RELATORIO-B1-2026-12-11.md` | Este relatório |

Commit exclusivo (local, sem push/merge/PR):

- `test(mediated): derive brain input size from live contract, add route-leak tests (B1/D3)` — o commit desta etapa (hash no fecho, §9).

**Limites respeitados:** rota não desligada; contrato não encolhido; nenhum teste
enfraquecido, nenhum skip/mock/tolerância/compatibilidade silenciosa; nenhuma
outra decisão pendente executada (1, 2, 3, 5, 6, 7, 8) nem pendências seguradas
(G2/G3, H-G3/D8, C-B1/C-B2, H-G5/H-G6/H-G7/D4/D9, C-B11).

## 9. Estado final

- HEAD inicial: `22fc510e`
- HEAD final: o commit exclusivo desta etapa (ver `git log --oneline -1` na branch `fix/chat-vivos-2026-12-10`)
- Testes B1: 2/2 passed; ficheiro mediado: 6/6; conjunto A+B+C: 76/76.
- Nenhuma falha por vazamento real; nenhum STOP acionado.
