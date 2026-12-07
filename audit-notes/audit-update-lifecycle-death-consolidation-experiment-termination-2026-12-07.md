# Auditoria: ciclo de vida, consolidação, morte e encerramento de experimentos

**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** executor A→B 2+X, `PopulationMemoryManager`, consolidação de memória, scheduler temporal, reprodução e encerramento global.  
**Limite:** inspeção estática. Nenhum experimento ou teste foi executado nesta etapa.

## 1. Resumo executivo

Foram identificados dois caminhos de ciclo de vida que não compartilham o mesmo contrato cognitivo:

1. **Executor A→B 2+X:** cada vida recebe um slot de memória individual. Na morte, o executor chama `consolidate_and_release()` antes de criar o substituto. A consolidação publica conhecimento/evidências no banco de herança, limpa o slot e só então o torna reutilizável.
2. **Executor temporal genérico:** `TemporalPopulationRunner` registra mortes no `BirthScheduler` e cria substitutos via `PopulationBreeder.breed_replacement()`. O caminho inspecionado não integra `PopulationMemoryManager`, `load_inheritance()` ou `consolidate_and_release()`. O descendente recebe cérebro mutado, mas não há transferência explícita de memória cognitiva nesse executor.

No A→B, o encerramento por limite global ou interrupção deixa as memórias dos indivíduos ainda ativos persistidas nos slots individuais, mas não as consolida automaticamente. Isso preserva os arquivos, porém não transforma os dados em herança coletiva consultável. O próprio resumo do experimento expõe os caminhos desses bancos ativos. Testes existentes esperam slots ativos após um smoke limitado, portanto a consolidação de sobreviventes no encerramento é uma decisão de política ainda não fechada, não um defeito que esta auditoria possa declarar.

## 2. Executor A→B: morte individual e reposição

Arquivo: `src/neural_link_game/examples/run_a_to_b_population.py`.

### Fluxo confirmado

Quando uma vida deixa de estar em execução:

1. O executor registra resultado, motivo, score, passos, posição final e diagnósticos.
2. O cérebro pode ser registrado no arquivo comportamental se houver descoberta individual ou curiosidade positiva.
3. A seleção de pai para o substituto é feita separadamente, com regras específicas para morte por score floor, Alfa vivo, arquivo comportamental ou nova linhagem aleatória.
4. A memória da vida encerrada é consolidada por `population_memory.consolidate_and_release()`.
5. Só depois é chamado `_make_life()` para criar o substituto.
6. O novo indivíduo adquire slot individual e carrega referências consolidadas/snapshot vivo do pai de memória selecionado.
7. O cérebro herdado é mutado independentemente da herança cognitiva.

A ordem evita reutilizar o slot da vida morta antes da confirmação da consolidação. Também deixa explícito que pai do cérebro e pai da memória podem ser selecionados por critérios próprios; a auditoria precisa manter essa distinção observável.

### Limites

- A consolidação é disparada no caminho normal de morte individual e no caminho de vitória do vencedor.
- O caminho de encerramento global sem vencedor não consolida todos os indivíduos ainda ativos.
- A interrupção por teclado também sai do laço sem consolidar automaticamente os sobreviventes.
- Os bancos individuais remanescentes não são apagados: aparecem no resumo em `active_individual_databases`.
- O executor fecha o lock de memória, mas não chama `PopulationMemoryManager.close()`; esse método recusaria o fechamento enquanto houver slots ativos.
- Não foi identificado um protocolo de encerramento que classifique cada slot como consolidado, preservado para retomada, arquivado sem consolidação ou descartado por política explícita.

A decisão de manter vidas ativas sem consolidar no fim já aparece como escolha de política em documentação anterior. O problema auditado é a ausência de um contrato de encerramento explícito que torne a escolha, os dados preservados e a possibilidade de retomada inequívocos.

## 3. Consolidação e liberação de slot

Arquivo: `src/neural_link_game/memory/population_memory.py`.

### Proteções existentes

- `consolidate_and_release()` exporta conhecimento e evidências do slot.
- A consolidação usa transação no banco de herança.
- `consolidation_id` é determinístico a partir de indivíduo e episódio.
- Evidências têm hash único; a consolidação é idempotente.
- Agregados são reconstruídos a partir das evidências canônicas, evitando somar snapshots duplicados.
- O lote é registrado como `committed` antes da limpeza do slot.
- Depois do commit, os dados locais são limpos e o lote passa a `cleared`.
- Só depois o indivíduo sai de `_active` e o slot entra em `_free_slots`.
- Na inicialização, `recover_committed_consolidations()` limpa slots cujo lote ficou confirmado como `committed` após uma interrupção.
- Slots sem confirmação de limpeza são classificados como órfãos e não são reutilizados automaticamente.
- `close()` recusa fechar o gerenciador se ainda houver indivíduos ativos.

