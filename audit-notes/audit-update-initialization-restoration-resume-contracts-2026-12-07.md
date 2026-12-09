# Auditoria de inicialização, restauração e retomada de indivíduos
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** inspeção estática de criação de população, checkpoints por geração, retomada do serviço e snapshots temporais. Nenhum código de produção ou teste foi alterado. Nenhum teste foi executado.

## 1. Resumo executivo

A restauração possui dois caminhos com contratos diferentes:

1. **Checkpoint de geração:** reconstrói indivíduos usando `PopulationFactory`, a fase carregada e `SimulationConfig`; depois recoloca os cérebros serializados.
2. **Snapshot temporal:** desserializa uma `Population` inteira por pickle e continua o estado do scheduler. O serviço verifica somente o `phase_id` dos indivíduos, embora o manifesto também guarde revisão e SHA-256 da fase.

O segundo caminho pode aceitar um snapshot temporal de uma revisão antiga da mesma fase. Isso contorna a validação de revisão que existe no caminho de checkpoint.

Também foi confirmado que a reconstrução por checkpoint valida dimensões neurais, mas não a equivalência semântica completa dos sensores e do mundo reconstruído.

## 2. Achados

### R1. Retomada temporal não valida revisão nem hash da fase
**Severidade:** alta.

O manifesto do experimento contém `phase_id`, `revision` e SHA-256 do documento da fase. Em `CoreService._experiments_resume()`, a fase atual é carregada pelo ID, mas o caminho que restaura `population_pickle` valida apenas:

- o objeto restaurado é uma `Population`;
- o conjunto de `member.episode.phase.phase_id` é exatamente o ID carregado.

Não compara a revisão da fase restaurada com `phase_info.revision`, nem calcula/compara o SHA-256 do documento restaurado com `phase_info.sha256`.

A diferença é material: o snapshot temporal contém o mundo e os episódios antigos serializados. A retomada usa esses objetos antigos, embora o serviço tenha carregado a fase atual. O caminho de checkpoint normal, em contraste, rejeita `phase_id` ou `phase_revision` diferentes em `FileGenerationCheckpointRepository.load()`.

**Conclusão comprovada estaticamente:** o caminho temporal não aplica o mesmo contrato de identidade/revisão de fase aplicado pelo caminho de checkpoint.

**Limite:** não foi feita alteração controlada de revisão nem executada retomada para demonstrar o efeito em runtime. A aceitação decorre diretamente da condição de validação observada.

### R2. Checkpoint recria o mundo a partir dos defaults atuais e valida apenas dimensões da rede
**Severidade:** alta para continuidade cognitiva e reprodutibilidade.

`FileGenerationCheckpointRepository.save()` persiste:
- `SimulationConfig`;
- metadata da população;
- IDs, linhagem, histórico, papel e cérebro de cada indivíduo;
- dados de avaliação/evolução.

No carregamento, `load()` chama `PopulationFactory.create()` com a fase fornecida, configuração de simulação e dimensões do primeiro cérebro salvo. A fábrica cria novos `EpisodeRunner`, corpos, componentes e sensores a partir da fase e dos construtores atuais. Em seguida, o loader substitui os cérebros recém-criados pelos cérebros serializados.

A validação da fábrica confirma `input_size` e `output_size`. Não compara um hash semântico do contrato sensorial, parâmetros efetivos de cada sensor, versão de significado das dimensões, nem o estado integral do mundo reconstruído com o mundo original.

Consequência arquitetural: uma alteração futura em defaults, sensores, propriedades ou construção de entidades pode produzir um mundo/percepção diferente, mas com as mesmas dimensões de entrada. O checkpoint pode então ser aceito e os pesos antigos interpretar sinais novos.

Este achado conecta a auditoria de configuração efetiva e a auditoria anterior de compatibilidade sensorial diretamente ao mecanismo real de restauração.

**Limite:** não foi introduzida uma alteração de sensor nem executado round-trip nesta rodada. Não afirmo que um checkpoint atual específico esteja incompatível.

### R3. O snapshot temporal não tem envelope próprio de identidade da execução/fase
**Severidade:** alta, relacionado a R1.

`TemporalPopulationRunner.to_dict()` salva duração, scheduler, contagem de sucessos, estado concluído, seed e mapas de linhagem/geração. Não salva `experiment_id`, `phase_id`, `phase_revision` ou hash da fase.

`TemporalLiveRun._persist_lifecycle()` serializa a população por pickle, separando temporariamente quatro campos de runtime ligados a callbacks/memórias. O arquivo `LifecycleStateRepository` persiste o objeto `state` com schema version 1, sem digest de conteúdo.

