# Auditoria de integração ponta a ponta entre percepção, decisão, cooperação, objetivos e memória
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `cff2a14b6bc62f62701ad062d1c249cf6eee1b62`  
**Escopo:** integração entre `EpisodeRunner`, `PopulationRunner`, codec cooperativo, objetivos compartilhados, memória coletiva e sensores. Inspeção estática; nenhum teste executado.

## 1. Resumo executivo

A montagem A→B conecta sensores base, memória semântica, habilidades, conhecimento coletivo, mapa individual e saídas extras no mesmo cérebro. O executor cooperativo, por outro lado, é um caminho separado que injeta codec de comunicação e sincroniza episódios em lockstep.

A integração entre esses caminhos não é completa. Foram identificadas incompatibilidades estáticas entre saídas extras individuais e payload cooperativo, além de risco de estado parcial quando um membro falha durante o tick coletivo. O conjunto de testes cooperativos encontrado usa episódios falsos e cobre o caminho feliz, não a combinação com o executor real, memórias persistentes e falha no meio do tick.

## 2. Achados

### X1. Tick cooperativo não é atômico entre episódios, bus e quadro de objetivos
**Severidade:** crítica no executor cooperativo.

`PopulationRunner._step_cooperative()` coleta observações/decisões, publica mensagens de todos os membros, abre o tick do `SharedObjectiveBoard` e então chama `episode.step()` sequencialmente. Se um episódio falha depois de outro já ter avançado, o código chama `board.abort_tick()` e propaga a exceção.

O abort limpa conclusões pendentes do quadro, mas não desfaz:
- passos já executados por episódios anteriores;
- mensagens já publicadas no bus;
- efeitos físicos/eventos já produzidos;
- alterações locais não transacionais dos episódios.

Na chamada seguinte, os episódios podem estar em ticks diferentes e o runner rejeita a população. O tick de equipe pode terminar parcialmente aplicado.

### X2. Falha cooperativa pode também divergir estado persistente e estado vivo
**Severidade:** crítica.

`PopulationRunner.step_all()` abre transações `WorldKnowledgeMemory.round()` para as memórias usadas pela população e executa o tick dentro delas. Uma exceção pode reverter as transações persistentes, mas não reverte os mundos/episódios que já avançaram. Assim, estado vivo e memória persistida podem divergir após falha parcial.

A atomicidade do SQLite não torna atômico o conjunto de mundos, bus, quadro de objetivos e bancos.

### X3. Saídas extras do EpisodeRunner são incompatíveis com payload cooperativo
**Severidade:** alta.

`EpisodeRunner.decide()` espera `action_size + extra_output_size`, consome as saídas extras (aceite espacial, publicação voluntária, modo de plano) e retorna apenas a ação física. `PopulationRunner._step_cooperative()` espera receber de `decide()` um vetor de `codec.output_size` para publicar o payload; se recebe apenas `action_size`, trata como ação sem mensagem.

Portanto, quando saídas extras do EpisodeRunner estão habilitadas, o payload cooperativo não atravessa o mesmo caminho. Se a dimensão do payload coincidir com a dimensão de saídas extras, seus valores podem ser consumidos como decisões de outro significado; se não coincidir, o EpisodeRunner pode rejeitar a dimensão. Não existe um codec composto que declare e decodifique todos os segmentos sem ambiguidade.

### X4. Codec cooperativo não integra automaticamente suas dimensões ao contrato do cérebro
**Severidade:** alta.

`EpisodeRunner.attach_cooperative_codec()` valida tamanho sensorial local e tamanho de ação, mas não atualiza `cooperative_input_size`/`cooperative_output_size`. `attach_brain()` usa esses campos para validar dimensões, enquanto `PopulationRunner` exige dimensões do codec. A composição depende de configuração externa manual e não há um builder único que calcule, valide e registre o contrato completo de entradas/saídas.

Além disso, a observação do EpisodeRunner passa pelo codec e depois pode anexar entradas extras individuais. O tamanho esperado pelo codec, pelo EpisodeRunner e pelo cérebro precisa ser reconciliado explicitamente.

### X5. Teste cooperativo não exercita a integração com EpisodeRunner real
**Severidade:** alta para cobertura.

`tests/test_cooperative_population_runner.py` usa `FakeEpisode`, cujo `observe()` e `decide()` implementam diretamente o comportamento esperado do codec. Isso não exercita `EpisodeRunner._compute_observation()`, `EpisodeRunner.decide()`, saídas extras, sensores de memória, persistência, aceitação de mensagens ou consolidação.

Os testes de memória e cooperação validam partes isoladas, mas não há evidência de teste ponta a ponta do conjunto completo sob falha parcial.

### X6. A comunicação cooperativa e o chat semântico são canais independentes
**Severidade:** média-alta.

O bus cooperativo carrega payloads numéricos com TTL por tick; `WorldKnowledgeMemory` carrega mensagens JSON semânticas com TTL por rodada e arquivamento. Não há adaptador geral que vincule uma mensagem numérica a uma afirmação semântica, proveniência, aceitação e uso. Um sistema pode entregar mensagem pelo bus enquanto o outro armazena evidência no chat, sem um ciclo de compreensão comum.

### X7. Sensores de memória alcançam a rede, mas não provam consulta ou influência
**Severidade:** alta para avaliação.

