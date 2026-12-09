# FASE E — Testes de integração do CoreService, criação e retomada (inversão T4 + grupo B)

**Missão:** correção definitiva da F3.17 (bypass de adoção retroativa de namespace
no `CoreService`, `allow_legacy_namespace_adoption=True`).
**Fase:** E — inverter o teste T4 do CoreService e criar os testes de integração
do grupo B.
**Data:** 2026-12-09
**Repositório:** Kyra2214/NeuralLinkGame
**Branch de trabalho:** `fix/forense-12x12-implementacao-2026-12-09`
**Worktree:** `~/workspace/nlg-forense-fix`
**HEAD da branch antes desta fase:** `3658c07aae3fe71d9bd74c3fc11aa1c600d77726`
(commit da Fase D; base main `04fd932dcfd9976573c8bf5e314c8f8d6795e3bf`).
**Âmbito:** só testes. **Nenhum código de produção foi alterado nesta fase**
(a correção foi feita na Fase C). A suíte completa é a Fase H — não foi rodada
aqui.

Leitura prévia: `docs/forense-12x12/f3-17-correcao/fase-C-implementacao.md`
e `fase-D-testes-unitarios.md`.

## 1. Linha de base (reproduzida antes de editar)

Ambiente: `~/workspace/nlg-musa-venv/bin/pytest` (pytest 9.2.0, Python 3.12.3),
`PYTHONPATH=src`, neste worktree, HEAD `3658c07a`:

```
$ pytest tests/test_core_service.py -q
1 failed, 20 passed in 13.19s
FAILED tests/test_core_service.py::CoreServiceTests::test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace   (T4)
```

Exactamente a falha esperada da linha de base da Fase D §4.2: T4 era o único
teste restante com asserção desatualizada. Nenhuma outra falha.

## 2. Teste invertido

### 2.1 T4 — `test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace` → `test_managed_world_knowledge_refuses_legacy_history_and_does_not_adopt_it`

**Ficheiro:** `tests/test_core_service.py:215`.

**Antes (regressão do módulo 00-26):** pré-semeava o banco legado com uma
mensagem (`payload {"finding": "must survive"}`) e afirmava que
`experiments.create` o adotava silenciosamente (o `CoreService` passava o
flag), carimbava o banco com o `experiment_id`, corria uma geração e a
retomada relia a mensagem legada como conhecimento do novo experimento.

**Depois (teste permanente do fecho):** afirma, através do `CoreService`:

- `experiments.create` sobre o banco legado pré-semeado é recusado —
  `{"ok": False, "error": {"type": "ValueError", "message": "…não pode
  receber experiment_id retroativamente; use um banco isolado. …"}}`
  (`match` por `"retroativamente"`);
- nenhuma sessão é registada (`experiment_id` fora de `service._sessions`);
- o banco **não recebe namespace novo** (leitura directa por SQLite:
  `experiment_id` ausente em `world_knowledge_metadata`);
- o histórico **não é adotado**: nenhuma sessão o serve, mas a mensagem
  legada continua legível sem identidade (reabertura directa do banco, que
  devolve o `message_id` original) — a recusa não destrói nem esconde os
  dados;
- `experiments.resume` (nova instância do `CoreService`) também é recusado
  (`ok False`, nenhuma sessão registada) e o banco continua sem carimbo.

**Nota sobre o resume no T4 invertido:** após o create recusado, o resume
não chega à porta de namespace — falha antes, com
`ServiceError("Nenhum checkpoint íntegro disponível para retomar")`, porque
o create nunca se completou e não há checkpoint. O teste afirma apenas
`ok False` + ausência de sessão + ausência de carimbo, sem fixar o tipo do
erro (comportamento incidental do caminho de checkpoints, não da regra de
namespace). A porta de namespace da retomada é provada pelo teste B.12,
cuja montagem garante um checkpoint íntegro (ver §3, B.12).

## 3. Testes novos do grupo B (integração)

**Ficheiro:** `tests/test_core_service.py` (secção "F3.17 — grupo B:
integração create/resume via CoreService (fase E)", após o T4 invertido,
dentro de `CoreServiceTests`). Todos passam por `experiments.create` /
`experiments.resume` do `CoreService`; bancos temporários em
`runs/<exp>/` (via `tempfile.TemporaryDirectory` do `setUp`), nunca bancos
reais. Nomes com o prefixo `test_f317_`.

