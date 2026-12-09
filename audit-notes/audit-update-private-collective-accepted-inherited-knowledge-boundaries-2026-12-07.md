# Auditoria de fronteiras entre conhecimento privado, recebido, aceito, herdado e utilizado
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** inspeção estática de ingestão de mensagens coletivas, aceite semântico, overlays coletivos e integração com memória individual. Nenhum teste foi executado.

## 1. Resumo executivo

O projeto já separa parcialmente receber uma mensagem de interpretá-la semanticamente: mensagens de chat são armazenadas na coleção recebida e a interpretação semântica dessas mensagens exige aceite explícito. Essa distinção é importante e deve ser preservada.

A separação, porém, não é universal. Outros tipos de evidência coletiva são agregados automaticamente em estruturas locais ou overlays, sem o mesmo estado de decisão individual. Além disso, o aceite semântico é mantido em conjuntos em memória do objeto `EpisodeRunner`, não como decisão durável e consultável após reconstrução/retomada. Não foi identificado um estado equivalente para recusar/ignorar explicitamente uma mensagem.

## 2. Achados

### K1. Aceite semântico é explícito, mas volátil e sem histórico de decisão
**Severidade:** alta para continuidade cognitiva.

`accept_collective_semantic_message(message_id)` verifica se a mensagem foi recebida e não veio do próprio indivíduo, adiciona o ID a `_accepted_collective_semantic_message_ids` e chama a interpretação. A lista de IDs aceitos e interpretados é mantida em conjuntos locais do `EpisodeRunner`.

O registro semântico interpretado pode persistir em `SemanticKnowledgeMemory`, mas a decisão individual de aceitar não possui, no caminho inspecionado, registro persistente com indivíduo, mensagem, instante, motivo, estado anterior e versão da política. Após reconstrução do executor, não há prova de que o sistema consiga distinguir uma mensagem nunca aceita de uma mensagem anteriormente aceita cujo estado em memória se perdeu.

### K2. Não há decisão explícita simétrica de recusar/ignorar
**Severidade:** média-alta para autonomia e diagnóstico.

O caminho inspecionado expõe aceite explícito e idempotente, mas não um comando equivalente para rejeitar, ignorar, silenciar ou retirar aceite. A ausência de aceite deixa a mensagem sem interpretação semântica, porém não registra se o indivíduo não a examinou, decidiu ignorá-la, adiou a decisão ou não teve capacidade/oportunidade de avaliá-la.

Esses estados são cognitivamente diferentes e não devem ser tratados como equivalentes.

### K3. A política de aceite não cobre todas as classes de evidência coletiva
**Severidade:** alta para consistência entre canais.

Mensagens de chat como `interaction-result`, `object-property`, `npc-dialogue` e `experience-note` são adicionadas ao conhecimento recebido e não são interpretadas automaticamente; o aceite semântico é exigido.

Já mensagens `transition-evidence` seguem outro caminho: o executor valida contexto, recompensa e consequências, agrega os dados em `_collective_context_evidence` e pode acrescentá-los automaticamente a um overlay de `SemanticMemory` quando o modo batch ou overlay está ativo. Em outro caminho, a evidência pode ser gravada em memória individual.

Portanto, “receber não é aceitar” está implementado para uma classe de mensagens semânticas, mas não é um contrato universal para toda evidência coletiva. A distinção entre overlay somente leitura e memória individual persistente também precisa estar explícita no diagnóstico e na política.

### K4. Exposição, aceite, interpretação e uso não têm uma trilha universal por destinatário
**Severidade:** alta.

O executor mantém estruturas distintas para mensagens recebidas, IDs aceitos, IDs interpretados e conhecimento interpretado. Isso permite distinguir alguns estágios durante a vida do objeto. Não foi encontrado um registro durável comum que relacione, por destinatário:
- mensagem disponível e efetivamente entregue;
- oportunidade de examinar;
- exame/consulta;
- aceite, rejeição ou adiamento;
- interpretação produzida;
- conhecimento incorporado em memória local ou overlay;
- recuperação posterior pelo cérebro;
- uso em decisão e consequência observada.

