# Auditoria independente — Módulo 6: pontuação, ranking e seleção

**Repositório:** `Kyra2214/NeuralLinkGame`  
**Branch de auditoria:** `audit/second-independent-2026-12-06`  
**Base de código auditada:** `8b27be2dad716c8d9240c71eeb4e62854f3f193d`  
**Checkout documental de entrada:** `ecedada8995b215c484aea99425a896a018c681d`; `HEAD`, upstream e ref consultada no GitHub coincidiram antes da análise, e a árvore estava limpa. `git diff --quiet 8b27be2dad716c8d9240c71eeb4e62854f3f193d HEAD -- src tests` retornou sem diferenças.  
**Escopo:** contratos e eventos de score; APIs de pontuação; `PopulationEvaluator`; `SelectionOperator`; fluxo de `EvolutionCoordinator` até avaliação/seleção e recompensas tardias; integração A→B apenas até score/ranking/seleção.  
**Exclusões:** breeding, cruzamento, mutação e linhagem (Módulo 7); persistência de checkpoints e recovery (Módulo 8); evolução/execução prolongada.

## Conclusão executiva

**Status: PARCIALMENTE CONFORME.** Nos cenários executados, o valor numérico do score do `EpisodeRunner` coincidiu com o do `ScoreTracker`, e a seleção genérica passou as regressões focalizadas, inclusive com scores negativos e iguais. Não foi encontrada distância ou posição até B como componente do score/ranking/seleção examinados.

Persistem lacunas e riscos de política. Penalidades aplicadas diretamente ao tracker não aparecem necessariamente em `EpisodeResult.events` (A21, média); `apply_progress_feedback` aceita deltas incompatíveis com a direção observada (A22, baixa); a proteção contra -30 depende da etiqueta exata (A23, baixa/média). O evaluator genérico é score-first por padrão e empates completos dependem da ordem de entrada (A24–A25). A integração A→B não usa `PopulationEvaluator`/`SelectionOperator`: escolhe Alfa com uma chave própria score-first, sem distância a B (A26). No fluxo genérico, recompensa tardia anterior à avaliação pode mudar ranking e sobreviventes da geração atual; no A→B, a aplicação observada vem depois da escolha de Alfa daquela rodada (A27).

Nenhum código, teste oficial, regra ou configuração foi alterado. A auditoria não conclui que o score-first genérico seja por si só uma violação técnica: a decisão histórica registra esse default. A conformidade desse default com a política de produto permanece um risco de política material a decidir explicitamente.

## Estado, método e reprodutibilidade

Antes da redação, foram executados `git fetch origin`, `git branch --show-current`, `git status --short --branch`, `git rev-parse HEAD`, `git rev-parse '@{upstream}'`, `git ls-remote origin refs/heads/audit/second-independent-2026-12-06` e a comparação de `src/`/`tests/` com a base auditada. O estado confirmado foi branch `audit/second-independent-2026-12-06`, `HEAD=ecedada8995b215c484aea99425a896a018c681d`, upstream e ref remota no mesmo SHA, árvore limpa, sem diferenças de código/testes frente a `8b27be2…`.

Inspeção principal: `domain/scoring.py`, `engine/episode.py`, `engine/events.py`, `engine/world.py`, `evolution/coordinator.py`, `evolution/evaluation.py`, `evolution/selection.py`, `evolution/population.py` e `examples/run_a_to_b_population.py`; também `REGRAS_DO_PROJETO.md`, `docs/DECISIONS.md`, `audit-notes/module-01.md`, `audit-notes/module-04.md` e o registro histórico de ranking/seleção em `CORRECOES_AUDITORIA_INDEPENDENTE_2026-12-06.md:352-390`.

As três baterias abaixo foram executadas nesta validação independente, com `PYTHONDONTWRITEBYTECODE=1`, `PYTHONPATH=src` e `-p no:cacheprovider`. Há sobreposição intencional entre os conjuntos; os totais não devem ser somados.

