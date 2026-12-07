# Auditoria: falhas silenciosas, exceções e integridade entre subsistemas

**Data:** 2026-12-07  
**Escopo:** leitura estática da branch `fix/key-door-chat-stall-audit-2026-12-07`.  
**Limite:** nenhum teste foi executado nesta auditoria; os testes abaixo são propostas de regressão.

## Resumo executivo

A arquitetura já possui boas proteções: a CLI captura somente classes explícitas de erro esperado; a fachada `CoreService` devolve erros estruturados em vez de deixar exceções atravessarem a fronteira Python/Kotlin; os context managers de vários repositórios fazem rollback e propagam a falha; o diário de recuperação publica JSON por arquivo temporário, `fsync` e `os.replace`.

Mesmo assim, foram encontrados caminhos em que uma falha de persistência pode ser descartada ou produzir estado parcial:

1. **Perda silenciosa no fechamento de `WorldKnowledgeMemory`:** se a gravação pendente do chat falhar, `close()` limpa `_pending_chat` e continua. Erros de `COMMIT` também são ignorados antes de fechar as conexões.
2. **Transação não atômica entre os bancos espacial e de chat:** `round()` abre transações em arquivos SQLite distintos e confirma cada conexão sequencialmente. Se um commit já tiver sido concluído e o commit seguinte falhar, o primeiro banco permanece confirmado enquanto o segundo sofre rollback. O chamador recebe erro, mas o estado fica parcialmente aplicado.
3. **Fachada transforma exceções em resposta estruturada:** isso é intencional e adequado à fronteira da API, não um engolimento por si só. Entretanto, todo consumidor precisa tratar `ok=false` como falha real e impedir que a interface mostre sucesso ou avance cursores/estado local como se a operação tivesse sido concluída.

## Achados

### F1 — `close()` descarta mensagens pendentes quando o flush falha

**Severidade: alta — perda silenciosa de dados.**

Em `src/neural_link_game/memory/world_knowledge.py`, `WorldKnowledgeMemory.close()` tenta executar `_flush_pending_chat()`. Se ocorrer `sqlite3.Error`, captura a exceção, limpa `_pending_chat` e continua fechando o objeto. Não há propagação, retorno de falha nem registro durável da quantidade/conteúdo descartado.

Na mesma função, erros de `COMMIT` das conexões em `_handles.begun` também são capturados e ignorados. O método então zera a profundidade da rodada e fecha todas as conexões. Isso pode transformar uma falha de persistência em encerramento aparentemente normal.

**Consequência:** o chamador não consegue distinguir fechamento íntegro de fechamento que perdeu mensagens ou transações. Em especial, um fluxo de encerramento de experimento pode prosseguir sem saber que o chat não foi persistido.

**Direção arquitetural:** fechamento deve ser uma operação verificável. Se flush/commit falhar, preservar os dados pendentes em memória enquanto o objeto continuar vivo, marcar o estado como falho e propagar uma exceção tipada. Não limpar a fila até confirmação do commit. Se o processo estiver encerrando, registrar claramente que a persistência falhou; não declarar fechamento bem-sucedido.

### F2 — `round()` não oferece atomicidade real entre arquivos SQLite

**Severidade: alta — estado parcial entre subsistemas.**

A memória pode usar um arquivo para conhecimento espacial e outro para mensagens coletivas (`chat_database_path`). `round()` inicia uma transação em cada conexão usada e, ao sair normalmente, `_leave_round()` percorre as conexões e executa `COMMIT` individualmente.

Se o primeiro banco confirmar e o commit do segundo falhar, o primeiro commit não pode ser desfeito por um `ROLLBACK` posterior. O código tenta rollback nas conexões restantes, registra o erro e propaga a falha, mas o estado já está dividido.

O teste existente `test_separate_chat_database_is_committed_with_the_round` cobre apenas o caminho de sucesso. O teste de rollback cobre falha durante o bloco, não falha parcial durante a sequência de commits.

**Consequência:** uma rodada pode gravar a observação espacial sem gravar a mensagem correspondente, ou o inverso, dependendo da ordem das conexões. Repetir a rodada após recuperação pode duplicar um lado ou deixar evidências sem o registro correlato.

**Direção arquitetural:** não chamar essa operação de transação atômica multi-banco. Preferir um único banco/transação para dados que exigem atomicidade; alternativamente, usar outbox/inbox com IDs idempotentes, estado de preparação e reconciliação recuperável. A recuperação deve identificar quais partes foram confirmadas e concluir/reverter logicamente sem duplicar eventos.

### F3 — A API transforma exceções em erros estruturados, mas exige tratamento consistente dos consumidores

**Severidade: média — risco de falha mascarada na interface.**

`CoreService.handle()` documenta e implementa o contrato `{"ok": true, "result": ...}` ou `{"ok": false, "error": {"type", "message"}}`, capturando `Exception` na fronteira. Essa escolha é intencional: a exceção não atravessa a ponte Python/Kotlin e o erro continua representado na resposta.

