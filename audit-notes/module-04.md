# Auditoria independente — Módulo 4: exploração, pressão e penalidades

**Repositório:** `Kyra2214/NeuralLinkGame`  
**Branch de auditoria:** `audit/second-independent-2026-12-06`  
**Código auditado:** commit efetivo `8b27be2dad716c8d9240c71eeb4e62854f3f193d`; o checkout da branch de auditoria contém somente publicações documentais posteriores e não altera os arquivos de produção/testes examinados.  
**Checkout de auditoria antes deste relatório:** `a5a680e10b4080c270820e9caa295174dbd4cbbe`.  
**Escopo:** exploração própria/global, tracker de pressão, D9, repetição, inatividade `-50`, penalidade suspensa `-30`, conhecimento espacial herdado, score, registros e diferenças entre execução individual/populacional/batch/recuperação.  
**Restrições:** nenhum arquivo de produção, teste, regra ou configuração do projeto foi alterado. As sondas independentes foram executadas em processos efêmeros; um helper de sonda ficou em `/tmp`, fora do repositório.

## Estado e conclusão executiva

**Status do Módulo 4: PARCIALMENTE CONFORME.**

A inspeção e os testes confirmam que o regime `contextual` já não suprime a cobrança de inatividade `-50` nem o avanço da pressão; a validação global tardia pode reiniciar o tracker; D9 distingue célula inédita individual, informação nova, plano conhecido com evidência, repetição recente e obstrução; o caso genérico de `-30` está bloqueado pelas APIs examinadas; e interações produtivas reconhecidas sem deslocamento zeram o contador de inatividade.

Foram, contudo, reproduzidos três problemas comportamentais e um risco condicional:

- **A14 (média):** pressão global `-10` é aplicada mesmo quando o indivíduo percorre células desconhecidas para si e D9 reconhece exploração válida, se essas células não são novas para a memória global. É uma tensão entre a regra específica de pressão global e a regra de que exploração pode ser válida sem descoberta global; não é evidência de que D9 classifique essas ações como improdutivas.
- **A15 (alta):** depois de uma descoberta global muito próxima da origem, a fórmula distancia/2 reduz o intervalo a um passo; o executor aplica `-10` em cada tick seguinte sem nova descoberta global, até novo verde. Reproduzido de ponta a ponta no episódio.
- **A16 (média):** dez passos imóveis e sem ação relevante, com D9 habilitado, produzem simultaneamente `aimless_repetition=-1` e `inactivity.penalty=-50` no mesmo tick, total `-51` pelo mesmo período de inatividade. Isso contraria a regra de não duplicar punições pelo mesmo comportamento sem justificativa independente documentada; um teste oficial confirma essa soma em vez de tratá-la como conflito.
- **A17 (baixa/média, condicional):** no caminho genérico sem D9, deslocamento físico artificial de `2e-6` por passo, sem mudança de célula, mantém o contador de inatividade em zero e evita `-50`; a guarda usa apenas `distance <= 1e-6`. A sonda substituiu `agent.act`, portanto demonstra a fragilidade do limiar e não que a rede neural padrão emita esse padrão.

Nenhuma correção foi feita. A conclusão não é aprovação integral: a pressão pode punir exploração individual válida e tem comportamento excessivamente agressivo perto da origem; a sobreposição D9/−50 foi reproduzida; e o limiar anti-inatividade permite microdeslocamento em um caminho customizado.

## Identidade, integridade e recuperação do estado

A primeira inspeção ocorreu na `main`, limpa, em `6dca6f508348ecd5dc6e530e23a003e7b44c3250`, mas a branch de auditoria remota estava em `a5a680e10b4080c270820e9caa295174dbd4cbbe`; os relatórios dos módulos anteriores não existiam na `main`. Após `git fetch origin audit/second-independent-2026-12-06`, criei checkout local de rastreamento para a branch remota, sem alterar `main`. O `HEAD` local passou a coincidir exatamente com `origin/audit/second-independent-2026-12-06` em `a5a680e…`, e `git status` confirmou árvore limpa.

Os cinco documentos solicitados foram lidos integralmente na árvore desse ref. O relatório de progresso e o histórico apontavam os módulos 1–3 concluídos e Módulo 4 como próximo; os commits remotos `0dc1ef0`, `94c8fed` e `a5a680e` publicam, respectivamente, os módulos 1, 2 e 3. O conteúdo dos arquivos de produção relevantes não diverge de `8b27be2…`; o diff contra esse commit não apresentou alterações em `src` ou `tests`.