```text
python3 -m pytest -q -p no:cacheprovider \
  tests/test_progress_feedback.py tests/test_penalty_regime.py \
  tests/test_domain_experience_scoring_movement.py tests/test_integration_consolidation.py \
  tests/test_individual_planning.py tests/test_evaluation_ranking.py tests/test_stable_ranking.py
# 104 passed in 5.98s

python3 -m pytest -q -p no:cacheprovider \
  tests/test_stable_ranking.py tests/test_multi_generation_progression.py \
  tests/test_coordinator_run_generations_and_failure.py
# 41 passed in 0.60s

python3 -m pytest -q -p no:cacheprovider \
  tests/test_evaluation_ranking.py tests/test_stable_ranking.py \
  tests/test_example_run_a_to_b_main_setup.py tests/test_example_run_a_to_b_main_reports.py \
  tests/test_example_run_a_to_b_main_loop.py tests/test_example_run_a_to_b_helpers.py
# 128 passed in 2.57s
```

Sondas independentes determinísticas adicionais, executadas pelas frentes de análise: combinação adversarial de deltas/distâncias e etiquetas de penalidade; episódio estacionário de dez ticks; chaves de ranking com empate, scores negativos e valores nulos malformados; variação de posição/distância a B; e recompensa tardia aplicada antes de evaluator/selection. Os resultados e comandos detalhados por frente estão registrados a seguir. Não foi rodada a suíte completa.

## Achados novos

### A21 — Penalidades no `ScoreTracker` não constam necessariamente nos eventos de `EpisodeResult`

**Severidade:** Média. **Classificação:** falha de rastreabilidade reproduzida; score numérico correto na sonda.

O `EpisodeRunner` reúne eventos do mundo e aplica penalidades de inatividade/pressão diretamente em `ScoreTracker`. `ScoreTracker.apply_penalty` altera score e `ScoreEvent`, mas não publica evento no `World`; `EpisodeRunner.result` monta score e eventos a partir desses fluxos separados. Sonda: dez ticks estacionários produziram `ScoreTracker.score=-50`, `ScoreEvent` `inactivity.penalty=-50` e `EpisodeResult.score=-50`, enquanto `EpisodeResult.events` não continha `inactivity.penalty`. O repositório de laboratório registra `result.events`, de modo que o agregado pode persistir sem a sua causa correspondente nesse fluxo.

**Reprodução mínima do cenário:** executar um `EpisodeRunner` real por dez ticks sem movimento/ação relevante e comparar `runner.score_tracker.score`, `runner.score_tracker.events` (ou accessor equivalente) com `runner.result().events`; a expectativa observada é score -50 e ausência da penalidade na lista de eventos do resultado. A sonda do episódio usou o caminho real, não uma chamada isolada ao tracker.

**Impacto e limite:** dificulta explicar e reproduzir o cálculo por eventos. Não foi observada divergência numérica no cenário; não foram verificados todos os formatos de exportação, UI e consumidores externos.

### A22 — `apply_progress_feedback` não valida a direção do delta contra a mudança de distância

**Severidade:** Baixa. **Classificação:** quebra de contrato de API reproduzida; efeito no executor corrente não demonstrado.

O contrato documenta recompensa por aproximação e penalidade sem redução de distância, mas a validação observada restringe tipos/faixas/valores finitos sem exigir que o sinal de `delta` corresponda à comparação entre `distance_before` e `distance_after`. A sonda aceitou `delta=+1`, distância 4→5, e aceitou `delta=-1`, distância 5→4; também aceitou distância booleana. Busca no código de produção não localizou chamada de `apply_progress_feedback`.

**Reprodução mínima:** em `ScoreTracker`, invocar `apply_progress_feedback(delta=1, distance_before=4, distance_after=5, ...)` e depois o caso inverso com `delta=-1`, 5→4; ambos foram aceitos. A assinatura exata pode ser consultada em `src/neural_link_game/domain/scoring.py`.

**Impacto e limite:** chamadores externos/futuros podem recompensar afastamento ou punir aproximação. Não se afirma que o runtime atual use essa API; a regra de auditoria de não usar a API foi respeitada durante o exame.

### A23 — Proteção contra a penalidade de -30 depende da etiqueta canônica

**Severidade:** Baixa/Média. **Classificação:** limite da proteção reproduzido; uso indevido por consumidores internos atuais não observado.