Apoios partilhados (métodos de `CoreServiceTests`):
`_seed_legacy_world_knowledge` (banco legado com mensagem + observação de
célula, como o helper `_legacy_with_history` da Fase D),
`_stamp_of` (carimbo em `world_knowledge_metadata`),
`_checkpoint` (`PRAGMA wal_checkpoint(TRUNCATE)`),
`_sha256` (hash dos bytes do ficheiro principal) e
`_assert_no_pending_wal` (WAL sem conteúdo pendente). Importados `gc`,
`hashlib` e `inspect` no topo do ficheiro.

| # | Teste | O que prova |
|---|---|---|
| B.8 | `test_f317_create_with_missing_database_creates_and_stamps_it` | Create com banco inexistente funciona: cria o arquivo, carimba com o `experiment_id` (`world_knowledge_metadata` e `session.world_knowledge.experiment_id`), e a geração corre. |
| B.9 | `test_f317_create_with_legacy_database_and_history_is_refused` | Create com banco legado preexistente e histórico é recusado (`ValueError`, `"retroativamente"`), sem sessão e sem carimbo. |
| B.10 | `test_f317_create_with_other_experiment_database_is_refused` | Create com banco carimbado por outro experimento é recusado (`ValueError`, `"outro experimento"`), sem sessão, e o carimbo alheio não é sobrescrito nem apagado. |
| B.11 | `test_f317_resume_with_legitimate_database_preserves_data` | Resume com banco legítimo do mesmo experimento funciona sem perda de dados: retoma na geração 1, a mensagem publicada antes do `finish` continua legível na sessão restaurada, a geração seguinte é a 2 e `experiments.history` lista 2 gerações; o carimbo mantém-se. |
| B.12 | `test_f317_resume_with_legacy_database_does_not_adopt_history` | Resume com banco legado sem proveniência comprovável NÃO adota o histórico (`ValueError`, `"retroativamente"`), sem sessão, sem carimbo, hash igual e mensagem legível sem identidade. Montagem: o experimento é criado e executado pelo fluxo gerenciado (checkpoint íntegro, sem o qual o resume nem chega à abertura do banco) e o carimbo é depois removido por SQLite — o que simula um banco de run pré-namespace, nunca carimbado e com histórico. A recusa é afirmada através de `experiments.resume`. |
| B.13 | `test_f317_resume_with_other_experiment_database_is_refused` | Resume com banco de outro experimento é recusado (`ValueError`, `"outro experimento"`), sem sessão, e o carimbo alheio continua lá. Montagem: dois experimentos criados e executados pelo fluxo gerenciado; o banco carimbado do primeiro é copiado para o lugar do banco do segundo (simula a troca do arquivo por um banco alheio). A recusa é afirmada através de `experiments.resume`. |
| B.14 | `test_f317_refusal_leaves_original_history_untouched` | A recusa não destrói nem modifica o histórico original: `sha256` dos bytes do ficheiro principal é igual antes e depois do create recusado e do resume recusado; contagens de `collective_messages` (1) e `cell_observations` (1) e o `payload_json` original são iguais; sem carimbo; sem conteúdo pendente no WAL; a mensagem continua legível sem identidade. |
| B.15 | `test_f317_managed_flow_offers_no_legacy_adoption_option` | O fluxo gerenciado não contém nenhum bypass implícito de namespace, em três planos: (1) inspeção — `"allow_legacy_namespace_adoption"` não aparece no código de `neural_link_game.service.core_service` nem de `neural_link_game.memory.world_knowledge`, e nenhuma variável de ambiente é lida nesses módulos (`"environ"`/`"getenv"` ausentes); (2) assinatura — o construtor de `WorldKnowledgeMemory` já não aceita o kwarg, e `CoreService._new_session` não o menciona; (3) comportamento — passar `"allow_legacy_namespace_adoption": True` ao create sobre um banco legado continua a recusar (`ValueError`, `"retroativamente"`, sem carimbo): a opção é ignorada, não honrada. Nota: `handle` não rejeita parâmetros desconhecidos de nível superior (a opção é silenciosamente ignorada quando o banco é novo — verificado por sonda: create com banco novo + opção devolve `ok True`); por isso o teste não afirma rejeição do parâmetro em si, e sim a ausência da opção no código e a sua ineficácia sobre o banco legado. |

