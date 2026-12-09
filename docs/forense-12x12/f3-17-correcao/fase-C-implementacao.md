# FASE C — Implementação da correção definitiva da F3.17

**Missão:** correção definitiva da F3.17 (bypass de adoção retroativa de namespace
no `CoreService`, `allow_legacy_namespace_adoption=True`).
**Fase:** C — implementação da correção (código de produção + regra oficial).
**Data:** 2026-12-09
**Repositório:** Kyra2214/NeuralLinkGame
**Branch de trabalho:** `fix/forense-12x12-implementacao-2026-12-09`
**Worktree:** `~/workspace/nlg-forense-fix`
**HEAD da branch antes desta fase:** `f4807935928ae2ead2ebb799f741ba614a091476`
(commit da Fase B; base main `04fd932dcfd9976573c8bf5e314c8f8d6795e3bf`).
**Desenho seguido:** `docs/forense-12x12/f3-17-correcao/fase-B-investigacao.md`
§8 (decisões D-B1 a D-B5, matriz §8.2, provas §8.5) — implementado exatamente
como decidido, sem desvios.

## 1. O que foi alterado

### 1.1 `src/neural_link_game/memory/world_knowledge.py` — D-B2

Remoção completa do parâmetro `allow_legacy_namespace_adoption`:

| Ponto (antes → depois) | Antes | Depois |
|---|---|---|
| Assinatura, `:130` | `allow_legacy_namespace_adoption: bool = False,` | **removido** — a assinatura termina em `experiment_id: str \| None = None,` (`:129`) |
| Validações, `:134-136` | `type(...) is not bool` → `ValueError`; `True` sem `experiment_id` → `ValueError` ("A adoção de namespace legado exige experiment_id explícito.") | **removidas** |
| Guarda de arquivo único, `:156-162` | com o flag, `chat_database_path` tem de ser o mesmo arquivo ("A adoção de namespace legado exige um único arquivo…") | **removida** |
| Atributo, `:163` | `self.allow_legacy_namespace_adoption = ...` | **removido** |
| Guarda de decisão, `:222` → `:207` | `if has_history and not self.allow_legacy_namespace_adoption: raise ValueError(...)` | `if has_history: raise ValueError(...)` — **rejeição incondicional** |

A rejeição passou a ser incondicional: qualquer banco sem carimbo e com
histórico em `cell_observations`, `collective_messages` ou
`world_knowledge_operations` é recusado, sem nenhuma válvula que a dispense.
O `INSERT` canónico do carimbo (`:218`,
`INSERT INTO world_knowledge_metadata(key,value) VALUES('experiment_id',?)
ON CONFLICT(key) DO NOTHING`) foi mantido sem alteração — continua a ser o
único ponto de escrita de `experiment_id` em `world_knowledge_metadata` no
repo (ver §3), e só executa quando não há histórico (política aditiva do
módulo 00-05 preservada).

### 1.2 `src/neural_link_game/service/core_service.py` — D-B1

`_new_session` (`:981-984`): removido o kwarg `allow_legacy_namespace_adoption=True`
(literal hard-coded). A construção passou a ser exactamente a decidida:

```python
world_knowledge = WorldKnowledgeMemory(
    run_root / "world-knowledge.sqlite3",
    experiment_id=experiment_id,
)
```

`_experiments_create` (`:614`) e `_experiments_resume` (`:909`) herdam a
mudança por `_new_session` — nenhum dos dois precisou de alteração própria.
A ordem das construções em `create`/`resume` foi preservada
(`_build_coordinator` antes de `_new_session`): um `collective.sqlite3`
legado com histórico continua a fazer a criação falhar primeiro, com a
mensagem do helper partilhado (Fase B §2.4).

### 1.3 Ajustes mecânicos de call sites (kwarg removido, asserções intactas)

Nenhuma asserção de teste foi invertida nesta fase — isso pertence às
Fases D/E/F. Só o kwarg foi removido onde era passado:

| Local | Ajuste |
|---|---|
| `tests/test_world_knowledge_round.py:327` (T2) | `allow_legacy_namespace_adoption=True` removido da construção de `adopted` |
| `tests/test_world_knowledge_round.py:349,356` (T3) | kwarg removido das duas construções dentro dos blocos `pytest.raises` que testavam as validações do próprio parâmetro |
| `tests/test_fase_g_validacao_integrada.py:1094` (T1) | kwarg removido da construção de `adopted` |
| `tests/test_fase_g_validacao_integrada.py:1109` (T1) | kwarg removido da construção sobre o banco já carimbado |

Produção: nenhum outro call site passava o flag (os outros dois
construtores em `src/` — `examples/run_a_to_b_population.py:589` e
`lab/storage_benchmark.py:52` — nunca o passaram). A docstring do teste
PINNED (`test_fase_g_validacao_integrada.py:1068`) continua a mencionar o
flag como registo histórico do comportamento fixado; a sua reescrita é da
Fase D, juntamente com a inversão das asserções.

### 1.4 `REGRAS_DO_PROJETO.md` — regra oficial de isolamento

Nova secção **§7 "Isolamento entre experimentos (namespace)"** (`:120-130`),
antes de "Como usar este documento". Nenhuma outra regra foi alterada.
Texto registado:

- **Regra exacta:** "Banco legado com histórico não pode receber experiment_id retroativamente; use um banco isolado."
- **O isolamento entre experimentos é uma invariante arquitetural**: o
  conhecimento, o histórico e as mensagens de um experimento nunca podem ser
  servidos como conhecimento de outro experimento, nem por abertura directa
  nem pelo fluxo gerenciado (`CoreService`).
- **Não existe exceção automática de adoção legada**: nenhum parâmetro, flag,
  configuração ou variável de ambiente no fluxo gerenciado dispensa esta
  regra. Uma eventual migração explícita futura seria uma ferramenta de
  operador separada, fora do fluxo gerenciado, com proveniência declarada e
  registo — nunca adoção silenciosa na abertura.
- Banco já carimbado só abre com o mesmo `experiment_id`; banco legado sem
  histórico pode ser carimbado (política aditiva); a rejeição não destrói
  dados (o arquivo fica intacto; o operador pode movê-lo para fora do
  diretório do experimento ou apagá-lo para começar limpo).

Antes desta fase, o documento tinha **0 ocorrências** de `namespace` /
`experiment_id` / `isolamento` (constatado na Fase B §6.1); agora tem a
regra registada.

**Não feito nesta fase (fora do âmbito definido):** a anotação do módulo
00-26 (`audit-notes/module-00-26-managed-world-knowledge-experiment-namespace.md:17`)
e do MASTER-PLAN §568 (divergência D5 / decisão D-1) com a resolução pelo
fecho — ficam para as fases documentais seguintes (Fase H), como previsto
na Fase B §11.

## 2. Prova de ausência do flag

Executado após as edições, neste worktree:

```
$ grep -rn "allow_legacy_namespace_adoption" src/ --include="*.py"
(exit 1 — 0 ocorrências)
```

**0 ocorrências em `src/`** — o nome desapareceu do código de produção:
nem parâmetro, nem validações, nem atributo, nem leitura de decisão, nem
`True` hard-coded. A única ocorrência restante em `tests/*.py` é a docstring
do teste PINNED (`test_fase_g_validacao_integrada.py:1068`), que não é código
executável e será reescrita na Fase D. As ocorrências restantes em
`audit-notes/` e `docs/forense-12x12/f3-17-dossie/` são registos históricos
da regressão e do dossiê — não são código e não reabrem o bypass.

Outras verificações de ausência de bypass alternativo (Fase B §8.5):

- `grep -rn "WorldKnowledgeMemory(" src/` → exactamente **3 construções**
  (`service/core_service.py:981`, `examples/run_a_to_b_population.py:589`,
  `lab/storage_benchmark.py:52`), nenhuma com adoção — a do `CoreService`
  sem o kwarg.
- `grep -rn "INSERT INTO world_knowledge_metadata" src/` → só o `INSERT`
  canónico de `experiment_id` (`world_knowledge.py:218`, caso sem histórico)
  e o `INSERT` de `schema_version` (`:896`, inicialização de esquema, não
  é namespace). Nenhum outro ponto escreve `experiment_id` em
  `world_knowledge_metadata`.