Assim, uma contagem de mensagens recebidas não prova que o indivíduo as percebeu, aceitou, compreendeu ou usou. Da mesma forma, uma interpretação gravada não prova que a rede neural teve acesso ao conteúdo específico ou o utilizou.

## 3. Contrato necessário

Cada destinatário precisa de estados distintos e auditáveis, sem forçar aceitação:

1. **Disponível:** a mensagem está endereçada e pode ser consultada.
2. **Entregue:** o executor a colocou no canal de conhecimento recebido.
3. **Examinada:** houve consulta efetiva pelo processo cognitivo.
4. **Aceita:** o indivíduo autoriza a interpretação/incorporação no escopo definido.
5. **Recusada/ignorada:** decisão explícita de não incorporar, com possibilidade de expiração ou revisão.
6. **Adiada:** ainda não há decisão.
7. **Interpretada:** uma regra versionada produziu uma representação semântica.
8. **Incorporada:** o conteúdo entrou em memória individual, herdada ou overlay, com escopo identificado.
9. **Recuperada:** o cérebro teve acesso à representação em uma decisão específica.
10. **Utilizada:** há vínculo com decisão/ação e consequência observada.

Esses estados não são uma sequência obrigatória. Por exemplo, o indivíduo pode examinar e recusar; pode aceitar uma evidência para consulta sem incorporá-la como fato; pode incorporar uma hipótese sem usá-la imediatamente. A autonomia deve permitir essas diferenças.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Receber mensagem sem aceite e garantir que não entre na memória semântica individual.
2. Aceitar mensagem e persistir decisão com indivíduo, mensagem, instante e escopo.
3. Reiniciar/restaurar executor e preservar estado de aceite sem duplicar interpretação.
4. Recusar mensagem e garantir que não seja reinterpretada automaticamente em ciclos posteriores.
5. Adiar mensagem e permitir decisão futura sem tratá-la como recusada.
6. Distinguir mensagem não entregue, entregue não examinada e examinada sem decisão.
7. Aplicar a mesma política de aceite a cada classe extensível de evidência coletiva, sem lista duplicada de tipos em subsistemas.
8. Garantir que `transition-evidence` em overlay não seja confundida com conhecimento aceito e incorporado à memória individual.
9. Desativar overlay e confirmar que nenhum caminho alternativo grave evidência individual sem a política correspondente.
10. Confirmar que remetente não aceite automaticamente a própria mensagem.
11. Aceitar uma mensagem com conteúdo contraditório e preservar evidências e confiança sem promover automaticamente a alegação a fato.
12. Garantir que a mesma mensagem possa ser aceita para consulta contextual sem ser tratada como verdade universal.
13. Registrar versão do interpretador e escopo da transformação.
14. Provar que o conteúdo específico ficou disponível ao cérebro, não apenas um contador agregado.
15. Correlacionar recuperação de memória com ID de decisão, ação e consequência.
16. Testar mensagens expiradas, destinatário ausente, destinatário recém-nascido e destinatário restaurado.
17. Garantir que política de privacidade impeça que decisão privada de um indivíduo seja publicada automaticamente.
18. Testar herança de conhecimento aceito, recusado e ainda não avaliado, preservando o estado e a origem sem impor a decisão do ancestral.

## 5. Prioridade sugerida

1. Formalizar estados de recebimento, exame, aceite, recusa, interpretação, incorporação, recuperação e uso.
2. Persistir decisões individuais por destinatário, com proveniência e escopo.
3. Unificar a política de acesso para mensagens semânticas, evidência de transição, overlays e outros envelopes coletivos.
4. Manter overlays como fonte explicitamente separada de memória individual consolidada.
5. Integrar recuperação e uso à trilha de decisão, sem presumir que exposição equivale a aprendizagem.
6. Preservar autonomia: aceitar uma mensagem não pode obrigar o indivíduo a acreditar nela, e herdar não pode obrigar a utilizá-la.

## 6. Limites desta rodada

- Inspeção estática dos caminhos citados.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
