# Auditoria: ação, observação, consequência e atribuição causal

Data: 2026-12-07  
Branch: `fix/key-door-chat-stall-audit-2026-12-07`  
Escopo: leitura estática de `episode.py`, `world.py`, `events.py`, `recording.py`, `experience.py`, `individual.py` e `physics.py`. Nenhum código de produção/teste foi alterado e nenhum teste foi executado nesta etapa.

## Resumo executivo

O projeto já registra observações, ações, eventos e trajetórias com tick/sequence. Também constrói transições de experiência com observação, ação, recompensa e próxima observação. Isso é uma base útil para reprodução e aprendizagem por transição.

Entretanto, esses registros são correlacionados principalmente pelo tick e não por um identificador causal universal. O envelope `WorldEvent` não tem campos padronizados de ator, alvo, ação tentada, operação, estado anterior/posterior, observabilidade pelo agente ou vínculo com a decisão que originou o evento. Alguns produtores incluem `actor_entity_id`, outros `agent_id`, e colisões informam `entity_a/entity_b` sem indicar qual deles é o indivíduo que decidiu agir.

Assim, o sistema consegue registrar que uma ação foi emitida e que certos eventos ocorreram no mesmo tick, mas não garante universalmente que o indivíduo causou, percebeu ou compreendeu a consequência.

## Evidências

### 1. O envelope de evento é mínimo

Arquivo: `src/neural_link_game/engine/events.py`

`WorldEvent` contém apenas `sequence`, `tick`, `name` e `payload`. O barramento oferece publicação FIFO e assinatura por nome ou wildcard.

- Não existe `actor_id` tipado no envelope.
- Não existe `target_id` tipado no envelope.
- Não existe `action_id` ou `decision_id` para vincular a consequência à decisão.
- Não existe referência universal à observação que precedeu a ação.
- Não existe estado anterior/posterior nem resultado padronizado.
- Não existe classificação comum de observabilidade, privacidade ou proveniência.

O wildcard permite captura genérica, mas não resolve a semântica dos dados capturados.

### 2. O gravador registra trilhas paralelas, não uma relação causal explícita

Arquivo: `src/neural_link_game/engine/recording.py`

`EpisodeRecorder` assina `*` e grava todos os eventos. Também grava observações, ações, traces neurais, posições e estados inicial/final.

Observações e ações guardam `tick` e `individual_id`; eventos guardam `sequence`, `tick`, `name` e `payload`. Não há um identificador comum de decisão/ação anexado aos três registros. Uma correlação por tick é útil para inspeção, mas não distingue universalmente:
- evento provocado pela ação atual;
- evento produzido por comportamento autônomo do cenário;
- evento provocado por outro agente;
- evento decorrente de uma ação anterior ou de uma condição persistente;
- vários eventos iguais ocorridos em subpassos do mesmo tick.

O gravador é observador passivo: registrar não significa que o indivíduo viu o evento ou recebeu sua interpretação.

### 3. O ciclo de decisão mantém a transição, mas não formaliza a causalidade

Arquivo: `src/neural_link_game/engine/episode.py`

No `EpisodeRunner.step()`, o fluxo observado é:
1. recupera a observação usada na decisão;
2. guarda posição e pontuação anteriores;
3. inicia o tick;
4. aplica a ação do indivíduo;
5. atualiza cenário, física e objetivos;
6. grava observação e ação sob o mesmo tick;
7. finaliza o passo e despacha eventos;
8. consome eventos para pontuação e processa consequências;
9. calcula a próxima observação;
10. registra uma `ExperienceStep` com observação, ação, recompensa, próxima observação e contexto.

Isso cria uma transição temporal coerente. Porém, o evento não recebe o identificador da decisão que iniciou o passo. O conjunto de eventos do tick pode incluir causas diferentes. A próxima observação também não declara quais mudanças foram efetivamente perceptíveis pelos sensores.

### 4. A experiência de aprendizagem é agregada

Arquivo: `src/neural_link_game/domain/experience.py`

`ExperienceStep` contém:
- tick;
- observação;
- ação;
- reward;
- próxima observação;
- done;
- context_id opcional.

Não contém eventos de consequência, ator/alvo, tentativa de interação, estado alterado, visibilidade do resultado ou grau de atribuição causal.

Além disso, `learning_memory.record_outcome()` recebe um conjunto de nomes de eventos selecionados por allowlist no `EpisodeRunner`. O sinal de consequência é, portanto, uma lista de tipos ocorridos no tick, não uma explicação universal da transição.

### 5. Os produtores usam identidades inconsistentes

