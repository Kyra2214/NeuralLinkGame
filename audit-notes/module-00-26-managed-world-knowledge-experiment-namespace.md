# Módulo 0.26 — namespace experimental da memória coletiva gerenciada

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base:** `852390fc89c920756e3aa8ba8fde3567871b97fc`  
**Escopo:** vincular `WorldKnowledgeMemory` criado pelo `CoreService` ao `experiment_id` canônico, validar reabertura e preservar de modo controlado históricos de serviço anteriores ao marcador.

## Auditoria

O construtor `WorldKnowledgeMemory` já suportava `experiment_id` e verificava o namespace em cada arquivo. No entanto, `CoreService._new_session()` construía o banco `runs/<experiment_id>/world-knowledge.sqlite3` sem informar esse identificador. Assim, o fluxo real dependia somente do caminho e não verificava o namespace ao reabrir/resumir a sessão.

A aplicação simples do construtor vinculado não seria compatível com todos os dados gerenciados existentes: o verificador rejeita, corretamente, adicionar identidade retroativamente a um banco legado com histórico. Como versões anteriores do `CoreService` criavam esses bancos sem marcador, a correção precisou distinguir essa migração confiável e aditiva dos usos standalone ou externos que não têm o mesmo contexto canônico.

## Correção

- `CoreService._new_session()` passa o `experiment_id` da sessão à `WorldKnowledgeMemory`, tanto na criação quanto na retomada.
- A chamada gerenciada ativa `allow_legacy_namespace_adoption=True` apenas para o banco único em `runs/<experiment_id>/world-knowledge.sqlite3`. A identidade vem do contexto canônico do serviço, não do conteúdo arbitrário da memória.
- O novo opt-in é recusado sem `experiment_id`, exige booleano estrito e não pode ser usado com arquivos separados para conhecimento e chat, prevenindo adoção parcial entre bancos.
- Sem o opt-in, o comportamento permanece inalterado: bancos legados com histórico não aceitam associação retroativa; construtores standalone sem identidade continuam funcionando; bancos já marcados para outro experimento continuam sendo recusados.
- A adoção acrescenta somente `experiment_id` em `world_knowledge_metadata`, sem reescrever, descartar ou misturar observações e mensagens. A detecção de histórico também inclui o journal de operações.
- A inserção é idempotente diante de reabertura concorrente: conflito não substitui o namespace existente e o valor persistido é relido e comparado com o identificador solicitado.

## Testes e verificações

- Testes focados em `test_world_knowledge_round.py` e `test_core_service.py`: **39 passed**.
- Regressão de fluxo gerenciado cria uma sessão sobre um banco legado com mensagem, confirma a preservação da mensagem e a gravação do namespace, executa uma geração, retoma em nova instância de `CoreService` e confirma novamente identidade e histórico.
- Regressões diretas demonstram que a associação retroativa continua bloqueada por padrão, que o opt-in adota apenas com contexto explícito, que os dados sobrevivem, que outro `experiment_id` é rejeitado e que banco separado não é adotado.
- Suíte completa: **2.312 passed, 33 subtests passed**.
- `python3 -m compileall -q src tests`: aprovado.
- `git diff --check`: aprovado.
- As regressões usam diretórios temporários; nenhum banco ou histórico preexistente do projeto foi alterado.

## Limites e próxima lacuna

A correção fecha a falta de namespace no fluxo gerenciado de `WorldKnowledgeMemory`; não demonstra que todos os consumidores downstream aplicam classes de acesso, nem resolve importação universal de envelopes. Permanece aberto no achado integrado de isolamento: `EpisodeMemoryRepository.export_json()` não valida cada linha carregada antes de exportar, apesar de as consultas e gravações vinculadas validarem identidade. Essa será a próxima unidade, com foco em exportação somente de leitura, mismatch e compatibilidade explícita de registros legados. **A Fase 0 permanece aberta.**
