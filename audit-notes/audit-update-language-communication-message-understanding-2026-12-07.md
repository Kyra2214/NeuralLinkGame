# Auditoria de linguagem, comunicação e compreensão de mensagens
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `3ecd0780cf04b1c8da3ec98265f62b25497bddcf`  
**Escopo:** chat coletivo, interpretação semântica, codec neural cooperativo, bus de equipe e integração no episódio. Inspeção estática; nenhum teste executado.

## 1. Resumo executivo

O projeto possui comunicação estruturada e evidência semântica: mensagens carregam tipo, remetente, geração, episódio, tick, payload e destinatário; há canais de equipe, broadcast, mensagens direcionadas e interpretação de relações. Isso é uma base útil para compartilhar experiências.

Mas há dois sistemas distintos: o chat semântico usa objetos JSON com tipos de mensagem; a comunicação cooperativa neural usa vetores numéricos de tamanho fixo. O codec não transmite uma linguagem aberta com intenção, referência, contexto e semântica verificável. Ele transmite um emissor codificado por posição no roster e um vetor de floats.

A compreensão semântica também não está integrada à decisão neural de forma completa: mensagens são recebidas e guardadas, mas não há saída neural geral para selecionar qual mensagem examinar, aceitar, rejeitar, pedir esclarecimento ou testar. A aceitação semântica depende de chamada explícita de API, enquanto parte da evidência `transition-evidence` entra automaticamente na memória/overlay por outro caminho.

## 2. Achados

### L1. Chat semântico é protocolo estruturado, não linguagem geral
**Severidade:** alta para extensibilidade.

`WorldKnowledgeMemory` persiste `message_type` e payload JSON. `EpisodeRunner._ingest_collective_messages()` reconhece um conjunto explícito de tipos semânticos (`green-discovery`, `interaction-result`, `object-property`, `npc-dialogue`, `experience-note`) e um caminho separado para `transition-evidence`. `SemanticKnowledgeMemory.interpret()` transforma tipos conhecidos em relações normalizadas.

Isso permite mensagens estruturadas úteis, mas não foi identificado um mecanismo geral que compreenda uma mensagem nova ou uma explicação livre sem adicionar suporte específico no código.

### L2. Interpretação de diálogo NPC registra tópico/resposta, não compreensão linguística
**Severidade:** média-alta.

O tipo `npc-dialogue` é normalizado para a relação `communicated`, usando `npc_id`, `topic` e `response`. Não há, nesse caminho, interpretação composicional de frases, entidades referidas, negação, condição, temporalidade, ambiguidade, intenção comunicativa ou contradição. Uma resposta armazenada não prova que o indivíduo compreendeu o conteúdo.

### L3. Codec cooperativo transmite slots numéricos sem semântica explícita
**Severidade:** alta.

`CooperativeDecisionCodec` concatena observação local, papel one-hot, slots de mensagens e código numérico do remetente. A saída neural divide ação física e payload numérico. O bus armazena canal, destinatário, sequência, payload e TTL.

Não há, no codec, estrutura tipada por mensagem com intenção, assunto, referente, afirmação, evidência, confiança, pergunta ou pedido de esclarecimento. O significado dos índices do vetor depende de um contrato externo fixo.

### L4. Identidade do emissor vira posição normalizada no roster
**Severidade:** média-alta.

O código do emissor é `roster_index / (member_count - 1)`. Isso identifica posição relativa na lista, não identidade semântica estável nem capacidades do remetente. Reordenar a equipe pode mudar o sinal de identidade sem mudar o indivíduo.

### L5. A rede pode publicar, mas não escolhe destinatário no protocolo neural
**Severidade:** alta para cooperação flexível.

O bus aceita `recipient_id`, mas `CooperativeDecisionCodec.publish_outputs()` publica sem destinatário selecionado pela rede. A decisão neural controla payload, não roteamento semântico para um colega específico. Pedir ajuda a alguém com uma competência conhecida não é representado como escolha geral.

### L6. Receber uma mensagem não significa examiná-la ou compreendê-la
**Severidade:** alta.

`_ingest_collective_messages()` registra mensagens recebidas no histórico local. Isso não registra se o indivíduo examinou o conteúdo, resolveu referências, entendeu a afirmação ou considerou sua confiabilidade. O histórico de recebimento não é uma prova de compreensão.

### L7. Aceitação semântica não tem decisão neural geral
**Severidade:** alta.

`accept_collective_semantic_message(message_id)` exige uma chamada explícita e grava IDs aceitos/interpretação no objeto `EpisodeRunner`. As saídas extras neurais documentadas cobrem decisão espacial, publicação voluntária e modo de plano, não aceitação/rejeição geral de mensagens semânticas. Assim, o indivíduo não possui um canal neural universal para decidir sobre cada mensagem recebida.

### L8. Caminhos diferentes aplicam políticas diferentes de aceitação
**Severidade:** alta.

Mensagens semânticas do chat dependem de aceitação explícita para interpretação. Já `transition-evidence` é agregada durante ingestão e pode alimentar automaticamente overlay coletivo ou memória individual. Isso viola a uniformidade do princípio “receber não é aceitar” e torna difícil explicar por que algumas mensagens exigem decisão e outras não.