O risco não está no `except` isoladamente, mas em qualquer consumidor que leia apenas a existência de uma resposta, ignore `ok=false`, use valores padrão ou atualize seu estado local antes de validar o resultado. Uma camada pode parecer responsiva enquanto uma operação de persistência falhou.

**Direção arquitetural:** padronizar um único decodificador de resposta em cada fronteira. Toda operação deve falhar explicitamente quando `ok` não for verdadeiro; nenhuma atualização otimista irreversível, cursor ou confirmação visual deve ocorrer antes da validação. Preservar `type`, mensagem e contexto de correlação do pedido.

### F4 — O diário de recuperação tem publicação atômica de arquivo, mas a recuperação depende da validade do próprio diário

**Severidade: média — limite de recuperação, não falha silenciosa confirmada.**

`RunRecoveryJournal._write()` escreve em arquivo temporário no mesmo diretório, faz flush/fsync e publica com `os.replace`; erros de sistema operacional são propagados. Isso é uma proteção positiva.

Por outro lado, `read()` transforma erro de leitura e JSON inválido em `ValueError`, e rejeita schema incompatível. Não há cópia histórica/fallback do diário nessa classe. Um diário corrompido interrompe a leitura e exige que uma camada superior decida como recuperar.

**Direção arquitetural:** manter versões anteriores ou um journal append-only/checksummed, validar checkpoint referenciado antes de retomar e oferecer recuperação explícita para diário inválido. Nunca adivinhar o último estado nem iniciar silenciosamente um experimento novo.

## Proteções existentes confirmadas por leitura

- `__main__.main()` captura uma lista fechada de erros esperados. `TypeError`, `KeyError`, `RuntimeError`, `PermissionError` e exceções genéricas permanecem visíveis como falhas inesperadas.
- Repositórios como `learning_memory.py`, `semantic_memory.py`, `semantic_knowledge.py`, `collective_memory.py`, `population_memory.py` e `experience_repository.py` usam rollback e propagam a exceção em seus context managers.
- `WorldKnowledgeMemory.round()` desfaz gravações da rodada quando a exceção ocorre dentro do bloco, e tem teste cobrindo esse caminho.
- `RunRecoveryJournal._write()` usa arquivo temporário, fsync e replace atômico.
- `CoreService.handle()` fornece envelope de erro estruturado para a fronteira de integração, em vez de fingir sucesso.

Essas proteções não anulam F1 e F2: falha dentro do bloco e falha durante fechamento/commit são fases diferentes do ciclo de persistência.

## Testes de regressão propostos

1. Injetar `sqlite3.OperationalError` em `_flush_pending_chat()` durante `close()`; verificar que o erro não é descartado e que a fila não é limpa como se tivesse sido persistida.
2. Injetar falha no `COMMIT` de uma conexão durante `close()`; verificar erro observável e estado de fechamento explícito.
3. Com dois bancos, permitir o primeiro commit e falhar o segundo; confirmar que o sistema detecta estado parcial e que a reconciliação é idempotente.
4. Repetir a recuperação após falha entre commits; verificar que nenhum registro é duplicado e que nenhuma mensagem é perdida.
5. Injetar falha antes de qualquer commit; verificar rollback em todos os bancos e preservação das filas.
6. Injetar falha no primeiro commit e no último commit, cobrindo todas as ordens possíveis de conexão.
7. Verificar que `CoreService.handle()` devolve `ok=false` com tipo/mensagem e que os consumidores Kotlin não atualizam estado nem mostram sucesso.
8. Verificar `handle_json()` com resposta de erro, JSON inválido e exceção de serialização; garantir que o contrato de fronteira permaneça inequívoco.
9. Corromper o diário de recuperação e verificar que a aplicação não cria um novo estado nem escolhe checkpoint por suposição.
10. Interromper escrita do diário antes do replace e depois do replace; validar que a leitura encontra o documento anterior ou o novo completo, nunca JSON parcial.
11. Simular erro de permissão/disco cheio durante persistência e garantir que a interface apresente falha recuperável, sem apagar a evidência pendente.
12. Verificar que o encerramento do experimento só é marcado como concluído depois que todas as persistências obrigatórias foram confirmadas.

## Limites desta auditoria

- Inspeção estática dos arquivos na branch indicada.
- Não foram executados pytest, smoke tests, Android, CI ou testes de injeção de falha.
- F1 e F2 são riscos diretamente sustentados pelo fluxo de controle lido; ainda precisam de testes de falha injetada para demonstrar o comportamento em execução.
- F3 é um requisito de integração a verificar nos consumidores, não uma afirmação de que a interface atual esteja ignorando erros.
- F4 descreve um limite da estratégia de recuperação; não foi reproduzido um diário corrompido em execução.
- Nenhum arquivo de produção ou teste foi alterado nesta auditoria.
