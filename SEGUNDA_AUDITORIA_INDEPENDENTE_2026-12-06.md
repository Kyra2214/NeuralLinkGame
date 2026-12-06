# Segunda Auditoria Independente — NeuralLinkGame

**Status:** concluída — Módulo 13 encerrado
**Repositório:** `Kyra2214/NeuralLinkGame`  
**Branch auditada:** `fix/audit-independent-2026-12-06`  
**Branch de auditoria:** `audit/second-independent-2026-12-06`

## Identificação da versão

- SHA de `main` verificado: `6dca6f508348ecd5dc6e530e23a003e7b44c3250`
- SHA declarado no protocolo para a branch de correções: `ae710fff74eb671dd48c0a64c0ea5173221676d8`
- SHA remoto efetivamente verificado para a branch de correções: `8b27be2dad716c8d9240c71eeb4e62854f3f193d`
- **Divergência:** o SHA remoto não corresponde ao SHA declarado. A auditoria prossegue sobre o SHA remoto efetivamente encontrado, sem alterar a branch de correções.
- Commit inicial da branch de auditoria: `8b27be2dad716c8d9240c71eeb4e62854f3f193d`

A branch de auditoria foi criada diretamente do SHA remoto efetivo. Nenhum código de produção ou teste foi alterado nesta etapa.

## Metodologia

A auditoria combinará inspeção estática, execução dos CLIs e executores reais, sondas adversariais independentes, comparação entre caminhos de execução e verificação de persistência/recuperação. Os testes existentes serão tratados como evidência, não como prova suficiente.

Cada módulo será documentado com comandos, evidências, resultado e limitações. Achados serão classificados como crítico, alto, médio ou baixo. Resultados serão distinguidos entre aprovado, reprovado, inconclusivo, não executado e não reproduzido.

## Escopo

Foram reexaminados os 13 módulos definidos no protocolo e os achados A01–A39, além dos registros complementares M2-01, M3-01, M3-02 e DOC-01–DOC-05. O fechamento está em `AUDITORIA_FINAL_INDEPENDENTE_2026-12-06.md`. Não foram feitas correções na implementação auditada.

## Registro de progresso

Ver [`PROGRESSO_SEGUNDA_AUDITORIA_2026-12-06.md`](PROGRESSO_SEGUNDA_AUDITORIA_2026-12-06.md).

## Achados

Achados novos do Módulo 4: **A14–A17**, detalhados em [`audit-notes/module-04.md`](audit-notes/module-04.md). A14 registra pressão global durante exploração válida individual (média/tensão normativa); A15 reproduz intervalo de pressão de um passo após descoberta próxima da origem (alta); A16 reproduz sobreposição de D9 (-1) e inatividade (-50) na mesma sequência (média); A17 reproduz evasão condicional do -50 por microdeslocamento em controlador customizado (baixa/condicional). O Módulo 5 documentou **A18–A20**, detalhados em [`audit-notes/module-05.md`](audit-notes/module-05.md): agregação semântica sem escopo contextual suficiente (baixa/condicional), ingestão de mensagem sem validação/aceite no caminho semântico (média) e replay condicional de chat em consumidor genérico (baixa). Nenhuma correção foi aplicada.

## Módulo 1 — Documentação e contratos

**Status:** parcialmente conforme. Relatório detalhado: [`audit-notes/module-01.md`](audit-notes/module-01.md).

O módulo confirmou estaticamente os contratos centrais de penalidade, exclusão padrão de `goal` nos raios, autorização explícita para `goal_vector`/proximidade, ranking `score` como padrão e elitismo `1`. A reprodução direta de `ScoreTracker.apply_repeated_cell_penalty(...)` levantou `RuntimeError`, sem aplicação indevida observada do `-30`.

Foram reproduzidas as seguintes inconsistências documentais:

- **DOC-01 (médio):** o README apresenta `main` em `ad11534` como fotografia de estado sem marcar claramente que é histórica.
- **DOC-02 (médio):** o changelog e o fechamento anterior tratam `ae710fff…` como SHA final, enquanto o SHA remoto efetivo auditado é `8b27be2…`.
- **DOC-03 (médio):** `docs/DECISIONS.md` ainda menciona comunicação para cinco indivíduos, mas o executor atual fixa dez por padrão.
- **DOC-04 (baixo/médio):** `ScorePolicy.repeated_cell` continua serializando `-30`, embora a API de aplicação esteja suspensa; a aplicação indevida não foi reproduzida.
- **DOC-05 (médio):** o help da CLI A→B ainda descreve `contextual` como desligando `-50/pressão`, contradizendo a regra e a implementação corrigida.

