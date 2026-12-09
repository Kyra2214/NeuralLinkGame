# FRENTE 3 — Testes e reprodução da F3.17

- **Repositório:** `~/workspace/nlg-f3-17-worktree`, HEAD `9b8b96d7`
  (branch `fix/forense-12x12-implementacao-2026-12-09`, base main `04fd932d`)
- **Data da execução:** 2026-12-09 (sessão iniciada 18:45 -03)
- **Método:** somente leitura de código; nenhum arquivo do repositório foi
  alterado (`git status --short` vazio ao fim; HEAD inalterado `9b8b96d7`).
  Sonda executada a partir de `/tmp/f317_repro.py` (fora do repo).
- **Ambiente de testes:** `~/workspace/nlg-musa-venv/bin/pytest`
  com `PYTHONPATH=src`, o mesmo usado no relatório da Fase G.

## 1. Inventário — todos os testes que tocam a F3.17

Busca executada (repo inteiro, `tests/` + `src/` + `docs/` + `audit-notes/`):

```text
grep -rn "F3.17\|allow_legacy_namespace_adoption\|legacy_namespace\|namespace_adoption" tests/ src/ docs/
```

Resultado: **4 testes** tocam diretamente o flag / a regra de namespace
legado. Não há nenhum outro teste com `allow_legacy_namespace_adoption`.

### 1.1 `tests/test_fase_g_validacao_integrada.py:1062` — o teste de documentação da Fase G

**Nome:** `test_f317_legacy_namespace_adoption_bypass_still_open_PINNED`

**O que faz (linhas 1062–1126):**

1. Cria um banco legado sem `experiment_id` e grava uma observação de
   célula (`mapa-1`, `(3,4)`, `color=green`, `agente-antigo`/`ep-antigo`,
   tick 10) — linhas 1086–1093.
2. Sem o flag, a reabertura com `experiment_id="exp-novo"` é recusada
   com `ValueError` (`match="retroativamente"`) — linhas 1095–1096.
3. Com o flag (`allow_legacy_namespace_adoption=True`), o banco é
   re-carimbado e a célula antiga fica legível como conhecimento de
   `exp-novo`, com a proveniência original intacta
   (`individual_id == "agente-antigo"`, `episode_id == "ep-antigo"`) —
   linhas 1097–1106.
4. Limite: um banco **já carimbado** com `exp-antigo` é recusado mesmo
   com o flag (`match="outro experimento"`) — linhas 1107–1126.

**O que ele PROVA:**

