# Auditoria: cooperação social, coordenação e comunicação entre indivíduos

Data: 2026-12-07  
Branch: `fix/key-door-chat-stall-audit-2026-12-07`  
Escopo: leitura estática das primitivas de equipe, quadro de objetivos, mailbox, codec neural cooperativo, execução lockstep, integração evolutiva e avaliação de especialização. Nenhum código de produção/teste foi alterado e nenhum teste foi executado nesta etapa.

## Resumo executivo

O projeto já possui um protótipo técnico real de cooperação multi-indivíduo:
- mailbox numérica com broadcast/destinatário, canal, TTL e capacidade limitada;
- objetivos compartilhados com claims/leases e conclusão sincronizada;
- papéis one-hot opcionais como entrada neural;
- saídas neurais adicionais para publicar payload numérico;
- execução em duas fases para evitar vantagem por ordem de iteração;
- matriz de pesquisa para comparar variantes com e sem papéis/comunicação.

Isso ainda não equivale a cooperação social autônoma. O código atual não demonstra que indivíduos reconhecem capacidades reais uns dos outros, escolhem quem deve executar uma tarefa, negociam, explicam descobertas, pedem ajuda, ensinam, verificam entendimento ou aprendem a partir de demonstrações alheias.

A arquitetura fornece canais e sincronização, mas o significado das mensagens, os protocolos sociais e a atribuição de papéis continuam majoritariamente externos ou fixos.

## Achados

### 1. Papéis e capacidades são declarativos; capacidades não chegam ao cérebro

Arquivos: `cooperation/team.py`, `evolution/population.py`, `evolution/coordinator.py`, `cooperation/codec.py`.

- `TeamRole` contém `role_id` e `capabilities`.
- `CooperativeTeam` valida que cada membro tenha exatamente um papel e expõe `role_for()` e `role_ids_for()`.
- A integração da população, porém, persiste/transporta essencialmente `role_id`, vocabulário de papéis e atribuição por membro.
- `CooperativeDecisionCodec` codifica somente um vetor one-hot de `role_id`; não codifica as capacidades declaradas.
- A busca no código não encontrou consumo operacional de `TeamRole.capabilities` fora da definição/validação do próprio modelo.

Consequência: o indivíduo pode receber a etiqueta fixa “scout” ou “carrier”, mas não recebe uma representação fundamentada das capacidades reais, demonstradas, disponíveis ou incertas dos colegas. A etiqueta não prova que ele sabe explorar, carregar, defender ou executar qualquer tarefa.

### 2. Papéis são atribuídos externamente, não descobertos ou negociados

- `PopulationFactory.create()` recebe `cooperative_role_vocabulary` e uma lista `cooperative_role_ids`, uma atribuição para cada membro.
- `ResearchMatrixRunner` pode randomizar/balancear essas atribuições por seed para um contraste experimental.
- A atribuição é fixa durante a população/variante e a rede recebe a identidade one-hot do papel.
- Não foi encontrado mecanismo no qual o indivíduo proponha um papel, demonstre competência, solicite mudança, aceite/rejeite atribuição ou negocie redistribuição.

A randomização experimental é útil para medir efeitos de papéis impostos, mas não é auto-organização.

### 3. O quadro compartilhado coordena claims, mas não representa planejamento social

Arquivo: `cooperation/team.py`, integração em `engine/objectives.py` e `engine/population_runner.py`.

- `SharedObjectiveBoard` mantém objetivos conhecidos, claims temporários, leases, conclusões pendentes e concluídas.
- `ObjectiveSystem.update()` percorre o grafo de objetivos e tenta reivindicar automaticamente cada objetivo elegível.
- O claim é determinado pelo fluxo do sistema de objetivos e pelas precondições; não é uma decisão neural de escolher uma tarefa entre alternativas.
- A conclusão é sincronizada entre episódios na fronteira do tick.
- `PopulationRunner` inicia/finaliza a transação compartilhada e evita que a ordem de execução conceda vantagem temporal.

Isso impede duplicação de trabalho em alguns cenários, mas não prova que os indivíduos entendem o trabalho dos outros, escolhem a divisão ótima, planejam dependências em conjunto ou se recuperam socialmente de um colega incapaz.

### 4. Comunicação neural é numérica e de protocolo fixo

Arquivos: `cooperation/codec.py`, `cooperation/team.py`.