Exemplos no fluxo atual:
- interações podem usar `agent_id` ou `actor_entity_id`;
- alvos podem surgir em `entity_id`, `item_id` ou `key_id`;
- colisões usam `entity_a` e `entity_b`, além de normal, penetração e causa geométrica;
- alguns eventos identificam apenas o objeto alterado, sem ator;
- teleporte e outras mudanças de cenário não carregam necessariamente vínculo com uma decisão neural.

O próprio `EpisodeRunner` precisa testar múltiplas chaves para identificar o ator e o alvo. Isso demonstra que a identidade não é um contrato uniforme.

### 6. Colisão é evidência física, não necessariamente uma tentativa consciente

Arquivo: `src/neural_link_game/engine/physics.py`

`PhysicsSystem` emite `collision.resolved` com entidades envolvidas, normal, penetração e causa geométrica. Em subpassos, vários contatos podem ser produzidos.

O evento prova que houve resolução física de contato. Não prova, isoladamente, que o indivíduo escolheu colidir, tentou interagir com o objeto, percebeu o contato ou identificou a causa. Para aprendizagem, colisão deve permanecer evidência física com contexto, não ser automaticamente interpretada como tentativa intencional.

## Achados e classificação

1. **Existe trilha de reprodução:** observações, ações, eventos, traces e posições são registrados.
2. **Existe transição de experiência:** observação/ação/recompensa/próxima observação são armazenadas.
3. **Atribuição causal universal não está garantida:** a relação entre decisão e evento depende de coincidência temporal e convenções de payload.
4. **Percepção do resultado não está comprovada:** evento no barramento/gravador não equivale a evento visível na observação individual.
5. **Consequências são parcialmente filtradas:** aprendizagem e publicação coletiva ainda usam conjuntos fixos de nomes de eventos.
6. **Eventos físicos e intencionais não estão suficientemente separados:** colisão pode ser consequência física sem ser uma ação deliberada.
7. **Não se deve interpretar ausência de evento como falha de ação sem um resultado explícito:** pode haver ação sem efeito, tentativa bloqueada, alvo inválido, condição ausente ou ausência de observabilidade.

## Direção arquitetural

- Criar identidade universal de decisão/ação, independente do tipo de ação.
- Padronizar envelope de experiência/evento com ator, alvo opcional, operação, parâmetros autorizados, decisão de origem, tick/sequence, pré-condições, resultado, mudança de estado e proveniência.
- Diferenciar ação emitida, ação aceita, ação executada, efeito produzido e efeito percebido.
- Registrar falhas e resultados neutros como evidências, não apenas sucessos.
- Anexar ao resultado uma descrição do que mudou e o que ficou observável ao indivíduo, sem expor dados privados ou pistas sobre B.
- Manter eventos autônomos do mundo identificados como tais; não atribuí-los automaticamente ao indivíduo só por ocorrerem no mesmo tick.
- Tratar colisão como evidência física com participantes e contexto, sem presumir intenção.
- Fazer a aprendizagem consumir envelopes extensíveis, não allowlists de nomes.
- Preservar evidências originais, confiança e relações temporais para que o indivíduo possa formar e revisar hipóteses causais.
- Não promover correlação de um único episódio a regra causal confirmada sem suporte adicional.

## Testes de regressão necessários

1. Ação sem efeito: registrar ação emitida e resultado neutro/falha sem inventar consequência.
2. Ação com efeito: ligar decisão, operação, alvo, mudança de estado e evento por identificador causal.
3. Evento autônomo no mesmo tick: não atribuir ao indivíduo.
4. Dois indivíduos agindo no mesmo tick: atribuição correta e independente.
5. Múltiplas colisões em subpassos: preservar eventos e ordem sem presumir intenção.
6. Consequência fora do campo sensorial: gravar no observador, mas não tratá-la como percebida pelo indivíduo.
7. Consequência dentro do campo sensorial: registrar que havia oportunidade perceptiva, sem afirmar compreensão automática.
8. Evento novo criado em teste: capturar e transportar sem editar allowlists.
9. Falha de interação: preservar pré-condições ausentes e resultado, sem descartar a tentativa.
10. Ação e consequência em ticks diferentes: manter correlação causal explícita sem depender de igualdade de tick.
11. Repetição experimental: distinguir correlação de causalidade e manter evidências contraditórias.
12. Cadeia completa: episódio → memória individual → publicação/aceite coletivo → herança → consulta pelo descendente, preservando proveniência e sigilo de B.

## Limites

- Leitura estática; nenhum teste foi executado nesta etapa.
- Não foi realizada simulação ou reprodução de episódios.
- A presença de logs e transições não prova aprendizagem causal efetiva.
- Nenhum código de produção ou teste foi alterado.
- Nenhuma CI, PR ou merge foi iniciado.
