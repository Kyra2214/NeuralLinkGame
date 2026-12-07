# Auditoria de concorrência, sincronização e condições de corrida
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base de referência:** `55e09808d6792857943007afc142d6829419ff89`  
**Escopo:** inspeção estática do caminho de execução, eventos, memória coletiva, chat, serviço e recuperação. Nenhum código de produção foi alterado. Nenhum teste foi executado nesta etapa.

## 1. Resumo executivo

O projeto já possui proteções importantes contra concorrência no fluxo normal de execução: `CoreService.handle()` serializa chamadas na mesma instância; `PopulationRunner` atribui um episódio a cada tarefa do executor; `WorldKnowledgeMemory` serializa acesso às conexões com `RLock`; SQLite usa transações, WAL e timeout; e o caminho cooperativo captura decisões antes de publicar mensagens.

Essas proteções não constituem, contudo, um contrato universal de concorrência. Algumas classes públicas não são reentrantes nem thread-safe por contrato; a ordem de coleta de eventos entre indivíduos pode variar; o diário de recuperação não tem coordenação entre escritores; e a atomicidade entre bancos/arquivos distintos não é global.

Não foi demonstrada perda real de eventos ou corrupção de banco no uso normal. Os riscos abaixo distinguem o comportamento observado das condições em que ele pode falhar.

## 2. Proteções existentes

### 2.1 Serviço Android / CoreService

- `CoreService.handle()` envolve a execução de cada método em `self._lock` (`threading.RLock`).
- Isso serializa chamadas concorrentes que chegam à mesma instância de `CoreService`, inclusive operações de avanço, aborto, consulta e mutação de sessão.
- A proteção é por instância e por processo. Não é um lock entre dois objetos `CoreService`, dois processos ou duas instâncias do aplicativo apontando para o mesmo `project_root`.
- `_experiments_live_step()` avança a sessão dentro dessa fronteira serializada e recupera a população após exceção.

**Conclusão:** o caminho de chamadas pelo serviço tem uma proteção eficaz dentro de uma única instância. Não se deve extrapolar essa garantia para acesso direto às classes ou múltiplos processos.

### 2.2 PopulationRunner

- `step_all(parallel=True)` usa `ThreadPoolExecutor.map` e cada tarefa chama `_step_member` para um membro.
- O resultado é ordenado por `member_id` antes de ser devolvido.
- No caminho cooperativo, observações e decisões são preparadas antes da publicação das mensagens; depois as ações são executadas.
- `WorldKnowledgeMemory.round()` é aberto ao redor da rodada, quando disponível.
- `close()` aguarda o encerramento do executor.

**Limite:** não há lock/rejeição explícita para duas chamadas simultâneas a `step_all()`, nem para `reset()` ou `add_member()` durante uma rodada. A implementação pressupõe um único controlador de ciclo de vida do runner. Duas chamadas simultâneas podem avançar o mesmo episódio duas vezes, compartilhar estado neural/ambiental e disputar a mesma transação de memória. O serviço normal evita esse cenário ao serializar a sessão, mas o contrato da classe não o impede para consumidores diretos.

### 2.3 WorldKnowledgeMemory e SQLite

- A memória usa `threading.RLock` em operações de leitura/gravação e nas estruturas em memória.
- Conexões persistentes são abertas com `check_same_thread=False`; seu uso é serializado pelo lock da instância.
- As gravações usam `BEGIN IMMEDIATE`, savepoints dentro da rodada, rollback em falha, `busy_timeout=30000` e WAL.
- `round()` agrupa gravações concorrentes dos trabalhadores numa transação por arquivo. A thread que abre a rodada não mantém o lock durante todo o bloco; cada operação adquire o lock, executa e o libera, permitindo que os trabalhadores gravem na conexão compartilhada de forma serializada.
- A fila `_pending_chat`, o cache e os contadores são manipulados sob o mesmo lock.
- `queue_message()` devolve zero quando a mensagem é apenas enfileirada para flush no final da rodada; o ID definitivo é atribuído no flush.

**Limites:**
- O lock pertence à instância Python. Duas instâncias de `WorldKnowledgeMemory` para o mesmo arquivo não compartilham o lock nem o cache. SQLite serializa as transações de escrita, mas não sincroniza os caches privados das instâncias.
- `_round_depth` é estado compartilhado da instância, não é local à thread. O desenho funciona para uma rodada coordenada por um único controlador; duas rodadas externas simultâneas podem ser interpretadas como uma única rodada aninhada.
- A transação é por arquivo/conexão. Quando a memória usa arquivos separados, não existe commit atômico distribuído entre eles.

### 2.4 Arquivamento do chat

- O depósito usa cursor persistido por mapa, chave primária composta e `INSERT OR IGNORE` para eventos discretos.
- O arquivamento ordena mensagens por ID e ignora mensagens até o cursor já confirmado.
- Quando a instância do arquivador permite usar `archive_in_transaction`, arquivo e expiração podem compartilhar a transação SQLite.

