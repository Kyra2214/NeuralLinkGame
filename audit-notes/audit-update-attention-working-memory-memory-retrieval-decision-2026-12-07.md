# Auditoria: atenção, memória de trabalho, recuperação e decisão

Data: 2026-12-07  
Branch: `fix/key-door-chat-stall-audit-2026-12-07`  
Escopo: leitura estática de sensores, composição da observação neural, recuperação de memória, saídas de decisão e executor A→B. Nenhum código de produção/teste foi alterado e nenhum teste foi executado nesta etapa.

## Resumo executivo

O cérebro não está desconectado da memória. No executor populacional A→B, cada indivíduo recebe na observação neural três sensores de memória: `SemanticMemorySensor`, `LearnedSkillSensor` e `CollectiveSemanticSensor`. A configuração atual também força o mapa individual, a decisão enriquecida de chat e o planejamento contextual como capacidades ativas.

Entretanto, a recuperação é majoritariamente automática e baseada em correspondência de vetores sensoriais, enquanto a observação é uma concatenação fixa de sensores. Não foi encontrado um mecanismo geral de atenção que escolha entidades/conteúdos relevantes, nem uma memória de trabalho com itens selecionáveis, manutenção, atualização, descarte e consulta deliberada pelo indivíduo.

A rede tem saídas adicionais para decisões específicas já previstas (aceitar oferta espacial, publicar experiência, modo de plano), mas não uma interface neural geral para decidir qual memória consultar, qual mensagem semântica examinar, qual hipótese manter em foco ou qual informação ignorar.

## Evidências

### 1. A observação neural é uma concatenação fixa

Arquivo: `domain/sensors.py` (`SensorSuite.observe`) e montagem de vida em `examples/run_a_to_b_population.py`.

- Cada sensor é lido em ordem e seus valores são concatenados.
- Os três sensores de memória são anexados ao final da suíte base.
- O cérebro recebe os sinais junto com os demais valores, sem seleção dinâmica de subconjunto.
- A ordem e a dimensão são parte do contrato estrutural da rede e dos snapshots/herança.
- Não foi encontrado um módulo geral de atenção que atribua relevância por entidade, objetivo cognitivo, incerteza, novidade informativa ou tarefa em curso.

Isso não significa que a rede não possa aprender pesos diferentes para entradas. Significa que não existe um mecanismo explícito e auditável de atenção/seleção de conteúdo antes da decisão.

### 2. Recuperação semântica individual usa o contexto sensorial completo

`SemanticMemorySensor.read()` lê os sensores de contexto, concatena seus valores e chama `memory.features(context)`. O resultado tem três dimensões agregadas: confiança do contexto, recompensa média e tendência positiva.

A recuperação é automática para o contexto atual. O cérebro recebe indicadores agregados, não uma lista de memórias candidatas, entidades relacionadas, conteúdo da relação, evidência, fonte ou alternativas concorrentes.

A API semântica pode ter capacidade de consulta mais rica, mas este sensor não a expõe ao cérebro. Portanto, não se deve confundir a existência de uma API de consulta com uma escolha neural de qual memória consultar.

### 3. Habilidade aprendida é recuperada por igualdade de assinatura

`LearnedSkillSensor.read()` constrói o contexto com os sensores base e chama `LearningMemoryRepository.query(context, limit=1)`.

- A memória usa hash de observação quantizada.
- Só retorna habilidades validadas.
- O sensor expõe confiança e os dois primeiros componentes da ação associada.
- Não expõe a descrição semântica da habilidade, alvo, pré-condições, consequência, evidências ou alternativas.
- O sinal da ação é contexto de entrada, não comando; o cérebro ainda produz a própria ação.

Isso preserva autonomia de ação, mas restringe recuperação a contexto sensorial muito semelhante. Não há mecanismo geral para recuperar por significado, relação, affordance, causa, entidade ou pergunta atual.

### 4. Conhecimento coletivo chega como quatro agregados

