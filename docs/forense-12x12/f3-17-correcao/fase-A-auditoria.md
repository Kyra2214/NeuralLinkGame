# FASE A — Auditoria da branch e confirmação do dossiê (correção definitiva da F3.17)

**Missão:** correção definitiva da F3.17 (bypass de adoção retroativa de namespace
no `CoreService`, `allow_legacy_namespace_adoption=True`).
**Fase:** A — verificação e documentação. Nenhum código de produção foi alterado.
**Data:** 2026-12-09
**Repositório:** Kyra2214/NeuralLinkGame
**Branch de trabalho:** `fix/forense-12x12-implementacao-2026-12-09`
**Worktree:** `~/workspace/nlg-forense-fix`

## 1. SHAs verificados

| Ref | SHA esperado | SHA verificado | Resultado |
|---|---|---|---|
| Branch remota `origin/fix/forense-12x12-implementacao-2026-12-09` | `12435bd63bd2a566bbbe0b88117e8eefa306e0f4` | `12435bd63bd2a566bbbe0b88117e8eefa306e0f4` | ✅ igual |
| Main remota `origin/main` | `04fd932dcfd9976573c8bf5e314c8f8d6795e3bf` | `04fd932dcfd9976573c8bf5e314c8f8d6795e3bf` | ✅ igual |
| HEAD local do worktree (após alinhamento, ver §2) | `12435bd6` | `12435bd63bd2a566bbbe0b88117e8eefa306e0f4` | ✅ igual |
| Branch do experimento `origin/experiment/key-door-teleport-12x12-2026-12-09` | intacta, preservada | `5fb46f806cf603f89c353345ace5db3d0bfad500` | ✅ intacta |

Verificação feita com `git fetch origin` seguido de `git rev-parse` das três refs
e de `list_commits` via GitHub (o commit do topo da branch no GitHub é
`12435bd63bd2a566bbbe0b88117e8eefa306e0f4`,
"docs(forense-12x12): dossiê de revisão para fechamento da F3.17 (contrato,
implementação, testes e compatibilidade)", autor/committer Kyra2214,
2026-12-09T21:52:27Z).

## 2. Estado do worktree antes e depois do alinhamento

**Antes:** o worktree estava em `9b8b96d7` (fase G), com
`docs/forense-12x12/f3-17-dossie/` ainda untracked — ou seja, 1 commit atrás
do HEAD remoto (`12435bd6`, o dossiê). O `git status` mostrava apenas essa
pasta untracked; nenhum outro arquivo modificado, em stage ou deletado.

**Alinhamento:** as 4 cópias untracked foram conferidas byte a byte contra os
blobs remotos (ver §4) e contra as cópias de segurança em
`~/workspace/f3-17-dossie-fechamento-2026-12-09/` (sha256 idênticos); só então
foram removidas e o branch local foi avançado com
`git merge --ff-only origin/fix/forense-12x12-implementacao-2026-12-09`
(fast-forward `9b8b96d7..12435bd6`, 4 arquivos, +1.772 linhas, sem conflitos).

**Depois:** `git status --short` vazio (worktree limpo), HEAD local =
`12435bd63bd2a566bbbe0b88117e8eefa306e0f4`, igual ao remoto.

## 3. Histórico da branch

`git log --oneline origin/main..origin/fix/forense-12x12-implementacao-2026-12-09`
— 8 commits à frente da main `04fd932d`:

| SHA | Mensagem |
|---|---|
| `7e32b9ff` | fix(forense-12x12): ciclo de vida após morte, tolerância de coleta e identidade canônica de descoberta (fase A) |
| `ff53fab2` | fix(forense-12x12): tabela oficial de pontuação e correção de fitness/seleção (fase B) |
| `b1b0109e` | fix(forense-12x12): aprendizagem durante a vida — memória como contexto da decisão (fase C) |
| `c751ac48` | fix(forense-12x12): memória coletiva e herança de conhecimento validado (fase D) |
| `bc6c2fb6` | fix(forense-12x12): descoberta de B, semântica chave/porta e teleporte aprendível (fase E) |
| `dcd7aed7` | fix(forense-12x12): persistência durável e desempenho SQLite (fase F) |
| `9b8b96d7` | fix(forense-12x12): validacao integrada em camadas e correcao do funil da missao (fase G) |
| `12435bd6` | docs(forense-12x12): dossiê de revisão para fechamento da F3.17 (contrato, implementação, testes e compatibilidade) |

**Diff contra a main:** `git diff --stat origin/main...HEAD` →
**67 arquivos, +13.807 / −254 linhas.**
Inclui as 4 fases de documentação (`docs/forense-12x12/fase-A…G`), os 4
arquivos do dossiê F3.17, código em `src/neural_link_game/` (domínio, engine,
evolução, memória, persistência, serviço) e testes das fases A–G mais ajustes
em testes Musa existentes. Nenhum arquivo fora do escopo da missão
forense-12x12 aparece no diff.

## 4. Confirmação do dossiê (byte a byte)

Os 4 arquivos em `docs/forense-12x12/f3-17-dossie/` foram conferidos por três
vias independentes, todas concordantes:

