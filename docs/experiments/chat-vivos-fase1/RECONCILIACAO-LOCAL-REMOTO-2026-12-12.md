# Reconciliação local vs remoto — passo zero do ataque às pendências

**Data:** 2026-12-12
**Branch:** `fix/chat-vivos-2026-12-10`
**Comando:** `git fetch origin` seguido de comparação de árvores.

## Estado verificado

| | HEAD | Descrição |
|---|---|---|
| Local | `ec1cc416` | `docs(coorte): investigar travamento da coorte com pop >= 2 (GENERATIONS nunca completa)` |
| Remoto | `b9498b81` | `C (A1+B) + B1 (D3) + investigação da coorte — lote 2/2 (snapshot local ec1cc416)` |
| Remoto anterior | `ffac4fde` | `C (A1+B) + B1 (D3) + investigação da coorte — lote 1/2 (snapshot local ec1cc416)` |

Contagens: 60 commits só no local, 8 só no remoto. O remoto é uma
reescrita em snapshots (lotes) do histórico local: a base remota antes dos
lotes é `a9cd7cc3` (merge da PR #26), e os lotes re-aplicam o trabalho local
em poucos commits grandes, com mensagens "snapshot local <HEAD>".

## Comparação de árvores (não só de HEADs)

```
git diff HEAD origin/fix/chat-vivos-2026-12-10
```

Resultado: **conteúdo idêntico, exceto o modo de um ficheiro**:

```
diff --git a/scripts/snapshot_test_round.sh b/scripts/snapshot_test_round.sh
old mode 100755
new mode 100644
```

Ou seja: o snapshot remoto `ffac4fde`/`b9498b81` equivale ao local
`ec1cc416` em conteúdo; a única divergência é a perda do bit executável
de `scripts/snapshot_test_round.sh` no snapshot (local 100755, remoto
100644). Nenhum ficheiro de código, teste, documento ou regra difere.

## Decisão de base (coordenador)

- **Trabalhar a partir do local `ec1cc416`**, que preserva o histórico
  completo (60 commits) e o bit executável correto.
- **Não fazer merge** do remoto: um merge criaria um commit de junção
  entre duas histórias do mesmo conteúdo e duplicaria a divergência.
- **Não fazer reset nem force push:** nada a reescrever; a história
  local é a canónica e o remoto já a espelha em conteúdo.
- **Não fazer push** neste ataque (ordem permanente: nada sobe sem
  aprovação expressa de Alexandre).
- A perda do bit executável no snapshot remoto fica registada aqui; se
  um futuro push for autorizado a partir do local, o bit volta ao
  remoto por si só. Não é um problema de código nem bloqueia nada
  (o script é invocado via `bash`, não por execução direta, nos
  fluxos conhecidos).

## Verificação posterior

Antes da suíte completa final, re-confirmar com `git diff` contra o
remoto que o trabalho novo não introduziu divergência de conteúdo
acidental além dos commits locais novos.
