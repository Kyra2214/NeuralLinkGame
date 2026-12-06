# Progresso — Segunda Auditoria Independente

**Estado final:** concluída; os 13 módulos foram documentados e publicados na branch `audit/second-independent-2026-12-06`.

## Estado remoto recuperado

- Repositório: `Kyra2214/NeuralLinkGame`.
- Branch de auditoria: `audit/second-independent-2026-12-06`.
- Antes do Módulo 5, `HEAD`, upstream e ref consultado no GitHub coincidiam em `65d533e590234cda2cc7ef612eafd59ebde655c4`; árvore limpa.
- Código e testes em `src/` e `tests/` foram comparados com a base auditada `8b27be2dad716c8d9240c71eeb4e62854f3f193d`; sem diferenças.

## Módulos concluídos

1. **Documentação e contratos — parcialmente conforme.** DOC-01 a DOC-05 em `audit-notes/module-01.md`.
2. **Mundo, terreno e movimentação — parcialmente conforme.** M2-01 reproduzido; A01 não reproduzido nos cenários realizados. `audit-notes/module-02.md`.
3. **Sensores, observação e planejamento — parcialmente conforme.** M3-01 e M3-02 reproduzidos em caminhos alternativos; A09 não reproduzido. `audit-notes/module-03.md`.
4. **Exploração, pressão e penalidades — parcialmente conforme.** 65 testes focados passaram; A14–A17 e reavaliações em `audit-notes/module-04.md`.
5. **Descoberta global, memória e conhecimento — parcialmente conforme.** Bateria final estritamente M5: 240 testes focados e 19 subtestes passaram; smoke A→B (3 indivíduos/100 rodadas) e testes associados: 31 passaram. A18 (agregação semântica sem escopo contextual suficiente, baixa/condicional), A19 (ingestão sem validação/aceite no caminho semântico, média) e A20 (replay condicional de chat em leitor genérico, baixa) foram registrados em `audit-notes/module-05.md`. MEM-01/MEM-02 e o erro histórico de contenção SQLite não foram reproduzidos nos caminhos focados. O fluxo A→B aplica diretório isolado, cursor no nascimento e TTL; sem alegação de que todos os riscos condicionais desaparecem em qualquer consumidor.
6. **Pontuação, ranking e seleção — parcialmente conforme.** Relatório `audit-notes/module-06.md`; A21–A27. Baterias focadas repetidas passaram: 104, 41 e 128 testes (conjuntos sobrepostos). SCO-03 foi mantido como risco material de política do evaluator genérico score-first; SCO-04 foi confirmado no fluxo genérico, em que recompensa tardia anterior a avaliação mudou o sobrevivente na sonda, enquanto A→B escolhe Alfa antes de aplicar a recompensa tardia daquele laço. Nenhum uso de distância a B como critério foi encontrado nos caminhos examinados.
7. **Evolução, reprodução e herança — parcialmente conforme.** Relatório `audit-notes/module-07.md`; 146 testes focalizados passaram, além de 4 testes adicionais selecionados. Reprodução, clonagem, mutação paramétrica/topológica, elitismo, expansão compatível e genealogia válida foram exercitados. Os riscos históricos de descendentes imóveis, mutação do progenitor, perda de conectividade e ausência de elitismo não foram reproduzidos nos cenários avaliados. A28 (dimensões/tipos inválidos em `expand_brain`) e A29 (invariantes incompletos em `GenealogyGraph.from_dict`) foram reproduzidos. Nenhuma correção foi aplicada.
8. **Persistência, checkpoints e isolamento — parcialmente conforme.** Relatório `audit-notes/module-08.md`; a bateria ampliada passou com 184 testes e a bateria de serviço/isolamento com 77 testes, com sobreposição. Checkpoints, hashes, migrações, atomicidade, recovery, backups, restauração e diretórios por experimento passaram nos cenários normais. A30 (snapshots aceitam não finitos/geração negativa), A31 (checkpoint estruturalmente inválido escolhido por `load_latest`) e A32 (reconciliação aceita geração negativa) foram reproduzidos. Nenhuma correção foi aplicada.