1. `git ls-tree -r 12435bd6` (blobs do commit remoto, após `git fetch`);
2. `git hash-object` das cópias locais do worktree;
3. `get_file_contents` no GitHub (branch
   `fix/forense-12x12-implementacao-2026-12-09`), que devolveu o blob SHA de
   cada arquivo — idêntico ao `ls-tree`;
4. `sha256sum` das cópias em `~/workspace/f3-17-dossie-fechamento-2026-12-09/`
   — idênticos aos do worktree.

| Arquivo | Tamanho (bytes) | Blob SHA (GitHub = local) | sha256 local | Resultado |
|---|---|---|---|---|
| `F3-17-DOSSIE.md` | 43.924 | `3974a4506b450fd418fc023d99898fb9b1dc7939` | `16295809a18dc096fd5442d26167d4edea22fe6a28c064f1602311a2e8615be7` | ✅ |
| `evidencia-contrato.md` | 28.198 | `6997da630216aa2703f634185667b06d981c5959` | `4dc2ba591f34469922c25f31b680d2568864ed355c02f6c38bb28fea65ff6c91` | ✅ |
| `evidencia-implementacao.md` | 19.575 | `e81bbd4c61d5f73b24248cbc33b6451f8071b577` | `e1a78be18a352e40b6c0c2fc5e48ad1948f47be968eb5289d39e07667111e166` | ✅ |
| `evidencia-testes-reproducao.md` | 17.077 | `96172699b5384f0e0d298cbf880834b2b8167f32` | `4454e6e6e8607e2ac97484086d3d06e7743dcef52375f3fd5bfec2e798f3ecb4` | ✅ |

O dossiê existe no GitHub, no HEAD da branch, com tamanhos e conteúdos
idênticos às cópias locais. Premissa do dossiê registrada em
`F3-17-DOSSIE.md:4`: a base de verificação do dossiê é o HEAD `9b8b96d7`
(base main `04fd932d`); o dossiê em si foi publicado como o commit seguinte,
`12435bd6`, sem alteração de código.

## 5. Branch do experimento preservada

`origin/experiment/key-door-teleport-12x12-2026-12-09` está intacta em
`5fb46f806cf603f89c353345ace5db3d0bfad500`:

| SHA | Data | Mensagem |
|---|---|---|
| `04fd932d` | 2026-12-09 | Merge branch 'fix/musa-comparative-findings-2026-12-08' into main (base) |
| `e9843de9` | 2026-12-09 | experiment: 12x12 key-door-teleport scenario, partial run 21/35 generations (seed 7, life 550) + motor investigation + final report in Portuguese |
| `5fb46f80` | 2026-12-09 | docs(experiment): forensic post-experiment investigation 12x12 (10 fronts + consolidated report) |

Nenhum commit novo, nenhuma reescrita, nenhum push para essa branch nesta
fase. O histórico do experimento não foi tocado.

## 6. Pontos de partida da correção no código atual da branch

Apenas localização e citação (`arquivo:linha`, relativos à raiz do repo, HEAD
`12435bd6`). Nenhum arquivo de produção foi alterado nesta fase.

### 6.1 Flag `allow_legacy_namespace_adoption`

- `src/neural_link_game/memory/world_knowledge.py:130` — parâmetro
  `allow_legacy_namespace_adoption: bool = False` em
  `WorldKnowledgeMemory.__init__` (validação de tipo em `:134–135`; exige
  `experiment_id` explícito em `:136–139`; guarda em `:157–163`).