**Observação importante:** no executor A→B, `CoreService._new_session()` configura o arquivador por meio de uma `lambda`. Essa função não expõe diretamente o método proprietário `archive_in_transaction`; portanto, o caminho genérico chama `deposit.archive()` com sua própria conexão. O depósito e o banco de chat são arquivos separados e a operação não é uma transação única entre ambos. O cursor idempotente reduz duplicação e permite repetir o arquivamento, mas não oferece atomicidade distribuída. Falhas entre os commits podem deixar temporariamente o depósito e o chat em estados diferentes.

## 3. Achados e riscos

### C1. EventBus não é thread-safe por contrato

**Evidência:** `engine/events.py` mantém `_queue`, `_handlers` e `_sequence` sem lock. `publish()` incrementa sequência e acrescenta à fila; `dispatch_pending()` remove eventos e chama handlers.

No fluxo atual, cada episódio costuma ser avançado por uma única tarefa do runner, então os produtores daquele mundo executam sequencialmente. Isso reduz o risco no uso padrão. Entretanto, o próprio barramento não protege múltiplos produtores, publicação concorrente com despacho, inscrição/remoção concorrente ou dois avanços simultâneos do mesmo episódio.

**Risco condicional:** sequências duplicadas/perdidas, ordem de fila instável ou despacho concorrente inconsistente se extensões, callbacks ou consumidores externos publicarem no mesmo mundo por threads diferentes.

**Não comprovado:** que o fluxo normal atual publique eventos concorrentes no mesmo EventBus.

### C2. Ordem dos eventos agregados da população é não determinística

**Evidência:** `LiveRun._attach_collectors()` registra em cada barramento um callback que faz `self._pending.append((member_id, event))`. Em execução paralela, vários trabalhadores podem chamar callbacks de mundos diferentes e acrescentar à mesma lista. `_digest_events()` consome a lista na ordem em que os callbacks chegaram.

O append individual é uma operação curta no runtime Python usado, mas não há ordenação explícita posterior por membro, tick e sequência local. A sequência de cada EventBus é local ao mundo e não fornece uma ordem global entre indivíduos.

**Impacto:** mensagens do chat ao vivo, contadores e linhas de observabilidade podem aparecer em ordens diferentes entre execuções equivalentes. Isso afeta reprodutibilidade e comparação de traces, mesmo que as experiências individuais e os eventos sejam preservados.

**Direção de correção:** coletar por membro/buffer isolado e consolidar ao fim da rodada com ordenação canônica, por exemplo `(tick, member_id, event.sequence)`. Se for necessária causalidade entre mundos, criar um identificador/ordem global de rodada separado, sem confundir sequência local com ordem global.

### C3. PopulationRunner e LiveRun não impedem reentrada concorrente

**Evidência:** `PopulationRunner.step_all()`, `reset()`, `add_member()` e `LiveRun.advance()` não possuem lock de ciclo de vida nem verificação de operação já em andamento. O executor interno controla tarefas de membros, não chamadas concorrentes ao próprio runner.

O serviço normal serializa as requisições por `CoreService._lock`; o risco surge em uso direto, integração alternativa ou dois controladores compartilhando o mesmo objeto.

**Impacto possível:** ticks duplicados, decisões feitas sobre observações de rodadas diferentes, mutação de população durante iteração, reset durante execução ou transações de rodada com fronteiras ambíguas.

**Direção de correção:** estabelecer propriedade explícita do ciclo de vida (single-writer), lock de avanço ou rejeição de reentrada; impedir reset/adição enquanto uma rodada está ativa. Não introduzir paralelismo adicional por indivíduo sem esse contrato.

### C4. RunRecoveryJournal tem gravação atômica, mas não read-modify-write concorrente

**Evidência:** `RunRecoveryJournal._write()` escreve arquivo temporário, faz flush/fsync e `os.replace()`, protegendo contra arquivo parcialmente escrito. Porém `begin_generation()`, `complete_generation()`, `record_failure()` e `reconcile_completed_checkpoint()` fazem `read()`, modificam o estado em memória e chamam `_write()` sem lock ou compare-and-swap.

**Impacto condicional:** dois escritores usando o mesmo `run_id` podem ler a mesma versão e sobrescrever a atualização um do outro. O arquivo final continua íntegro, mas pode perder um evento ou estado mais recente. A atomicidade do replace não impede lost update.

**Limite de escopo:** a serialização de `CoreService.handle()` protege chamadas feitas pela mesma instância; não coordena processos ou instâncias diferentes que compartilhem a pasta de execução.

**Direção de correção:** se execução multi-processo for suportada, usar lock de arquivo/lease e revisão monotônica/CAS no diário. Se não for suportada, validar e documentar exclusividade do escritor por `run_id`.

### C5. Transações em múltiplos arquivos não são uma unidade atômica

**Evidência:** `WorldKnowledgeMemory.round()` confirma as conexões abertas em sequência. O código faz rollback das conexões ainda abertas quando uma confirmação anterior falha, mas um commit que já foi concluído não pode ser desfeito pelo rollback do arquivo seguinte.

