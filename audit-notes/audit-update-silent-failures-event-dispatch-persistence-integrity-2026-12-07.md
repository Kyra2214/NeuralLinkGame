# Auditoria: falhas silenciosas, despacho de eventos e integridade entre subsistemas

**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** barramento de eventos, despacho do mundo, transações e fechamento de `WorldKnowledgeMemory`, fila de mensagens, arquivamento e integridade de persistência.  
**Limite:** inspeção estática. Nenhuma falha foi injetada e nenhum teste foi executado nesta etapa.

## 1. Resumo executivo

Foram encontrados três riscos concretos de falha parcial:

1. **Despacho de eventos:** `EventBus.dispatch_pending()` remove o evento da fila antes de chamar os assinantes. Se um handler lançar exceção, a exceção interrompe o despacho; os handlers seguintes não recebem aquele evento e ele não é recolocado na fila. `World.finish_step()` só atualiza `_recent_events` depois do despacho completo, portanto uma exceção pode deixar a visão recente apontando para o tick anterior.
2. **Fechamento de memória:** `WorldKnowledgeMemory.close()` captura `sqlite3.Error` ao descarregar mensagens pendentes e ao confirmar transações, ignora a falha e fecha as conexões. No primeiro caso também limpa a fila pendente. O chamador pode receber retorno normal apesar de mensagens/transações não terem sido confirmadas.
3. **Transações em múltiplos arquivos:** `WorldKnowledgeMemory.round()` mantém uma transação por arquivo SQLite e confirma conexões em sequência. Se uma confirmação já foi concluída e a seguinte falhar, não existe rollback capaz de desfazer a primeira. O método reporta a falha, mas o estado pode ficar parcialmente confirmado entre arquivos.

Há mecanismos fortes em outras partes: transações SQLite com rollback em operações, importação coletiva transacional, publicação atômica de arquivos, hashes e auditorias de integridade. O problema não é ausência geral de proteção, e sim lacunas em fronteiras específicas onde um subsistema pode avançar sem os demais.

## 2. EventBus: entrega parcial quando um assinante falha

Arquivo: `src/neural_link_game/engine/events.py`.

### Código observado

`dispatch_pending()` executa:
1. remove o próximo evento com `popleft()`;
2. adiciona o evento à lista local de despachados;
3. chama todos os handlers específicos;
4. chama todos os handlers wildcard.

Não há isolamento por handler, registro de falha, fila de retry ou dead-letter. Uma exceção de qualquer handler escapa diretamente do método.

### Consequências

- O evento já foi removido da fila.
- Os handlers posteriores para o mesmo evento não executam.
- Handlers wildcard não executam se a falha ocorreu num handler específico.
- Eventos seguintes continuam na fila, mas o evento que falhou não está mais nela.
- `World.finish_step()` atribui `_recent_events` apenas depois de `dispatch_pending()` retornar. Se houver exceção, `recent_events` pode continuar contendo os eventos do tick anterior.

A exceção não é totalmente silenciosa: ela propaga ao chamador. A perda parcial de entrega, porém, não possui registro durável nem mecanismo automático de recuperação. Um chamador que capture a exceção e continue pode prosseguir sem que todos os subsistemas tenham recebido o mesmo evento.

## 3. WorldKnowledgeMemory.close(): erros de persistência ignorados

Arquivo: `src/neural_link_game/memory/world_knowledge.py`.

### Comportamento observado

- Se `_pending_chat` não estiver vazia, `close()` chama `_flush_pending_chat()`.
- Se ocorrer `sqlite3.Error`, a exceção é ignorada e a fila pendente é limpa.
- Para cada conexão com transação aberta, `close()` tenta `COMMIT`.
- Se o commit falhar, a exceção também é ignorada.
- Em seguida, define profundidade de rodada como zero e fecha todas as conexões.
- `_Handles.close_all()` também trata erros de fechamento como melhor esforço, o que é razoável para liberar recursos, mas não substitui a obrigação de reportar falha de commit.

### Consequência

A chamada de fechamento pode aparentar sucesso mesmo quando:
- mensagens ainda em memória não foram gravadas;
- uma transação SQLite não foi confirmada;
- o estado final do banco não corresponde ao estado que o executor considera encerrado.

Esse é um caso de falha silenciosa confirmado pela leitura estática. Não foi demonstrado que tenha ocorrido em execução real.

## 4. Fila de mensagens: remoção antes da persistência

O método `_flush_pending_chat()` copia a fila para uma variável local e limpa `_pending_chat` antes de executar os INSERTs.

Se a escrita falhar:
- os registros não foram gravados;
- a fila original já foi esvaziada;
- o lote local deixa de estar disponível ao objeto após a exceção.

No encerramento normal de `round()`, o erro de flush é capturado e relançado depois do rollback, portanto o chamador recebe a falha. Entretanto, o lote não é preservado para retry. Em `close()`, a falha SQLite é engolida e a perda deixa de ser reportada.

A fila precisa ter semântica explícita de entrega: pendente, persistida, arquivada, falha recuperável ou rejeitada. Um contador de `buffered`/ `flushed` não substitui uma identidade estável de lote e um estado recuperável.

## 5. Transações distribuídas entre arquivos SQLite

`WorldKnowledgeMemory` pode usar um arquivo para conhecimento e outro para chat. A implementação abre uma transação por conexão e confirma as conexões em ordem.

Se o primeiro `COMMIT` tiver sucesso e o segundo falhar:
- o primeiro banco permanece confirmado;
- o segundo banco é revertido quando possível;
- a rodada é reportada como falha;
- não existe transação SQLite única envolvendo os dois arquivos.