## Evidências e limitações do Módulo 5

- Regressões focadas incluem descoberta coletiva, integração, mapa/herança, chat, memória semântica, `WorldKnowledgeMemory` e importação/exportação portátil do conhecimento.
- Sondas próprias em bancos temporários reproduziram colisão de assinatura arredondada, hipótese apoiada por mensagem não validada e leitura de mensagem antiga no consumidor genérico.
- A suíte completa, campanhas evolutivas longas, compartilhamento entre dois experimentos completos e falha/crash real não foram executados.
- Nenhuma alteração em código de produção, testes oficiais, regras ou configurações; sondas temporárias fora do repositório.
- Uma frente paralela preliminar ultrapassou o limite do Módulo 5 para inspecionar checkpoints/snapshots/recovery, e uma bateria ampla incluiu quatro testes do Módulo 8; esse conteúdo foi excluído da bateria final e das conclusões do Módulo 5. O desvio está detalhado no relatório individual; **naquele estágio** o Módulo 8 continuava pendente e não era declarado concluído.

## Evidências e limitações do Módulo 6

- Inspeção focada de APIs de scoring, eventos, evaluator/selection, coordinator até seleção e integração A→B até a escolha de Alfa; código e testes em `src/`/`tests/` sem diferenças para a base auditada.
- Três regressões focadas passaram (104, 41 e 128; com sobreposição). A suite completa, evolução prolongada e reprodução de reward tardio via memória coletiva ponta a ponta não foram executadas.
- Achados A21–A27: rastreabilidade de penalidades entre tracker e eventos; validação direcional da API; limitação de proteção contra -30; risco score-first; desempate por ordem de entrada; integração A→B score-first própria; recompensa tardia antes da seleção genérica e após a escolha A→B.
- A14–A17 foram reexaminados somente quanto a possível efeito no score/ranking; os comportamentos de M4 não foram reexecutados. Módulos 7 e 8 continuam pendentes e não foram examinados.
- O desvio de escopo da frente M5 sobre checkpoints/recovery permanece expressamente registrado em `audit-notes/module-05.md`; conclusões/testes daquela incursão permanecem excluídos, sem serem reutilizados como resultados de M6 ou M8.
- Nenhuma alteração em código de produção, testes oficiais, regras ou configurações.

## Publicação

O relatório individual, relatório principal e progresso do Módulo 5 compõem a publicação documental específica desse módulo. O commit documental `68508ee4d262c129d9a124694ef5c1cac8c409f9` foi enviado e confirmado no remoto; a atualização posterior do progresso foi publicada em `ecedada8995b215c484aea99425a896a018c681d`.

O relatório individual, relatório principal e progresso do Módulo 6 foram publicados no commit documental `05bda9f1f1645ec964f1f3f47d703ad502eba578`. Após `git fetch origin`, `git rev-parse HEAD`, `git rev-parse '@{upstream}'` e `git ls-remote origin refs/heads/audit/second-independent-2026-12-06` retornaram o mesmo SHA; a árvore estava limpa. O commit alterou somente os três documentos do Módulo 6; `src/` e `tests/` permanecem sem diferenças frente à base auditada.

## Evidências e limitações do Módulo 7

- A bateria focalizada cobriu progressão 0→3, seleção/reprodução, mutação paramétrica e topológica, topologias heterogêneas, genealogia, expansão de cérebros e o caminho A→B. Resultado: 146 aprovados; bateria adicional: 4 aprovados e 44 não selecionados.
- Sondas independentes confirmaram isolamento de clones, determinismo por seed, progenitor intacto, preservação de saídas na expansão compatível, mutação topológica determinística, namespaces de IDs e ancestralidade transitiva.
- A28 reproduziu aceitação silenciosa de saída zero e erro incidental para entrada float em `expand_brain`. A29 reproduziu aceitação de geração negativa, `brain_id` duplicado e progenitor repetido na desserialização genealógica; progenitor ausente e ordem de geração inválida foram rejeitados nos casos sondados.
- Não foram realizados experimento quantitativo longo de aprendizagem, campanha evolutiva estatística, Android, crash/recovery real ou checkpoint durante a auditoria do Módulo 7. A integração técnica não foi tratada como prova de melhoria comportamental; o Módulo 8 foi auditado em etapa posterior, conforme seção própria abaixo.
- Nenhuma alteração em produção, testes oficiais, regras ou configurações; sondas permaneceram fora do repositório.