`_make_life()` adiciona `SemanticMemorySensor`, `LearnedSkillSensor` e `CollectiveSemanticSensor` ao `SensorSuite`. Os testes confirmam que essas dimensões chegam ao vetor neural e que a ação continua sendo gerada pela rede. Não provam que a rede identificou um registro específico, selecionou-o, compreendeu sua proveniência, aceitou-o ou mudou a ação por causa dele.

Os sensores fornecem resumos numéricos agregados, não uma interface geral de atenção/consulta a evidências individuais.

### X8. Conexão física de evento não garante conexão cognitiva
**Severidade:** alta.

O fluxo A→B conecta `EpisodeRunner.step()`, eventos e registros de memória por caminhos específicos. Contudo, o pipeline de ingestão classifica tipos de mensagem/evento por ramificações fixas; o caminho `transition-evidence` pode ser incorporado automaticamente, enquanto mensagens semânticas exigem aceitação. O evento físico pode existir no recorder e não chegar como conteúdo interpretável à decisão individual.

### X9. O executor cooperativo só sincroniza o quadro, não todos os subsistemas
**Severidade:** alta.

O quadro compartilhado possui `begin_tick/end_tick/abort_tick`, mas não existe transação correspondente para o estado dos episódios, bus, eventos, memória individual e memória coletiva. A sincronização lockstep das decisões evita que mensagens do mesmo tick favoreçam membros processados depois, mas não garante commit/rollback coordenado dos efeitos.

## 3. Contrato de integração necessário

- Criar um contrato único de vetor neural com segmentos nomeados, versão, dimensões e semântica, para sensores, memória, decisões e mensagens.
- Compor codecs sem consumir uma saída como decisão de outro subsistema.
- Ter um único ponto que calcula e valida input/output size antes de anexar o cérebro.
- Definir o tick de população como unidade transacional: preparar decisões, validar todas, publicar/commit de forma coordenada ou restaurar todos os estados.
- Se rollback de mundos não for viável, usar journal/outbox com recuperação explícita e estado de tick parcialmente aplicado, sem continuar como se fosse atômico.
- Incluir bus, quadro de objetivos, episódios e bancos no contrato de checkpoint/recovery.
- Unificar proveniência entre mensagem numérica, mensagem semântica, evento físico, evidência e decisão.
- Instrumentar disponibilidade, exame, aceitação, consulta, influência, ação e consequência.
- Separar testes de integração estrutural de testes comportamentais/causais.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Usar EpisodeRunner real com codec cooperativo e confirmar dimensões do vetor observado.
2. Combinar codec cooperativo com chat espacial, mapa individual, publicação e planejamento.
3. Garantir que cada segmento de saída chega somente ao decodificador correspondente.
4. Confirmar que payload cooperativo é publicado quando saídas extras individuais estão habilitadas.
5. Injetar exceção no primeiro, segundo e último membro durante `episode.step()`.
6. Após falha, verificar igualdade de ticks ou recuperação coordenada de todos os membros.
7. Confirmar que nenhuma mensagem do tick abortado permanece visível.
8. Confirmar que quadro de objetivos, mundos e memórias persistentes refletem o mesmo commit.
9. Falhar após publicar mensagens e antes de iniciar o quadro, e validar recuperação.
10. Falhar após conclusão pendente do quadro e antes do último episódio, e validar recuperação.
11. Comparar estado persistente e estado vivo após cada ponto de falha.
12. Executar o mesmo cenário serial/paralelo e verificar equivalência observável.
13. Verificar que mensagens numéricas têm proveniência e identidade estáveis.
14. Relacionar message_id/sequence com evento, decisão e consequência.
15. Confirmar que memória recebida não é considerada compreendida só por aparecer no vetor.
16. Registrar quais dimensões sensoriais/memória foram consultadas e influenciaram a ação.
17. Garantir que eventos relevantes chegam à memória individual e coletiva conforme classificação.
18. Garantir que eventos privados/operacionais não são publicados como conhecimento coletivo.
19. Validar recovery do tick coletivo após crash entre decisões e commits.
20. Executar teste ponta a ponta com nascimento, mensagem, aceitação, herança, decisão e consequência.

## 5. Prioridade sugerida

1. Corrigir atomicidade/recuperação do tick cooperativo.
2. Criar contrato composto de entradas/saídas para EpisodeRunner e codec.
3. Testar cooperação com EpisodeRunner real e saídas extras.
4. Integrar proveniência dos canais numérico e semântico.
5. Medir influência cognitiva real dos sensores de memória.
6. Instrumentar e testar o caminho completo evento → evidência → decisão → consequência.

## 6. Limites desta rodada

- Inspecionados diretamente: `engine/population_runner.py`, `engine/episode.py`, `examples/run_a_to_b_population.py`, `cooperation/codec.py`, `cooperation/team.py`, `memory/world_knowledge.py`, `memory/population_memory.py`, `domain/sensors.py`, `tests/test_cooperative_population_runner.py`, `tests/test_memory_sensor_integration.py` e `tests/test_integration_consolidation.py`.
- Os achados de falha parcial e incompatibilidade de saídas são inferências estáticas do fluxo; não foram reproduzidos por teste.
- O protótipo cooperativo é separado do executor A→B padrão; não se afirma que o bug afete toda execução A→B.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