`apply_repeated_cell_penalty` rejeita a aplicação, e `apply_penalty(kind='cell.repeated', delta=-30, ...)` também rejeita. Porém, a API genérica aceitou `apply_penalty(kind='x', delta=-30, tick=1, details={})`, deixando o score em -30. Os consumidores internos pesquisados aplicam inatividade, pressão e `aimless_repetition`; não foi observada aplicação de -30 por contagem ou pelo rótulo alternativo. `ScorePolicy.repeated_cell=-30` permanece serializado como legado.

**Reprodução mínima:** comparar as duas chamadas `cell.repeated/-30` (rejeitada) e `x/-30` (aceita) e imprimir o score após cada uma. A sonda reportou preservação do score 0 no caso rejeitado e score -30 no caso genérico.

**Impacto e limite:** a suspensão não é uma rejeição universal de magnitudes/semânticas equivalentes. Isso é uma superfície para chamadores alternativos, não prova de reativação da regra no fluxo interno vigente. DOC-04, EXP-06 e SCO-01 foram reavaliados com essa distinção.

### A24 — Evaluator genérico usa score bruto como critério primário por padrão

**Severidade:** Média, risco de política conhecido. **Classificação:** comportamento reproduzido; não é automaticamente defeito técnico.

`PopulationEvaluator()` cria `ranking_mode='score'`; nesse modo, a chave primária é score bruto, e sinais globais/não estacionários incorporados ao score podem decidir sobreviventes. `stable` é opt-in. Testes de ranking e sondas confirmaram modo padrão, ordenação decrescente e distinção entre modos.

**Reavaliação de SCO-03:** antes descrito como decisão confirmada e “não reproduzido como defeito”. A auditoria confirma o default, mas mantém risco material de política: documentar uma escolha histórica não prova que ela seja adequada às regras atuais de exploração. `stable` evita usar discovery.new/pressure como chave primária, mas exige configuração explícita. A decisão `docs/DECISIONS.md:630-646` não foi alterada.

**Limite:** aplica-se ao evaluator genérico. Não implica que o executor A→B passe por `PopulationEvaluator`.

### A25 — Empate completo no ranking depende da ordem de entrada

**Severidade:** Baixa. **Classificação:** determinismo de entrada reproduzido; defeito depende do contrato de desempate.

A ordenação usa chave de fitness com sort estável e não acrescenta `member_id` como desempate. Uma sonda com fitness keys exatamente iguais preservou a ordem de entrada; selecionar o primeiro, inclusive `best`, faz a identidade variar quando a população empatada é permutada. Scores negativos e iguais não causaram falha; scores negativos foram ordenados corretamente em ordem decrescente.

**Impacto e limite:** identidade de best/sobrevivente em empate total depende da ordem populacional. Não há defeito se o contrato considera tais indivíduos intercambiáveis; nenhuma exigência de desempate por identidade foi encontrada.

### A26 — Integração A→B usa seleção própria score-first, separada do evaluator genérico

**Severidade:** Média, diferença de integração/política. **Classificação:** confirmado por inspeção e sondas determinísticas.

O caminho A→B ordena candidatos Alfa por `(score_tracker.score, curiosity_scores, -tick)`, escolhe o primeiro elegível e extrai seu brain. O executor não chama `PopulationEvaluator`, `SelectionOperator` ou `SelectionPolicy`, nem expõe `ranking_mode` nos argumentos identificados. Distância restante é reportada, mas não integra a chave. Sondas variaram a distância a B e a distância percorrida sem alterar fitness/chave; não foi encontrado uso de proximidade de B para score, ranking ou seleção nesse escopo.

**Reavaliação de SCO-03:** score-first também está presente no A→B, mas por regra própria; o default configurável `stable` do evaluator genérico não chega a essa seleção contínua de Alfa. Não se conclui orientação a B.

### A27 — Recompensa tardia pode mudar a seleção genérica atual; no A→B observado vem após a escolha da rodada

**Severidade:** Alta no fluxo genérico; informativa quanto à ordem observada no A→B. **Classificação:** caminho genérico reproduzido por sonda determinística; ordem A→B confirmada por inspeção.