A primeira auditoria histórica usa identificadores de área (`MOV-01`, `MOV-02`, `EXP-01`…`EXP-06`), não uma tabela literal A01–A13. Reavaliei os achados históricos relacionados a este módulo por esses IDs. Não atribuo falsamente correspondência entre os dois esquemas.

## Metodologia e comandos executados

Foram inspecionados os contratos em `REGRAS_DO_PROJETO.md`, os relatórios anteriores, o changelog, a implementação, os caminhos de execução e testes focados. As sondas controladas usaram `EpisodeRunner` real, tracker real, mapa individual e APIs de score; nos testes de classificação global, callbacks determinísticos representaram os resultados do classificador/verificador, sem gravar nem alterar memória permanente.

Comandos relevantes:

1. Recuperação da branch e estado: `git fetch origin audit/second-independent-2026-12-06`, `git status --short --branch`, `git rev-parse HEAD`, `git rev-parse origin/audit/second-independent-2026-12-06`, `git log --oneline --decorate -12 origin/audit/second-independent-2026-12-06`.
2. Leitura dos cinco documentos dos módulos anteriores e comparação do progresso com o histórico remoto.
3. Busca de caminhos e símbolos: `rg -n "explor|pressure|inactiv|stagn|repeated_cell|cell\\.repeated|apply_progress_feedback|apply_penalty|D9|contextual|penalty_regime|record_green|globally_validated|visited|last_progress|activity" src/neural_link_game tests`.
4. Busca de APIs legadas/configuração: `rg -n "apply_progress_feedback|apply_repeated_cell_penalty|cell\\.repeated|repeated_cell" src` e busca de texto `contextual` na CLI A→B.
5. Tentativa inicial de `pytest` confirmou que o pacote não estava instalado. Foi instalado no ambiente do sandbox (fora do repositório) e executado:
   `PYTHONPATH=src python3 -m pytest -q tests/test_exploration_pressure.py tests/test_penalty_regime.py tests/test_progress_feedback.py tests/test_individual_planning.py tests/test_repetition.py tests/test_integration_consolidation.py`
   **Resultado: 65 passed in 6.39s.**
6. Helper temporário `/tmp/module4_probes.py` e sondas Python inline para novidade individual/global em 150 passos, mapa herdado, APIs `-30`, imobilidade, microdeslocamento, descoberta global próxima da origem e reset do tracker.
7. Verificação final de `git status --short --branch` e `git diff --stat 8b27be2…..HEAD -- src tests`: sem alterações de produção/testes.

## Arquivos, rotas e contratos examinados

- `src/neural_link_game/engine/episode.py`: `EpisodeRunner.step` (movimento, registro de visita, `report_discovery`, D9, eventos relevantes, inatividade, pressão e score); `report_discovery`; `_assess_planning`; semeadura e herança do mapa; `reset`; resultado/metadata.
- `src/neural_link_game/evolution/exploration.py`: `ExplorationPressureTracker.threshold`, `record_green`, `advance`, `to_dict`.
- `src/neural_link_game/evolution/repetition.py`: `RepetitionTracker.observe`, tipos `STATIONARY`, `REENTRY`, `OBSTRUCTED`, `NEUTRAL`, montagem de evidência D9.
- `src/neural_link_game/evolution/planning.py`: `ContextualPlanning.assess`, janela consecutiva, propósito, reinício da sequência e dedução `-1`.
- `src/neural_link_game/engine/individual_planning.py`: limiar de comando `0.05`, alvo por conhecimento individual, informação produzida, chamada ao tracker D9.
- `src/neural_link_game/engine/individual_map.py`: origem `memory/chat/own`, `knows`, `record_visit`, `add_known`, contagem de visitas.
- `src/neural_link_game/domain/scoring.py`: `ScorePolicy`, `apply_repeated_cell_penalty`, `apply_penalty`, `apply_progress_feedback`, `update_motion`.
- `src/neural_link_game/examples/run_a_to_b_population.py`: criação de vida (planejamento/contexto/regime), validação coletiva, consumo de `discovery.known` validado para `last_discovery_round`, help da CLI e loop populacional.
- `src/neural_link_game/engine/population_runner.py`: caminhos por indivíduo, serial/paralelo/cooperativo e `run_batch`/`reset`.
- Testes focalizados listados acima, especialmente os testes de validação tardia, `-51`, interação sem movimento, bloqueio por comando sem deslocamento, visita repetida e exploração desconhecida.