## 4. Sondas executadas antes de escrever os testes

Ambiente: `~/workspace/nlg-musa-venv/bin/python`, `PYTHONPATH=src`, neste
worktree. Sondas em `/tmp` (não entram no repo).

### 4.1 `/tmp/fase_e_probe.py` — matriz gerenciada

1. Create sobre legado → `ValueError` `"retroativamente"`; manifesto
   existe (o `start_experiment` corre antes de `_new_session`); hash do
   banco inalterado; sem `-wal`.
2. Resume após o create recusado → `ServiceError("Nenhum checkpoint
   íntegro disponível para retomar")` — não chega à porta de namespace;
   hash inalterado; sem carimbo; 1 mensagem preservada. (Motivou a
   montagem do B.12 com checkpoint íntegro e a nota do T4 em §2.1.)
3. Banco carimbado por `exp-a` copiado para `exp-b` → create de `exp-b`
   recusa `"outro experimento"`; resume de `exp-b` recusa
   `ServiceError` de checkpoint (sem checkpoint de `exp-b`, pois o create
   falhou) — motivou a montagem do B.13 com geração corrida nos dois
   experimentos antes da troca.
4. Opção de adoção passada ao create com banco novo → `ok True` (opção
   ignorada) — motivou a formulação honesta do B.15 (ver §3).

### 4.2 `/tmp/fase_e_probe2.py` — portas de namespace da retomada

1. Create + mensagem via sessão gerenciada + geração + finish: banco com
   1 mensagem, 0 observações, carimbo correcto.
2. Carimbo removido por SQLite → resume recusa `ValueError`
   `"retroativamente"`; hash inalterado; sem carimbo; 1 mensagem
   preservada. (Montagem adoptada pelo B.12.)
3. Dois experimentos executados, banco do primeiro copiado sobre o do
   segundo → resume recusa `ValueError` `"outro experimento"`. (Montagem
   adoptada pelo B.13.)

### 4.3 `/tmp/fase_e_probe3.py` — origem do ficheiro `-wal` no B.14

A primeira versão do B.14 falhou ao afirmar a ausência do ficheiro
`-wal` após a recusa. A sonda provou que o `-wal` (0 bytes, vazio) é
criado pelo próprio helper `_checkpoint` do teste — abrir uma conexão
SQLite cria `-wal`/`-shm` — e não pela abertura recusada: após
`semeadura + close` não há `-wal`; após o `checkpoint` há um `-wal` de
0 bytes; após o create recusado + `gc.collect()` o `-wal` continua com
0 bytes. O teste foi corrigido para afirmar "sem conteúdo pendente no
WAL" (tamanho 0 quando o arquivo existe) em vez de "sem arquivo `-wal`".
O hash do ficheiro principal passou em todas as versões.

## 5. Resultados das execuções

Ambiente: `~/workspace/nlg-musa-venv/bin/pytest` (pytest 9.2.0, Python
3.12.3), `PYTHONPATH=src`, neste worktree após as edições. A suíte completa
**não** foi rodada nesta fase (é a Fase H).

### 5.1 `tests/test_core_service.py` (ficheiro afectado pela Fase E)

```
$ pytest tests/test_core_service.py -q
29 passed in 28.61s
```

Contagem: 21 testes pré-existentes (20 que já passavam + T4 invertido) +
8 novos do grupo B = 29, todos verdes. Execução intermédia
(`-k "f317 or world_knowledge"`): 8 passed, 1 failed (B.14, versão com a
asserção de ausência do `-wal` — ver §4.3); após a correcção, o ficheiro
inteiro passou.

### 5.2 Ficheiros da Fase D (controlo — não tocados nesta fase)

```
$ pytest tests/test_world_knowledge_round.py tests/test_musa_cross_experiment_memory.py \
         tests/test_fase_g_validacao_integrada.py -q
53 passed in 36.97s
```

