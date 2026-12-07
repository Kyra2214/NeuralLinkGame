# Auditoria do corpo, consequências físicas e aprendizagem sensório-motora
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `fac9c2dcaa72cc2e9597c50aceb79f50aae71191`  
**Escopo:** inspeção estática de sensores, corpo, física, cenário, transporte de objetos, armadilhas e ciclo de episódio. Nenhum teste foi executado.

## 1. Resumo executivo

O NeuralLinkGame possui simulação física real, componentes de saúde/inventário/transporte e vários eventos de consequência. Isso não significa que o indivíduo tenha uma percepção completa dessas variáveis nem controle neural geral sobre todas as interações.

No perfil circular padrão, o cérebro recebe velocidade/orientação, raios, um sinal binário de contato/morte e proximidade resumida de alguns tipos. Não recebe diretamente saúde atual, inventário, identidade/propriedades completas dos objetos, massa, atrito, velocidade de objetos próximos ou estado de ferramenta. Ações neurais padrão controlam movimento; coleta automática, teleporte, armadilhas e regras de portas são executados por sistemas externos.

O resultado é um ambiente com física e consequências, mas um canal sensório-motor parcial: parte do que acontece não é observável em detalhe pelo indivíduo e parte do que parece ação/interação é automação do simulador.

## 2. Achados

### P1. Percepção do próprio corpo é resumida e não inclui variáveis essenciais
**Severidade:** alta.

`SelfStateSensor` fornece quatro valores: velocidade X/Y normalizada e seno/cosseno da orientação. Não expõe diretamente aceleração, massa, atrito, restituição, saúde, dano acumulado, estado de carregamento ou inventário.

`ContactSensor` fornece um único bit se houve `collision.resolved` envolvendo o indivíduo ou `entity.died`. Não distingue parede, porta, inimigo, objeto empurrável, colisão lateral/frontal, força, dano ou se o contato impediu movimento.

### P2. Sensores de proximidade e raios ocultam identidade e affordances
**Severidade:** alta.

`ProximitySensor` retorna distância normalizada e código de categoria do alvo mais próximo entre tipos configurados. Não retorna ID, propriedades, estado, capacidades, relação com outros objetos ou opção de interação. O sensor padrão configura inimigo, chave, porta e armadilha.

`RaySensor` entrega distância/categoria/hit geométrico. Ajuda a evitar obstáculos, mas não revela material, massa, mecanismo, estado da porta, se algo pode ser empurrado, carregado, ativado ou usado como ferramenta.

### P3. Saúde e inventário existem no corpo, mas não estão no vetor sensorial padrão
**Severidade:** alta.

`Health` mantém vida máxima/atual e aplica dano. `Inventory` mantém IDs de itens e `CarrySlot` mantém entidade carregada. Esses componentes são anexados ao indivíduo, mas não há `HealthSensor` ou `InventorySensor` no conjunto padrão inspecionado. A rede não recebe o conteúdo desses componentes por meio de `SelfStateSensor`.

### P4. Coleta e transporte podem acontecer sem decisão neural explícita
**Severidade:** alta para atribuição de agência.

`CarrySystem.update()` procura objetos próximos com `Carryable.auto_pickup=True` e coleta automaticamente se o slot estiver livre. `PhaseLoader` cria caixas com `Carryable(auto_pickup=False)`, mas chaves e itens configurados como `Collectible` seguem outra via de coleta por objetivo/contato.

O sistema possui métodos explícitos `pickup`, `drop` e `push`, mas a ação física padrão do cérebro não inclui seleção de alvo nem comando geral para chamar esses métodos. `push` exige chamada externa com ID do objeto e impulso. Portanto, encontrar um objeto no inventário ou movê-lo não prova que o indivíduo escolheu conscientemente coletar/transportar/empurrar.

### P5. Teleporte e portas podem produzir efeitos por regra externa
**Severidade:** alta para interpretação de comportamento.

`ScenarioSystem` executa regras declarativas, `CarrySystem`, armadilhas e teleportadores. Teleporte ocorre por sobreposição de zona e cooldown, atualizando a posição do agente e emitindo `entity.teleported`. Portas podem abrir por `OpenDoorAction` quando as condições da regra são satisfeitas.

Esses mecanismos podem ser úteis como affordances do mundo, mas a execução automática não constitui uma ação neural deliberada. A auditoria anterior já identificou que a saída neural geral para selecionar interação/uso não existe no contrato padrão.

### P6. Consequência física é registrada, mas sua semântica sensorial é pobre
**Severidade:** alta.

`PhysicsSystem` resolve contatos, altera posição/velocidade e emite `collision.resolved` com IDs dos corpos, normal, penetração e causa geométrica. O sensor reduz isso a contato binário. O evento não descreve intenção, tentativa, objeto que o indivíduo pretendia manipular ou se a colisão foi percebida.

Armadilhas aplicam dano à saúde e emitem `trap.triggered` e, quando necessário, `entity.died`. O conjunto padrão não entrega quantidade de dano/saúde restante à rede. O indivíduo pode receber apenas um sinal de morte no passo, sem saber se foi dano, contato ou outro mecanismo, a menos que outro canal de memória/evento faça essa associação.

### P7. O sistema de aprendizagem registra algumas consequências, mas a cobertura é parcial
**Severidade:** alta.