`CollectiveSemanticSensor` entrega presença, proporção de sucessos, proporção de falhas e confiança média.

O sensor não entrega mensagens individuais, conteúdo semântico, remetentes, proveniência, evidência contraditória ou identificadores para o cérebro selecionar uma mensagem. A decisão de aceite semântico individual existe como API externa, mas não foi localizado output neural correspondente para escolher mensagens semânticas específicas.

Há uma interface neural separada para ofertas espaciais e para publicação voluntária. Isso não constitui atenção geral sobre conhecimento coletivo.

### 5. O mapa individual pode fornecer contexto espacial, mas é um canal distinto

O executor A→B força `individual_map_sensor=True`, `enriched_chat_decision=True` e `contextual_planning=True` na configuração efetiva do experimento. O mapa individual acrescenta sinais espaciais; o planejamento usa o próprio mapa individual para classificar alvos espaciais; o chat enriquecido acrescenta contexto para a decisão sobre ofertas.

Esses mecanismos são capacidades úteis, porém especializadas. Não formam uma memória de trabalho universal nem uma política geral de atenção para objetos, propriedades, ferramentas, NPCs e relações causais.

### 6. As saídas neurais extras são decisões especializadas

Em `EpisodeRunner.decide()`, as saídas extras podem controlar:
- aceite/recusa de oferta espacial;
- publicação/retensão de experiência;
- modo de planejamento contextual.

O número e a ordem das saídas são configurados por flags explícitas. Não foi encontrado output geral para:
- escolher uma memória semântica específica;
- examinar ou ignorar uma mensagem semântica individual;
- manter/descartar um item na memória de trabalho;
- selecionar entidade/objeto para investigação;
- pedir recuperação de uma relação ou evidência;
- escolher entre hipóteses concorrentes.

### 7. Replay de ação existe, mas não é o caminho padrão A→B

`EpisodicReplayPolicy` pode localizar uma ação de uma transição anterior com contexto idêntico, recompensa não negativa e, por padrão, episódio bem-sucedido. Conflito entre ações candidatas resulta em nenhuma ação.

No executor A→B, `episodic_replay_policy=None` e `memory_decision_policy=None`. Portanto, não há substituição da ação neural por replay nesse fluxo. Isso é coerente com a exigência de que o cérebro escolha, mas torna ainda mais importante demonstrar que os sinais contextuais de memória são recuperados e influenciam utilmente a decisão.

Testes de integração existentes provam que os sensores de memória chegam à observação neural e que a ação continua sendo produzida pela rede. Também há teste de herança, recuperação contextual e presença no cérebro descendente. Esses testes provam conectividade estrutural, não melhoria comportamental, atenção seletiva ou compreensão semântica.

### 8. Memória de trabalho não foi encontrada como contrato explícito

A observação atual é reconstruída a partir dos sensores a cada leitura; o buffer episódico registra transições. Há filas de mensagens e estados pendentes em subsistemas especializados, mas não foi encontrado um espaço cognitivo universal com:
- itens em foco;
- capacidade/limite explícito;
- manutenção temporária;
- atualização por evidência nova;
- competição por atenção;
- descarte/expiração cognitiva;
- recuperação voluntária;
- origem e confiança por item;
- distinção entre informação percebida, lembrada, aceita e atualmente usada.

Não afirmar que a rede não possui estado interno: a rede e suas ativações têm estado computacional. A conclusão é que não há uma memória de trabalho semântica explícita, inspecionável e governada pelo indivíduo no contrato analisado.

## Conclusões