## Evidências e limitações do Módulo 8

- A bateria ampliada cobriu `FileGenerationCheckpointRepository`, `RunRecoveryJournal`, snapshots individuais, publicação atômica, migrações, scanner JSON/SQLite, backups, restauração em novo projeto, CLI, manifestos e `CoreService` resume/exclusão. Resultado: 184 aprovados; a bateria de serviço/isolamento: 77 aprovados; os conjuntos têm sobreposição.
- Sondas independentes aceitaram `NaN`, `Infinity` e geração negativa em `IndividualSnapshot.from_dict`; classificaram um checkpoint com hash válido mas cérebro inválido como `valid=True`; fizeram `load_latest()` escolher esse checkpoint sem fallback; e aceitaram reconciliação de geração negativa em diário válido.
- A contenção SQLite histórica não foi reproduzida nas baterias focalizadas. Não foram feitos kill de processo, queda de energia, stress concorrente longo ou prova de continuidade exata de uma vida no meio da geração.
- Nenhuma alteração em produção, testes oficiais, regras ou configurações; sondas permaneceram fora do repositório.

## Publicação

O relatório individual, o relatório principal e este progresso do Módulo 7 foram atualizados. O commit documental específico, o push e a confirmação do SHA remoto devem ser verificados antes de iniciar qualquer outro módulo.

## Próximo módulo

**Módulo 8 concluído documentalmente.** O Módulo 9 — Executor A→B — permanece pendente e não foi iniciado nesta sessão.


## Evidências e limitações do Módulo 9

- O executor A→B foi auditado módulo a módulo em `run_a_to_b_population.py`, com inspeção de `_make_life`, `main`, seleção de Alfa, renascimento, consolidação, recompensas tardias, vitória, logs e resumo.
- A bateria focalizada correta passou com **152 testes**: `test_example_run_a_to_b_main_loop.py`, `main_setup.py`, `main_reports.py`, `make_life.py` e `helpers.py`. A primeira tentativa listou um arquivo inexistente e foi corrigida; essa falha de seleção não foi tratada como resultado do código.
- Smoke real de uma vida e duas rodadas criou resumo/log/memória, terminou por `max_population_steps` e não declarou vitória por aproximação. A ordem real é `observe → decide → step`; a vitória depende de `status == "success"`; distância a B é apenas métrica de relatório.
- A fábrica sanitiza `GoalVectorSensor`, raios e proximidade; não foi encontrado uso de posição/distância de B para observação, ação, score, seleção ou renascimento. IDs, gerações, `alpha_parent_id`, herança, mutação, topologia e memória 2+X foram confirmados pelos testes.
- A26 (Alfa score-first próprio do A→B) e A27 (recompensas tardias após a escolha da rodada) foram reexaminados sem duplicação. A integração técnica não foi tratada como prova de aprendizagem, melhoria de score, trajetória ou conclusão da missão.
- A sonda de exceção durante `_make_life` reproduziu **A33 (médio)**: artefatos parciais (`individual-logs.jsonl`, bancos SQLite, WAL/SHM e `.run.lock`) permanecem sem `result.json`; uma nova tentativa no mesmo diretório é recusada. Não foi simulado kill real, queda de energia ou corrupção de SQLite.
- Nenhum arquivo de produção, teste oficial, regra ou configuração foi alterado; sondas ficaram fora do repositório.

## Publicação do Módulo 9

O relatório individual e os dois documentos centrais foram atualizados para o Módulo 9. O commit documental específico, o push e a confirmação dos três SHAs devem ser verificados antes de considerar a etapa publicada.