- A regra de recusa existe em `WorldKnowledgeMemory._ensure_experiment_namespace`
  (`src/neural_link_game/memory/world_knowledge.py:222-228`: se há
  histórico e o flag está desligado, `ValueError` "não pode receber
  experiment_id retroativamente").
- O flag dispensa essa regra e o carimbo é escrito
  (`world_knowledge.py:229-240`, `INSERT ... ON CONFLICT DO NOTHING`).
- O histórico antigo (observação de célula) fica legível sob o novo
  experimento, mantendo a proveniência do experimento anterior.
- O bypass não vale para bancos já carimbados com outro experimento.

**O que ele NÃO prova:**

- **Não exercita o `CoreService` [este teste, individualmente].** O teste PINNED constrói
  `WorldKnowledgeMemory` diretamente; o caminho gerenciado
  (`CoreService._new_session`, `src/neural_link_game/service/core_service.py:984`,
  `allow_legacy_namespace_adoption=True`) não é percorrido **por este teste**.
  **[Corrigido na Fase B — ver `F3-17-DOSSIE.md` §9.2:]** a afirmação original
  ("nunca é percorrido por nenhum teste") estava errada: o teste de regressão
  do módulo 00-26 (`tests/test_core_service.py:215`) percorre o caminho
  gerenciado (`experiments.create` + `experiments.resume` sobre banco legado
  pré-semeado) e afirma a adopção. A sonda da §3 desta frente cobre o mesmo
  gesto como sonda, não como teste commitado — mas o gesto já estava coberto
  pela suíte.
- **Não prova contaminação a jusante.** Mostra que o histórico fica
  *legível*, não que ele seja efetivamente servido a indivíduos do novo
  experimento nem que influencie decisões/pontuação. Não há teste de
  contaminação (o fecho proposto na auditoria pede um).
- **Não cobre a mensagem de chat** — só a observação de célula. (A sonda
  da §3 cobre também `collective_messages`; ver §3, parte A2.)
- **Não cobre a retomada de runs** (`experiments.resume`,
  `core_service.py:909` chama `_new_session`): se a remoção do flag
  quebra a retomada de um run legítimo, nenhum teste o detetaria hoje.

### 1.2 `tests/test_world_knowledge_round.py:313`

**Nome:** `test_legacy_world_knowledge_history_requires_explicit_adoption`

**O que faz:** banco legado com uma mensagem de chat (`legacy-agent`,
`legacy-episode`, payload `{"finding": "kept"}`); sem o flag, a reabertura
com `experiment_id="exp-a"` é recusada; com o flag, a mensagem fica
legível, o carimbo em `world_knowledge_metadata` passa a `exp-a` (verificado
por SQL direto) e uma reabertura posterior com `exp-b` é recusada.

**O que PROVA:** a mesma regra/bypass do teste da Fase G, mas no canal
de **mensagens** (`collective_messages`) em vez de observações de célula,
e verifica o carimbo persistido por SQL direto.

**O que NÃO prova:** o caminho do `CoreService`; contaminação a jusante;
o caso da célula (coberto pelo teste da Fase G, não por este).

### 1.3 `tests/test_world_knowledge_round.py:303`

**Nome:** `test_world_knowledge_namespace_is_enforced_on_reopen`

**O que faz:** banco carimbado com `exp-a` reabre com `exp-a` (ok) e é
recusado com `exp-b` ou sem `experiment_id` (`match="outro experimento"`).

**O que PROVA:** o namespace é imposto na reabertura para bancos já
carimbados (o limite do bypass).

**O que NÃO prova:** nada sobre bancos legados sem carimbo nem sobre o
flag — é o teste da regra "normal", não da exceção.

### 1.4 `tests/test_world_knowledge_round.py:346`

**Nome:** `test_legacy_namespace_adoption_requires_explicit_single_database_context`

**O que faz:** o flag sem `experiment_id` explícito é recusado
(`match="experiment_id explícito"`); o flag com `chat_database_path`
separado é recusado (`match="um único arquivo"`).

**O que PROVA:** as duas guardas de validação do construtor
(`world_knowledge.py:134-136` e `:157-163`): o flag exige
`experiment_id` explícito e um único arquivo para conhecimento+chat.

**O que NÃO prova:** o comportamento de adoção em si (nenhum banco
legado é adotado aqui).

### 1.5 Menções que NÃO são testes da F3.17

- `tests/test_musa_data_boundary_audit.py:29` — "F3.17" aparece apenas na
  docstring do módulo, como limitação registada ("arquivos legados, F3.17,
  ..."), sem nenhum teste do flag.
- `docs/forense-12x12/fase-G-validacao-integrada.md:189-198` (§5),
  `:281` e `:297` — o relatório da Fase G cita a sonda e o teste PINNED;
  não é teste, é documentação da revalidação.
- `docs/forense-12x12/fase-C/D/E/F-*.md` — apenas "F3.17 continua aberta
  (pendência herdada)".
- `audit-notes/consolidation-2026-12-08/03-autonomia-planejamento-generalizacao.md:270-284`
  — secção de origem da F3.17 (regressão introduzida pelo commit
  `c85e087d`; o flag é exceção explícita no caminho gerenciado, sem
  justificação no módulo correspondente nem no MASTER-PLAN).

### 1.6 Âmbito confirmado no código (para o dossiê)

- O flag existe **só** em `WorldKnowledgeMemory`
  (`world_knowledge.py:130`, defeito `False`). A `CollectiveMemory` não
  tem o flag: usa `ensure_experiment_namespace`
  (`src/neural_link_game/memory/collective_memory.py:776`, via
  `src/neural_link_game/memory/experiment_namespace.py:27`) sem exceção
  — coerente com o que o teste PINNED afirma na docstring.
- O único chamador com o flag ligado é o fluxo gerenciado:
  `core_service.py:984`, dentro de `_new_session` (def `:974`), chamado
  por `_experiments_create` (`:614`) e por `_experiments_resume` (`:909`).
- O flag é um literal `True` hardcoded em `core_service.py:984`; não há
  parâmetro de API, configuração ou variável de ambiente para o desligar
  no fluxo gerenciado (ver §4).
- Outros `allow_legacy*` no repo (`persistence/experience_repository.py`,
  `persistence/generation_checkpoint_repository.py`,
  `persistence/individual_repository.py`, `domain/individual.py`,
  `engine/episode.py`) são flags **distintos** (recuperação explícita de
  documentos legados / interface de cérebro legada), não o flag de adoção
  de namespace — fora do âmbito da F3.17.

## 2. Testes executados (resultados reais)

### 2.1 Os 4 testes que tocam o flag/namespace

```bash
cd ~/workspace/nlg-f3-17-worktree
PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest \
  tests/test_fase_g_validacao_integrada.py::test_f317_legacy_namespace_adoption_bypass_still_open_PINNED \
  tests/test_world_knowledge_round.py::test_world_knowledge_namespace_is_enforced_on_reopen \
  tests/test_world_knowledge_round.py::test_legacy_world_knowledge_history_requires_explicit_adoption \
  tests/test_world_knowledge_round.py::test_legacy_namespace_adoption_requires_explicit_single_database_context \
  -v
```

Saída (resumo):

```text
tests/test_fase_g_validacao_integrada.py::test_f317_legacy_namespace_adoption_bypass_still_open_PINNED PASSED [ 25%]
tests/test_world_knowledge_round.py::test_world_knowledge_namespace_is_enforced_on_reopen PASSED [ 50%]
tests/test_world_knowledge_round.py::test_legacy_world_knowledge_history_requires_explicit_adoption PASSED [ 75%]
tests/test_world_knowledge_round.py::test_legacy_namespace_adoption_requires_explicit_single_database_context PASSED [100%]
4 passed in 2.81s
```

### 2.2 Os dois arquivos completos (vizinhança dos testes)

```bash
cd ~/workspace/nlg-f3-17-worktree
PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest \
  tests/test_fase_g_validacao_integrada.py tests/test_world_knowledge_round.py -q
```

Saída:

```text
........................................                                 [100%]
40 passed in 28.20s
```

(22 testes em `test_fase_g_validacao_integrada.py` + 18 em
`test_world_knowledge_round.py`; `--collect-only` confirmou 40 testes.)

### 2.3 Suíte completa — NÃO rodada

A suíte completa (2.962 testes, ~626 s segundo o relatório da Fase G)
**não foi rodada nesta frente**. O âmbito pedido era o subconjunto
relevante ao flag/namespace, e foi esse o executado (§2.1–§2.2). Nenhuma
afirmação desta frente depende da suíte completa.

## 3. Reprodução da sonda da revalidação

- **Script:** `/tmp/f317_repro.py` (fora do repo; nada criado dentro dele).
- **Comando:**
  ```bash
  cd ~/workspace/nlg-f3-17-worktree
  ~/workspace/nlg-musa-venv/bin/python /tmp/f317_repro.py
  ```
- **Resultado: reprodução CONFIRMA o relatado na Fase G, sem divergências.**
  A sonda replica o gesto do teste PINNED (parte A) e estende-o ao fluxo
  gerenciado real (parte B), que nenhum teste cobre.

### 3.1 Saída completa relevante

```text
TMP=/tmp/f317-repro-skv3lmcr
== A) WorldKnowledgeMemory direto (sonda da Fase G) ==
  legado semeado em world-knowledge-a.sqlite3: carimbo experiment_id = None
  mensagem legada id = 1
-- A1) flag DESLIGADO (False / padrão): reabrir com experiment_id --
  RESULTADO: ValueError recusado: Banco legado com histórico não pode receber experiment_id retroativamente; use um banco isolado.
-- A2) flag LIGADO (True): reabrir com experiment_id --
  carimbo após adoção: exp-novo
  célula (3,4) legível como exp-novo: attributes={'color': {'observation_group_id': 'mapa-1:default:3:4:agente-antigo:ep-antigo:10:1796852804.331198692', 'value': 'green', 'individual_id': 'agente-antigo', 'generation': 0, 'episode_id': 'ep-antigo', 'tick': 10, 'confidence': 1.0, 'experience_delta': None, 'entry_direction': None, 'experience_note': None, 'observed_at': 1796852804.3311987}}
  mensagens legíveis como exp-novo: [(1, {'finding': 'kept'})]
-- A3) limite: banco JÁ carimbado, mesmo COM o flag --
  RESULTADO: ValueError recusado: Banco de conhecimento já pertence a outro experimento; não é permitido reutilizá-lo sem o namespace correto.

== B) Fluxo gerenciado via CoreService (experiments.create) ==
  legado semeado em world-knowledge.sqlite3: carimbo experiment_id = None
  mensagem legada id = 1
  fase salva: reference-simple-route; banco legado pré-semeado em runs/exp-novo/world-knowledge.sqlite3
  experiments.create ok = True
  carimbo do banco após create: exp-novo
  célula legada legível VIA SESSÃO GERENCIADA: attributes={'color': {'observation_group_id': 'mapa-1:default:3:4:agente-antigo:ep-antigo:10:1796852804.341189384', 'value': 'green', 'individual_id': 'agente-antigo', 'generation': 0, 'episode_id': 'ep-antigo', 'tick': 10, 'confidence': 1.0, 'experience_delta': None, 'entry_direction': None, 'experience_note': None, 'observed_at': 1796852804.3411894}}
  mensagens legadas legíveis VIA SESSÃO GERENCIADA: [(1, {'finding': 'kept'})]

== C) Flag DESLIGADO no fluxo gerenciado? ==
  O flag é literal hardcoded em core_service.py:984 (allow_legacy_namespace_adoption=True); não há parâmetro de API, configuração ou variável de ambiente para desligá-lo no fluxo gerenciado — só uma mudança de código o desliga.

CONCLUSÃO DA SONDA: reprodução CONFIRMA o relatado na Fase G — banco legado sem carimbo é re-carimbado com o flag e o histórico antigo fica legível como do novo experimento, inclusive pelo fluxo gerenciado (experiments.create). Com o flag desligado, a reabertura é recusada com ValueError.
```

### 3.2 Leitura dos resultados

| Passo | Observado |
|---|---|
| (a) Re-carimbo | Banco legado (`experiment_id = None` antes) fica com carimbo `exp-novo` em `world_knowledge_metadata` após a abertura com o flag — tanto direto (A2) como via `CoreService` (B). |
| (b) Histórico legível como do novo experimento | A observação de célula `(3,4)` (`color=green`, `agente-antigo`/`ep-antigo`) e a mensagem de chat (`finding=kept`, id 1) são lidas pela sessão `exp-novo` sem qualquer distinção de origem — a proveniência antiga é preservada nos campos, mas nada a marca como "adotada/legada". |
| (c) Extensão além da Fase G | A parte B prova o que o teste PINNED não prova: o bypass acontece **no fluxo gerenciado real** (`experiments.create` → `_new_session` → flag `True`). Basta um arquivo `runs/<exp>/world-knowledge.sqlite3` legado pré-existente para a adoção acontecer silenciosamente na criação do experimento. |
| (d) Divergências | **Nenhuma.** Todos os passos reproduziram exatamente o relatado na Fase G (`fase-G-validacao-integrada.md:189-198`). Nada foi ajustado para "fazer passar". |

## 4. Comportamento com o flag DESLIGADO (False) — evidência de compatibilidade

- **Nível `WorldKnowledgeMemory` (sonda A1):** reabrir um banco legado
  com histórico e `experiment_id` novo é **recusado** com
  `ValueError: "Banco legado com histórico não pode receber experiment_id
  retroativamente; use um banco isolado."` — a regra existe e funciona
  quando o flag está desligado. É o comportamento que o fecho da F3.17
  (remover o flag do `CoreService`) tornaria universal no fluxo gerenciado.
- **Nível `CoreService` (sonda C):** **não é possível desligar o flag no
  fluxo gerenciado sem mudar código.** O valor é um literal `True` em
  `core_service.py:984`; `experiments.create` e `experiments.resume`
  passam sempre por `_new_session` com o flag ligado. Não há parâmetro de
  API (`handle`/`handle_json`), configuração de projeto ou variável de
  ambiente que o controle — verificado por leitura de `core_service.py`
  e pelo grep da §1.6 (única ocorrência de `allow_legacy_namespace_adoption=True`
  no `src/` é a linha 984).
- **Consequência para o fecho:** remover o flag do `CoreService` muda o
  comportamento observável de **um único caminho**: a criação/retomada de
  um experimento cujo `runs/<exp>/world-knowledge.sqlite3` já exista como
  banco legado com histórico passaria de "adota silenciosamente" a
  `ValueError` na criação. Experimentos novos (arquivo inexistente) e
  bancos já carimbados com o mesmo experimento não são afetados — o
  carimbo `INSERT ... ON CONFLICT DO NOTHING` só dispara quando não há
  carimbo, e o teste `:303` cobre a reabertura do mesmo experimento.
  Nenhum teste atual cobre a retomada **directa** (`experiments.resume`
  sem `create` prévio que adote) com banco legado — ver §1.1, último
  ponto. (O teste do 00-26 cobre `resume` apenas após o `create` já ter
  adotado o banco.)

## 5. O que fica por provar (lacunas para o dossiê)

1. **[Corrigido na Fase B — ver `F3-17-DOSSIE.md` §9.2.]** O teste de regressão
   do módulo 00-26 (`tests/test_core_service.py:215`,
   `test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace`)
   **exercita o flag no caminho do `CoreService`** (`experiments.create` +
   `experiments.resume` sobre banco legado pré-semeado, afirmando a adopção).
   A sonda B desta frente demonstra o mesmo gesto, mas o gesto já estava
   coberto pela suíte. O fecho da F3.17 devia inverter esse teste **e**
   acrescentar um teste de `experiments.resume` **directo** sobre banco
   legado (sem create prévio que adote), ou documentar explicitamente por
   que não o faz.
2. **Não há teste de contaminação.** Ninguém prova que o histórico
   adotado alimenta (ou não) indivíduos do novo experimento — nem a
   leitura de célula/mensagem, nem a influência em decisão ou pontuação.
   A auditoria de consolidação pede-o como condição alternativa de fecho
   ("documentá-lo como migração explícita com teste de contaminação").
3. **A retomada (`experiments.resume`) com banco legado não é testada.**
   Se o fecho for remover o flag, a retomada de runs legítimos é o
   caminho com maior risco de regressão de compatibilidade — e é
   precisamente o caminho sem cobertura.
4. **A suíte completa não foi revalidada nesta frente** (§2.3). Os 40
   testes da vizinhança passaram; qualquer afirmação sobre o resto da
   suíte continua a depender da execução da Fase G (2.962 passed, §8 do
   relatório da Fase G).
