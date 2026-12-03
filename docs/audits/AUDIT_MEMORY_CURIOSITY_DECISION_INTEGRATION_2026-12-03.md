# Auditoria de integração entre curiosidade, memória e decisão

**Data:** 2026-12-03  
**Branch:** `main`  
**Escopo:** leitura estática do executor A→B, do ciclo de decisão e dos módulos de memória. Nenhum código de produção foi alterado.

## Resumo

O projeto já possui arquivos persistentes de novidade, conhecimento espacial, evidência coletiva, habilidades e herança. Porém, armazenamento não equivale a aprendizagem operacional. A auditoria encontrou pontos em que os dados são registrados, mas não há evidência suficiente de que influenciem a percepção e a decisão neural em condições normais do executor A→B.

## Evidências

### 1. Curiosidade mede novidade, não utilidade

`evolution/curiosity.py` calcula novidade estatística de observações e transições, com redução do sinal em revisitas. O arquivo não preserva uma descrição semântica do que foi descoberto nem valida se a informação ajudou a resolver uma situação.

No executor A→B, o sinal é acumulado por indivíduo. Ele não entra diretamente no `ScoreTracker` nem no `PopulationEvaluator`. O `BehaviorArchive` usa curiosidade como fração inferior a um ponto na qualidade, depois de descobertas e score. Na amostragem de um pai arquivado, `sample_parent()` escolhe aleatoriamente entre as entradas, sem ponderar pela qualidade.

**Conclusão:** curiosidade está ativa e influencia de forma auxiliar a preservação/seleção no executor A→B, mas ainda não representa conhecimento útil demonstrado.

### 2. A memória é armazenada e consultável, mas o caminho até a decisão é parcial

O executor A→B atribui às vidas referências para memórias semântica, de aprendizagem, coletiva e espacial. O `EpisodeRunner` consegue ingerir mensagens coletivas antes de calcular a observação e agrega evidências recebidas.

Entretanto, no construtor de vida do executor A→B:
- `memory_decision_policy = None`;
- `episodic_replay_policy = None`.

O ciclo `EpisodeRunner.decide()` só substitui a ação neural por uma ação validada quando uma política de replay está presente. Como as duas políticas são nulas no executor examinado, esse caminho de reutilização de ações não é usado ali.

Isso não é necessariamente um defeito: evita que a memória dite comandos e preserva a decisão do próprio cérebro. Mas significa que precisamos provar outra forma de influência cognitiva, por exemplo por contexto semântico/espacial disponibilizado à observação ou usado pelo próprio processo de decisão.

### 3. Entradas adicionais de contexto não estão ativadas por padrão

No executor A→B:
- `--individual-map-sensor` inicia desativado;
- `--enriched-chat-decision` inicia desativado;
- `--contextual-planning` inicia desativado.

Essas opções alteram dimensões da rede ou saídas neurais. A observação só concatena mapa individual e contexto espacial/chat quando os respectivos recursos estão habilitados.

**Incompatibilidade com a diretriz do usuário:** capacidades cognitivas devem permanecer ativas, sem interruptores para desligá-las. A configuração atual do executor ainda expõe opções de recursos cognitivos e defaults desativados. Não alterar às pressas: a remoção dessas opções e a ativação coerente dos recursos exigem revisar compatibilidade de dimensões de rede, herança de cérebros e migração dos experimentos existentes.

### 4. Conhecimento espacial não é uma rota imposta

`query_world_cell_knowledge()` restringe a consulta ao conhecimento conhecido pela vida, herdado ou explicitamente aceito. O sistema coletivo remove coordenadas, vetores, comandos e rotas dos payloads compartilhados. Isso é coerente com a regra de compartilhar evidências, não instruções de movimento.

A arquitetura deve preservar essa separação: conhecimento pode informar a decisão, mas não fornecer uma sequência de ações pronta.

## Lacunas que precisam ser comprovadas por comportamento

1. Uma descoberta de uma vida chega a outra vida/geração com evidência e confiança preservadas.
2. O agente consegue consultar esse conhecimento quando encontra contexto relevante.
3. A informação altera a percepção/contexto neural ou a decisão de forma observável, sem executar uma ação prescrita por outro agente.
4. A reutilização melhora desempenho em uma situação nova, não apenas repete o estado exato de origem.
5. O sistema distingue informação recebida, assimilada, aplicada e validada.
6. O resultado é replicável em mais de uma seed, sem desligar nenhuma capacidade cognitiva.

## Próxima sequência recomendada