- `src/neural_link_game/memory/world_knowledge.py:199–222` —
  `_ensure_experiment_namespace`: com histórico e sem o flag, recusa com
  `ValueError` ("Banco legado com histórico não pode receber experiment_id
  retroativamente; use um banco isolado.") — a regra existe; o flag é o
  bypass (`:222`: `if has_history and not self.allow_legacy_namespace_adoption`).
- `src/neural_link_game/service/core_service.py:984` — o bypass no fluxo
  gerido: `_new_session` constrói `WorldKnowledgeMemory(...,
  allow_legacy_namespace_adoption=True)` (literal hard-coded).

### 6.2 Chamadores de `_new_session` (o bypass vale em create E resume)

- `src/neural_link_game/service/core_service.py:585` —
  `_experiments_create`, chama `_new_session` em `:614`.
- `src/neural_link_game/service/core_service.py:850` —
  `_experiments_resume`, chama `_new_session` em `:909`.
- Definição: `src/neural_link_game/service/core_service.py:974`
  (`def _new_session`).

Isto confirma a premissa corrigida do dossiê registrada na missão: o bypass
também acontece em `experiments.create`, não só em `resume` — ambos os
caminhos passam pelo mesmo `_new_session` com o flag ligado.

### 6.3 Validação de namespace (sem bypass)

- `src/neural_link_game/memory/experiment_namespace.py` (2.271 bytes) —
  `validate_experiment_id` (`:20`) e `ensure_experiment_namespace` (`:27`),
  que **não** tem parâmetro de adoção legada: com histórico, a marcação
  retroativa é sempre recusada (`:66–71`, "Banco legado com histórico não
  pode receber experiment_id retroativamente").

### 6.4 Teste PINNED da F3.17

- `tests/test_fase_g_validacao_integrada.py:1062` —
  `test_f317_legacy_namespace_adoption_bypass_still_open_PINNED`. O teste
  fixa o comportamento atual (bypass aberto): banco legado sem carimbo
  re-etiquetado com o flag serve o histórico antigo como se fosse do novo
  experimento; banco já carimbado com outro experimento é recusado mesmo
  com o flag. O docstring (`:1063–1081`) declara que fechar a F3.17 =
  remover o flag do `CoreService` e **inverter as asserções COM FLAG**
  deste teste. Referência interna ao bypass: `core_service.py:984`.

## 7. Discrepâncias encontradas

| # | Discrepância | Gravidade | Ação |
|---|---|---|---|
| D-1 | **Caminho do CoreService divergente do enunciado da missão.** O enunciado cita `src/neural_link_game/core/core_service.py`; esse caminho **não existe**. O arquivo real é `src/neural_link_game/service/core_service.py` (o flag está em `:984`). | Baixa — correção de referência, não bloqueia. | Registrar aqui; a Fase B deve usar o caminho real `service/`. |
| D-2 | **Worktree 1 commit atrás do HEAD remoto no início da fase**, com o dossiê ainda untracked (HEAD local `9b8b96d7` vs remoto `12435bd6`). | Baixa — esperado pelo enunciado ("traga-o para o HEAD da branch") e resolvido sem conflito. | Fast-forward `9b8b96d7..12435bd6` após conferência byte a byte das cópias untracked (ver §2 e §4). |
| D-3 | **pytest indisponível nesta VM** (`python3 -m pytest`: `No module named pytest`; nenhum venv ou binário pytest localizado). O teste PINNED foi localizado e lido, **não executado aqui**. | Baixa — não é exigência desta fase; a suíte completa (2.962 testes, 0 falhas) foi verificada no trabalho da fase G, noutro ambiente. | A Fase B deve executar a suíte no ambiente com pytest antes de declarar qualquer resultado de teste. |

**Nenhuma outra discrepância:** SHAs da branch e da main conferem, dossiê
completo e idêntico no GitHub, diff contra a main dentro do escopo, experimento
preservado, worktree limpo ao fim, todos os pontos de partida localizados.

## 8. Comandos executados (resumo)

```text
git fetch origin
git rev-parse HEAD                                    # 9b8b96d7 (antes) / 12435bd6 (depois)
git rev-parse origin/fix/forense-12x12-implementacao-2026-12-09   # 12435bd63bd2a566bbbe0b88117e8eefa306e0f4
git rev-parse origin/main                             # 04fd932dcfd9976573c8bf5e314c8f8d6795e3bf
git rev-parse origin/experiment/key-door-teleport-12x12-2026-12-09  # 5fb46f806cf603f89c353345ace5db3d0bfad500
git status --short                                    # só docs/forense-12x12/f3-17-dossie/ untracked; vazio após o alinhamento
git log --oneline origin/main..origin/fix/forense-12x12-implementacao-2026-12-09  # 8 commits
git diff --stat origin/main...HEAD                     # 67 arquivos, +13807 / -254
git ls-tree -r 12435bd6 -- docs/forense-12x12/f3-17-dossie/
git hash-object docs/forense-12x12/f3-17-dossie/*     # blob SHAs = ls-tree
sha256sum docs/forense-12x12/f3-17-dossie/* ~/workspace/f3-17-dossie-fechamento-2026-12-09/*
github call-read-tool get_file_contents (4 arquivos do dossiê, branch fix/...)   # blob SHAs = locais
github call-read-tool list_commits (branch fix/..., 10)                            # topo = 12435bd6
grep -rn allow_legacy_namespace_adoption src/          # world_knowledge.py + service/core_service.py:984
grep -n "_new_session|def create_experiment|def resume_experiment" src/neural_link_game/service/core_service.py
grep -n -i "PINNED|F3.17" tests/test_fase_g_validacao_integrada.py
git merge --ff-only origin/fix/forense-12x12-implementacao-2026-12-09   # 9b8b96d7..12435bd6
```

## 9. Conclusão

**Ponto de partida confirmado para a Fase B.** Branch e main nos SHAs
esperados, dossiê completo e byte a byte idêntico no GitHub, experimento
preservado, worktree limpo em `12435bd6`, e todos os pontos de partida da
correção localizados: o flag em
`src/neural_link_game/service/core_service.py:984` (caminho real `service/`,
não `core/`), a regra e o bypass em
`src/neural_link_game/memory/world_knowledge.py:130,199–222`, a validação sem
bypass em `src/neural_link_game/memory/experiment_namespace.py:27`, os dois
chamadores do bypass (`_experiments_create:614` e `_experiments_resume:909`
via `_new_session:974`), e o teste PINNED a inverter em
`tests/test_fase_g_validacao_integrada.py:1062`.

Ressalvas para a Fase B: usar o caminho real `service/core_service.py`
(D-1); executar os testes num ambiente com pytest, pois esta VM não o tem
(D-3). Nenhum merge à main foi feito nem autorizado nesta fase.
