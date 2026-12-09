# Auditoria de identidade, proveniência e cadeia de custódia do conhecimento
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** inspeção estática da memória individual/populacional, consolidação, herança, memória coletiva e memória semântica. Nenhum teste foi executado.

## 1. Resumo executivo

O NeuralLinkGame já preserva mais proveniência do que uma memória simples: há hashes de evidência, identidade de indivíduo, geração, episódio, tick, referências de linhagem, snapshots vivos e consolidação idempotente. A arquitetura, porém, não mantém uma cadeia de custódia universal e imutável para cada transformação do conhecimento.

O risco central é confundir três coisas diferentes:
- identidade de um registro agregado;
- identidade de uma evidência que contribui para ele;
- identidade/origem de cada transformação, interpretação, validação, migração ou transferência.

O código representa partes dessas dimensões, mas não há um envelope comum que as conecte de ponta a ponta.

## 2. Achados

### P1. A referência de origem da herança é singular, mesmo quando o conhecimento tem múltiplas origens
**Severidade:** alta para rastreabilidade de linhagem.

`InheritedKnowledge` e `individual_knowledge_refs` carregam um único `original_source_id` por registro de conhecimento. Já um registro canônico pode agregar evidências de vários indivíduos, episódios e gerações em `knowledge_evidence`.

A tabela de evidências preserva múltiplos autores, mas a referência de linhagem do conhecimento agregado aponta para uma única origem. Isso não é suficiente para responder, usando somente a referência do registro: “quais indivíduos contribuíram para este conhecimento?” ou “qual parte veio de cada ramo?”. É necessário percorrer todas as evidências e reconstruir a genealogia.

**Limite:** as evidências individuais não são apagadas por esse desenho; o problema é que a referência singular não representa a proveniência completa do agregado.

### P2. Consolidação funde conhecimento por chave sem registrar um evento universal de transformação
**Severidade:** alta.

`consolidate_and_release()` usa `knowledge_key` para determinar o registro canônico e `_merge_inherited_payload()` combina agregados para alguns tipos conhecidos. As evidências permanecem associadas ao registro, mas a operação de fusão não gera um objeto universal de transformação que registre:
- registros de entrada;
- evidências consideradas;
- regra/versão do algoritmo de fusão;
- payload antes e depois;
- autor/processo e instante;
- perdas, campos ignorados ou valores inferidos.

A tabela `consolidation_batches` registra o lote e contagens, não a transformação semântica campo a campo. Assim, a origem das evidências pode ser consultada, mas não é possível reconstruir com precisão qual regra produziu cada versão do agregado apenas pelo histórico persistido.

### P3. Hashes de evidência identificam conteúdo, mas não autenticam quem o produziu
**Severidade:** alta para confiança e importação.

`IndividualMemory.record_knowledge()` calcula SHA-256 determinístico sobre chave, identidade declarada, geração, episódio, tick, resultado e evidência. Isso é útil para deduplicação e detecção de alterações quando o hash confiável já é conhecido.

Mas os campos de identidade são fornecidos pelo próprio registro. Sem assinatura verificável, identidade autenticada ou âncora externa confiável, quem altera o conteúdo pode recalcular o hash. Portanto, o hash não prova que o indivíduo indicado realmente produziu a evidência, nem que dois IDs representam duas entidades independentes.

O mesmo limite se aplica à proveniência declarada em importações: consistência interna não equivale a autenticidade.

### P4. Interpretação semântica não possui vínculo universal e versionado entre mensagem original e conhecimento derivado
**Severidade:** média-alta.

`SemanticKnowledgeMemory.interpret()` recebe `message_id`, remetente, geração, episódio e tick, normaliza campos e grava a interpretação. O registro preserva `message_id` e a origem declarada, e rejeita reutilização do mesmo ID com conteúdo semântico diferente.

Entretanto, a relação entre mensagem original, regra de interpretação aplicada, versão do interpretador e registro semântico derivado não é um contrato comum a todos os subsistemas. A normalização seleciona campos por tipo de mensagem e pode alterar a forma do conteúdo. Sem registrar versão/identidade da regra e hash do payload original, uma futura reinterpretação não pode ser comparada de forma inequívoca com a interpretação anterior.

**Limite:** o achado não significa que o vínculo atual por `message_id` inexista; ele existe nesse subsistema, mas não é universal nem registra a versão da transformação.