### L9. Não existe ciclo completo de diálogo
**Severidade:** alta.

O protocolo não apresenta, no caminho neural padrão, estados de pergunta, resposta, confirmação, reparo, esclarecimento, recusa, negociação de significado, referência resolvida ou entendimento confirmado. O bus transporta mensagens, mas não prova que o destinatário leu, interpretou ou conseguiu usar o conteúdo.

### L10. TTL e capacidade podem remover contexto antes da compreensão
**Severidade:** média-alta.

O chat possui TTL por rodada e o bus cooperativo possui TTL em ticks/capacidade limitada. Há arquivamento de mensagens no canal de memória coletiva, mas o estado de leitura/compreensão é separado e incompleto. Uma mensagem pode expirar sem uma confirmação de que os destinatários tiveram oportunidade de examiná-la; o arquivo coletivo não substitui o contexto ativo do diálogo.

## 3. Contrato necessário para comunicação compreensível

- Separar transporte, conteúdo, interpretação, entendimento, aceitação e uso.
- Usar envelope extensível: identidade estável, destinatário/canal, intenção, conteúdo tipado, referências, contexto, evidências, confiança, idioma/modalidade, versão e proveniência.
- Permitir mensagens desconhecidas sem descartar o payload; preservar como evidência não interpretada.
- Representar afirmações, perguntas, pedidos, respostas, negações, condições, hipóteses e contradições sem depender de uma lista fechada de tipos.
- Permitir ao indivíduo selecionar mensagem, solicitar esclarecimento, responder, recusar, adiar ou ignorar.
- Distinguir recebida, disponível, examinada, interpretada, compreendida, aceita, incorporada e usada.
- Permitir destinatário escolhido por capacidade/relação conhecida, sem revelar objetivo secreto B.
- Preservar a identidade do emissor independentemente da ordem do roster.
- Não transformar confiança declarada pelo remetente em confiança objetiva.
- Permitir tradução/representação alternativa sem apagar o conteúdo original e sua proveniência.
- Uniformizar a política de aceitação de evidências semânticas e de transição.
- Não declarar compreensão apenas porque a mensagem foi armazenada ou uma tarefa foi concluída.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Reordenar roster e verificar que identidade semântica do remetente permanece estável.
2. Enviar mensagem direcionada e confirmar que somente o destinatário autorizado a recebe.
3. Permitir que a rede escolha destinatário, canal e intenção, validando limites de acesso.
4. Enviar payload de tipo desconhecido e preservar conteúdo original sem interpretá-lo como fato.
5. Interpretar pergunta, afirmação, negação, condição, incerteza e contradição em mensagens estruturadas.
6. Distinguir texto recebido de conteúdo efetivamente compreendido.
7. Exigir decisão individual para aceitar, rejeitar, adiar ou ignorar toda evidência semântica.
8. Confirmar que `transition-evidence` não contorna silenciosamente a política de aceitação.
9. Registrar leitura/exame com message_id, destinatário, tick e versão do interpretador.
10. Registrar entendimento com uma verificação de paráfrase, consequência ou uso discriminativo, sem assumir que isso prova verdade.
11. Pedir esclarecimento e vincular resposta à pergunta original.
12. Resolver referência de objeto/entidade sem confundir IDs locais entre indivíduos.
13. Preservar idioma e payload original ao criar representação normalizada.
14. Confirmar que mensagens contraditórias coexistem com suas evidências e proveniência.
15. Expirar mensagem não examinada e preservar registro de oportunidade perdida.
16. Testar overflow do bus e indicar quais mensagens foram removidas e para quem.
17. Confirmar que o código do remetente não muda com a posição do roster.
18. Verificar que o destinatário pode usar conhecimento aceito sem executar comandos do remetente.
19. Testar comunicação de uma habilidade com condições e contraexemplos, não apenas payload numérico.
20. Distinguir mensagem publicada, entregue, lida, interpretada, aceita, incorporada e utilizada em métricas.

## 5. Prioridade sugerida

1. Unificar o ciclo de vida da evidência recebida em todos os tipos de mensagem.
2. Criar um envelope extensível e preservador de payload.
3. Dar ao cérebro decisões gerais de atenção/aceitação/pergunta/destinatário.
4. Versionar a semântica dos vetores cooperativos e estabilizar identidade.
5. Criar ciclo de diálogo com esclarecimento e confirmação.
6. Medir entendimento e uso efetivo sem confundir com entrega ou sucesso de missão.

## 6. Limites desta rodada

- Inspecionados diretamente: `memory/population_memory.py`, `memory/world_knowledge.py`, `memory/semantic_knowledge.py`, `cooperation/codec.py`, `cooperation/roles.py`, `cooperation/team.py`, `engine/episode.py` e testes de chat, ciclo de vida e interpretação semântica.
- Os achados descrevem os caminhos de comunicação encontrados; não afirmam que todos os protótipos cooperativos estejam ativos no executor A→B padrão.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