Limitações principais: `pytest` não está instalado; portanto, a suíte e regressões pytest não foram executadas. `compileall`, scripts estáticos e reproduções Python diretas foram executados. Não foram alterados arquivos de produção, testes ou configurações.

## Módulo 2 — Mundo, terreno e movimentação

**Status:** parcialmente conforme. Relatório detalhado: [`audit-notes/module-02.md`](audit-notes/module-02.md).

Foram executados oito testes focalizados via `unittest`, todos aprovados, além de sondas independentes de movimento, limites, colisões, células, trajetória e carregamento de obstáculos. O achado anterior A01, relacionado à escala do movimento por mini-célula, não foi reproduzido nos cenários avaliados.

Foi reproduzido integralmente o achado novo **M2-01 (médio/alto em fases com rotação)**: blocos retangulares rotacionados em ângulos arbitrários são posicionados pelo centro da footprint rasterizada, enquanto o colisor mantém as dimensões físicas originais. No cenário 10×10 com bloco 2×1 em 37,5°, a diferença medida foi `(+0,5; -1,0)` em relação ao centro geométrico esperado. Isso desloca a geometria física em relação ao terreno declarado e pode fazer colisões ocorrerem em locais diferentes do editor. Nenhuma correção foi aplicada.

A física, limites, conversão mundo→célula e registro pós-físico da trajetória permaneceram coerentes nos cenários executados. Limitações: `pytest` não está instalado; a suíte completa, Android, renderização, benchmark e replay completo não foram executados.

## Módulo 3 — Sensores, observação e planejamento

**Status:** parcialmente conforme. Relatório detalhado: [`audit-notes/module-03.md`](audit-notes/module-03.md).

Foram executados 19 testes focalizados via `unittest`, todos aprovados, além de sondas independentes de sensores, snapshot e consistência entre observação, trace e persistência. O A09 não foi reproduzido nos caminhos individual, cooperativo e de trace examinados.

O A02 foi apenas parcialmente resolvido. Dois achados foram reproduzidos:

- **M3-01 (alto em caminhos alternativos):** `RaySensor` ignora `entity_type="goal"`, mas detecta uma `CircularZone` com `ZoneKind.GOAL` quando o tipo textual é outro, revelando direção e distância aproximada.
- **M3-02 (alto):** `_sensor_from_dict`, usado na restauração de snapshot, reconstitui `GoalVectorSensor` sem exigir autorização explícita da fase; a sonda produziu direção e distância reais até B. A integração completa com uma entrada externa não confiável permaneceu inconclusiva.

Nos caminhos normais, `goal_vector` não é padrão, `proximity(goal)` é bloqueado, B como entidade `goal` é ignorado e a observação usada pelo cérebro coincide com trace, experiência e registro. Nenhuma correção foi aplicada.

## Módulo 4 — Exploração, pressão e penalidades

**Status:** parcialmente conforme. Relatório detalhado: [`audit-notes/module-04.md`](audit-notes/module-04.md).

Foram executados 65 testes focados, todos aprovados, e sondas independentes no `EpisodeRunner`. As regressões históricas de supressão do -50/pressão no regime `contextual`, validação global tardia sem `record_green` e API ativa de -30 não foram reproduzidas nos caminhos examinados. O evento de validação global tardia reinicia o relógio sem duplicar o bônus; ambas as penalidades de regime são aplicadas nos testes.

Achados novos reproduzidos: A14 (média, pressão global pode cobrar durante exploração nova para o indivíduo sem descoberta global); A15 (alta, verde próximo da origem resulta em intervalo de um tick e -10 em ticks consecutivos); A16 (média, a mesma sequência estacionária aciona -50 e D9 -1 simultaneamente); A17 (baixa/média, microdeslocamento customizado acima de 1e-6 evita -50 sem progresso, caminho padrão da rede não demonstrado). A configuração D9 continua desligada por default no `EpisodeRunner` genérico, embora habilitada pela fábrica A→B; o help da CLI ainda diz incorretamente que `contextual` desliga pressão e -50. Nenhum código/teste/regra foi alterado.


