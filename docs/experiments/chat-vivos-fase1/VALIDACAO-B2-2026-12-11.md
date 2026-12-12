# VALIDAÇÃO B2 — guarda dimensional do codec cooperativo + correção do decide()

**Data:** 2026-12-11
**Repositório:** Kyra2214/NeuralLinkGame
**Branch:** `fix/chat-vivos-2026-12-10`
**HEAD inicial:** `1a0fb42f` (`docs(c): investigate inherited brain without interface options`)
**HEAD final desta etapa:** `bb1bf9f6` (`fix(episode): decide() lê extras depois do payload cooperativo`)
**Âmbito:** Etapa 1 do PROTOCOLO DE EXECUÇÃO CONTÍNUA POR ETAPAS (autorização de Alexandre, 2026-12-11).
**Base:** auditoria `docs/experiments/chat-vivos-fase1/AUDITORIA-GRUPOS-B-C-2026-12-11.md` §2.

## 1. Veredicto

**A correção da guarda em `8d878b97` está CORRETA e foi validada do zero
contra o código real.** A fórmula `cérebro == codec.input_size +
episode.extra_input_size` (e o análogo de saída) é a identidade exata que
a fábrica (`evolution/population.py:468-483`) já usava; a guarda antiga era
o único dos quatro pontos de verificação que não somava os extras. A
validação encontrou **uma limitação real a jusante, desmascarada pela
guarda**: `decide()` ignorava o payload cooperativo quando havia saídas
extras (cooperação + aprendizagem individual não conseguia dar um passo).
Essa limitação foi corrigida nesta etapa (commit `bb1bf9f6`, ver §4) — não
é um defeito da guarda, e sim o segundo degrau do mesmo caminho de
produção, previsto como "outra etapa" pelo autor do `8d878b97`.