1. Rastrear, recurso por recurso, quais dados de memória entram efetivamente em `_compute_observation()`, nos recursos de contexto e na decisão neural.
2. Definir testes de integração que provem o caminho percepção → decisão → ação → consequência → atualização, mantendo todas as capacidades ativas.
3. Corrigir a integração mínima necessária sem introduzir novos motores, perfis ou controles de liga/desliga.
4. Executar um cenário A→B pequeno e registrar se conhecimento previamente adquirido é recuperado e usado em situação relevante.
5. Só depois ampliar para várias seeds e ambientes.

## Limites

Esta é uma auditoria estática do código. Não demonstra que a memória nunca influencia o comportamento por outros caminhos, nem prova falha geral de aprendizagem. Também não executa um benchmark novo. A conclusão segura é que os testes atuais não comprovam, de ponta a ponta, a influência causal do conhecimento armazenado nas decisões futuras.

**Decisão:** não adicionar arquitetura nova nem desligar capacidades para comparação. Primeiro fechar a rastreabilidade e a prova de integração do cérebro existente.


## Complemento: sensores de memória conectados à entrada neural

A inspeção complementar de `run_a_to_b_population.py` e `domain/sensors.py` refinou a conclusão anterior:

- `_make_life()` sempre acrescenta `SemanticMemorySensor`, `LearnedSkillSensor` e `CollectiveSemanticSensor` ao `SensorSuite`, tanto no fluxo legacy quanto no 2+X.
- Portanto, os sinais semânticos, habilidades validadas e conhecimento semântico coletivo **já possuem um caminho direto para a observação neural**. Não é correto dizer que toda a memória está fora da decisão.
- `SemanticMemorySensor` consulta resultados associados ao contexto sensorial atual e entrega três sinais normalizados.
- `LearnedSkillSensor` entrega confiança e dois componentes da ação associada como sinais de contexto. Ele não substitui a ação neural.
- `memory_decision_policy = None` desativa apenas o replay externo de ação no executor A→B. Isso é coerente com a regra de não impor comandos memorizados; não impede os sensores de memória de informar a rede.
- A lacuna real é comprovar a cadeia completa no executor populacional e entre gerações: consolidação → herança → recuperação por contexto → presença na observação usada pela rede → mudança comportamental útil.

Foi adicionado `tests/test_memory_sensor_integration.py` para provar que evidência semântica e habilidade validada aparecem na observação e que a ação continua sendo produzida pela rede neural. O teste entrou no CI #301; o resultado ainda está pendente nesta atualização.

As entradas opcionais de mapa individual, contexto enriquecido de ofertas e planejamento contextual permanecem uma questão separada. Seus defaults/flags ainda precisam ser avaliados à luz da decisão ADR-016, sem alterar dimensões de rede ou compatibilidade de herança de forma apressada.


## Resultado CI #301 e prova de herança em andamento

- CI #301 ([47020837006](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47020837006)) terminou com sucesso: suíte Python, compilação/publicação do APK debug e limpeza de APKs antigos.
- O teste inicial cobre a presença dos sinais semânticos e de habilidades validadas na observação neural, sem substituir a ação produzida pela rede.
- Foi acrescentado um teste mais forte no commit `7e9eb7b812f730d3f80069dadb8eeeef2822c82f`: geração 0 registra evidência real nos repositórios de memória; `PopulationMemoryManager` consolida e entrega a herança à geração 1; sensores consultam o contexto do filho; os sinais herdados chegam à observação neural; a rede continua produzindo a ação.
- CI #302 ([47021332133](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021332133)) foi disparado, mas ainda estava enfileirado no momento do registro.
- Limite: o teste prova transferência e recuperação contextual em integração automatizada. Não prova que a informação herdada melhora a trajetória, o progresso ou a conclusão da missão. Essa será a próxima prova comportamental, mantendo todas as capacidades ativas.

### Correção do teste de herança após CI #302

CI #302 ([47021332133](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021332133)) identificou duas falhas no próprio teste: a média semântica do sensor é normalizada (recompensa 4,0 resulta em 0,4), e o teste precisava consolidar/liberar a memória do filho antes de encerrar o gerenciador. Asserção e cleanup corrigidos no commit `c32efbb38f6db63afd81b3361fc97bd252ecec7e`. Nenhum comportamento de produção foi alterado.

CI #303 ([47021441765](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021441765)) está enfileirado para validar a correção. Até sua aprovação, a integração herança → recuperação contextual → observação neural permanece em validação, não concluída.

 
## CI #303 — integração de herança aprovada