O caminho de arquivamento chat→depósito também usa dois arquivos e, na configuração A→B observada, conexões próprias.

**Impacto:** uma falha de disco/SQLite durante o segundo commit pode deixar um arquivo atualizado e outro não. Cursores e chaves idempotentes reduzem duplicações em caminhos específicos, mas não substituem um protocolo de recuperação transacional.

**Direção de correção:** definir fonte de verdade e reconciliação por operação, com IDs idempotentes e journal/outbox durável. Não declarar atomicidade entre bancos SQLite separados.

### C6. Múltiplas instâncias da memória podem divergir em cache

**Evidência:** o lock e `_chat_cache` pertencem ao objeto `WorldKnowledgeMemory`. O banco SQLite é compartilhável, mas caches e cursores temporários são locais à instância.

**Impacto condicional:** duas instâncias apontadas para o mesmo arquivo podem gravar corretamente no SQLite, mas uma instância pode continuar respondendo a partir de cache desatualizado ou manter um cursor/estado de rodada independente.

**Direção de correção:** garantir uma única instância proprietária por arquivo/mapa no processo ou invalidar cache por versão/ID máximo consultado. Se múltiplos processos forem permitidos, usar leituras que validem o estado persistido em vez de presumir coerência do cache local.

## 4. O que já está protegido no caminho normal

1. Requisições ao mesmo `CoreService` são serializadas.
2. Tarefas paralelas do runner trabalham em episódios distintos no fluxo esperado.
3. Resultados de `step_all()` são ordenados por `member_id`.
4. A execução cooperativa coleta decisões antes de publicar mensagens do mesmo tick.
5. A memória coletiva serializa operações dentro da instância e usa transações SQLite.
6. O arquivamento de mensagens usa cursor persistente e operações idempotentes.
7. O diário usa arquivo temporário, fsync e replace atômico para evitar conteúdo parcialmente escrito.

Essas garantias são úteis, mas cada uma tem um escopo específico. Não devem ser descritas como thread-safety global, transação distribuída ou ordenação causal global.

## 5. Testes de regressão propostos

Nenhum dos testes abaixo foi executado nesta auditoria.

1. Dois produtores concorrentes publicam no mesmo EventBus; verificar unicidade da sequência e preservação de todos os eventos.
2. Publicação concorrente com despacho; verificar que nenhum evento desaparece, duplica ou fica preso sem diagnóstico.
3. Dois membros publicam eventos em paralelo; repetir a mesma execução e verificar ordem canônica do digest, independente do escalonamento.
4. Chamar `PopulationRunner.step_all()` simultaneamente duas vezes; exigir serialização ou erro explícito de reentrada, nunca avanço duplo silencioso.
5. Tentar `reset()` e `add_member()` durante rodada ativa; exigir bloqueio/rejeição determinística.
6. Chamar `LiveRun.advance()` simultaneamente; exigir exclusão mútua ou rejeição.
7. Duas instâncias de `WorldKnowledgeMemory` no mesmo arquivo publicam e leem; validar cache, IDs e visibilidade após commit.
8. Duas rodadas concorrentes na mesma instância; validar fronteiras transacionais e isolamento.
9. Injetar falha no commit da segunda conexão da rodada; validar reconciliação sem perda silenciosa.
10. Interromper arquivamento entre commit do depósito e expiração do chat; reiniciar e verificar cursor, mensagem original e ausência de dupla contagem.
11. Dois escritores concorrentes atualizam o mesmo `RunRecoveryJournal`; garantir que nenhuma transição/evento confirmado seja perdido ou rejeitado por conflito.
12. Dois processos tentam assumir o mesmo `run_id`; garantir exclusividade ou falha explícita.
13. Rodar o mesmo conjunto de indivíduos serial e paralelamente; comparar estados individuais, sequência local de eventos, evidências, mensagens e resultados, separando diferenças de ordem global das diferenças comportamentais.
14. Injetar exceção num trabalhador no meio da rodada; confirmar rollback/recuperação de todos os estados e que nenhuma metade da rodada é apresentada como concluída.

## 6. Prioridade arquitetural recomendada

1. Definir contrato de single-writer para população, runner, episódio e diário de recuperação.
2. Definir ordenação determinística dos eventos agregados de todos os indivíduos.
3. Definir se EventBus é estritamente single-thread ou thread-safe; aplicar a mesma regra a todos os produtores/consumidores.
4. Definir propriedade única ou coerência de cache para cada arquivo de memória.
5. Formalizar reconciliação idempotente para operações que atravessam mais de um banco/arquivo.
6. Só então ampliar paralelismo ou permitir múltiplos processos sobre o mesmo experimento.

## 7. Limites desta auditoria

- Inspeção estática dos arquivos da branch indicada.
- Nenhuma condição de corrida foi reproduzida.
- Nenhum teste foi executado.
- Nenhum código de produção ou teste foi modificado.
- Nenhum CI, PR ou merge foi iniciado.
- `main` permanece intocada.
