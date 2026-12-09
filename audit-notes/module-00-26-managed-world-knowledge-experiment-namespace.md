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

---

## Adendo — correção definitiva da F3.17 (2026-12-09, Fase G da missão de correção definitiva)

**Este adendo corrige o presente documento; o texto original acima é preservado como registo histórico e não foi reescrito.**

- A alegação de "migração confiável e restrita" feita neste módulo — "a correção precisou distinguir essa migração confiável e aditiva dos usos standalone ou externos que não têm o mesmo contexto canônico" e "A chamada gerenciada ativa `allow_legacy_namespace_adoption=True` apenas para o banco único em `runs/<experiment_id>/world-knowledge.sqlite3`" — foi **rejeitada** pela investigação da Fase B (`docs/forense-12x12/f3-17-correcao/fase-B-investigacao.md` §6.2): a restrição alegada **não é verificada pelo código**. `_ensure_experiment_namespace` não distingue um banco criado por uma versão anterior do `CoreService` de qualquer outro banco legado sem marcador colocado nesse caminho; a única barreira era o caminho do diretório, que é um facto de colocação de arquivo, não uma prova de proveniência. Um banco copiado de outro experimento para esse caminho era adotado da mesma forma, e o histórico antigo passava a ser servido como conhecimento do novo experimento.
- O bypass foi **removido** na Fase C da mesma missão (commit `3e32b162`): o parâmetro `allow_legacy_namespace_adoption` foi removido do `WorldKnowledgeMemory` por completo e o `CoreService._new_session` deixou de o passar; a rejeição de banco legado com histórico passou a ser incondicional. Prevalece a regra sem exceção dos módulos 00-05, 00-06 e 36: "Não é permitido anexar uma identidade retroativamente a um banco legado que já tenha histórico."
- O teste de regressão deste módulo (`tests/test_core_service.py`, `test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace`) foi **invertido** na Fase E como teste permanente do fecho (`test_managed_world_knowledge_refuses_legacy_history_and_does_not_adopt_it`): `experiments.create` sobre banco legado pré-semeado é recusado, sem sessão e sem carimbo.
- A divergência D5 e a decisão D-1 (MASTER-PLAN §568) ficam **resolvidas pelo fecho**. A regra oficial vive agora em `REGRAS_DO_PROJETO.md` §7. A regressão da correção está documentada em `docs/forense-12x12/f3-17-correcao/fase-G-regressao.md`.
