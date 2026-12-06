# Correções da auditoria independente — 2026-12-06

## Controle da execução

- Repositório: `Kyra2214/NeuralLinkGame`.
- Branch: `fix/audit-independent-2026-12-06`, criada diretamente de `origin/main`.
- SHA inicial confirmado de `main`/`origin/main`: `6dca6f508348ecd5dc6e530e23a003e7b44c3250`.
- Comparação da base auditada com `origin/main`: sem diferenças (`git diff` vazio no checkpoint inicial).
- A árvore estava limpa ao criar a branch. `main` não foi modificada.
- A especificação está em `/home/ubuntu/upload/pasted_content.txt`; README, regras oficiais, CHANGELOG e documentação técnica pertinente foram consultados.
- **Limitação de evidência:** `AUDITORIA_INDEPENDENTE_2026-12-06.md`, embora referenciada pela especificação, não existe no checkout (`git ls-files` não lista o arquivo) e não foi localizada no ambiente. Não atribuir a ela achados específicos que não possam ser examinados. Os módulos serão investigados contra o escopo detalhado da especificação, o código e as regras oficiais disponíveis; a comparação linha a linha com a auditoria permanece pendente se o artefato não puder ser recuperado.

## Módulo 1 — Contratos de penalidade e regimes

**Situação:** corrigido, validado e publicado.

### Achados investigados e causa

- `EpisodeRunner.step()` em `src/neural_link_game/engine/episode.py` condicionava ao regime `legacy` a aplicação da inatividade `-50` e a chamada de `ExplorationPressureTracker.advance()`. Isso contrariava as regras oficiais de inatividade e pressão, que não são desligadas pelo rótulo de regime.
- A inatividade só acumulava quando não havia deslocamento **e** o vetor de ação era nulo. Assim, um comando ineficaz podia impedir a penalidade apesar de não haver movimento mensurável nem interação relevante.
- `ScoreTracker.apply_repeated_cell_penalty()` em `src/neural_link_game/domain/scoring.py` aplicava `policy.repeated_cell` (padrão `-30`) exclusivamente por `visit_count == 3`, sem evidência contextual. A reprodução direta na base auditada produziu `score=-30` e evento `cell.repeated` na terceira visita.
- Consumidores de produção: nenhum encontrado para `apply_repeated_cell_penalty`; a API continuava publicamente invocável e os testes existentes legitimavam seu contrato. O executor A→B escolhe `contextual` por padrão, enquanto `EpisodeRunner` genérico começa em `legacy`; os rótulos ficam registrados como metadados. Ambos agora seguem os mesmos contratos oficiais de penalidade.
- Testes antigos afirmavam que `contextual` suprimia inatividade/pressão e foram atualizados para refletir a regra normativa. Com planejamento contextual habilitado, D9 (`-1`) e a regra separada de inatividade (`-50`) podem produzir eventos distintos; ambos são agora explicitamente verificados nos testes de integração existentes.

### Correção e regressões

- Removida a supressão por `penalty_regime` da aplicação de `-50` e do avanço da pressão `-10`; a publicação de consequências de penalidade também não depende do regime.
- Inatividade agora se baseia em deslocamento medido e em eventos de interação relevantes; a simples existência de um comando neural não conta como movimento/ação produtiva.
- As APIs antigas `apply_repeated_cell_penalty()` e `apply_penalty(kind="cell.repeated")` falham fechadas com `RuntimeError`, sem alterar score/eventos. O campo `ScorePolicy.repeated_cell` foi mantido inerte apenas para compatibilidade de serialização.
- Regressões atualizadas/adicionadas em `tests/test_penalty_regime.py`, `tests/test_domain_experience_scoring_movement.py`, `tests/test_contextual_planning_configuration.py` e `tests/test_individual_planning.py`; testes existentes de interação sem movimento e ausência de alerta por terceira entrada foram preservados/executados.
- Changelog atualizado.

### Testes executados

Com `PYTHONPATH=src`, `pytest` real instalado no ambiente efêmero:

```text
PYTHONPATH=src python3 -m pytest -q \
  tests/test_penalty_regime.py \
  tests/test_domain_experience_scoring_movement.py \
  tests/test_progress_feedback.py \
  tests/test_contextual_planning_configuration.py \
  tests/test_contextual_planning_episode.py \
  tests/test_individual_planning.py \
  tests/test_example_run_a_to_b_main_setup.py
111 passed in 1.63s
```

Uma execução exploratória inicial, antes de atualizar as expectativas dos testes antigos, identificou quatro falhas que codificavam a supressão de inatividade em `contextual`; após atualizar as expectativas para o contrato oficial, os sete arquivos direcionados passaram (111 testes). A reprodução direta do comportamento antigo da API de terceira visita ocorreu antes da correção.

### Publicação e risco residual

- SHA do commit/publicação: `9e88d9c4238a38bfd33c159a4a758f2b21c8f6ff` (`fix(penalties): enforce official penalty contracts`).
- Confirmação remota: `git ls-remote origin refs/heads/fix/audit-independent-2026-12-06` retornou o mesmo SHA; branch local acompanha `origin/fix/audit-independent-2026-12-06` e estava limpa após a publicação.
- Risco residual principal: o arquivo da auditoria independente citado na especificação está ausente; comparações exatas com suas evidências não são possíveis até recuperá-lo. O campo legado `repeated_cell` ainda aparece em serialização, mas nenhuma API pode aplicá-lo.

## Módulos 2–11

Ainda não investigados. Serão registrados individualmente, na ordem da especificação, apenas depois da publicação do módulo precedente. Nenhuma conclusão de ausência/persistência foi presumida.

## Fechamento global

Pendente: validação da suíte completa, verificações de compilação/integridade/concorrência/persistência, revisão integral do diff e sequência de commits, inventário final de achados/riscos e confirmação de que `main` permanece intacta.
