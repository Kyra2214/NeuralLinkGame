# Testes — como rodar (NeuralLinkGame, branch `fix/chat-vivos-2026-12-10`)

## O comando padrão

```bash
TMPDIR=~/tmp-nlg PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/python -m pytest -q -p no:cacheprovider
```

- **O python do sistema não tem pytest** — usar sempre o venv
  `~/workspace/nlg-musa-venv`.
- `-p no:cacheprovider`: sem cache entre rodadas (nenhum estado misturando
  commits).
- `PYTHONPATH=src`: nunca usar install editável apontando para o HEAD —
  o `git stash`/`bisect` com install editável lê o HEAD e invalida a
  comparação (armadilha registrada na onda C-B6).

## TMPDIR=~/tmp-nlg — padrão documentado (não convenção oral)

`/tmp` é um tmpfs de **512 MB**. A suíte completa escreve **~2,5 GB** de
SQLite local por rodada (~1,4 banco por teste, dezenas de transações por
teste; medido na auditoria §5: subconjunto de 32 testes escreveu 3,9 MB
em 44 `*.sqlite3`). Sem `TMPDIR` redirecionado, a suíte **não cabe** no
`/tmp` e falha por falta de espaço — não por falha de teste.

`~/tmp-nlg` vive num btrfs com espaço livre (116 GB livres na medição da
auditoria). **Toda** rodada de testes — parcial ou completa — roda com
`TMPDIR=~/tmp-nlg`. O diretório pode ser limpo entre rodadas; nada de
experimento vive nele (dados de experimento vivem no diretório durável
do experimento, REGRAS §6 — nunca em temporário).

## Snapshot por rodada — a fonte de verdade é o commit git

Não existe banco remoto consultado pelos testes (auditoria §5: zero
imports de rede em `src/`/`tests/`/`scripts/`; strace com 0 syscalls
`AF_INET`/`AF_INET6`; **consultas remotas por rodada: 0**). Por isso o
"snapshot" de uma rodada é do **estado do repositório no commit**:

```bash
scripts/snapshot_test_round.sh --round-name onda2-medicao
```

O script (`scripts/snapshot_test_round.sh`):

1. Identifica o commit exato validado (HEAD) e regista branch, data e
   estado da árvore (a rodada exige árvore limpa, salvo `--allow-dirty`,
   que regista os ficheiros sujos no manifesto).
2. Cria um snapshot local consistente daquele commit (`git archive HEAD`,
   sem `.git`), numa estrutura isolada e **somente leitura**, com SHA-256
   do tarball para verificar integridade.
3. Roda os testes da rodada **exclusivamente contra o snapshot**
   (`cwd` = snapshot, `PYTHONPATH=<snapshot>/src`,
   `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider`,
   `TMPDIR=~/tmp-nlg`).
4. Regista o manifesto `<base>/<round>-<shortsha>.MANIFESTO-RODADA.json`:
   commit, integridade (hash re-verificado), tamanho e nº de ficheiros do
   snapshot, tempos (criação e testes), resumo dos resultados e
   `remote_queries_before = 0`, `remote_queries_after = 0`.

Snapshots vivem em `~/workspace/nlg-test-snapshots/` (fora do repo; não
são commitados). Para remover um: `chmod -R u+w <snapshot> && rm -rf
<snapshot> <snapshot>.tar <snapshot>.MANIFESTO-RODADA.json`.

## Comparar com a fonte de verdade

Quando for preciso comparar um resultado com a fonte de verdade, a
comparação é contra o **commit registado no manifesto** (não contra um
banco): re-criar o tarball com `git archive <commit>` e comparar o
SHA-256 com o do manifesto; ou rodar os mesmos testes no worktree
naquele commit e comparar os resumos. O manifesto guarda tudo o que é
preciso para reproduzir a rodada.

## Falhas pré-existentes conhecidas (não corrigir sem decisão)

- 4 testes cooperativos com `ValueError` (`input_size`).
- `test_small_inherited_brain_is_expanded_to_the_current_sizes`
  (`tests/test_brain_upgrade.py:181`).

Ver o relatório da onda para o estado exato em cada HEAD. Falhas novas
causadas por uma onda de correção são regressão e devem ser investigadas
(`git stash`/`bisect` com `PYTHONPATH=<worktree>/src`) antes de declarar
a suíte verde.