Esse protocolo protege contra reutilização prematura e perda por queda entre commit e limpeza.

### Limites

1. **Recuperação de órfãos é preservação, não retomada cognitiva:** `orphaned_slots` identifica arquivos não confirmados como limpos, e o alocador evita reutilizá-los. Não foi identificado um fluxo geral que reabra o indivíduo órfão, associe seu ID/episódio e ofereça sua memória para retomada ou herança.
2. **Slot ativo sem registro durável de identidade no gerenciador:** `_active` e `_slot_by_id` são mapas em memória. Após reinício, os arquivos não são automaticamente reconstituídos como indivíduos ativos.
3. **Lote por indivíduo/episódio:** a chave determinística é boa para repetição, mas o protocolo depende de identidade estável de indivíduo e episódio em todas as tentativas de recuperação.
4. **Limpeza não é exportação integral do runtime:** o método limpa as tabelas cognitivas conhecidas do slot, mantendo schema/identidade; dados de runtime e referências externas precisam ter política própria.
5. **Fechamento rígido:** o gerenciador não oferece uma operação explícita de encerramento que preserve slots ativos e registre que eles não foram consolidados. O chamador precisa conhecer essa política.

## 4. Executor temporal genérico: nascimento e morte sem integração cognitiva

Arquivos:
- `src/neural_link_game/evolution/experiment_lifecycle.py`
- `src/neural_link_game/evolution/breeding.py`
- `src/neural_link_game/engine/population_runner.py`

### Comportamentos confirmados

- `TemporalPopulationRunner._observe_finished()` identifica `dead`, `failure` e `timeout`.
- O scheduler registra morte, linhagem, pai e tick, decrementa sobreviventes e enfileira reposição.
- A fila FIFO preserva nascimentos pendentes.
- O descendente é criado por `breed_replacement()`, com cérebro mutado e metadados de linhagem.
- O runner registra resultado do episódio encerrado em `member.history`.
- O estado temporal serializa scheduler, nascimentos, mortes, membros/linhagens e gerações para recuperação.

### Lacuna de integração

No caminho inspecionado, `TemporalPopulationRunner` não recebe `PopulationMemoryManager` nem chama as operações de consolidação/herança. `breed_replacement()` cria um episódio novo e muta o cérebro do pai, mas não conecta memória individual, memória semântica, evidência coletiva ou snapshot cognitivo.

Isso não demonstra que o executor temporal esteja incorreto para todos os usos; demonstra que o contrato 2+X do executor A→B não é universal no ciclo temporal genérico. Se ambos os executores forem caminhos oficiais para experimentos com aprendizagem individual, o ciclo de vida cognitivo está fragmentado.

## 5. Morte, vitória e encerramento global são estados diferentes

O código distingue corretamente vitória de morte na política individual: `GOAL_REACHED` tem prioridade sobre score floor e step limit.

Porém, o ciclo global precisa distinguir explicitamente:

- morte de uma vida, que exige consolidar e depois repor;
- sucesso de uma vida, que pode encerrar a missão;
- fim do orçamento global, que encerra o experimento sem necessariamente encerrar as vidas;
- interrupção solicitada pelo usuário, que deve preservar o estado retomável;
- falha fatal do processo, que exige recuperação;
- encerramento administrativo/aborto, que precisa declarar a política aplicada aos vivos.

No A→B, somente o vencedor é consolidado no final bem-sucedido. No encerramento por limite/interrupção, os vivos permanecem em bancos individuais. Essa retenção é observável, mas não há no resumo um estado explícito por indivíduo que diferencie "vivo preservado para retomada" de "slot órfão sem sessão ativa".

## 6. Separação entre cérebro, memória e linhagem

A arquitetura possui três relações distintas:

1. **Linhagem biológica/identidade:** IDs hierárquicos e parent_id.
2. **Herança neural:** cérebro clonado/mutado a partir de um pai selecionado.
3. **Herança cognitiva:** referências consolidadas e snapshot do pai de memória.

