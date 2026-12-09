# Auditoria: recuperação de execução, checkpoints e estado temporal

**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** diário de recuperação, checkpoints de geração, retomada via serviço e persistência temporal de execuções ao vivo.  
**Limite:** inspeção estática. Nenhuma interrupção foi simulada e nenhum teste foi executado nesta etapa.

## 1. Resumo executivo

O projeto possui dois caminhos de recuperação com granularidades diferentes:

1. **Execução por geração:** checkpoint atômico da população no início de cada geração, diário de recuperação e retomada na última fronteira íntegra.
2. **Execução temporal ao vivo:** arquivo `lifecycle-state.json` atualizado após cada tick, contendo estado do scheduler e um `population_pickle` serializado em Base64.

A separação é intencional: o primeiro caminho não promete retomar o tick exato; o segundo tenta preservar o estado temporal em andamento. O código tem proteção contra gravação parcial e reconciliação de uma janela específica entre checkpoint e diário, mas os contratos de integridade e fallback não são equivalentes entre os dois caminhos.

## 2. Recuperação por fronteira de geração

Arquivos:
- `src/neural_link_game/persistence/run_recovery.py`
- `src/neural_link_game/persistence/generation_checkpoint_repository.py`
- `src/neural_link_game/evolution/coordinator.py`

### Comportamentos confirmados

- `begin_generation()` registra geração ativa e checkpoint de retomada.
- `record_failure()` registra exceção e preserva o checkpoint anterior.
- `complete_generation()` só avança o ponteiro depois da conclusão e da gravação do próximo checkpoint.
- Se o próximo checkpoint foi salvo e o processo caiu antes de atualizar o diário, `restore_interrupted_run()` procura o checkpoint pendente e reconcilia o diário.
- Checkpoint é gravado somente no início da geração, exigindo mundo no tick zero e experiência vazia.
- O checkpoint contém configuração de simulação, metadados da população, indivíduos, linhagem, histórico e cérebros.
- O documento de checkpoint v2 possui SHA-256 do payload.
- A restauração exige a mesma fase e revisão.
- O serviço cria diretório de execução próprio por experimento em `runs/<experiment_id>/`.

### Limite explícito

A retomada por geração recomeça da fronteira íntegra. Não restaura o tick exato de uma geração interrompida no modo rápido. Isso está documentado e não deve ser descrito como retomada intraepisódio.

## 3. Validação do checkpoint: envelope versus conteúdo executável

O checkpoint v2 valida envelope, identidade e SHA-256. `list_checkpoints()` marca o arquivo como válido após essas verificações, sem reconstruir integralmente a população e validar cada cérebro.

Consequência: integridade binária/criptográfica do documento não garante integridade semântica do estado executável. Um documento pode ter hash correto e ainda conter cérebro, metadado ou estrutura incompatível, falhando somente em `load()`.

Há registro de auditoria anterior de caso em que `list_checkpoints()` marcou como válido um checkpoint com cérebro estruturalmente inválido; `load()` rejeitou depois. O caminho `load_latest()` seleciona o mais recente da lista filtrada como válido e não demonstra fallback automático ao checkpoint anterior quando a reconstrução estrutural falha.

O status precisa distinguir pelo menos:
- arquivo legível;
- envelope/schema íntegro;
- digest correto;
- fase/revisão compatível;
- estado estruturalmente reconstruível;
- estado operacionalmente restaurável com as dependências exigidas.

## 4. Estado temporal ao vivo

Arquivos:
- `src/neural_link_game/service/live_run.py`
- `src/neural_link_game/persistence/lifecycle_state_repository.py`
- `src/neural_link_game/service/core_service.py`

### Comportamentos confirmados

- `TemporalLiveRun` carrega o estado lifecycle ao iniciar.
- Após cada tick, `_persist_lifecycle()` serializa scheduler e população em andamento.
- Antes de serializar, remove temporariamente referências runtime específicas dos episódios e as restaura em memória após o pickle.
- O pickle da população é armazenado em Base64 no documento JSON.
- `LifecycleStateRepository.save()` escreve em arquivo temporário, faz flush/fsync e substitui o arquivo final com `os.replace()`.
- `experiments.resume` tenta restaurar primeiro o estado lifecycle; se não houver população pickle, tenta a recuperação pelo diário/checkpoint.
- O serviço valida que a população restaurada pertence à fase esperada.

### Lacunas e riscos

1. **Sem histórico de snapshots lifecycle:** um único arquivo é substituído a cada tick. Não há versões anteriores para fallback caso o arquivo atual fique ilegível ou semanticamente inválido.
2. **Sem digest próprio:** o envelope lifecycle contém schema e state, mas não checksum do estado/pickle.
3. **Validação estrutural limitada na leitura:** o repositório valida JSON, versão e tipo de `state`; a validação da população ocorre depois do `pickle.loads()`.
4. **Falha de leitura interrompe a retomada:** erro de JSON/schema no lifecycle não é convertido em tentativa explícita de fallback para checkpoint íntegro. O caminho de retomada lê o lifecycle antes de decidir usar o checkpoint.
5. **Pickle pressupõe origem confiável:** carregar pickle deve permanecer restrito a arquivos locais gerados pelo próprio aplicativo. Não deve ser aceito como formato de importação de bundles ou conteúdo externo não confiável.
6. **Dependências runtime são reconstruídas:** referências como classificador de descoberta, memória coletiva e WorldKnowledgeMemory são removidas do pickle e precisam ser reconectadas após a restauração. É necessário verificar que todas as referências e callbacks são reinstalados antes do próximo tick.
7. **Estado compartilhado fora do pickle:** bancos coletivos e outros arquivos por experimento são persistidos separadamente. A retomada depende de que esses arquivos correspondam à mesma geração e versão de conhecimento do snapshot.
8. **Efeitos de inicialização:** o construtor temporal chama `coordinator.begin_generation()` mesmo quando recebe um snapshot lifecycle existente. Essa chamada pode limpar bus cooperativo, reinicializar quadro compartilhado e reconfigurar runtime. É necessário testar quais desses efeitos são corretos e quais podem apagar estado que o snapshot pretendia preservar.
9. **Atomicidade não equivale a histórico:** fsync + replace protege a publicação do arquivo atual, mas não permite voltar ao estado anterior se o arquivo completo for perdido ou corrompido depois.