## Módulo 5 — Descoberta global, memória e conhecimento

**Status:** parcialmente conforme. Relatório técnico: [`audit-notes/module-05.md`](audit-notes/module-05.md).

Foram executados **240 testes focados e 19 subtestes** em bateria final restrita ao Módulo 5, além de um smoke A→B de três indivíduos/100 rodadas (**31 passaram**). Sondas independentes reproduziram três riscos delimitados: A18 (baixa/condicional), agregação semântica por assinatura arredondada sem chave de fase/experimento; A19 (média), interpretação de mensagem recebida sem validação ou aceite do destinatário; A20 (baixa/condicional), chat antigo reapresentado a leitor genérico com cursor zero e TTL desligado. O executor A→B examinado usa memória por experimento/indivíduo, cursor no nascimento e TTL; não foi demonstrada contaminação entre experimentos nesse caminho.

A identidade canônica espacial por fase/revisão/célula, evidência por fontes individuais distintas, promoção tardia sem bônus duplicado e herança de mapa sem rota forçada foram confirmadas nos testes/sinais examinados. MEM-01 e MEM-02 não foram reproduzidos no caminho atual. O erro histórico de contenção SQLite também não foi reproduzido no smoke focalizado. Limitações: sem suíte completa, campanha evolutiva longa, duas campanhas compartilhando banco ou teste real de crash. Houve uma frente preliminar que ultrapassou o limite e inspecionou checkpoints/recovery do Módulo 8; seus resultados e os respectivos testes foram excluídos das conclusões e da bateria final deste módulo. Essa extrapolação metodológica está registrada no relatório individual; o Módulo 8 permanece pendente. Nenhum código, teste, regra ou configuração foi alterado.

## Módulo 6 — Pontuação, ranking e seleção

**Status:** parcialmente conforme. Relatório técnico: [`audit-notes/module-06.md`](audit-notes/module-06.md).

Três baterias focadas repetidas nesta validação passaram: **104**, **41** e **128 testes** (há sobreposição; não somar). Sondas independentes encontraram A21 (média: penalidade no `ScoreTracker` ausente de `EpisodeResult.events`, embora score numérico coincida), A22 (baixa: `apply_progress_feedback` aceita direção incompatível), A23 (baixa/média: API genérica aceita -30 com etiqueta alternativa), A24 (média: evaluator genérico score-first por padrão, risco de política), A25 (baixa: empate total depende da ordem de entrada), A26 (média: A→B escolhe Alfa por regra própria score-first e não usa `PopulationEvaluator`/`SelectionOperator`) e A27 (alta no fluxo genérico: reward tardio pré-avaliação pode mudar sobrevivente; no A→B, vem depois da escolha daquela rodada).

Scores negativos/iguais e invariantes focadas da seleção passaram. Não foi identificado uso de posição/distância a B como score/ranking/seleção nos caminhos examinados. SCO-03 foi requalificado como risco material de política, sem afirmar violação técnica automática; SCO-04 foi confirmado no fluxo genérico por sonda determinística e testes, e parcialmente delimitado por ordem no A→B. A suíte completa, campanha longa e Módulos 7/8 não foram executados. Nenhuma alteração de produção/testes/regras/configuração foi feita.

## Módulo 7 — Evolução, reprodução e herança

**Status:** parcialmente conforme. Relatório técnico: [`audit-notes/module-07.md`](audit-notes/module-07.md).

Foram executados **146 testes focalizados** de progressão multi-geração, reprodução, mutação paramétrica e topológica, topologias heterogêneas, ranking usado pela reprodução, memória populacional e executor A→B; todos passaram. A bateria adicional relacionada a genealogia, mutação e população passou com **4 testes**, com 44 testes não selecionados. Sondas independentes confirmaram clone isolado, mutação determinística por seed, progenitor intacto, expansão compatível, mutação topológica, namespaces de IDs e genealogia transitiva.

Os riscos históricos de descendentes imóveis, mutação do progenitor, perda de conectividade topológica e ausência de elitismo não foram reproduzidos nos cenários focalizados. Isso não prova aprendizagem útil nem melhora causal de score, trajetória, exploração ou conclusão: não foi feito experimento quantitativo longo.

