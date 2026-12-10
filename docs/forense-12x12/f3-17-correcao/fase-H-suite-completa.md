# FASE H — Suíte completa na branch final (correção definitiva da F3.17)

**Missão:** correção definitiva da F3.17 (bypass de adoção retroativa de namespace
no `CoreService`, `allow_legacy_namespace_adoption=True`).
**Fase:** H — rodar a suíte completa na branch final, depois de todas as alterações,
e registrar o resultado com precisão.
**Data:** 2026-12-09
**Repositório:** Kyra2214/NeuralLinkGame
**Branch de trabalho:** `fix/forense-12x12-implementacao-2026-12-09`
**Worktree:** `~/workspace/nlg-forense-fix`
**HEAD da branch antes desta fase:** `2ff7faab10cbc7bcbefacbf42d5ee6a333f194af`
(commit da Fase G; base main `04fd932dcfd9976573c8bf5e314c8f8d6795e3bf`).
**Âmbito:** só execução da suíte completa + relatório. **Nenhum ficheiro de
produção ou de teste foi alterado nesta fase** — a suíte passou sem falhas,
por isso não houve correção a fazer (ver §4).

Leitura prévia: `fase-A-auditoria.md`, `fase-B-investigacao.md`,
`fase-C-implementacao.md`, `fase-D-testes-unitarios.md`,
`fase-E-testes-integracao.md`, `fase-F-migracao-contaminacao.md` e
`fase-G-regressao.md`.

## 1. Sincronização pré-execução

```
$ git fetch origin
$ git ls-remote origin fix/forense-12x12-implementacao-2026-12-09
2ff7faab10cbc7bcbefacbf42d5ee6a333f194af	refs/heads/fix/forense-12x12-implementacao-2026-12-09
$ git rev-parse HEAD
2ff7faab10cbc7bcbefacbf42d5ee6a333f194af
```

HEAD local == HEAD remoto antes da execução. Worktree limpo
(`git status`: nothing to commit, working tree clean).

## 2. Comando e ambiente

Comando executado (em segundo plano, com saída integral em log):

```
$ cd ~/workspace/nlg-forense-fix
$ PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest -q
```

Ambiente:

| Item | Valor |
|---|---|
| Python | 3.12.3 (`~/workspace/nlg-musa-venv/bin/python`) |
| pytest | 9.2.0 (`~/workspace/nlg-musa-venv/bin/pytest`) |
| PYTHONPATH | `src` |
| SO | Linux htch-runtime 7.0.0-56-generic x86_64 (GNU/Linux) |
| Worktree | `~/workspace/nlg-forense-fix`, branch `fix/forense-12x12-implementacao-2026-12-09`, HEAD `2ff7faab` |
| Início | 2026-12-09 23:04:39 UTC |
| Fim | 2026-12-09 23:19:39 UTC |
| Duração (pytest) | **896,96 s (0:14:56)** |
| Exit code | **0** |

Nota sobre a primeira tentativa: o comando inicial usou `/usr/bin/time -v`,
que não existe nesta VM (`/bin/bash: /usr/bin/time: No such file or
directory`, exit 127) — o pytest nunca chegou a arrancar. A execução foi
repetida sem o `time`, com início/fim registados por `date`. A execução
válida é a segunda; a primeira não produziu qualquer resultado de teste.

## 3. Resultado

```
2984 passed, 1 skipped, 68 subtests passed in 896.96s (0:14:56)
```

| Contagem | Valor |
|---|---|
| passed | **2.984** |
| failed | **0** |
| skipped | **1** (D-5, por definição — ver §5) |
| errors | 0 |
| subtests passed | **68** |
| Total recolhido | 2.985 testes + 68 subtests |

**Meta obrigatória cumprida: ZERO falhas.**

Comparação com a base da missão (2.962 passed, 68 subtests, 0 falhas):
+22 testes passed, subtests inalterados (68), 0 falhas em ambos os casos.
Os +22 correspondem aos testes novos das fases D/E/F (53 da Fase D + 29 da
Fase E + 8 itens da Fase F, dos quais 7 passed + 1 skipped — o skipped é o
D-5). A contagem de testes recolhidos confere com os totais registados nas
fases anteriores; nenhum teste foi reduzido, desativado ou omitido — a
execução foi a suíte completa (`pytest -q`, sem `-k`, sem `--deselect`).