- Passar o kwarg agora levanta `TypeError` (verificado na sonda §5, item 6):
  `WorldKnowledgeMemory.__init__() got an unexpected keyword argument
  'allow_legacy_namespace_adoption'` — qualquer chamador futuro que tente
  reabrir o bypass falha ruidosamente em vez de silenciosamente.

## 3. Matriz de comportamento implementada

`_new_session` é o único ponto de abertura gerenciada; `create` e `resume`
partilham a matriz (a verificação é por abertura, não por verbo da API).
Verificada por sonda executada nesta fase (ver §5) e pelos testes
existentes que continuam verdes (ver §6):

| Estado do banco `runs/<exp>/world-knowledge.sqlite3` | `experiments.create` | `experiments.resume` |
|---|---|---|
| Inexistente | Cria novo, carimba com o `experiment_id` — sem alteração | Cria novo e carimba — sem alteração |
| Carimbado com o **mesmo** experimento | Reabre normalmente — sem alteração (retomada legítima preservada, sem perda de dados) | Idem — sem alteração |
| Carimbado com **outro** experimento | `ValueError` "já pertence a outro experimento" — sem alteração (já recusado mesmo com o flag) | Idem — sem alteração |
| Legado **sem histórico** (tabelas vazias) | Adota (carimba) — sem alteração; política aditiva preservada (módulo 00-05) | Idem — sem alteração |
| Legado **com histórico**, sem carimbo | **`ValueError` com a mensagem do §4** — antes: adoção silenciosa | **Idem** — antes: adoção silenciosa |

**Retomada legítima preservada:** um experimento criado e executado pelo
`CoreService` actual já tem o banco carimbado com o seu `experiment_id`
(o create carimba na primeira abertura); a retomada reabre o mesmo carimbo
e não é afectada. A única retomada que passa a falhar é a de um run cujo
banco nunca foi carimbado e tem histórico — exactamente o caso que a regra
proíbe.

## 4. Texto do erro de rejeição

Mensagem completa, levantada por `_ensure_experiment_namespace`
(`world_knowledge.py:207-218`), para os casos "main" e "chat" (o caminho
incluído é o do banco em causa, via `self._kind_path(kind)`):

> Banco legado com histórico não pode receber experiment_id retroativamente;
> use um banco isolado. Arquivo: `<caminho do banco>`. Para começar limpo,
> mova este banco para fora do diretório do experimento ou apague-o; não há
> migração automática de bancos legados — uma migração explícita futura, se
> existir, será uma ferramenta de operador separada, fora do fluxo gerenciado.

Propriedades verificadas:

- **Prefixo estável:** a mensagem começa exactamente com o texto canónico
  anterior ("Banco legado com histórico não pode receber experiment_id
  retroativamente; use um banco isolado."), citado em documentos e casado
  por testes com `match="retroativamente"` — esses testes continuam a casar
  (ver §6: os testes de rejeição existentes passam).
- **Remediação instruída:** as duas opções imediatas (mover o banco para
  fora de `runs/<id>/` ou apagá-lo para começar limpo) e a indicação de que
  não há migração automática; uma migração explícita futura, se existir,
  será ferramenta de operador separada (contrato da Fase B §8.3, D-B3/D-B5).
- **Sem vazamento de conteúdo:** a mensagem inclui apenas o caminho do
  arquivo — nenhum conteúdo, mensagem, célula ou payload do banco.
- No fluxo gerenciado, o `ValueError` chega ao chamador como resposta JSON
  `{"ok": False, "error": {"type": "ValueError", "message": ...}}`
  (`handle`/`handle_json`, `core_service.py:173-200`) — verificado na
  execução do T4 (§6).

## 5. Sonda da matriz (execução directa, `/tmp/fase_c_matriz_probe.py`)

Ambiente: `~/workspace/nlg-musa-venv/bin/python`, `PYTHONPATH=src`,
neste worktree após as edições. Resultado (6/6):

1. Banco inexistente → cria e carimba: **OK**
2. Mesmo experimento → reabre: **OK**
3. Outro experimento → rejeitado ("Banco de conhecimento já pertence a outro experimento…"): **OK**
4. Legado sem histórico → carimbado (`('exp-c',)` em `world_knowledge_metadata`): **OK**
5. Legado com histórico → rejeitado, prefixo estável, **sem carimbo**
   gravado (consulta SQL confirma `experiment_id` ausente após a rejeição):
   **OK**
6. Kwarg removido → `TypeError: WorldKnowledgeMemory.__init__() got an
   unexpected keyword argument 'allow_legacy_namespace_adoption'`: **OK**

## 6. Resultados dos testes afectados (linha de base para a Fase D)

Ambiente: `~/workspace/nlg-musa-venv/bin/pytest` (pytest 9.2.0, Python
3.12.3), `PYTHONPATH=src`, neste worktree após as edições. A suíte completa
**não** foi rodada nesta fase (é a Fase H).

### 6.1 `tests/test_world_knowledge_round.py` + `tests/test_musa_cross_experiment_memory.py`

**2 failed, 22 passed em 4,70 s.** Falhas esperadas (asserções desatualizadas,
a inverter na Fase D):

- **T2 — `test_legacy_world_knowledge_history_requires_explicit_adoption`
  (`test_world_knowledge_round.py:313`):** agora levanta o `ValueError` com
  a nova mensagem na tentativa de adoção (antes: a adoção com o flag era o
  comportamento afirmado). A inversão passa a afirmar a rejeição e a
  ausência de carimbo.
- **T3 — `test_legacy_namespace_adoption_requires_explicit_single_database_context`
  (`test_world_knowledge_round.py:346`):** `Failed: DID NOT RAISE ValueError`
  — as duas validações que testava eram do parâmetro removido (D-B2). A
  Fase D remove-o/reescreve-o (por exemplo, teste de que o construtor já
  não aceita o kwarg, `TypeError`).

Passam, entre outros: `test_world_knowledge_namespace_is_enforced_on_reopen`
(`:303`, namespace imposto na reabertura) e todos os testes de
`test_musa_cross_experiment_memory.py` (incl. `:82`, legado não ganha
namespace) — **T8 confirmado: os testes da regra não mudam.**

### 6.2 `tests/test_core_service.py` + `tests/test_fase_g_validacao_integrada.py`

**2 failed, 41 passed em 52,61 s.** Falhas esperadas (asserções desatualizadas,
a inverter na Fase D):

- **T4 — `test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace`
  (`test_core_service.py:215`, regressão do módulo 00-26):**
  `experiments.create` sobre o banco legado pré-semeado devolve agora
  `{"ok": False, "error": {"type": "ValueError", "message": "Banco legado
  com histórico não pode receber experiment_id retroativamente; use um banco
  isolado. Arquivo: …/runs/world-knowledge-exp-a/world-knowledge.sqlite3. …"}}`
  — exactamente o comportamento que a inversão vai afirmar (create recusa,
  banco fica sem carimbo; resume idem).
- **T1 — `test_f317_legacy_namespace_adoption_bypass_still_open_PINNED`
  (`test_fase_g_validacao_integrada.py:1062`):** levanta agora o `ValueError`
  com a nova mensagem na tentativa de adoção com o flag removido (antes: o
  banco era re-carimbado e o histórico ficava legível). A inversão renomeia
  o teste (deixa de ser PINNED do bypass aberto) e afirma a recusa; o limite
  (banco carimbado recusado) mantém-se.

### 6.3 Linha de base total dos ficheiros afectados

| Ficheiro | Passaram | Falharam (esperado) |
|---|---|---|
| `tests/test_world_knowledge_round.py` + `tests/test_musa_cross_experiment_memory.py` | 22 | 2 (T2, T3) |
| `tests/test_core_service.py` + `tests/test_fase_g_validacao_integrada.py` | 41 | 2 (T4, T1) |
| **Total** | **63** | **4 — exactamente T1–T4** |

Nenhuma outra falha apareceu nos ficheiros afectados: não há regressão
fora dos 4 testes cuja inversão é o trabalho da Fase D.

## 7. Âmbito respeitado

- **Não alteradas:** regras de aprendizagem, exploração, pontuação, herança
  ou evolução. Nenhum ficheiro desses domínios foi tocado.
- **Bancos-irmãos confirmados fechados (sem alteração):**
  `CollectiveMemory` usa o helper partilhado sem válvula
  (`collective_memory.py:776`, `ensure_experiment_namespace`);
  `PopulationMemoryManager` rejeita incondicionalmente com histórico
  (`population_memory.py:710-724`, `if has_history: raise ValueError(...)`);
  `CollectiveExperienceDeposit` usa o helper partilhado
  (`experience_deposit.py:71`). Continuam a falhar fechado, como antes.
- **Sem migração construída** (D-B3): apenas rejeição com erro claro +
  instrução. Nenhuma nova exceção automática com outro nome foi criada.
- **Sem merge, sem alteração da main, sem reescrita de histórico.**
  `git diff --stat` desta fase: 5 ficheiros — `REGRAS_DO_PROJETO.md`,
  `src/neural_link_game/memory/world_knowledge.py`,
  `src/neural_link_game/service/core_service.py`,
  `tests/test_fase_g_validacao_integrada.py`,
  `tests/test_world_knowledge_round.py` (20 inserções, 23 remoções).

## 8. Limitações e riscos

1. **Contaminação histórica continua sem delimitação por execução.** O
   fecho impede adoções futuras; não desfaz adoções já ocorridas nem prova
   que nenhuma ocorreu em runs anteriores. O teste de contaminação (T7)
   continua pendente para as fases seguintes.
2. **Inventário de runs legados desconhecido.** `runs/` é artefacto local,
   fora do repo. Se existirem projectos locais com bancos gerenciados
   anteriores sem marcador e com histórico, o primeiro create/resume após
   o fecho falha com `ValueError` — comportamento correcto pela regra, mas
   uma quebra de compatibilidade para quem dependia da adoção silenciosa.
   A mensagem com remediação (§4) é a mitigação; não há como inventariar
   esses bancos a partir do repo.
3. **Suíte completa não rodada nesta fase** (Fase H): os resultados do §6
   cobrem apenas os ficheiros directamente afectados. É possível que outros
   ficheiros de teste dependam indirectamente do comportamento antigo (por
   exemplo, via `CoreService` sobre bancos pré-semeados) — a Fase H dirá.
4. **"Invariante 3" continua sem definição localizada** (lacuna herdada da
   Fase B §6.2) e **F2-13 continua PARCIAL** — o fecho da F3.17 não fecha o
   item F2-13 por si só.
5. **Anotações documentais pendentes:** módulo 00-26 e MASTER-PLAN §568
   (D5/D-1) ainda descrevem a exceção como vigente; a sua actualização ficou
   para as fases documentais seguintes (ver §1.4).
6. **Quebra de compatibilidade externa deliberada:** código fora do repo
   que passasse `allow_legacy_namespace_adoption=` (kwarg keyword-only)
   passa a levantar `TypeError`. Nenhum chamador conhecido em repo; é a
   consequência pretendida de D-B2 (a superfície de bypass deixa de existir
   em vez de ficar adormecida com default `False`).

## 9. Conclusão

**A Fase C está implementada.** D-B1 e D-B2 executados exactamente como
desenhado na Fase B; o flag não existe mais em `src/` (grep: 0 ocorrências);
a matriz de comportamento da Fase B §8.2 está implementada e verificada por
sonda executada (6/6); a regra oficial está registada em
`REGRAS_DO_PROJETO.md` §7; os testes afectados dão a linha de base esperada
para a Fase D — **63 passaram, 4 falharam, e as 4 falhas são exactamente
T1–T4, por asserção desatualizada**. As Fases D/E podem começar: o trabalho
delas é inverter T1–T4, acrescentar T5–T6 (resume directo sobre legado;
create pré-semeado se não ficar coberto por T4) e delimitar/executar T7
(contaminação).