### P5. Herança viva e herança consolidada usam representações de proveniência diferentes
**Severidade:** média-alta.

O filho pode receber referências canônicas e snapshots `live-*` do pai ainda vivo. A reconciliação posterior procura hashes publicados e cria referências canônicas quando a evidência é consolidada. Esse mecanismo trata o caso em que um ancestral consolida depois do nascimento do descendente.

É uma proteção importante, mas a identidade `live-<hash>` e a referência canônica representam estados diferentes do ciclo de vida. Não há um registro universal explícito de evento que ligue a referência provisória à sua substituição/reconciliação, incluindo a regra e o instante da transição. O estado final pode ser reconciliado, mas a trilha das transições não é diretamente consultável como histórico de eventos.

## 3. O que já funciona e deve ser preservado

- Evidências locais são append-only e possuem hash determinístico.
- Consolidação tem ID determinístico por indivíduo/episódio e evita repetir um lote concluído.
- Evidências canônicas preservam indivíduo, geração, episódio, tick, resultado e conteúdo.
- Herança usa referências e consulta paginada, evitando copiar todo o histórico para cada recém-nascido.
- Snapshots de pai vivo carregam evidências ainda não publicadas.
- A reconciliação posterior considera ancestral que consolida depois do nascimento do filho.
- Memória semântica vincula interpretação a mensagem e rejeita colisão de ID com conteúdo diferente.

Esses mecanismos são uma base útil, não devem ser substituídos por cópia indiscriminada de bancos.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Agregar evidências de três indivíduos e confirmar que todas as origens permanecem recuperáveis sem depender de um único `original_source_id`.
2. Criar dois ramos de linhagem que contribuem para a mesma `knowledge_key`; consultar a contribuição por ramo.
3. Confirmar que fusão registra IDs de entrada, IDs de saída, regra/versão e hashes dos payloads.
4. Reexecutar a mesma consolidação e garantir idempotência também no registro de transformação.
5. Alterar o algoritmo de fusão entre versões e demonstrar qual regra produziu cada agregado histórico.
6. Forçar colisão semântica de `knowledge_key` com tipos diferentes e exigir conflito explícito, não fusão silenciosa.
7. Alterar um campo da evidência mantendo o hash antigo e exigir detecção.
8. Alterar conteúdo e recalcular SHA-256; confirmar que o sistema não trata o hash recalculado como prova de autoria.
9. Importar duas evidências com IDs individuais diferentes, mas mesma identidade autenticada, e impedir que contem como confirmação independente.
10. Importar evidência assinada por identidade desconhecida/revogada e exigir quarentena.
11. Interpretar uma mensagem com versão V1 do interpretador, atualizar para V2 e preservar ambos os resultados ligados ao mesmo payload original.
12. Confirmar que o hash do payload original e o identificador/versão da regra de interpretação sejam persistidos.
13. Testar colisão de `message_id` com remetente ou payload original diferente.
14. Criar filho antes da consolidação do pai, consolidar depois e verificar a trilha completa da referência `live-*` até o registro canônico.
15. Repetir reconciliação em crash/restart e garantir que não duplique nem perca evidências.
16. Migrar/exportar/importar memória e comparar a cadeia de origem, transformação e referências sem alterar IDs estáveis.
17. Verificar que evidências contraditórias mantenham suas origens separadas e que agregados não apaguem resultados negativos/parciais.
18. Consultar proveniência de um conhecimento herdado em gerações sucessivas sem depender da existência do banco individual original.
19. Confirmar que expurgo de slots individuais não destrua evidência ou metadados necessários à linhagem.
20. Validar que exportação para destinatários diferentes preserve a proveniência autorizada sem vazar dados privados.

## 5. Prioridade sugerida

1. Definir um envelope universal de proveniência para evidência e conhecimento derivado.
2. Registrar transformações como eventos imutáveis: consolidação, interpretação, validação, migração, importação e reconciliação.
3. Separar identidade do registro, identidade da evidência e identidade da transformação.
4. Preservar múltiplas origens por conhecimento agregado, sem reduzir linhagem a um único ancestral.
5. Tratar hash como integridade/deduplicação; adicionar autenticação verificável somente quando houver identidade confiável e gestão de chaves.
6. Construir consultas de auditoria capazes de percorrer a cadeia completa sem depender de slots individuais vivos.

## 6. Limites desta rodada

- Inspeção estática dos caminhos citados.
- Nenhum teste executado.
- Nenhum código de produção/teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