No A→B, essas relações podem apontar para indivíduos diferentes. Isso pode ser legítimo, mas precisa estar explicitamente registrado por nascimento, com:
- parent_brain_id;
- parent_memory_id;
- parent_lineage_id;
- evidências e versões de memória efetivamente herdadas;
- decisão de não herdar, quando aplicável, e motivo.

Não se deve inferir herança cognitiva a partir de `parent_ids` do cérebro.

## 7. Contrato universal de encerramento proposto

Todo caminho de execução deve passar por um serviço de ciclo de vida comum, ou por adaptadores que cumpram o mesmo contrato:

1. Registrar evento terminal e motivo.
2. Capturar estado final, resultado, observações, decisões, eventos e evidências.
3. Fechar/publicar experiências pendentes de acordo com o contrato universal de eventos.
4. Consolidar memória individual de forma idempotente.
5. Confirmar durabilidade do lote antes de limpar/reutilizar slot.
6. Registrar separadamente pai neural, pai cognitivo e linhagem.
7. Criar descendente somente depois da consolidação necessária.
8. Carregar herança com proveniência e estado de validade.
9. Preservar sobreviventes no encerramento global em estado retomável ou consolidá-los explicitamente.
10. Distinguir pausa, interrupção, limite global, vitória, aborto e falha fatal.
11. Na retomada, reconciliar indivíduo, episódio, slot, lote, linhagem e checkpoint.
12. Nunca tratar slot órfão como slot vazio nem reutilizá-lo sem recuperação/revisão explícita.

A arquitetura não deve forçar consolidação prematura de indivíduo vivo a cada tick. Deve permitir checkpoint/retomada de estado vivo e consolidação terminal no momento adequado.

## 8. Testes de regressão necessários

1. Morte individual: consolidar evidência, confirmar lote, limpar slot e só então criar substituto.
2. Falha durante transação de consolidação: nenhuma evidência parcial publicada.
3. Falha após commit e antes da limpeza: recuperação idempotente limpa o slot sem duplicar registros.
4. Falha após limpeza e antes de atualizar status do lote: recuperação reconcilia sem duplicar nem perder evidência.
5. Slot órfão mantém dados e nunca é alocado como vazio.
6. Recuperação explícita de órfão restaura identidade, episódio e memória ou declara impossibilidade sem apagar arquivo.
7. Morte de múltiplos indivíduos no mesmo tick: cada memória é consolidada uma vez e a fila FIFO de nascimentos permanece correta.
8. Pai neural diferente do pai cognitivo: descendente recebe exatamente as fontes declaradas.
9. Pai vivo com evidência não consolidada: snapshot herdado não duplica evidência posteriormente consolidada.
10. Pai já morto/arquivado: herança continua disponível pelas referências canônicas.
11. Vitória: vencedor é consolidado; sobreviventes restantes são preservados conforme política explícita.
12. Limite global: sobreviventes têm estado persistido e retomável, ou são consolidados por política declarada.
13. Interrupção por usuário: não descarta memória dos vivos e informa a granularidade de retomada.
14. Falha fatal: recuperação identifica slots ativos/orfãos e não os reutiliza.
15. Executor temporal genérico com memória habilitada: morte, consolidação, herança e reposição seguem o mesmo contrato do executor A→B.
16. Executor temporal sem memória cognitiva configurada: não afirma herança cognitiva apenas por herdar cérebro.
17. Encerramento global com slots ativos: resumo identifica cada slot como preservado, consolidado, arquivado ou pendente.
18. Nenhum experimento importa dados de slots ou bancos de outro experiment_id.

## 9. Conclusão

O executor A→B tem um protocolo sólido de consolidação terminal e proteção contra reutilização prematura de slots. O ponto mais sensível é o encerramento global com vidas ainda ativas: seus arquivos permanecem preservados, mas não são automaticamente consolidados nem reconstruídos como indivíduos ativos após reinício.

O executor temporal genérico, por sua vez, implementa morte, nascimento e herança neural, mas não está ligado ao gerenciador 2+X no caminho analisado. Portanto, o ciclo de vida cognitivo ainda não é universal entre os executores.

A prioridade arquitetural futura é unificar o contrato de terminalidade e recuperação sem confundir cérebro herdado com memória herdada e sem apagar o conhecimento de indivíduos vivos quando o experimento é interrompido.

Nenhuma alteração de código de produção foi realizada. Nenhum teste foi executado nesta auditoria.