Nenhum teste foi enfraquecido: os dois testes que fixavam a limitação do
`decide()` foram atualizados para afirmar o comportamento corrigido (o
próprio autor do `8d878b97` escreveu que o teste "fixa o comportamento
atual para que a correção futura o atualize explicitamente"). Nenhuma
regra foi alterada. Nenhum push, merge ou PR.

## 2. Verificação da guarda contra o código real (leitura)

| Grandeza | Valor | Origem |
|---|---|---|
| Sensores | 32 | `domain/sensors.py:74` |
| `episode.extra_input_size` (só rota, na config do gate) | 12 | `engine/episode.py:1030-1040` (`ROUTE_FEATURE_COUNT`) |
| `codec.input_size` | 35 = 32 + 3 coop | `cooperation/codec.py` (`local + papéis + max_messages*(1+payload)`, 1×(1+2)) |
| `brain.input_size` (fábrica) | 47 = 32 + 12 + 3 | `evolution/population.py:468-483` |
| `codec.output_size` / `brain.output_size` | 4 = 2 ação + 2 payload | `codec.py` / `population.py` |
| Guarda corrigida | `47 == 35 + 12`, `4 == 4 + 0` | `engine/population_runner.py:47-76` (`_check_cooperative_dimensions`) |

Conferido também:

- **Ordem de montagem da observação** (`engine/episode.py:975-1010`):
  sensores → `encode_observation` (codec, 35) → extras anexados depois
  (rota, 12) → 47. A guarda antiga comparava 47 com 35 como se fossem a
  mesma largura; a nova soma os extras, exatamente como a fábrica.
- **`add_member`**: chama `_check_cooperative_dimensions` (paridade com o
  construtor) — `population_runner.py:115`. Antes de `8d878b97` não
  verificava nada e um membro errado só falharia em `decide()`.
- **Mensagens de erro**: citam os valores esperado vs. recebido
  (`cérebro tem X entradas, mas a entrada completa exige Y (codec A +
  extras B)`), acionáveis em log.
- **Matriz dimensional**: `max_messages ∈ {1, 4}`, com/sem
  `role_vocabulary`, `individual_learning` ligado — coberta pelos testes
  novos (ver §3).
- **Caminho de produção**: `evolution/coordinator.py:653-687`
  (`_build_cooperative_codecs`) constrói os codecs exatamente como o teste
  e `create_runner` (`:500`) entrega-os ao `PopulationRunner` — o caminho
  que morria na construção agora passa pela guarda.

## 3. Testes executados (números reais, HEAD `1a0fb42f` e `bb1bf9f6`)

Comando (worktree, `TMPDIR=/home/hatch/workspace/tmp-nlg`,
`PYTHONPATH=src`, venv `~/workspace/nlg-musa-venv`):

```sh
python -m pytest tests/test_musa_cooperative_semantic_secrecy.py \
  tests/test_cooperative_population_runner.py \
  tests/test_cooperative_codec_guard.py -p no:cacheprovider -q
```

| Ficheiro | Antes da etapa (`1a0fb42f`) | Após `bb1bf9f6` |
|---|---|---|
| `test_musa_cooperative_semantic_secrecy.py` (gate de correlação, 10 testes incl. B2-1 e B2-2) | 10 passed em 4,12 s | 10 passed |
| `test_cooperative_population_runner.py` (fakes + episódio real) | 3 passed em 0,24 s | 3 passed |
| `test_cooperative_codec_guard.py` (14 testes novos do `8d878b97`) | 14 passed em 3,39 s | 14 passed |
| **Total** | **27 passed em 9,74 s** | **27 passed em 12,69 s** |

Conteúdo dos 14 testes de guarda (cérebros REAIS da fábrica, não fakes):

1. Aceita população real: cérebro 47 + codec 35, rota ligada, 3 passos,
   mensagens trocadas nos dois sentidos.
2. Recusa cérebro sem rota (35) e sem cooperação (44) — guarda morde.
3. Recusa `output_size` errado.
4. `add_member` aceita membro cooperativo com entrada completa e recusa
   cérebro errado (paridade).
5. Matriz dimensional (`max_messages`, papéis): identidade
   `cérebro == codec + extras` vale em todas as combinações; fábrica
   proíbe `spatial_chat_decision` com cooperação (teste negativo).
6. Aprendizagem individual: sensores 35, extras 36 (20 mapa + 4
   estagnação + 12 rota), codec 38, cérebro 74, saída 5 — identidade vale.
7. Divergência memória→transmissão (§2.6 da auditoria): com replay
   coletivo, o tick replayado publica o payload replayado
   `(0.25, -0.25)` e o tick seguinte retoma a publicação neural — e o
   ramo "só a ação, sem payload" é coberto por fakes no runner (tick sem
   publicação, tick seguinte retoma). Ver §5 para o refinamento deste
   ponto.

## 4. Achado novo: `decide()` ignorava o payload com saídas extras — CORRIGIDO

### 4.1 Causa raiz

`EpisodeRunner.decide()` (`engine/episode.py:2982`, antes da correção):

```python
if self.extra_output_size:
    if len(neural_outputs) != self.agent.action_size + self.extra_output_size:
        raise RuntimeError("Cérebro precisa de uma saída extra ...")
    extra = self.agent.action_size
    ...
    neural_action = tuple(neural_outputs[:self.agent.action_size])
```

A verificação ignorava `cooperative_output_size`. Com cooperação +
aprendizagem individual, o cérebro emite 5 saídas (2 ação + 2 payload +
1 plano, ordem da fábrica: ação + payload + extras), mas o `decide()`
exigia 3 e levantava `RuntimeError`. Antes de `8d878b97` o caminho morria
mais cedo (na construção do runner); a guarda correta desmascarou este
segundo degrau. O `8d878b97` fixou o comportamento com um teste
(`test_cooperative_with_individual_learning_stepping_blocked_by_decide`)
e escreveu que corrigir o `decide()` era "outra etapa".

Além do erro de comprimento, havia um erro de **ordem**: as decisões
extras eram lidas a partir de `action_size` (índice 2), onde está o
payload — com 5 saídas, o modo de plano seria lido do payload, não da
saída de plano. E o retorno descartava o payload (`neural_action` só com
a ação), pelo que `_step_cooperative` nunca publicaria nada nesse modo.

### 4.2 Correção (`bb1bf9f6`, `engine/episode.py`)

- `cooperative_outputs = cooperative_output_size` **só quando há codec
  anexado** (`self.cooperative_codec is not None`); sem codec não há quem
  consuma o payload e preserva-se o comportamento antigo (só a ação) para
  `run_brain()` e para o ciclo unitário de `run_a_to_b_population.py`
  (linhas 735 e 4739), que chamam `decide()` seguido de `step(action)` e
  nunca anexam codec.
- Comprimento esperado: `ação + payload + extras`.
- Extras lidos a partir de `ação + payload` (índice 4 no caso 2+2+1).
- Retorno: `ação + payload` quando há codec (o que `_step_cooperative`
  espera: `len == codec.output_size` → publica; `len == action_size` →
  ramo de replay sem publicação).
- Quando `cooperative_output_size == 0`, o comportamento é
  byte-identico ao anterior (mesma verificação, mesmo índice, mesmo
  retorno) — nenhum teste não-cooperativo muda de comportamento por
  esta correção.

### 4.3 Testes atualizados (mesmo commit)

- `test_cooperative_with_individual_learning_stepping_blocked_by_decide`
  → `test_cooperative_with_individual_learning_steps_and_publishes`:
  `step_all()` sucede, tick avança para 1 e depois 2, os dois membros
  publicam no tick 1.
- `test_runner_accepts_individual_learning_with_route`: além da guarda,
  agora dá passos e confirma a troca de mensagens no tick 1.
- Comentário da secção 7 do ficheiro (divergência memória→transmissão)
  atualizado: o `decide()` agora suporta `extra_output_size > 0` com
  codec; o ramo "só a ação" só é atingido por replay de ação de 2 valores.
- Nenhum outro teste depende da mensagem `RuntimeError` antiga
  (verificado por grep em `src/` e `tests/` — só esse teste a referia).

## 5. Divergência memória→transmissão (auditoria §2.6) — refinada

A auditoria dizia que, com ação replayada, `_step_cooperative` trata o
retorno como `outputs=None` e não publica o payload nesse tick. A
verificação com cérebros reais mostra o quadro completo:

- **Configuração cooperativa da fábrica (`extra_output_size == 0`)**: o
  `decide()` devolve as saídas completas e a política de replay só aceita
  ações com o mesmo comprimento (4). Um tick replayado **publica o
  payload replayado** — não há supressão (teste
  `test_replayed_collective_action_publishes_replayed_payload_then_resumes`).
- **Ramo "só a ação"**: só é atingido quando a memória replaya uma ação
  de 2 valores (registo antigo / sem payload). Nesse caso o tick não
  publica e o seguinte retoma — coberto pelo teste com fakes
  (`test_replayed_action_tick_publishes_nothing_and_next_tick_resumes`).
- **Com `extra_output_size > 0` + codec**: desde `bb1bf9f6` o `decide()`
  devolve ação + payload; um replay de ação de 2 valores nesse modo
  seguiria o mesmo ramo "não publica neste tick, retoma no seguinte".
  Não é uma decisão de semântica a tomar aqui: é o comportamento já
  codificado no runner e agora coberto por testes nos dois ramos.

Nada disto exige decisão de Alexandre: é comportamento documentado e
testado, não uma escolha arquitetural pendente.

## 6. O que NÃO foi alterado

- `REGRAS_DO_PROJETO.md`: intocado.
- Guarda do `8d878b97`: intocada — a validação confirmou-a como correta;
  só o `decide()` a jusante mudou.
- Nenhuma semântica de observação, contrato ou layout mudou; nenhum
  teste foi removido (1 renomeado para afirmar o comportamento corrigido,
  1 estendido).
- `main` intocado; nenhum push, merge ou PR.

## 7. Estado final da Etapa 1

- B2 (guarda): **validado e fechado** — 27/27 testes direcionados.
- `decide()` cooperativo+extras: **corrigido e testado** (`bb1bf9f6`).
- Próximo passo desta onda: suíte completa no HEAD `bb1bf9f6` (Etapa 4;
  log `~/workspace/suite-b2-decisao-2026-12-11.log`).
- Restrição conhecida: a Etapa 4 dirá se o `decide()` alterado afeta
  algum teste fora do conjunto B2; a correção é comportamento-preservante
  sem codec, mas a suíte completa é o veredicto.