## Caminho real: descoberta individual e descoberta global são sinais distintos

`EpisodeRunner.step` calcula `planning_novel_cell` antes de registrar a visita, consultando `individual_map.knows(current_cell)`. Se houver mudança de célula, grava a visita individual. Separadamente, se existir contexto de classificação, envia `spatial-cell:x:y` ao classificador global. Esse desenho separa corretamente a novidade local do indivíduo da primeira descoberta populacional.

`IndividualSpatialMap` distingue origem `memory` (incluindo herança/memória), `chat` e `own`; célula herdada entra em `known`, mas não em `visits`. A propriedade de mapa é semeada sob demanda a partir do conhecimento espacial compatível. O executor A→B carrega `inherited_knowledge`, aplica a identidade espacial e marca a célula de nascimento como conhecida/visitada; o teste de integração de herança da linhagem passou.

D9 usa o mapa individual, não consulta o mapa global. Uma ação que entra em célula inédita para o indivíduo é `NOVEL_CELL`; nova informação e plano conhecido com evidência também protegem a ação. Parado sem comando ou reentrada numa célula da janela recente são os dois sinais repetitivos. Um comando que não muda a célula é `OBSTRUCTED`, neutro para D9 e zera a sequência; célula repetida fora da janela também não prova laço. São proteções coerentes contra punir automaticamente toda revisita.

## Sondas independentes e resultados

### Sonda de descoberta global tardia (reavaliação de EXP-01)

`tests/test_integration_consolidation.py::test_late_independent_validation_resets_pressure_without_duplicate_bonus` foi executado. A primeira fonte registra candidato sem verde/recompensa imediata; a segunda faz o verificador confirmar validação global, gera evento `discovery.known` com `globally_validated=True` e reinicia `last_green_tick` em 1, sem bônus duplicado ao segundo observador. O bônus pendente permanece com o primeiro autor. **EXP-01: não reproduzido neste caminho integrado testado; correção funcional observada.** Isso não elimina A14/A15, que são caminhos e propriedades diferentes.

### A14 — Pressão global penaliza exploração nova para o indivíduo

**Severidade:** Média. **Classificação:** **Reproduzido** como efeito de score; **tensão normativa** quanto à validade da exploração.  
**Evidência independente:** criei `EpisodeRunner`, liguei D9, configurei o classificador para retornar “já conhecido globalmente” (`False` para novidade) e o verificador como já validado (`True`), defini um contexto de decisão e executei 150 passos reais alternando 25 ticks para leste/oeste. O episódio mudou de célula em cada passo. O mapa registrou 26 células distintas como `origin='own'` (reentradas adicionais incluíram células próprias), com **zero penalidades D9**, sem `last_green_tick` e sem descoberta global nova. No tick 150, o score recebeu `exploration.pressure=-10`; `steps_since_green=50`, score `-10`.

**Interpretação:** a pressão é calculada exclusivamente pela ausência de verde/validação global, sem considerar o avanço mensurável no mapa individual ou ações de exploração reconhecidas pelo D9. Assim, um indivíduo pode explorar áreas desconhecidas para si, mesmo dentro de região já globalmente conhecida, e ainda ser penalizado por ausência de descoberta global. Isso responde afirmativamente à pergunta protocolar, mas não equivale a D9 marcar o indivíduo como ocioso. A regra 2.4 descreve expressamente pressão por ausência de descoberta global; as regras gerais também dizem que exploração pode ser válida sem descoberta global e que pressão não deve punir exploração válida. O conflito deve permanecer explícito, sem reinterpretar a regra para justificar o código.

### A15 — Distância muito pequena da descoberta torna a pressão de um passo