- A observação inclui os valores locais, one-hot de papel e até N slots de mensagens.
- Cada slot contém um código numérico normalizado do remetente e um payload numérico de tamanho fixo.
- As saídas neurais são divididas entre ação física e payload numérico publicado.
- O codec usa um canal fixo por instância.
- `publish_outputs()` publica broadcast; embora o bus aceite destinatário específico, o caminho de publicação neural não seleciona destinatário.
- Não há vocabulário simbólico, tipo de mensagem, intenção, referência a objeto, tarefa, evidência, confiança, pedido, oferta, recusa ou confirmação no envelope neural.
- O código do remetente é a posição normalizada no roster, não uma representação semântica de identidade/capacidade.
- Mensagens podem ser repetidas na observação durante a janela de validade; não há confirmação de leitura/entendimento nem estado de consumo individual no protocolo neural.

O cérebro pode aprender correlações entre vetores transmitidos e observações, mas não há contrato que torne o payload uma linguagem compartilhada interpretável ou composicional.

### 5. A execução lockstep protege causalidade temporal, mas não cria cooperação por si só

`PopulationRunner._step_cooperative()`:
1. captura observações e decisões de todos os membros ativos;
2. publica as mensagens somente depois de todas as decisões do tick;
3. avança os episódios;
4. finaliza o quadro de objetivos compartilhados.

Isso evita que um indivíduo receba uma mensagem publicada por outro no mesmo tick e impede que a ordem de iteração/thread determine quem vê primeiro a informação.

É uma boa propriedade de sincronização. Não garante que a mensagem seja útil, compreendida, confiável, relevante, nem que altere a ação de forma benéfica. A execução cooperativa também é síncrona por desenho mesmo quando o chamador solicita paralelismo.

### 6. A mailbox é efêmera e tem observabilidade limitada

- O bus limita capacidade e contabiliza mensagens removidas por excesso de capacidade.
- Mensagens expiram por tick e podem ser removidas por leitura/prune.
- O bus é limpo no início de cada geração.
- A documentação de cooperação informa que mensagens não são persistidas dentro do checkpoint; recuperação recomeça com mailbox vazia.
- As métricas do bus expõem quantidade enfileirada, descartes por capacidade e última sequência, mas não entregas por destinatário, leituras, mensagens ignoradas, compreensão, confirmação ou efeito comportamental.

A efemeridade pode ser apropriada para coordenação transitória, mas não substitui memória social durável. Uma informação importante pode desaparecer sem ser transformada em evidência/herança se não existir outro caminho que a capture.

### 7. Avaliação de especialização é descritiva, não prova competência causal

Arquivo: `cooperation/roles.py`.

`RoleSpecializationEvaluator` agrupa membros por `role_id` e calcula:
- taxa de sucesso;
- score médio;
- passos médios;
- mortes médias;
- quantidade de topologias distintas.

O próprio relatório declara que diferenças entre papéis não demonstram especialização causal ou competência aprendida. A matriz de pesquisa pode construir contraste com atribuições randomizadas e controles equivalentes, mas a existência do protocolo não significa que os experimentos tenham sido executados ou que a especialização tenha sido observada.

Mesmo uma diferença de desempenho por papel não prova que o indivíduo adquiriu competência social transferível: pode refletir efeitos da entrada one-hot, distribuição de indivíduos, topologia, seed ou dificuldade.

### 8. Não foi encontrado ciclo universal de aprendizagem social

Não há, no caminho cooperativo inspecionado, contrato completo para:
- observar uma ação/demonstração de outro indivíduo;
- identificar o objetivo e o contexto da demonstração;
- separar ação observada de intenção inferida;
- registrar sucesso, falha e consequências com proveniência;
- perguntar/solicitar esclarecimento;
- aceitar, ignorar ou contestar informação;
- testar a informação em contexto próprio;
- consolidar conhecimento social e herdá-lo com origem identificável.

O payload numérico e a memória coletiva factual são canais distintos. Não se deve assumir que a existência de um deles implica ensino, imitação ou aprendizagem social.

### 9. A fronteira de objetivo compartilhado precisa ser distinguida de objetivo secreto da missão

O quadro de objetivos contém IDs e grafo fornecidos pela fase. Isso é apropriado para coordenar tarefas explicitamente compartilhadas, mas a futura arquitetura não deve transformar o objetivo final secreto B em uma tarefa social revelada, nem transmitir pistas de direção, distância ou rota. Cooperação deve poder surgir de informação observável e objetivos intermediários legítimos, sem canal privilegiado para B.

## Conclusões

1. Há infraestrutura cooperativa funcional em nível de mailbox, sincronização e claims de objetivos.
2. Papéis são fixos/externos e as capacidades declaradas em `TeamRole` não chegam ao cérebro nem são usadas para alocação.
3. O quadro de tarefas coordena automaticamente objetivos do grafo; não é negociação neural de trabalho.
4. Comunicação neural transmite vetores numéricos fixos, com broadcast no caminho neural, sem protocolo semântico ou confirmação de entendimento.
5. O lockstep resolve uma classe de viés temporal, não a qualidade da cooperação.
6. A mailbox é efêmera, não checkpointada e pouco observável quanto a entrega/uso.
7. Métricas por papel são descritivas; especialização causal e competência social não foram demonstradas.
8. Não foi encontrado pipeline geral de demonstração, ensino, imitação crítica ou aprendizagem social.
9. Não há evidência de experimento empírico atual que demonstre benefício líquido da cooperação.