Não foi demonstrado que esses riscos tenham causado perda real em execução. São lacunas de contrato e cenários que precisam de regressão dirigida.

## 5. Consistência entre diário, checkpoint, lifecycle e bancos auxiliares

O sistema mantém várias fontes:
- manifesto do experimento;
- diário de recuperação;
- checkpoint de geração;
- lifecycle temporal;
- bancos coletivos/experiência;
- episódios e snapshots de cérebro do repositório experimental.

Cada arquivo possui seu próprio mecanismo de gravação. A ordem do checkpoint de geração e do diário tem reconciliação explícita. Não foi encontrado um protocolo único que compare todos os artefatos e determine se representam o mesmo ponto lógico de execução.

A retomada precisa validar:
- mesmo experiment_id;
- mesma fase e revisão;
- mesma seed e política de vida;
- mesma geração/tick global;
- mesmo scheduler e fila de nascimentos;
- mesmos indivíduos vivos, IDs e linhagens;
- mesma versão dos bancos de conhecimento;
- mesma configuração neural/sensorial;
- mesmo estado de objetivos compartilhados e mensagens, quando aplicável.

Se um artefato estiver ausente ou divergente, o sistema deve declarar qual estado pode ser recuperado e qual será perdido, sem montar silenciosamente uma mistura de épocas diferentes.

## 6. Contrato de recuperação proposto

1. Todo snapshot deve declarar experiment_id, ponto lógico (geração/tick), fase/revisão, seed e versões de schema.
2. Integridade do arquivo e validade semântica devem ser verificações distintas.
3. Um checkpoint só deve ser chamado de restaurável após validação estrutural suficiente ou após restauração isolada bem-sucedida.
4. Falha estrutural no checkpoint mais recente deve permitir avaliar o anterior, sem esconder corrupção nem misturar gerações.
5. Lifecycle deve possuir checksum e pelo menos uma estratégia de fallback versionado.
6. Falha lifecycle deve permitir fallback explícito ao checkpoint de geração, informando que ticks da geração em curso serão perdidos.
7. Bancos auxiliares devem expor versão/ponto lógico compatível com o snapshot.
8. A restauração deve religar todas as dependências runtime antes de permitir o próximo passo.
9. A reconciliação deve ser idempotente e registrar o artefato escolhido e o motivo.
10. Pickle deve ser tratado como formato privado e confiável, nunca como entrada externa.
11. A retomada deve preservar isolamento do experimento e recusar arquivos de outro ID.
12. A interface deve informar se retomou tick exato, fronteira de geração ou fallback degradado.

## 7. Testes de regressão necessários

1. Interrupção após diário iniciado, antes do primeiro tick.
2. Interrupção em tick intermediário temporal e restauração do mesmo tick/scheduler.
3. Lifecycle JSON truncado com checkpoint válido: fallback explícito e estado degradado informado.
4. Lifecycle JSON válido com Base64/pickle inválido: rejeição segura e fallback conforme política.
5. Checkpoint mais recente com digest correto e cérebro estruturalmente inválido: rejeitar e tentar anterior válido, se compatível.
6. Checkpoint mais recente com fase/revisão divergente: não misturar com execução atual.
7. Interrupção após salvar checkpoint seguinte e antes de atualizar diário: reconciliação idempotente.
8. Interrupção após gravar relatório de geração e antes de checkpoint: repetição idêntica sem duplicar nem sobrescrever divergência.
9. Bancos coletivos e snapshot com versão/ponto lógico divergente: rejeitar ou recuperar com degradação explícita.
10. Restauração religa classificador, memória coletiva, WorldKnowledgeMemory, bus e quadro compartilhado sem duplicar inscrições.
11. Retomada mantém IDs, linhagem, fila FIFO de nascimentos e relógio global.
12. Dois experimentos não compartilham diário, lifecycle, checkpoint ou banco auxiliar.
13. Arquivo lifecycle ausente em execução temporal: política explícita de fallback, sem assumir tick zero como retomada exata.
14. Falha durante escrita lifecycle não deixa arquivo temporário tratado como snapshot válido.
15. Snapshot de origem externa não é desserializado como pickle confiável.

## 8. Conclusão

A recuperação por geração tem contrato claro e reconciliação de uma janela crítica. O modo temporal vai além, salvando estado após cada tick, mas usa um arquivo único com validação mais simples e sem fallback histórico. A principal frente é unificar a identidade do ponto lógico e validar consistência entre lifecycle, checkpoints, diário e bancos auxiliares.

A arquitetura deve ser honesta sobre a granularidade recuperada: tick exato, fronteira de geração ou fallback degradado. Não se deve declarar retomada integral quando apenas o cérebro/população de uma fronteira foi restaurado.

Nenhuma alteração de código de produção foi realizada. Nenhuma interrupção foi simulada e nenhum teste foi executado nesta auditoria.