[GitHub Actions #303](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021441765), commit `c32efbb38f6db63afd81b3361fc97bd252ecec7e`, terminou com sucesso: 513 testes Python, 9 subtests, zero falhas; APK debug compilado e publicado; limpeza de APKs antigos aprovada.

A prova integrada cobre registro e consolidação de evidência semântica e habilidade validada pelo pai, herança pela `PopulationMemoryManager`, recuperação contextual na memória do filho, sinais presentes na observação neural e decisão de ação pela rede. A correção de CI #302 limitou-se ao teste (escala normalizada e liberação da memória ativa); não alterou produção.

**Conclusão limitada:** o canal de transferência de informação está coberto por teste automatizado. Ainda não há evidência de que a informação herdada melhore decisões, trajetória, progresso ou taxa de sucesso. O próximo trabalho deve auditar o caminho de produção do executor A→B e definir uma medição comportamental sem desligar capacidades ou fornecer ações/rotas.

 
## Auditoria complementar: caminho real do executor A→B

Depois da aprovação do CI #303, foi adicionado um teste adicional que usa `_make_life()` diretamente para criar a vida do pai e a do filho, em vez de montar manualmente os sensores do filho. O pai grava evidência semântica e habilidade validada, consolida a memória populacional; o filho é criado pelo fluxo de produção, recebe os registros herdados e os sensores anexados pelo próprio executor fornecem os sinais na observação. O teste verifica que a rede continua decidindo sem replay de ação.

- Teste: `tests/test_memory_sensor_integration.py::test_population_executor_wires_inherited_memory_into_real_child_life`.
- Commit: `c06104902efeff7e7c125947699b56319c6ef97d`.
- [CI #305](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021923304): em andamento no momento deste registro.

Esta é uma cobertura mais próxima do caminho de produção que a prova anterior, mas ainda é uma integração automatizada em mapa/contexto determinístico. Não mede se a habilidade herdada melhora a trajetória nem se a missão é concluída.


## CI #305 aprovado e auditoria do registro por experiência

[CI #305](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021923304), commit `c06104902efeff7e7c125947699b56319c6ef97d`, terminou com sucesso. O teste do nascimento real via `_make_life()` passou junto com a suíte Python, build Android debug, publicação do APK e limpeza de artefatos antigos.

A inspeção de `EpisodeRunner.step()` confirmou que cada passo real chama `learning_memory.record_outcome()` com observação, ação, recompensa e consequências, e `semantic_memory.record_outcome()` com observação, recompensa, indivíduo, geração, episódio e tick. Para proteger esse elo, foi acrescentado `test_real_episode_step_records_semantic_and_action_memory`, que executa um `step()` real e verifica as duas gravações por meio de repositórios espiões. O teste não injeta rota nem ação na rede; a ação é apenas a entrada normal do passo do episódio.

- Commit do novo teste: `22fff5a5acad8eeb635a9bcca9a677b208398a2f`.
- CI #306: execução automática disparada para validar o novo teste; resultado ainda pendente neste registro.

**Estado da cadeia de memória:** o código de produção registra experiência por passo; o teste dedicado verifica essa chamada; testes anteriores verificam consolidação, herança no nascimento real do filho e sinais chegando à observação neural. Continua sem comprovação o elo mais importante: se o conhecimento herdado muda decisões e melhora comportamento ou sucesso. Não confundir integração técnica com aprendizagem demonstrada.


## Capacidades cognitivas sempre ativas no executor A→B — implementação em validação

A auditoria confirmou que as três opções experimentais anteriores acrescentam dimensões neurais, mas são compatíveis com herança para a frente: `_make_life()` calcula a dimensão total antes de anexar o cérebro; `expand_brain()` acrescenta entradas com peso zero e novas saídas de forma determinística, preservando as entradas/saídas antigas. A expansão não consegue reduzir dimensões, mas o fluxo agora mantém uma configuração única durante toda a execução e só expande cérebros herdados antigos.

O executor A→B foi alterado para manter sempre ativas as capacidades, sem argumentos CLI de liga/desliga:

- mapa individual: 20 entradas;
- decisão de chat espacial: 3 entradas e 1 saída, com memória populacional 2+X;
- contexto enriquecido de ofertas: 5 entradas;
- planejamento contextual D8/D9: 1 saída neural adicional.

Assim, no executor A→B completo, as dimensões extras são 28 entradas e 2 saídas. A arquitetura 2+X passa a ser fixa no fluxo principal A→B, pois o chat e a herança populacional são parte da configuração completa. A opção de regime de penalidade continua separada; esta alteração não implementa a regra futura de isentar toda ação durante missão nem muda a pontuação legado.

Foram adicionados testes para verificar que `_make_life()` mantém as quatro capacidades ativas e que um cérebro antigo menor pode ser expandido para as novas dimensões preservando exatamente as saídas físicas originais quando as novas entradas são zero. CI #307 e #308 falharam porque um teste de integração ainda invocava a CLI antiga com opções que foram intencionalmente removidas. O teste foi atualizado para usar os padrões completos. CI #310 (commit `21d53127f47a6890ecad58e6ea093d74edb11e69`) está validando o ajuste; aguardar resultado final antes de marcar a alteração como aprovada.
