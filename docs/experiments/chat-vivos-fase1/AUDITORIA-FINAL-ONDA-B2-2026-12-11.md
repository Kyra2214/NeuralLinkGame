# AUDITORIA FINAL — Onda B2/C/B1 (PROTOCOLO DE EXECUÇÃO CONTÍNUA POR ETAPAS)

**Data:** 2026-12-11 (noite; suíte concluída 2026-12-11 ~22:00 UTC)
**Repositório:** Kyra2214/NeuralLinkGame
**Branch:** `fix/chat-vivos-2026-12-10`
**HEAD inicial da onda:** `1a0fb42f` (`docs(c): investigate inherited brain without interface options`)
**HEAD final:** o commit que adiciona este ficheiro (ver `git log -1`).
**Âmbito:** Etapas 1–5 do protocolo autorizado por Alexandre em 2026-12-11.
**Base de referência:** `AUDITORIA-GRUPOS-B-C-2026-12-11.md`,
`PREPARACAO-B1-2026-12-11.md`, `INVESTIGACAO-GRUPO-C-2026-12-11.md`.

## 1. Commits da sequência (revisados um a um)

Desde `6d53c55f` (Etapa A), 5 commits nesta onda — todos locais, sem push,
merge ou PR:

| Commit | Assunto | Verificação |
|---|---|---|
| `8d878b97` | `fix(cooperative): align codec guard with full brain input` | **Validado do zero nesta onda** (ver `VALIDACAO-B2-2026-12-11.md` §2–§3). Guarda correta; fórmula é a identidade da fábrica; `add_member` em paridade; mensagens com valores. |
| `4a3f864f` | `docs(b1): prepare fixture update and route-leak test design` | Só preparação; nada aplicado. Desenho **revalidado por sonda** no HEAD final (contrato 45; rota zero e idêntica nas 4 posições de B, t0 e t30) — ver `VERIFICACAO-C-B1-2026-12-11.md` §2. |
| `1a0fb42f` | `docs(c): investigate inherited brain without interface options` | Investigação **rechecada contra o código** no HEAD final: `assert` em `brain_upgrade.py:181`, fabricação de interface em `run_a_to_b_population.py:349`, `interface is None` em `test_musa_interface_contracts.py:210`, recusa em `individual.py:176` — tudo confirmado. |
| `bb1bf9f6` | `fix(episode): decide() lê extras depois do payload cooperativo` | **Novo nesta onda.** Causa raiz documentada em `VALIDACAO-B2-2026-12-11.md` §4: `decide()` ignorava `cooperative_output_size` e lia os extras no índice do payload. Correção mínima, comportamento-preservante sem codec anexado; 2 testes atualizados (1 renomeado para afirmar o comportamento corrigido, 1 estendido a dar passos). Nenhum outro teste dependia do `RuntimeError` antigo (grep em `src/` e `tests/`). |
| `46620180` | `docs(b2/c/b1): validação da guarda B2, verificação de C e revalidação de B1` | Relatórios desta onda; só documentação. |

**Diff acumulado desde `6d53c55f` (antes deste ficheiro):** 8 ficheiros,
+1.512/−7. Produção: só 2 ficheiros — `engine/population_runner.py`
(guarda, +39/−4) e `engine/episode.py` (`decide()`, +17/−3). Testes: 2
ficheiros novos/estendidos (+514). Documentação: 4 ficheiros (+949).
Nada mais foi tocado.

## 2. Contratos — sem alterações

- Nenhum contrato dimensional, layout de observação, semântica de
  partilha ou regra mudou. A guarda B2 **restaura** o contrato
  (47 = 35 + 12); o `decide()` **cumpre** a ordem de saídas da fábrica
  (ação + payload + extras).
- `REGRAS_DO_PROJETO.md`: intocado em toda a onda.
- `main`: intocada. Nenhum push, merge, PR ou branch nova.

## 3. Suíte completa no HEAD final (Etapa 4)

Comando (worktree, `TMPDIR=/home/hatch/tmp-nlg`, `PYTHONPATH=src`, venv
`~/workspace/nlg-musa-venv`):

```sh
python -m pytest -q -p no:cacheprovider
```

Log: `~/workspace/suite-b2-decisao-2026-12-11.log`

**Resultado: 3 failed, 3.159 passed, 1 skipped, 68 subtests passed,
em 5.567,57 s (1:32:47), EXIT=1. NÃO VERDE — e não declarado verde.**

| | Etapa A (`6d53c55f`) | Esta onda (HEAD final) | Δ |
|---|---|---|---|
| Passed | 3.141 | 3.159 | **+18** |
| Failed | 5 | 3 | **−2** |
| Errors | 0 | 0 | 0 |
| Skipped | 1 | 1 | 0 |

Aritmética do +18: 16 testes novos (14 de guarda + 2 no runner) + 2
testes B2 que estavam a falhar e agora passam. Exato, sem discrepância.

### 3.1 As 3 falhas restantes — todas por decisão pendente, nenhuma nova