## Próximo módulo

**Módulo 9 concluído documentalmente, aguardando confirmação da publicação. O Módulo 10 — próximo módulo — permanece pendente e não foi iniciado.**


## Evidências e limitações do Módulo 10

- O escopo formal foi ranking e seleção: `PopulationEvaluator`, modos `score`/`stable`, chaves reavaliáveis, `SelectionPolicy`, `SelectionOperator`, coordinator e integração com breeding. O benchmark Android e os CLIs posteriores não foram antecipados.
- Bateria principal: **46 passed** em avaliação, ranking stable, generalização, progressão e coordinator. Bateria adicional: **77 passed**, com sobreposição, em população cooperativa, memória 2+X, score/movimento e ranking stable.
- O modo score-first padrão e o modo stable opt-in foram confirmados. `individual_progress` é binário e não usa distância a B; recompensas globais `discovery.new`/`exploration.pressure` ficam fora da chave stable. Seleção, elitismo, validações principais e progressão de gerações passaram nos cenários focalizados.
- A sonda adversarial reproduziu **A34 (baixo/médio)**: `survival_ratio` não comparável (`str`, `list` ou objeto) produz `TypeError` incidental em `SelectionPolicy.validate()`/`SelectionOperator.select()`, enquanto outros tipos inválidos recebem `ValueError` explícito. Não houve aceitação silenciosa nem seleção incorreta demonstrada.
- A24–A27 foram reexaminados sem novos identificadores; nenhum código de produção, teste oficial, regra ou configuração foi alterado.

## Publicação do Módulo 10

O relatório individual e os dois documentos centrais foram atualizados para o Módulo 10. O commit documental específico, o push e a confirmação dos três SHAs devem ser verificados antes de considerar a etapa publicada.

## Próximo módulo

**Módulo 10 concluído documentalmente, aguardando confirmação da publicação. O Módulo 11 — próximo módulo — permanece pendente e não foi iniciado.**


## Módulo 11 — validação de `max-steps` nos CLIs

- Escopo: `src/neural_link_game/examples/run_reference.py` e `run_single_goal.py`, exclusivamente a validação do argumento `--max-steps`.
- Resultado: **conforme nos cenários auditados**, sem achado novo.
- Bateria focalizada: **89 passed** em `test_example_run_reference_main.py`, `test_example_run_single_goal_main.py` e `test_cli_expected_errors.py`; `compileall` dos dois entry points também aprovado.
- A implementação usa `_positive_max_steps` no `argparse`, rejeitando entradas não inteiras ou menores que 1 com `SystemExit(2)` e mensagem amigável em stderr.
- Sonda independente em subprocessos: seis valores inválidos por CLI (`0`, `-1`, `1.5`, `abc`, `nan`, string vazia) foram rejeitados sem traceback, sem stdout e sem artefatos. Três representações positivas (`1`, `+1`, ` 1 `) foram aceitas por CLI.
- O commit histórico `a0e788f` foi reexaminado; ele corrige o comportamento anterior que permitia `0` alcançar a configuração e gerar `ValueError`. A correção está presente no checkout atual.
- Nenhum código de produção, teste oficial, regra ou configuração foi alterado durante a auditoria.

## Publicação do Módulo 11

Publicação confirmada antes do Módulo 12: commit `0fc6f790cdbcc3403a9233c75a6341df2fb251d2`, pai `16b1ab86562843e34341710d251e7eb370a4c07b`. `HEAD`, upstream e `git ls-remote origin refs/heads/audit/second-independent-2026-12-06` coincidiam nesse SHA. O commit contém somente o relatório principal, este progresso e `audit-notes/module-11.md`.

## Módulo 12 — configurações, CLI e exemplos

