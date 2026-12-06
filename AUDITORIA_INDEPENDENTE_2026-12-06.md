# Auditoria técnica independente — NeuralLinkGame

**Estado:** parcial; auditoria em andamento.
**Referência auditada:** branch `main`, commit `6dca6f508348ecd5dc6e530e23a003e7b44c3250`.
**Branch de publicação do relatório:** `audit/neural-link-game-6dca6f5`.
**Escopo desta branch:** somente este documento; o código da `main` auditada não foi alterado.

A auditoria é feita diretamente sobre o código do commit fixado, sem usar auditorias anteriores como ponto de partida. Os resultados aqui são parciais e não equivalem à aprovação final. Classificações: **Conforme**, **Violação comprovada**, **Parcialmente conforme**, **Risco arquitetural** e **Não verificável**.

## Plano e andamento — 13 fases

Há 12 revisões estáticas especializadas, seguidas por validação e síntese ponta a ponta. O estado é atualizado a cada publicação nesta branch.

| Fase | Escopo | Estado após a publicação 2 |
|---:|---|---|
| 1 | Leitura integral da documentação e contratos oficiais | **Publicada** no commit `82269c704526d4fdb816d33ee7379e84dff602f9` |
| 2 | Movimento, mundo, física, missão e ciclo do episódio | **Publicada nesta atualização** |
| 3 | Sensores, observações, planejamento individual e interface cérebro–ação | Em execução |
| 4 | Exploração, pressão exploratória, repetição, curiosidade e inatividade | Aguardando análise |
| 5 | Descobertas, conhecimento espacial/global e memória coletiva/herdada | Aguardando análise |
| 6 | Pontuação, métricas, ranking e seleção evolutiva | Aguardando análise |
| 7 | Evolução populacional, reprodução, herança genética e diversidade | Aguardando análise |
| 8 | Persistência, checkpoints, restauração e isolamento de experimentos | Aguardando análise |
| 9 | Executor A→B e integração real ponta a ponta | Aguardando análise |
| 10 | Serviço, execução ao vivo, recuperação e compatibilidade de regimes | Aguardando análise |
| 11 | Cooperação, mensagens, currículo e generalização | Aguardando análise |
| 12 | Configurações, CLI, exemplos secundários e módulos auxiliares | Aguardando análise |
| 13 | Execução da suíte completa e testes direcionados; consolidação final de evidências, limitações e prioridades | Pendente até o término das revisões estáticas |

## Fase 1 — Documentação e contratos oficiais

**Resultado:** leitura documental apenas; não é auditoria de implementação e não estabelece conformidade do código. Foram lidos integralmente `README.md`, `REGRAS_DO_PROJETO.md`, `CHANGELOG.md`, `RESUME_SESSION.md` e todos os arquivos de `docs/`, inclusive conteúdo histórico e `docs/AUDITS.md`. Relatórios anteriores foram tratados como contexto histórico, não como premissas para procurar falhas.

As regras oficiais exigem missão sem pistas, com exploração como processo central; proíbem fornecer direção, distância, localização, rota ou caminho de B; exigem evidência contextual para penalidades; determinam -50 após dez passos consecutivos sem movimento nem ação relevante; e estabelecem pressão global de -10 por intervalo configurado após tolerância. A primeira descoberta global válida recebe +2 uma única vez; conhecimento existente vale 0; a conclusão deve ser registrada sem bônus numérico não autorizado. Falhar em alcançar B não prova exploração improdutiva e colisão isolada não é erro de caminho.

A documentação descreve núcleo Python separado da interface Android, execução por ticks, redes neurais e população, memória individual/coletiva, persistência versionada e serviço JSON. Também distingue testes unitários, build Android e evidência experimental como tipos distintos de validação.

**Inconsistências documentais — contexto, não defeitos de código comprovados:**

- `docs/ENGINE.md:317-327` e `docs/PROJECT.md:1786` descrevem `GoalVectorSensor` como vetor/direção/distância até a chegada, em tensão com a regra normativa de `REGRAS_DO_PROJETO.md:11-14`. A regra primária prevalece; a implementação foi examinada na fase 2.
- `docs/DECISIONS.md:229`, `docs/ENGINE.md:524-528` e `docs/F1A4_STABLE_ELITISM.md:37` divergem sobre o default de elitismo.
- As fotografias de estado em `README.md`, `docs/ENGINE.md` e `docs/STATUS.md` citam commits diferentes do commit auditado. Isso não substitui a verificação do código atual.