O caminho de experiência e memória seleciona consequências por nomes/eventos reconhecidos. `collision.resolved` é classificado como evidência negativa em `LearningMemoryRepository`; `EpisodeRunner` também seleciona um conjunto fixo de eventos para efeitos e publicação coletiva. Eventos como `trap.triggered`, `entity.teleported`, `item.picked_up`, `item.dropped` e `item.pushed` precisam de rastreamento explícito para confirmar que chegam ao mesmo ciclo de memória e à percepção do indivíduo.

Mesmo quando um evento é persistido, a transição precisa identificar quem tentou a ação, qual alvo, qual consequência mudou e se o indivíduo teve oportunidade de perceber o resultado. Sem essa correlação, uma colisão próxima pode ser indevidamente associada à própria ação.

### P8. Falta um ciclo geral de investigação física e causal
**Severidade:** crítica para aprendizagem aberta de mecânicas.

Não foi identificado um ciclo geral em que o indivíduo:
1. reconhece objeto/entidade e suas propriedades observáveis;
2. formula hipótese sobre uma capacidade ou mecanismo;
3. escolhe uma intervenção (tocar, empurrar, carregar, ativar, esperar, usar ferramenta);
4. prevê consequência;
5. observa mudança de estado e efeitos secundários;
6. compara previsão com resultado;
7. atualiza hipótese com evidência/proveniência;
8. testa novamente em contexto distinto.

Há regras e comportamentos específicos de cenário, mas não uma interface universal de investigação que possa funcionar com tipos novos de objeto sem adicionar lógica dedicada.

## 3. Distinções obrigatórias na telemetria

- **Contato físico:** corpos se sobrepuseram e a física resolveu a colisão.
- **Tentativa de interação:** o indivíduo emitiu uma decisão de interação identificável.
- **Interação aceita:** o sistema validou a solicitação.
- **Efeito executado:** o estado do mundo foi alterado.
- **Efeito percebido:** o indivíduo recebeu informação sensorial/evento sobre a alteração.
- **Consequência atribuída:** existe vínculo confiável entre decisão, alvo, efeito e indivíduo.
- **Aprendizagem:** evidência foi retida e influencia decisões futuras de modo verificável.

Uma colisão não prova tentativa; um item coletado automaticamente não prova intenção; uma porta aberta por regra não prova compreensão; um teleporte não prova que o indivíduo descobriu o mecanismo.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Verificar quais componentes de saúde/inventário/carregamento chegam ao vetor neural em cada perfil corporal.
2. Confirmar que reduzir saúde sem morte altera uma observação sensorial adequada, se o contrato declarar saúde observável.
3. Confirmar que alteração de inventário altera observação quando inventário fizer parte do contrato sensorial.
4. Garantir que ContactSensor distingue ou preserva metadados suficientes para classificar tipos de contato.
5. Verificar que colisão com parede, porta, inimigo e caixa não são confundidas como uma única consequência sem proveniência.
6. Confirmar que evento de armadilha vincula agente, armadilha, dano aplicado, saúde antes/depois e tick.
7. Confirmar que teleporte vincula origem/destino, agente, cooldown, decisão (se houver) e mudança de posição.
8. Demonstrar que auto-pickup é explicitamente marcado como automação do mundo, não ação voluntária do agente.
9. Confirmar que pickup/drop/push por solicitação têm IDs de decisão, alvo e resultado.
10. Testar que objeto novo pode expor propriedades/affordances por contrato extensível sem alterar lista fixa de sensores.
11. Verificar se a consequência de uma ação é percebida no passo seguinte e permanece disponível para memória.
12. Verificar que eventos de efeito não percebido não são descritos como conhecimento individual.
13. Testar causalidade com intervenção controlada: mesma situação, ação diferente, efeito observado.
14. Confirmar que o indivíduo pode testar uma hipótese física sem precisar obter recompensa de missão.
15. Testar transferência de propriedade aprendida para outro objeto/contexto sem reutilizar IDs ou rótulos específicos.
16. Confirmar que ferramenta, material e alvo aparecem na cadeia de evidência sem expor B.
17. Verificar que nenhuma regra automática de cenário cria falso positivo de aprendizagem neural.
18. Validar que telemetria distingue intenção, aceitação, execução, percepção e uso posterior.

## 5. Prioridade sugerida

1. Completar o contrato de percepção do corpo e dos estados relevantes, sem revelar B nem fornecer mapa privilegiado.
2. Criar representação extensível de entidade, propriedades observáveis e affordances, preservando desconhecido como desconhecido.
3. Criar contrato geral de ação/interação selecionável pelo indivíduo, separado das automações do simulador.
4. Correlacionar decisão, ação, alvo, execução, mudança de estado, percepção e memória por IDs estáveis.
5. Construir ciclo de hipótese/intervenção/resultado/revisão e permitir que o indivíduo escolha quando investigar.
6. Validar que memória e aprendizagem resultantes alteram comportamento futuro em avaliação controlada.

## 6. Limites desta rodada

- Inspeção estática de `domain/sensors.py`, `domain/interactions.py`, `domain/physics_body.py`, `engine/physics.py`, `engine/carry.py`, `engine/scenario.py`, `engine/objectives.py`, `engine/phase_loader.py` e trechos do `engine/episode.py`.
- A cobertura de todos os produtores/consumidores de cada evento ainda exige inventário automatizado de chamadas e testes de integração dinâmicos.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