1. Memória semântica, habilidades validadas e conhecimento coletivo chegam à observação neural no executor A→B.
2. O mapa individual, chat enriquecido e planejamento contextual também são forçados ativos no fluxo atual.
3. Recuperação de habilidade e memória semântica é automática por assinatura/contexto sensorial, com poucos sinais agregados.
4. Conhecimento coletivo não oferece ao cérebro conteúdo individual de mensagens semânticas para seleção neural.
5. A observação é concatenação fixa, sem mecanismo geral explícito de atenção.
6. As saídas adicionais tratam decisões especializadas, não seleção universal de memória/atenção.
7. Replay de ação está desativado no A→B; isso mantém autonomia, mas não comprova que o conhecimento recuperado melhora decisões.
8. Os testes existentes comprovam conexão de dados, não efeito causal no comportamento.
9. Não foi localizado contrato universal de memória de trabalho semântica.

## Direção arquitetural a avaliar

- Separar memória de longo prazo, memória episódica, memória de trabalho e observação sensorial, com contratos claros.
- Permitir que o indivíduo escolha quais itens disponíveis examinar/manter/ignorar, sem receber conteúdo privado de B.
- Expor candidatos com conteúdo, proveniência, confiança, escopo e evidência, em vez de apenas agregados quando uma decisão exige detalhe.
- Permitir recuperação por relações e significado contextual, não apenas hash de vetor sensorial.
- Manter o cérebro como decisor final; sinais de memória devem informar, não executar ações por ele.
- Tratar atenção como alocação limitada e observável, sem transformar novidade ou recompensa em prioridade obrigatória.
- Permitir que o indivíduo mantenha informação relevante por vários passos e a atualize diante de evidência contraditória.
- Distinguir recebido, percebido, examinado, aceito, mantido em foco, usado e descartado.
- Registrar por que um item entrou/saiu do foco, com proveniência, sem converter telemetria do observador em percepção neural.
- Validar com testes comportamentais: mesma situação com e sem memória relevante; memória contraditória; distrações; múltiplas mensagens; foco que persiste e é revisado; herança de conhecimento consultável.
- Provar utilidade em mecânica fictícia, sem allowlists de objetos/eventos.

## Testes de regressão necessários

1. Sensor de memória retorna conteúdo/candidatos com proveniência quando a tarefa exige detalhe, não apenas agregados.
2. O indivíduo pode escolher examinar ou ignorar uma mensagem semântica específica.
3. Mensagem recebida não entra automaticamente na memória de trabalho.
4. Item aceito pode permanecer em foco por mais de um tick e ser atualizado por evidência nova.
5. Informação contraditória não é descartada por ordem de chegada; ambas as proveniências permanecem acessíveis.
6. Capacidade limitada de foco não apaga a memória de longo prazo.
7. Recuperação semântica funciona quando observações numéricas variam dentro de equivalência contextual validada.
8. Contextos semanticamente distintos não colidem apenas porque o hash sensorial é igual.
9. Habilidade recuperada apresenta pré-condições/escopo e não é aplicada automaticamente.
10. Replay de ação continua opcional e conflito de ações resulta em decisão neural, não em escolha arbitrária.
11. O cérebro recebe memória herdada específica com evidência e consegue consultá-la, não apenas um agregado.
12. Atenção não recebe posição, direção, distância ou dica derivada de B.
13. Debug e telemetria não são confundidos com memória de trabalho do indivíduo.
14. Teste com entidades e relações fictícias funciona sem novo sensor ou branch específico por nome.
15. Medição A/B demonstra mudança comportamental útil atribuível à memória, sem impor rota ou ação.
16. Alterar a ordem dos sensores sem atualizar o contrato versionado deve ser rejeitado; migração explícita deve preservar semântica.

## Limites

- Leitura estática da branch indicada; nenhum teste foi executado nesta etapa.
- Testes de integração existentes foram inspecionados, não reexecutados.
- Não foi feito experimento A/B de comportamento nem análise de ativações em execução real.
- Não se conclui que a rede seja incapaz de aprender atenção implícita em seus pesos; conclui-se que não há mecanismo geral explícito e auditável de atenção/memória de trabalho nos contratos examinados.
- Nenhum código de produção ou teste foi alterado.
- Nenhuma CI, PR ou merge foi iniciado.