## Fase 2 — Movimento, missão e ciclo do episódio

**Resultado:** quatro achados estáticos. A suíte geral não foi executada nesta auditoria; os testes abaixo foram lidos, não tratados como prova automática de conformidade.

### MOV-01 — A inatividade não recebe a penalidade obrigatória no regime contextual

**Classificação:** Violação comprovada. **Gravidade:** Alta.
**Regra:** `REGRAS_DO_PROJETO.md:27-31` exige -50 ao completar dez passos consecutivos sem movimento e sem ação relevante, sem condicionar a regra ao regime selecionado.

No fluxo A→B, `run_a_to_b_population.py:461-462` usa `contextual` por padrão e propaga o regime à vida em `:546-550`. Em `engine/episode.py:691-709`, a penalidade de -50 só é aplicada no regime `legacy`. Portanto, uma vida A→B imóvel e sem interação pode passar dez passos sem receber a penalidade normativa. `tests/test_penalty_regime.py:72-89` codifica explicitamente a ausência de penalidade contextual após 15 passos imóveis, em conflito com a regra oficial.

### MOV-02 — A pressão por ausência de descoberta global é suprimida no regime contextual

**Classificação:** Violação comprovada. **Gravidade:** Alta.
**Regra:** `REGRAS_DO_PROJETO.md:42-46` exige -10 por intervalo configurado sem descoberta global válida, respeitada a tolerância inicial.

`EpisodeRunner.step` só avança `exploration_pressure` no regime `legacy` (`engine/episode.py:723-730`); o fluxo A→B usa `contextual` por padrão (`run_a_to_b_population.py:461-462, 546-550`). Assim, no caminho padrão, o relógio de pressão não avança e a penalidade não pode ocorrer. `tests/test_penalty_regime.py:110-122` verifica a supressão contextual, enquanto `tests/test_exploration_pressure.py:44-77` cobre a cobrança do tracker isoladamente.

### MOV-03 — Uma configuração de fase pode expor diretamente a direção e a distância até B

**Classificação:** Risco arquitetural (não confirmado no default A→B). **Gravidade:** Média.

`engine/phase_loader.py:85-113` encaminha `phase.metadata["agent_sensors"]` a `build_sensors_from_config`. `domain/sensors.py:193-234, 650-655` aceita `type=goal_vector` e retorna deltas e distância normalizados até a entidade de chegada dentro do alcance. O perfil A→B e os sensores padrão lidos omitem esse sensor, mas não foi localizada guarda que impeça sua ativação por uma fase configurada. O comportamento do default está coberto em `tests/test_example_run_a_to_b_make_life.py:129-136`; isso não prova a segurança de todas as configurações possíveis.

### MOV-04 — A morte pode ser observada pelos objetivos somente no tick seguinte

**Classificação:** Risco arquitetural. **Gravidade:** Média.

A sequência integrada observada em `engine/episode.py:531-547, 744-809` chama física antes de objetivos, mas os objetivos consultam eventos recentes atualizados por `world.finish_step` posteriormente (`engine/world.py:74-80`). A física publica morte em `engine/physics.py:518-562`. Isso pode adiar a falha até o próximo tick e permitir que um timeout coincidente determine o motivo terminal. `tests/test_objective_conditions.py:137-145` pré-carrega o evento e não cobre a ordem integrada de `EpisodeRunner.step`; nenhum cenário físico foi executado nesta fase.

**Comportamentos conformes observados neste escopo:** o fluxo A→B padrão lido omite `GoalVectorSensor` e os raios ignoram o objetivo; a repetição por terceira entrada de célula não aplica automaticamente -30; interações relevantes sem deslocamento são reconhecidas no contador de inatividade; colisões não são automaticamente convertidas em `path.wrong`; o tick registra observação/ação, efeitos do ambiente, eventos, score e experiência.

**Limites:** análise estática baseada em código e testes lidos; sem execução da suíte geral ou benchmark físico.

## Registro de publicações

| Publicação | Fases incluídas | Commit da branch | Estado |
|---:|---|---|---|
| 1 | Fase 1 | `82269c704526d4fdb816d33ee7379e84dff602f9` | Enviada |
| 2 | Fase 2 | Este commit | Enviada nesta atualização |