No caminho de arquivamento do chat para `CollectiveExperienceDeposit`, quando o depósito está em arquivo separado, o arquivamento usa sua própria conexão/commit. O cursor persistente e a operação idempotente reduzem o risco de duplicação e permitem retry do arquivamento, mas não transformam dois arquivos em uma transação atômica única.

A documentação e a interface devem distinguir:
- atomicidade dentro de um arquivo;
- idempotência entre arquivos;
- consistência eventual recuperável;
- confirmação integral de todos os subsistemas.

Não chamar uma operação multi-arquivo de atomicamente confirmada quando ela depende de commits separados.

## 6. Proteções existentes que devem ser preservadas

A auditoria também confirmou proteções importantes:

- `WorldKnowledgeMemory._write()` usa transação ou savepoint e faz rollback quando a operação falha.
- `round()` desfaz transações abertas quando o bloco de rodada falha.
- Arquivamento do chat é idempotente por cursor persistente.
- Quando chat e depósito compartilham o mesmo arquivo, `archive_in_transaction()` permite arquivar e apagar na mesma transação.
- O teste `test_failing_archiver_undoes_the_round_and_keeps_the_message` cobre falha do arquivador e garante que a mensagem não seja apagada sem arquivamento.
- `CollectiveMemory` faz importação em transação; os testes cobrem rejeição de registros validados forjados, confirmação independente e importação idempotente.
- `JsonIntegrityScanner` verifica JSON, SQLite, chaves estrangeiras e integridade lógica da memória coletiva sem modificar os arquivos.
- `FileIndividualRepository.save()` escreve em temporário, faz flush/fsync e substitui o arquivo final com `os.replace()`.
- `link_or_copy_no_overwrite()` falha de forma fechada quando não consegue publicar sem sobrescrever.

Essas proteções não devem ser enfraquecidas ao corrigir os riscos acima.

## 7. Contrato universal de falha proposto

Cada etapa que recebe, transforma ou persiste uma experiência deve produzir um resultado explícito:

- concluída;
- rejeitada por validação;
- adiada para retry;
- falha recuperável;
- falha terminal;
- parcialmente concluída, com lista dos subsistemas confirmados.

Requisitos:

1. Um evento não pode desaparecer após falha de handler sem registro e política de retry/dead-letter.
2. A falha de um assinante não deve impedir silenciosamente a entrega aos outros; política de isolamento precisa preservar ordem e registrar qual handler falhou.
3. Retry deve ser idempotente e manter identidade do evento e do destinatário.
4. Falha no commit nunca pode ser engolida em caminho de encerramento.
5. Fila em memória não pode ser limpa antes de persistência confirmada, salvo se o lote tiver sido copiado para armazenamento durável.
6. Encerramento deve retornar/lançar um resultado que identifique o que foi confirmado e o que ficou pendente.
7. Operações multi-arquivo precisam de journal/outbox ou protocolo de recuperação por cursor, não alegação de atomicidade global.
8. A retomada deve reconciliar eventos, mensagens, arquivo de depósito, cursores e checkpoint pelo mesmo ID de operação.
9. Métricas devem contar falhas, retries, dead letters, lotes pendentes e commits parciais.
10. Falha de um subsistema deve permanecer visível ao observador e não ser convertida em sucesso vazio, zero ou estado padrão sem proveniência.

## 8. Testes de regressão necessários

1. Handler específico lança exceção: evento fica recuperável e a falha é registrada.
2. Primeiro handler falha: os handlers seguintes recebem o evento conforme política de isolamento.
3. Handler wildcard falha: os demais eventos/handlers não desaparecem.
4. Retry do mesmo evento não duplica efeitos idempotentes.
5. Evento com falha terminal aparece em dead-letter/relatório de falhas.
6. `World.recent_events` nunca apresenta silenciosamente o tick anterior após falha de despacho.
7. Falha SQLite em `_flush_pending_chat()` mantém lote recuperável.
8. Falha SQLite em `close()` é propagada ou retornada como encerramento incompleto.
9. Falha de commit em `close()` não é tratada como fechamento bem-sucedido.
10. Falha de commit no segundo arquivo deixa estado parcial identificável e reconciliável.
11. Reinício após commit do depósito e antes da limpeza do chat não duplica nem perde experiência.
12. Reinício após falha de arquivamento mantém mensagens disponíveis.
13. Importação coletiva com erro no último registro reverte o lote inteiro.
14. Arquivo individual com falha antes do replace mantém a versão anterior íntegra.
15. Erro de rollback/close secundário não mascara a exceção original, mas é registrado.
16. Falha de persistência nunca é convertida em `None`, lista vazia ou sucesso padrão sem sinal explícito.
17. Cada etapa do pipeline universal registra correlação por event_id/operation_id.
18. A auditoria de integridade consegue distinguir corrupção, incompatibilidade de schema e falha operacional de acesso.

## 9. Conclusão

A arquitetura possui boas proteções transacionais e de integridade, mas ainda há pontos em que a falha parcial quebra a cadeia de experiência:

- despacho de eventos sem isolamento/retry por assinante;
- fechamento que engole falhas de flush e commit;
- fila em memória removida antes da persistência;
- commits sequenciais entre bancos sem confirmação global.

Esses riscos se conectam diretamente ao contrato universal de aprendizagem: não basta o mundo emitir o evento ou um banco aceitar parte dele. O sistema precisa saber, com identidade e proveniência, quais destinatários receberam, quais transformações concluíram, o que ficou pendente e como recuperar sem duplicar.

Nenhuma alteração de código de produção foi realizada. Nenhuma falha foi injetada e nenhum teste foi executado nesta auditoria.