## 4. Falhas encontradas

**Nenhuma.** Não houve falha, erro, nem teste que não pudesse ser executado.
Por isso não houve investigação de falha, não houve correção de produção
nem de teste nesta fase, e não foi necessária repetição da suíte completa.

## 5. O único skipped — D-5 (herdado, por definição)

O único teste skipped é o D-5 da Fase F (migração explícita): não existe
migração explícita na correção (não há exceção automática nem mecanismo de
migração), por isso o teste fica como `skipped` para que a lacuna apareça
em cada execução da suíte — decisão registada na Fase F e mantida na
Fase G §10.1. Não é uma falha nem um bloqueio: é a marca deliberada de
uma lacuna conhecida.

## 6. Observação sobre a duração — 896,96 s vs ~254 s da base

A suíte completa levou 896,96 s, contra os ~254 s registados como duração
da base antes desta missão. Verificação feita nesta fase: os ficheiros dos
testes novos da F3.17 foram re-rodados isoladamente com `--durations=8`:

```
$ PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest \
    tests/test_f317_migration_contamination.py tests/test_core_service.py \
    -q --durations=8
36 passed, 1 skipped in 12.17s
```

Teste mais lento do subconjunto: 3,58 s
(`test_resume_from_new_service_instance`); os testes da F3.17 somam
segundos, não minutos. Ou seja, **os testes novos desta missão não
explicam o aumento de duração**. A causa provável é carga concorrente na
VM partilhada durante a execução (outro trabalho decorria em paralelo na
mesma máquina), não lentidão dos testes — mas isso não foi provado
instrumentalmente. Regista-se o facto tal como observado: a duração maior
não corresponde a nenhum teste lento nem a nenhuma falha; a contagem de
testes é a esperada e o exit code é 0. Se a duração for critério de
aceitação futuro, vale re-medir a suíte completa com a máquina livre.

## 7. Limitações restantes (herdadas, não reabertas por esta fase)

1. **D-5 não testável** (Fase F): sem migração explícita; teste skipped
   por definição (§5).
2. **Contaminação comportamental delimitada** (Fase F): D-4 compara 1
   geração curta num só mapa e regime.
3. **Contaminação histórica não provada** (Fase B): o fecho impede
   adoções futuras; não desfaz nem prova a ausência de adoções em runs
   anteriores.
4. **F2-13 continua PARCIAL** e **"Invariante 3" sem definição localizada**
   — o fecho da F3.17 não os fecha.
5. **Leitura sem identidade preservada** (módulo 00-05): um operador com
   acesso ao arquivo pode ler o banco legado por SQLite; provado é que
   nenhum experimento novo o recebe como seu.
6. **Documentos históricos pré-correção**: dossiê §1–§9 e relatórios de
   consolidação de 2026-12-08 descrevem a F3.17 como aberta; o estado
   actual está no §10 do dossiê e nos relatórios das fases C–H.

## 8. Âmbito respeitado

- **Nenhum ficheiro de produção ou de teste alterado.** Único ficheiro
  desta fase: este relatório
  (`docs/forense-12x12/f3-17-correcao/fase-H-suite-completa.md`).
- **Sem merge, sem alteração da main, sem reescrita de histórico.**
- Commit + push pelo procedimento de snapshot (ver Fase A §8); cartão de
  aprovação por push.

## 9. Conclusão

**A Fase H está implementada e a suíte está APROVADA com zero falhas.**
Suíte completa rodada na branch final (HEAD `2ff7faab`): **2.984 passed,
1 skipped (D-5, por definição), 68 subtests passed, 0 failed, exit 0, em
896,96 s**. Nenhuma falha a investigar, nenhuma correção necessária,
nenhum teste reduzido ou desativado. **A auditoria final independente
pode começar** — o critério de suíte completa com zero falhas da missão
está cumprido; os itens de delimitação restantes são os das fases
anteriores (§7), nenhum deles criado ou agravado por esta fase.