## Direção arquitetural a avaliar

- Separar comunicação de transporte, conteúdo, intenção, evidência e efeito.
- Permitir mensagens tipadas/extensíveis sem listas fixas de tipos em vários subsistemas.
- Manter identidade, proveniência, destinatário, escopo, validade, confiança, estado de entrega e confirmação.
- Preservar o direito de cada indivíduo examinar, aceitar, ignorar, rejeitar ou testar uma informação.
- Fazer o cérebro poder escolher quando comunicar, o que comunicar e a quem, sem impor broadcast universal.
- Descobrir capacidades por evidência de ações/consequências, não por rótulos fixos.
- Permitir proposta, negociação, recusa e revisão de papéis, mantendo opção experimental de papéis impostos como controle.
- Separar claim automático do objetivo de uma decisão autônoma de aceitar uma tarefa.
- Introduzir memória social com evidência e proveniência, ligada ao contrato universal de experiência já auditado.
- Medir ajuda recebida, ajuda útil, dependência, conflito, redundância, custo de comunicação e efeito sobre aprendizagem individual e coletiva.
- Comparar cooperação neural, sem comunicação, comunicação aleatória, papéis impostos e papéis auto-organizados com seeds pareadas.
- Manter o segredo de B em todas as mensagens, memórias, snapshots, heranças e sinais sociais.

## Testes de regressão necessários

1. Um indivíduo envia mensagem e somente destinatários autorizados a recebem.
2. Mensagem broadcast e mensagem direcionada têm semântica e métricas distintas.
3. Mensagem expirada, descartada por capacidade ou não entregue tem motivo observável.
4. Mensagem recebida não é automaticamente aceita nem incorporada.
5. Mensagem ignorada não volta a influenciar a observação como se fosse nova.
6. Mensagem repetida não é contada como evidência independente.
7. O indivíduo consegue escolher não comunicar em um tick.
8. O indivíduo consegue solicitar ajuda e receber resposta rastreável.
9. O indivíduo consegue recusar pedido sem corromper o estado do objetivo compartilhado.
10. Capacidades declaradas não são tratadas como competências comprovadas.
11. Competência inferida exige evidência e pode ser revisada por falhas.
12. Papéis podem ser renegociados sem alterar a identidade/linhagem do indivíduo.
13. Atribuição fixa de papéis permanece disponível apenas como variante de controle experimental.
14. Um membro incapaz/morto libera claims imediatamente ou por regra explícita e observável.
15. Um claim expirado pode ser assumido por outro membro sem duplicar conclusão.
16. A conclusão de objetivo compartilhado ocorre uma única vez e é sincronizada em todos os episódios.
17. A ordem de iteração e o paralelismo não alteram quem recebe informação no tick.
18. Uma mensagem não é considerada compreendida apenas por ter sido lida.
19. Demonstração observada preserva ator, ação, contexto, consequência e incerteza da intenção.
20. Conhecimento social pode ser testado em novo contexto antes de ser tratado como habilidade.
21. Conhecimento social elegível pode ser consolidado/herdado com proveniência.
22. Reinício/checkpoint tem política explícita para mensagens pendentes, sem perda silenciosa.
23. Comunicação e cooperação não expõem coordenadas, direção, distância, rota ou representação indireta de B.
24. Uma tarefa mecânica fictícia pode ser dividida e coordenada sem adicionar regra especial por nome ao motor.
25. Métricas distinguem comunicação enviada, entregue, lida, aceita, usada e efetivamente útil.
26. Experimento controlado detecta cooperação prejudicial, neutra e benéfica, sem assumir que comunicação melhora desempenho.

## Limites

- Leitura estática da branch indicada; nenhum teste foi executado nesta etapa.
- Os testes de bus, quadro, codec e objetivos foram inspecionados, não reexecutados.
- Não foram executadas campanhas cooperativas nem comparações empíricas.
- A busca por usos de `TeamRole.capabilities` não encontrou consumo operacional no código pesquisado; isso não prova inexistência de qualquer uso reflexivo fora do escopo inspecionado.
- Não foi feita auditoria de todos os consumidores de mensagens coletivas gerais, apenas do subsistema cooperativo neural e da sua integração imediata.
- Nenhum código de produção ou teste foi alterado.
- Nenhuma CI, PR ou merge foi iniciado.