No `EvolutionCoordinator`, recompensas pendentes são aplicadas antes de `evaluator.evaluate` e `selection.select`. Uma sonda com score inicial A=0/B=1 e recompensa tardia +2 em A resultou em ranking A=2 antes de B=1 e A como sobrevivente com `survival_ratio=.5` e um sobrevivente. Portanto, essa recompensa altera ranking e sobreviventes da geração corrente, não é apenas reporting.

No A→B, os candidatos Alfa são congelados/ordenados e escolhidos durante o laço da rodada; a aplicação de recompensas pendentes aparece depois do laço. A evidência sustenta apenas que a recompensa não muda retroativamente a escolha Alfa já feita naquela rodada e pode afetar seleções posteriores. Não se auditou a implementação completa de recompensa desse caminho.

**Reavaliação de SCO-04:** anteriormente inconclusivo por falta de execução. Agora confirmado para o fluxo genérico até avaliação/seleção por inspeção, regressões focalizadas e sonda determinística. A conclusão A→B é parcial e separada.

## Reavaliações adicionais e limites históricos

- **DOC-04 / EXP-06 / SCO-01:** chamadas canônicas de -30 continuam rejeitadas; etiqueta alternativa na API genérica aceita -30 (A23). Consumidor interno atual aplicando esse contorno não foi observado.
- **A14–A17:** reexaminados somente quanto à ligação causal possível com o score-first. A14/A15/A16 podem afetar score se as penalidades já observadas ocorrerem e forem incorporadas ao tracker; A17 continua condicional a controlador customizado. Isso pode alterar uma chave score-first em determinados cenários, mas não prova mudança de sobrevivente para toda população. Não se repetiu a auditoria de comportamento do Módulo 4.
- **A01–A13:** foram consultados os relatórios e a matriz histórica, mantendo os identificadores e as conclusões anteriores. Nenhum achado adicional entre os registros revisados foi identificado como diretamente exercitável no escopo de score/ranking/seleção além de SCO-03/SCO-04, DOC-04, EXP-06/SCO-01 já explicitados. Isso não representa nova execução de todos os caminhos dos Módulos 1–5; achados fora do escopo foram preservados como conclusões históricas, não reabertos como M6.

## Limitações

1. Não foi executada a suíte completa; as baterias focadas (104, 41 e 128) se sobrepõem.
2. Não foram testados todos os exports, UI, consumidores externos de `ScoreTracker`, nem entradas malformadas além das sondas descritas.
3. A sonda de recompensa tardia genérica aplicou diretamente ao `ScoreTracker` antes do evaluator/selection; não executou uma campanha de memória coletiva real nem toda a função `complete_generation` ponta a ponta.
4. No A→B, recompensa tardia é limitada à ordem de chamada inspecionada; persistência e efeito em rodadas posteriores não foram medidos.
5. Não foram examinados breeding, cruzamento, mutação, linhagem ou checkpoint/recovery; nenhum resultado de Módulos 7/8 foi usado.
6. Uma frente do Módulo 5 ultrapassou o limite ao examinar checkpoints/snapshots/recovery e uma bateria preliminar incluiu quatro testes do Módulo 8. Conforme registrado em `module-05.md`, tais resultados foram excluídos das conclusões/bateria final M5; esse desvio permanece registrado e não constitui trabalho ou conclusão de M6/M8.
7. Testes focados que passam confirmam os casos cobertos, não eliminam os riscos e lacunas acima.

## Conclusão

O Módulo 6 fica **parcialmente conforme**: os scores numéricos sondados e as invariantes de seleção genérica cobertas passaram; nenhum sinal de distância a B foi observado no score/ranking/seleção examinados. Persistem falhas de rastreabilidade entre tracker e eventos do episódio, validação incompleta de uma API, proteção de -30 dependente da etiqueta, riscos de política do score-first e dependência de ordem em empates completos. SCO-04 foi reavaliado e confirmado no fluxo genérico; o caminho A→B tem ordenação própria, também score-first, mas processa reward tardio depois da escolha de Alfa daquela rodada. Nenhuma correção foi aplicada.

**Módulo 6 concluído para fins de auditoria focalizada. O Módulo 7 só fica liberado após publicação documental específica e confirmação direta do SHA remoto.**