- **Status:** parcialmente conforme; somente este módulo foi auditado nesta etapa. As seis frentes cobriram defaults/compatibilidade, CLIs, penalidades e exploração, informação sobre B, exemplos oficiais, e população/limites/seleção/checkpoint.
- **Estado remoto recuperado:** `main` = `6dca6f508348ecd5dc6e530e23a003e7b44c3250`; branch-base auditada = `8b27be2dad716c8d9240c71eeb4e62854f3f193d`; branch de auditoria antes do Módulo 12 = `0fc6f790cdbcc3403a9233c75a6341df2fb251d2`. Árvore limpa e `HEAD`/upstream/remoto coincidentes. Base é ancestral do HEAD; nenhum diff em `src/`, `tests/` ou `REGRAS_DO_PROJETO.md`.
- **Testes:** bateria consolidada em `tests/` focada no módulo: **549 passed, 9 subtests passed em 25,29 s**. Baterias independentes adicionais passaram com 76 testes + 5 subtestes; 59 testes; 128 testes + 4 subtestes; e 21 testes, com sobreposição. Pytest e sondas temporárias ficaram em `/tmp`.
- **Novos achados reproduzidos:** A35 alta — metadata `allow_goal_guidance="false"` habilita `GoalVectorSensor` e revela vetor de B; A36 média — checkpoint da geração seguinte omite `ranking_mode=stable`, e resume volta silenciosamente para `score`, mudando o sobrevivente; A37 média — colisões de `--output` do A→B sobrescrevem banco SQLite ou log JSONL; A38 baixa/média — `SimulationConfig` aceita `fixed_delta_seconds=True`, resultando em um segundo simulado por step; A39 baixa — `storage_benchmark --individuals 0` termina com `ValueError` e traceback.
- **Achados anteriores reexaminados:** A02/M3-02 e M3-01 (sensores/restauração e zona GOAL com tipo alternativo), A14–A17 e DOC-05 (pressão/D9/-50 e texto do regime), A23/DOC-04 (-30 legado), A24–A27/A34 (ranking/seleção/configuração) e A33 (cenário distinto de resíduos por exceção). Não foram criados IDs duplicados. Uma possível falsa penalização D9 em percurso scripted permaneceu hipótese por falta de evidência de que a revisita produziu informação nova.
- **Divergências documentais:** o escopo do relatório principal ainda citava somente A01–A13/A14+, agora corrigido para A01–A34 com novos IDs a partir de A35. Blocos “Próximo módulo” antigos são snapshots cronológicos e são superados por esta seção; a publicação do Módulo 11 foi confirmada no Git remoto.
- **Limitações:** suíte completa, Android, campanhas evolutivas longas, carga extrema e desempenho de aprendizagem não executados. Não foi demonstrado que um agente seguiu a informação de B, que a colisão ocorra sem o operador escolher caminho sobreposto, ou que a perda de ranking mode afete o executor A→B.
- **Relatório técnico:** `audit-notes/module-12.md`. Nenhum código de produção, teste oficial, regra ou configuração foi alterado. A publicação documental desta etapa será registrada após commit/push e confirmação do SHA remoto.

**Registro histórico do Módulo 12: naquele ponto, o Módulo 13 permanecia pendente; o encerramento atual está registrado abaixo e no relatório final.**


## Encerramento do Módulo 13

13. **Auditoria cruzada e consolidação final — concluído.** Relatório: `AUDITORIA_FINAL_INDEPENDENTE_2026-12-06.md`.

- SHA auditado na entrada: `a5fc59abffe14c5dfc39cfbb757f68aae3c4e0b8`.
- Estado remoto e local coincidentes; árvore limpa antes da documentação final.
- Suíte completa: `2212 passed, 33 subtests passed`, 0 falhas, 0 ignorados, 65,31 s.
- Compilação de `src` e `tests`: aprovada.
- Consolidação: 47 registros; 29 confirmados, 6 parcialmente confirmados, 2 não reproduzidos e 10 inconclusivos.
- A03–A08 e A10–A13 permanecem inconclusivos por ausência da evidência histórica original na árvore publicada; nenhum ID foi inventado, apagado ou renomeado.
- Nenhuma alteração em produção, testes oficiais, regras ou configurações; nenhum merge.

A documentação histórica anterior foi preservada. O relatório principal agora referencia o relatório final e registra a conclusão do Módulo 13.