**Severidade:** Alta. **Classificação:** **Integralmente reproduzido** no `EpisodeRunner`.  
**Evidência independente:** com callbacks de descoberta global validada e um primeiro deslocamento para uma célula adjacente ao spawn, o verde foi registrado no tick 1 a `distance_from_origin=0.158113883…` unidades. `ExplorationPressureTracker.threshold` retornou `1` (`max(1, round(distance/2))`). Sem novos verdes, `step()` gerou `exploration.pressure=-10` no tick 2, novamente no tick 3 e no tick 4; score após o bônus inicial +2 foi −28 no tick 4. O tracker puro e o episódio integrado concordam.

**Causa observada:** o intervalo é metade da distância em unidades do mundo, arredondada, com piso 1, e é comparado diretamente a uma contagem em ticks. O movimento de episódio é aproximadamente `0,1` unidade por tick, mas a fórmula usa a distância sem conversão temporal. Descobertas muito próximas de A atingem o piso mínimo e causam cobrança em todos os ticks sem nova descoberta. A consequência pode dominar o bônus +2 e incentivar busca de eventos globais em vez de exploração válida não contributiva. Não determinei no código ou nas regras um limite máximo/mínimo temporal que legitime essa frequência.

### A16 — D9 e inatividade cobram duas penalidades pela mesma sequência parada

**Severidade:** Média. **Classificação:** **Integralmente reproduzido**; também coberto por teste oficial.  
**Sonda independente:** `EpisodeRunner`, D9 ligado, dez passos de ação `(0,0)`, sem movimento nem eventos de interação. No tick 10 houve `aimless_repetition=-1` e `inactivity.penalty=-50`, ambos no tick 10; score total `-51`, `_stationary_steps=10`. `tests/test_individual_planning.py::test_penalty_minus_one_only_after_ten_proven_repetitions` espera explicitamente score `-51` no mesmo cenário.

**Conflito:** D9 classifica dez passos estacionários sem comando como comportamento conhecido repetitivo; a penalidade de inatividade usa os mesmos dez passos sem deslocamento/ação relevante. Em vez de demonstrar duas evidências independentes, ambos derivam da mesma sequência de imobilidade sem interação. A regra 2.5 proíbe duplicar punições pelo mesmo comportamento sem justificativa independente/documentada. O fato de o teste existente aprovar o total prova o comportamento do teste, não sua conformidade com a regra normativa.

### A17 — Microdeslocamento supera o limiar da inatividade sem exploração efetiva

**Severidade:** Baixa/Média. **Classificação:** **Reproduzido em caminho customizado; aplicabilidade à rede neural padrão inconclusiva.**  
**Sonda independente:** substituí temporariamente `agent.act` no processo de teste para avançar a posição exatamente `2e-6` unidade por passo, mantendo a célula e sem interação, por 12 ticks. A distância acumulada foi `2.4e-5`, `_stationary_steps` permaneceu 0 e nenhuma penalidade foi aplicada. O código considera inativo apenas se distância `<=1e-6`; qualquer deslocamento maior zera o contador.

**Impacto/limite:** isso demonstra que deslocamento geometricamente desprezível pode evitar `-50` sem investigação/progresso, potencialmente permitindo comportamento artificial em controladores customizados. Não demonstrei que o cérebro/regras de movimento padrão conseguem gerar esse microdeslocamento: sondas com ações direcionais padrão moveram a unidade regular de mini-célula. D9 pode mitigar o caminho se estiver habilitado e a ação não for considerada comando; o experimento A→B tem D9 ligado, ao contrário do runner genérico. Por essas razões o achado é condicional, não uma afirmação de exploração da rede padrão.

### Exploração de célula globalmente conhecida e herança

A sonda A14 verificou separadamente que o indivíduo podia não conhecer uma célula marcada globalmente conhecida; ao entrar nela, a origem individual ficou `own`, mas a pressão não recebeu verde. Na sonda de herança, adicionei uma célula adjacente ao mapa individual com origem `memory`; ao se mover para ela, a célula permaneceu conhecida com origem `memory`, sem bônus/recompensa de descoberta individual. O teste de integração `test_child_knows_cells_of_the_whole_lineage` passou. A herança espacial modifica legitimamente o que é novo para a vida; o tracker de pressão, porém, não usa quantidade/origem do mapa herdado como sinal de progresso.

### Revisitas úteis, obstrução, alternância e interação sem deslocamento