Foram reproduzidos dois achados novos: **A28 (baixo/médio)**, `expand_brain` aceita silenciosamente `target_output_size=0` e produz `TypeError` incidental para `target_input_size=3.5`, em vez de uma validação de contrato estável; e **A29 (baixo/médio, potencialmente médio com dados não confiáveis)**, `GenealogyGraph.from_dict()` aceita geração negativa, `brain_id` duplicado e progenitor repetido, embora rejeite progenitor ausente ou na mesma geração. Nenhuma correção foi aplicada. Na conclusão dessa etapa, o Módulo 8 ainda não havia sido iniciado; ele foi auditado posteriormente e está documentado abaixo.

## Módulo 8 — Persistência, checkpoints e isolamento

**Status:** parcialmente conforme. Relatório técnico: [`audit-notes/module-08.md`](audit-notes/module-08.md).

Foram executados **184 testes** na bateria ampliada de persistência, checkpoints, recovery, atomicidade, migrações, integridade, backups, restauração, CLI e repositórios; todos passaram. A bateria de serviço, manifestos e isolamento passou com **77 testes**; há sobreposição entre as baterias. Os caminhos normais de checkpoint v2, SHA-256, migração, publicação atômica, diário de recovery, backup/restauração e diretórios `runs/<experiment_id>` funcionaram nos cenários cobertos.

Três achados novos foram reproduzidos: **A30 (médio)**, `IndividualSnapshot.from_dict()` aceita `NaN`, `Infinity` e geração negativa; **A31 (médio)**, `list_checkpoints()` marca como válido um checkpoint estruturalmente inválido e `load_latest()` pode escolhê-lo sem fallback ao checkpoint íntegro anterior; e **A32 (baixo)**, `reconcile_completed_checkpoint()` aceita geração negativa em diário válido. A contenção SQLite histórica não foi reproduzida nas baterias executadas, mas não houve kill real ou stress concorrente longo. Nenhuma correção foi aplicada. O Módulo 9 permanece pendente.


## Módulo 9 — Executor A→B

**Status:** parcialmente conforme. Relatório técnico: [`audit-notes/module-09.md`](audit-notes/module-09.md).

Foram executados **152 testes focalizados**, todos aprovados, abrangendo o laço principal, setup, relatórios, criação de vida, sensores, memória 2+X, herança, mutação, seleção de Alfa, renascimento, recompensas tardias e isolamento de artefatos. Um smoke real de uma vida por duas rodadas terminou corretamente com `stop_reason=max_population_steps`, sem vencedor por aproximação.

A inspeção e as sondas confirmaram que o executor processa `observe → decide → step`, reconhece vitória por `episode.status == "success"` e calcula `distance_remaining` somente como métrica posterior. B é removido das observações normais; não foi encontrado uso de posição/distância de B em score, ação, seleção ou renascimento. A26 (seleção própria score-first) e A27 (recompensa tardia após a escolha da rodada) foram reexaminados no caminho A→B e permanecem achados históricos, sem duplicação. A integração de IDs, gerações, `alpha_parent_id`, mutação, topologia e memória foi confirmada, mas não constitui prova de aprendizagem, melhoria de score, trajetória ou conclusão da missão.

Foi reproduzido o achado novo **A33 (médio)**: uma exceção não tratada durante `_make_life` deixa log, bancos SQLite, WAL/SHM e `.run.lock`, não grava resumo e impede a reutilização imediata do diretório, sem cleanup ou recuperação interna documentada. Nenhuma correção foi aplicada. **O Módulo 10 permanece pendente e não foi iniciado.**


## Módulo 10 — Ranking e seleção

**Status:** parcialmente conforme. Relatório técnico: [`audit-notes/module-10.md`](audit-notes/module-10.md).

Foram executadas duas baterias focalizadas com sobreposição: **46 testes** sobre avaliação, ranking stable, generalização, progressão e coordinator, e **77 testes** de integração sobre população cooperativa, memória 2+X, score/movimento e ranking stable; todos passaram. O modo `score` permanece padrão histórico e score-first; `stable` é opt-in, usa somente sinais reavaliáveis e não usa distância até B. A seleção valida população/geração, ranking completo, ordenação, sobreviventes e elitismo. A24–A27 foram reexaminados sem duplicação.

Foi reproduzido o novo achado **A34 (baixo/médio)**: `SelectionPolicy.validate()` rejeita `NaN`, infinito, booleanos e números inválidos com `ValueError`, mas tipos não comparáveis em `survival_ratio` (`str`, `list` ou objeto) geram `TypeError` incidental durante a comparação, em vez de uma rejeição uniforme de contrato. Nenhum código foi alterado. **O Módulo 11 permanece pendente e não foi iniciado.**