Os 53 testes da Fase D (incl. T1–T3 invertidos e os 7 do grupo A)
continuam verdes sem alteração.

### 5.3 Resumo

| Ficheiro(s) | Passaram | Falharam |
|---|---|---|
| `test_core_service.py` | 29 (incl. T4 invertido + 8 novos) | 0 |
| `test_world_knowledge_round.py` + `test_musa_cross_experiment_memory.py` + `test_fase_g_validacao_integrada.py` | 53 | 0 |
| **Total** | **82** | **0** |

Verificação de ausência do flag (após as edições):

```
$ grep -rn "allow_legacy_namespace_adoption" src/ --include="*.py"
(exit 1 — 0 ocorrências)
```

## 6. Âmbito respeitado

- **Nenhum ficheiro de produção alterado.** `git diff --stat` desta fase:
  1 ficheiro — `tests/test_core_service.py` (436 inserções, 26 remoções)
  — mais este relatório. Nenhuma asserção foi enfraquecida para passar:
  as inversões e os testes novos afirmam a rejeição, a ausência de
  carimbo, a integridade (hash e conteúdo) dos dados e a preservação da
  retomada legítima; a única asserção alterada durante o desenvolvimento
  foi a do `-wal` no B.14, corrigida após a sonda §4.3 provar que o
  arquivo vazio era artefacto do helper do próprio teste, não da recusa —
  e a asserção substituta (WAL sem conteúdo pendente) continua a provar
  que a recusa não escreve no banco.
- **Sem merge, sem alteração da main, sem reescrita de histórico.**
- Nenhum teste do grupo B revelou comportamento de produção incorrecto:
  a retomada legítima (B.11) preserva os dados e avança as gerações; as
  recusas comportam-se como decidido na Fase B e implementado na Fase C.

## 7. Limitações

1. **T4–T6 (Fase B §8.4):** T4 invertido nesta fase; T5 (resume directo
   sobre legado) e T6 (create pré-semeado) ficam cobertos pelos testes do
   grupo B — B.12 e B.9, respectivamente — que lhes correspondem em
   conteúdo, com nomes próprios do grupo B.
2. **Resume após create recusado não testa a porta de namespace** (falha
   antes, por falta de checkpoint — ver §2.1). A porta é testada pelo
   B.12, cuja montagem (remoção do carimbo por SQLite) simula um banco de
   run pré-namespace; não existe um caminho puramente gerenciado para
   produzir um banco legado com histórico *e* checkpoint íntegro, porque
   o create gerenciado carimba sempre o banco que abre.
3. **Contaminação (T7) continua sem teste** — o fecho prova que a porta
   fechou, não que nada passou por ela antes (limite herdado da Fase B
   §10 e da Fase D §6).
4. **Suíte completa não rodada** (Fase H): os resultados do §5 cobrem o
   ficheiro afectado e os ficheiros de controlo da Fase D. É possível que
   outros ficheiros de teste dependam indirectamente do comportamento
   antigo — a Fase H dirá.
5. **B.15 não prova a ausência de bypass fora dos dois módulos
   inspeccionados** (`core_service` e `world_knowledge`): a inexistência
   de outra válvula noutro módulo é garantida pela unicidade do ponto de
   abertura gerenciada (`_new_session`, Fase C §2) e pelo grep de 0
   ocorrências em `src/`, não por este teste isoladamente.
6. **O `-wal` vazio** deixado por aberturas em modo WAL (ver §4.3) é um
   artefacto do SQLite, não uma escrita: o hash do ficheiro principal e
   o conteúdo provam que a recusa não modifica o banco.

## 8. Conclusão

**A Fase E está implementada.** T4 invertido como teste permanente do
fecho no fluxo gerenciado (create recusa, sem sessão, sem carimbo,
histórico preservado mas não adotado; resume também recusado); 8 testes
novos do grupo B cobrem a matriz create/resume via `CoreService` (banco
novo, legado com histórico, outro experimento, retomada legítima sem
perda de dados, resume sobre legado, resume sobre banco alheio, recusa
sem destruição, ausência de bypass); 29 testes passam em
`test_core_service.py` e 53 nos ficheiros de controlo da Fase D — **82
passaram, 0 falharam**. **A Fase F pode começar.**