- D9 protege célula nova individual, informação nova, destino conhecido com evidência, exploração de alvo desconhecido fora de laço e ameaça/necessidade observada. O teste de célula conhecida com plano/evidência e o teste de exploração de células desconhecidas passaram.
- `RepetitionTracker` considera reentrada apenas na janela móvel de 10 passos; uma reentrada é avaliada junto com informação, novidade e plano/contexto. `ContextualPlanning` cobra `-1` por dez evidências improdutivas consecutivas; ação neutra/obstruída reinicia a sequência. Testes focalizados passaram.
- Um comando direcional bloqueado sem deslocamento é `OBSTRUCTED` para D9, não repetição por si só; o contador independente de inatividade pode, contudo, atingir −50 ao completar dez ticks sem deslocamento/ação relevante. O teste existente simula comando não atendido por monkeypatch, não uma geometria física de obstáculo integrada; não afirmo que um obstáculo real foi testado nesta execução.
- `item.collected`, `door.opened`, `entity.activated` e `objective.completed` atribuídos ao agente são eventos relevantes para inatividade. `test_relevant_interaction_resets_inactivity_counter` emite interação produtiva sem mudar de posição por 12 passos e confirma contador zero e ausência de −50. O teste passou.
- A alternância exploração/interação/planejamento foi coberta por componentes e integração focalizados; não executei episódio populacional longo com controlador que comute sistematicamente todos esses modos. Essa matriz permanece uma limitação, não um resultado presumido.

## Reavaliação dos achados anteriores de exploração/penalidades

| Identificador histórico | Conclusão nesta auditoria | Evidência/limite |
|---|---|---|
| **MOV-01** — `-50` suprimido em `contextual` | **Não reproduzido; correção comportamental confirmada** | Teste `test_contextual_regime_applies_inactivity_penalty` passou. `EpisodeRunner.step` aplica −50 sem condição por regime. |
| **MOV-02** — pressão suprimida em `contextual` | **Não reproduzido; correção comportamental confirmada** | `test_exploration_pressure_runs_in_both_penalty_regimes` passou; o tracker avança em ambos. |
| **EXP-01** — validação global tardia não reinicia pressão | **Não reproduzido no caminho integrado testado** | Teste de duas vidas confirma `last_green_tick=1`, `globally_validated=True`, sem bônus duplicado. Limitação: teste automatizado usa memória coletiva de integração; não foi feita população A→B longa. |
| **EXP-02** — validação tardia não atualiza estagnação populacional | **Não reproduzido por inspeção do caminho atual; execução ponta a ponta não feita** | O loop do executor reconhece `discovery.known` quando `score_event.details.globally_validated` é verdadeiro e atualiza `last_discovery_round`. Não foi executado um ciclo A→B completo até o mecanismo de 500 rodadas. |
| **EXP-03** — regimes tornam penalidades não universais | **Não reproduzido no runtime; contradição de help continua** | Os testes confirmam −50 e pressão em ambos os regimes. Porém `run_a_to_b_population.py:437` ainda diz que `contextual` desliga `-50/pressão`, incompatível com runtime e changelog; é texto de CLI obsoleto, já associado a DOC-05, não novo achado de runtime. |
| **EXP-04** — D9 depende de configuração externa | **Parcialmente reproduzido / dependente de configuração** | `EpisodeRunner` genérico inicia `contextual_planning_enabled=False`; portanto D9 não é avaliado nesse consumidor até ser habilitado. A fábrica A→B passa `contextual_planning=True` por padrão. Não foi demonstrado um bypass de D9 dentro do caminho A→B configurado. |
| **EXP-06** — API de `-30` aplicava penalidade só por contagem | **Não reproduzido; API agora rejeita** | Chamadas a `apply_repeated_cell_penalty(...)` e `apply_penalty(kind="cell.repeated", delta=-30, ...)` levantaram `RuntimeError`; score permaneceu 0. Repetições reais não geraram evento `cell.repeated` nem `-30`. |
| **Acesso a `apply_progress_feedback`** | **Nenhum uso no código de produção localizado** | Busca textual por `apply_progress_feedback` encontrou somente a definição em `domain/scoring.py`; não há caminho de chamada no `src`. Não foi usado pela auditoria. |

O campo legado `ScorePolicy.repeated_cell=-30` continua serializado em `ScoreTracker.to_dict`; isso é um risco documental/compatibilidade já registrado em DOC-04, não aplicação efetiva nos caminhos sondados. A ausência de chamadas em `src` não prova que consumidores externos nunca chamem a API, mas a API agora lança erro em vez de aplicar a multa.