O diretório por experimento reduz a chance de cruzamento acidental entre execuções, mas o próprio envelope não prova a qual experimento e revisão o snapshot pertence. A identidade depende exclusivamente do caminho do arquivo e de validações feitas pelo chamador.

**Recomendação:** incluir envelope com IDs do experimento/população, fase e revisão, hash do documento da fase, versão do código/schema, configuração efetiva e hash do snapshot. Validar esse envelope antes de desserializar/reativar o estado.

### R4. A retomada temporal reaplica algumas políticas de runtime, mas não verifica equivalência integral
**Severidade:** média-alta.

Ao iniciar `TemporalLiveRun`, o código:
- lê o estado lifecycle;
- chama `coordinator.begin_generation()`;
- religa o chat com `wire_chat()`;
- recria o runner;
- reconstrói scheduler e `TemporalPopulationRunner` com o estado restaurado.

`begin_generation()` reaplica a política de vida do coordenador, memória coletiva, classificador, política de retenção e algumas referências de runtime. Isso é uma proteção útil.

Porém, não existe uma verificação final de equivalência entre:
- o perfil original do indivíduo;
- o perfil desserializado;
- os recursos religados;
- a configuração declarada no manifesto;
- a configuração efetiva depois da retomada.

O snapshot temporal guarda a população por pickle, enquanto alguns recursos são removidos antes da serialização e reconstruídos por caminhos externos. Não há relatório de reconciliação dizendo quais recursos foram preservados, removidos, reanexados ou alterados.

## 3. Diferenças confirmadas entre os caminhos

| Contrato | Checkpoint de geração | Snapshot temporal |
|---|---|---|
| Mundo/episódio | Recriado pela fase atual | Restaurado por pickle |
| Cérebro | Restaurado do JSON | Incluído no pickle |
| Revisão da fase | Validada contra o checkpoint | Não comparada no caminho de pickle |
| Hash da fase | Não consta no checkpoint | Consta no manifesto, mas não é comparado ao snapshot |
| Scheduler temporal | Não é o estado principal do checkpoint | Restaurado separadamente |
| Recursos runtime | Reanexados pelo coordenador | Alguns são destacados antes do pickle e reanexados depois |
| Contrato sensorial semântico | Não validado integralmente | Não há reconciliação explícita |

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado nesta auditoria.

1. Criar snapshot temporal na revisão N, salvar, alterar a fase para revisão N+1 e tentar retomar; exigir rejeição explícita ou migração declarada.
2. Repetir com mesmo `phase_id` e revisão diferente, verificando que o caminho temporal não contorna a validação.
3. Repetir com conteúdo da fase alterado sem incremento de revisão; comparar SHA-256 e exigir rejeição.
4. Garantir que o caminho de checkpoint e o temporal usem a mesma política de identidade da fase.
5. Fazer round-trip de checkpoint sem mudanças e comparar entidades, componentes, sensores, ordem, parâmetros, dimensões e hashes.
6. Alterar um parâmetro sensorial mantendo o mesmo `input_size`; impedir restauração silenciosa com pesos antigos.
7. Alterar a ordem de sensores mantendo a mesma dimensão total; exigir incompatibilidade semântica.
8. Alterar propriedades de uma entidade mantendo a topologia e IDs; exigir validação do hash do mundo reconstruído.
9. Salvar snapshot temporal, reiniciar o serviço e verificar que scheduler, população, linhagens e recursos runtime são religados uma única vez.
10. Verificar que cada campo removido antes do pickle tem um mecanismo explícito de restauração e diagnóstico.
11. Comparar a configuração efetiva antes/depois da retomada e exigir igualdade ou um evento de migração auditável.
12. Validar que o estado lifecycle pertence ao mesmo `experiment_id`, população, fase e revisão do manifesto.
13. Corromper o snapshot e confirmar erro explícito sem executar estado parcial.
14. Testar migração de schema lifecycle e incompatibilidade de versão de código sem assumir compatibilidade por padrão.
15. Confirmar que a política de vida, memória, chat, comunicação, objetivos compartilhados e orçamento permanecem idênticos após retomada.

## 5. Prioridade sugerida

1. Corrigir o contrato de identidade/revisão/hash no snapshot temporal.
2. Criar envelope verificável e versionado para snapshots lifecycle.
3. Persistir hash do contrato sensorial e da configuração efetiva por indivíduo.
4. Exigir equivalência semântica, não apenas igualdade de dimensões, no checkpoint.
5. Adicionar diagnóstico de reconciliação pós-restauração.
6. Só então investigar migrações automáticas entre versões, com testes explícitos de preservação.

## 6. Limites desta rodada

- Inspeção estática somente.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` não foi alterada.