| Teste | Erro (idêntico ao da auditoria) | Bloqueado por |
|---|---|---|
| `test_small_inherited_brain_is_expanded_to_the_current_sizes` (C-1) | `AssertionError` em `evolution/brain_upgrade.py:181` | Decisão C (A vs C) |
| `test_honest_mediated_producer_pattern_is_identical_across_goals` (B1-1) | `ValueError: Cérebro espera 25 entradas, mas o contrato fornece 45` em `domain/individual.py:151` | Decisão 4 / D3 |
| `test_temporal_channel_capacity_with_injected_goal` (B1-2) | Idem (25 vs 45) | Decisão 4 / D3 |

Nenhuma falha nova surgiu; nenhum teste que passava deixou de passar; os
3 erros são os mesmos modos de falha documentados na auditoria. O grupo A
continua resolvido e o grupo B2 está resolvido.

### 3.2 Testes direcionados (reconfirmação no HEAD final, antes da suíte)

`test_musa_cooperative_semantic_secrecy.py` +
`test_cooperative_population_runner.py` +
`test_cooperative_codec_guard.py`: **27 passed** (12,69 s).

### 3.3 Nota sobre outra suíte em paralelo

Durante esta onda correu em paralelo uma segunda suíte completa
(`~/workspace/suite-etapa-b2-2026-12-11.log`, "TENTATIVA 2", iniciada
20:20 UTC por outro agente) sobre o HEAD anterior `1a0fb42f`, sem a
correção do `decide()`. **Não foi usada como evidência** — os números
deste relatório são exclusivamente da suíte lançada por esta onda sobre
o HEAD final. A contenção de CPU (1,5 CPUs partilhadas) explica a
duração de 1:32:47, acima dos ~60 min da Etapa A.

## 4. Estado por grupo

| Grupo | Estado | Próximo passo |
|---|---|---|
| A (benchmarks) | Resolvido na Etapa A; continua verde | — |
| B2 (codec cooperativo) | **Resolvido e validado** (guarda + `decide()`) | — |
| B1 (dimensão mediada) | **Segurado, aguardando D3.** Desenho pronto, revalidado por sonda; fixture não aplicada | Executar PREPARACAO-B1 §5 quando D3 chegar |
| C (cérebro herdado sem interface) | **Segurado, aguardando decisão A vs C.** Investigação completa e verificada | Implementar a opção escolhida (+ âmbito `enable_*` + marcador de proveniência, se A1) |

## 5. Decisões pendentes (exatas, para Alexandre)

### 5.1 Decisão C — cérebro herdado sem interface

- **Opção A (recomendação técnica): expansão legada** — A1 (carimbar a
  interface de destino, com marcador `legacy_expansion` nos metadados)
  ou A2 (anexo com `allow_legacy_interface=True`, sem carimbo) — mais
  Opção B (`ValueError` explícito em `brain_upgrade.py:181` em vez do
  `assert` nu). Teste atual passa como está; ciclo continua.
- **Opção C: recusa explícita** em `_make_life`. Teste atual precisa de
  reescrita; com arquivo legado, o ciclo morre no primeiro nascimento
  sorteado de pai legado e reiniciar não resolve — exige migração do
  arquivo e/ou fallback (C+fallback, terceira decisão).
- **Âmbito a confirmar junto:** aplicar o mesmo ramo a
  `enable_spatial_chat_decision` / `enable_individual_learning` ou
  deixá-los latentes.

### 5.2 Decisão 4 / D3 — rota da chave até à porta

- **Variante 1 (código atual):** marco DOOR só por contacto sensorial
  próprio.
- **Variante 2:** partilha validada de marcos DOOR com guarda de
  adjacência a B.
- Sem D3, B1 não se finaliza. O cenário do teste mediado não muda em
  nenhuma variante (sonda: rota zero nas 4 posições de B).

## 6. Pendências restantes (além das 2 decisões)

1. Executar a checklist B1 (PREPARACAO-B1 §5) quando D3 chegar, incluindo
   o teste negativo de vazamento via rota com controlo positivo.
2. Implementar a opção C escolhida e re-rodar o conjunto A+B+C + suíte
   completa.
3. Corrigir o relatório da Onda 2 (dividir o grupo B em B1/B2; emendar
   "byte-idêntica" para "mesma lista de testes; valores do erro 37→45")
   — item adiado para a execução pós-D3 (PREPARACAO-B1 §5 item 10).
4. Ficheiros de auditoria não commitados
   (`AUDITORIA-COMPLETA-2026-12-11.md`,
   `AUDITORIA-GRUPOS-B-C-2026-12-11.md`) mantidos como estavam, por ordem
   anterior — não incluídos nos commits desta onda; cabe ao coordenador
   seguinte decidir se os commita como evidência.
5. Achado documentado, sem ação: com `extra_output_size > 0` + codec, um
   replay de memória de ação de 2 valores faz o tick não publicar
   payload e o seguinte retomar — comportamento coberto por testes nos
   dois ramos, não uma decisão pendente.

## 7. Encerramento da onda

- Etapas 1, 2 (verificação), 3 (revalidação), 4 e 5 concluídas.
- A onda **não** termina com a suíte verde: termina com 3 falhas
  conhecidas, todas bloqueadas por decisões exclusivas de Alexandre —
  exatamente o ponto de interrupção previsto pelo protocolo.
- Nenhum commit válido ficou por enviar: todos os commits desta onda são
  locais, por ordem expressa (push só com aprovação de Alexandre).