## Módulo 11 — Validação de `max-steps` nos CLIs

**Status:** conforme nos cenários auditados. Relatório técnico: [`audit-notes/module-11.md`](audit-notes/module-11.md).

Foram reexaminados `run_reference` e `run_single_goal`, incluindo implementação, regressões e execução como subprocesso. A bateria focalizada teve **89 testes aprovados**, seguida de compilação dos dois entry points. Sondas independentes testaram `0`, `-1`, `1.5`, `abc`, `nan` e string vazia em cada CLI: todos produziram código 2, stderr com mensagem amigável, stdout vazio, sem traceback e sem criar arquivo ou diretório de saída. `1`, `+1` e ` 1 ` foram aceitos como controles positivos.

A validação dedicada `_positive_max_steps` ocorre no `argparse`, antes de construir a simulação ou criar artefatos. O comportamento histórico anterior, que deixava `0` alcançar `SimulationConfig`, foi localizado no commit `a0e788f` e está corrigido no checkout auditado. **Nenhum achado novo foi registrado e nenhum código foi alterado. Nenhum módulo posterior foi iniciado.**

## Módulo 12 — Configurações, CLI e exemplos

**Status:** parcialmente conforme. Relatório detalhado: [`audit-notes/module-12.md`](audit-notes/module-12.md).

Foram examinadas seis frentes com inspeção estática, testes focados, subprocessos reais das CLIs e sondas runtime. A bateria consolidada passou com **549 testes e 9 subtestes**; baterias por frente também foram executadas, com sobreposição. O checkout de entrada estava no SHA remoto `0fc6f790cdbcc3403a9233c75a6341df2fb251d2`, ancestralidade da base auditada `8b27be2dad716c8d9240c71eeb4e62854f3f193d` confirmada; `src/`, `tests/` e regras não diferiam da base. O Módulo 11 estava publicado no remoto nesse SHA, com commit documental cujo pai é `16b1ab86562843e34341710d251e7eb370a4c07b`.

Novos achados reproduzidos: **A35 (alta)**, metadata textual `"false"` habilita `GoalVectorSensor`; **A36 (média)**, checkpoint da próxima geração omite `ranking_mode=stable` e o resume volta silenciosamente a `score`; **A37 (média)**, colisões entre `--output` do A→B e banco/log substituem artefatos; **A38 (baixa/média)**, `SimulationConfig` aceita booleano como passo temporal e avança um segundo por step; **A39 (baixa)**, valor de faixa inválido em `storage_benchmark` termina com traceback. M3-01/M3-02, A14–A17, A23–A27, A33, A34 e DOC-04/DOC-05 foram reexaminados sem duplicar identificadores. Nenhuma alteração de produção, testes, regras ou configurações foi feita.

**Registro histórico do Módulo 12: naquele ponto, o Módulo 13 permanecia pendente; o encerramento atual está registrado abaixo e no relatório final.**


## Módulo 13 — Auditoria cruzada e consolidação final

**Status:** concluído. Relatório final: [`AUDITORIA_FINAL_INDEPENDENTE_2026-12-06.md`](AUDITORIA_FINAL_INDEPENDENTE_2026-12-06.md).

A branch remota foi recuperada em `a5fc59abffe14c5dfc39cfbb757f68aae3c4e0b8`, com árvore limpa e os 12 módulos anteriores publicados. A revisão cruzada preservou os IDs históricos, separou achados canônicos de reexames e registrou como inconclusivos A03–A08 e A10–A13 porque a evidência histórica original desses IDs não está na árvore publicada.

A suíte completa foi executada com `PYTHONPATH=/tmp/module13-pytest:src PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider`: **2212 passed, 33 subtests passed em 65,31 s**, sem falhas, sem testes ignorados e sem warnings. `compileall` de `src` e `tests` também passou. Isso não elimina os achados reproduzidos por sondas independentes.

O fechamento consolidou 47 registros entre A01–A39 e M/DOC: 29 confirmados, 6 parcialmente confirmados, 2 não reproduzidos e 10 inconclusivos; nenhum foi apagado, e nenhum novo registro foi classificado como duplicado ou superado. Não houve alteração de código, testes, regras ou configurações, nem merge.