## Caminhos individual, população, batch e recuperação

- **Runner genérico/individual:** `EpisodeRunner` começa com `penalty_regime="legacy"` e `contextual_planning_enabled=False`. Pressão e inatividade ainda executam, mas D9 depende de configuração explícita. `reset()` instancia um runner fresco, conserva flags/regime/contexto e zera pressão, visitas da vida, contador de inatividade e score.
- **Fábrica A→B/população:** `make_life` habilita planejamento contextual por padrão e define regime passado pelo CLI (default contextual). Classificador e verificador globais são conectados à memória coletiva. O código do tick é o mesmo `EpisodeRunner.step`; os testes de regimes confirmam que contextual não desliga pressão nem −50. O help da opção continua incorreto.
- **Execução serial/paralela/cooperativa:** `PopulationRunner` usa `_step_member` ou `_step_cooperative`; ambos acabam chamando observação/decisão/`EpisodeRunner.step`. Não encontrei um ramo separado de aplicação das penalidades. Os relatórios desta auditoria não reivindicam benchmark concorrente ou stress de população grande.
- **Batch:** `PopulationRunner.run_batch` mantém as vidas ativas até terminarem/limite e `reset()` reinicia episódios entre execuções. Pressão é estado da vida; não achei seu estado serializado no snapshot de geração. A cobrança começa do zero em vida reiniciada, conforme a sonda de `reset()`. A correção disso depende de que batch represente nova vida, não continuação da vida interrompida.
- **Checkpoint/recuperação:** os checkpoints de geração guardam estado de população/fronteira, não um `EpisodeRunner` ativo com `ExplorationPressureTracker`, `_stationary_steps` e janela D9. O recovery restaura a geração e recria vidas; portanto a auditoria não confirma continuidade exata do relógio de pressão durante uma vida interrompida. Nenhum restart real ou falha de processo foi simulado neste módulo. Relatar isso como limitação, não como defeito reproduzido.

## Limitações

1. O `pytest` não estava instalado inicialmente; foi instalado no ambiente do sandbox, sem mudanças no repositório. Foram executados 65 testes focados, não a suíte completa.
2. Não foi executado o build Android, um experimento evolutivo prolongado, um batch populacional grande, recuperação após kill de processo, benchmark multi-seed ou experimento de aprendizagem.
3. A sonda de A14 usou callbacks determinísticos (`classifier=False`, `checker=True`) com contexto explícito, não duas bases SQLite globais completas. A validação tardia real foi coberta separadamente pelo teste integrado.
4. A sonda de A17 substituiu `agent.act`; demonstra o limite do método, não comportamento observado da rede neural padrão.
5. A obstrução foi coberta pelo algoritmo D9 e teste de comando estacionário substituído, mas não por um indivíduo colidindo durante dez ticks com obstáculo físico real.
6. A execução do A→B populacional até 500 rodadas não foi realizada; a conclusão de EXP-02 usa o caminho atual de eventos e classificação, não observação daquele limiar em produção.
7. A auditoria não alterou testes para formalizar as sondas, não fez patch em produção e não alterou regras.

## Conclusão final

O runtime corrigiu os problemas antigos de supressão por regime, validação global tardia e aplicação direta de `-30` nos caminhos públicos examinados. D9 é contextualmente mais cuidadoso do que simples contagem de visitas e protege novidade individual, informação, plano justificado e obstrução; atividades produtivas sem deslocamento interrompem inatividade.

O Módulo 4, contudo, **não está totalmente conforme**. A pressão mede exclusivamente descoberta global e pode descontar pontos durante exploração pessoal legítima (A14); o intervalo derivado de distância é comparado diretamente com ticks e pode cair a um passo após descoberta perto de A (A15); a imobilidade pode receber simultaneamente −50 e −1 (A16); e um microdeslocamento customizado maior que `1e-6` evita −50 sem progresso (A17, condicional). O help público sobre regimes ainda descreve comportamento que o runtime não executa. Os achados ficam documentados sem correção, conforme o protocolo.

**Módulo 4 concluído e publicado nesta branch. Módulo 5 liberado para uma próxima etapa, mas não iniciado nesta sessão.**
