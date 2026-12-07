# Auditoria de aprendizagem durante a vida, plasticidade neural e evolução entre gerações
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `fac9c2dcaa72cc2e9597c50aceb79f50aae71191`  
**Escopo:** inspeção estática de `NeuralNetwork`, `ModularIndividual`, `EpisodeRunner`, `LearningMemoryRepository` e mutação evolutiva. Nenhum teste foi executado.

## 1. Resumo executivo

O fluxo padrão executa uma rede feedforward: observação entra, `forward/decide` calcula saídas e o indivíduo aplica a ação. A rede não mantém estado recorrente e não apresenta atualização de pesos durante a decisão ou o episódio. O código de mutação altera parâmetros ao criar descendentes; isso é evolução entre vidas, não aprendizagem online do indivíduo vivo.

Existe aprendizagem em sentido mais amplo no sistema: experiências podem ser registradas, padrões contexto-ação acumulam evidência e habilidades podem ser validadas após sucessos repetidos. Porém, essa biblioteca de habilidades não treina os pesos da rede. Ela é uma memória externa consultável por contexto e, quando conectada, pode fornecer sugestões/replay. Portanto, é necessário distinguir aprendizagem comportamental via memória, adaptação neural dos pesos e seleção evolutiva.

## 2. Achados

### L1. Não há atualização neural online no caminho de decisão padrão
**Severidade:** alta para a expectativa de aprendizagem individual.

`NeuralNetwork.decide()` chama `forward()`, que chama `forward_with_trace()` e calcula ativações feedforward. O trace registra entradas, pré-ativações, ativações e saídas. Não há cálculo de gradiente, regra Hebbiana, atualização por recompensa, estado de elegibilidade ou chamada de otimizador nesse caminho.

`load_flat_parameters()` substitui pesos/biases quando explicitamente chamado, mas não constitui um mecanismo de aprendizagem. Não foi encontrado no ciclo `EpisodeRunner` um update dos parâmetros após ação, recompensa ou consequência.

### L2. Mutação de pesos ocorre na criação de descendentes, não como plasticidade durante a vida
**Severidade:** alta para interpretação de resultados evolutivos.

`ParameterMutation.mutate()` clona a rede parental, altera parâmetros selecionados com ruído gaussiano e retorna uma nova rede. `NeuralNetwork.mutate()` faz operação equivalente. O indivíduo pai não é atualizado por esse processo.

Assim, mudança de comportamento entre gerações pode resultar de mutação e seleção, sem que o indivíduo que viveu a experiência tenha aprendido novos pesos durante sua própria vida.

### L3. Memória de habilidades aprende estatísticas de contexto-ação, mas não modifica o cérebro
**Severidade:** alta para separar memória de plasticidade.

`LearningMemoryRepository.record_outcome()` registra pares de observação quantizada e ação, junto com recompensa, consequências, contagens de sucesso/falha e contribuidores. Três sucessos validam um padrão quando superam as falhas; três falhas podem refutá-lo. `query()` recupera ações validadas para contexto com hash exato.

Essa estrutura é aprendizagem externa por memória. Não há atualização de pesos, generalização por similaridade ou compreensão causal automática. O hash exato da observação arredondada limita a recuperação a contextos equivalentes segundo essa quantização.

### L4. Registro de experiência não equivale a treinamento
**Severidade:** alta para validade científica.

O ciclo grava observação, ação, recompensa, próxima observação, terminalidade e contexto no `ExperienceBuffer`. O trace neural também é registrado. Não foi encontrado consumidor no fluxo padrão que use esse buffer para treinar a rede, calcular gradientes ou ajustar parâmetros.

Guardar dados suficientes para treinamento futuro não significa que o treinamento esteja acontecendo.

### L5. O sistema pode mudar o comportamento por consulta/replay de memória, mas isso não é mudança dos pesos
**Severidade:** média-alta para diagnóstico.

Quando políticas opcionais de memória/replay são conectadas, uma ação recuperada pode ser sugerida ou substituir a ação neural, conforme a política. O fluxo padrão A→B anteriormente auditado deixa `memory_decision_policy` e `episodic_replay_policy` desativadas/ausentes. Mesmo quando ativadas, é necessário registrar separadamente ação neural original, sugestão de memória, ação final e motivo da seleção.

### L6. A evidência de aprendizagem não é vinculada a uma alteração cognitiva causal
**Severidade:** alta para avaliação experimental.

A validação de habilidade indica repetição de resultados positivos em um contexto quantizado, não que a rede mudou, que o indivíduo compreendeu a relação causal ou que a habilidade generaliza. A seleção de descendentes pode depois favorecer indivíduos com desempenho melhor, mas isso é outro mecanismo e precisa de análise separada.

## 3. Taxonomia que a observabilidade deve preservar

- **Experiência registrada:** transição foi armazenada.
- **Memória consolidada:** padrão/evidência foi persistido.
- **Habilidade validada:** regra contexto-ação atingiu critério estatístico atual.
- **Memória recuperada:** conteúdo foi consultado para uma decisão.
- **Ação influenciada por memória:** a política alterou a ação final.
- **Plasticidade individual:** parâmetros/estado interno do cérebro mudaram durante a vida em resposta à experiência.
- **Evolução:** parâmetros/topologia mudaram entre descendentes por mutação/reprodução/seleção.
- **Aprendizagem demonstrada:** mudança retida melhora comportamento em avaliação controlada, com evidência de causalidade e sem confundir seleção, replay ou memorização.

Essas categorias não devem ser colapsadas em um único contador de “aprendizado”.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Capturar hash dos parâmetros neurais antes e depois de um episódio sem plasticidade e confirmar igualdade.
2. Confirmar que `forward_with_trace()` é puro quanto aos pesos e não altera estado neural persistente.
3. Confirmar que registrar `ExperienceStep` não altera parâmetros da rede.
4. Validar que `LearningMemoryRepository.record_outcome()` não altera o cérebro nem a ação já produzida.
5. Confirmar que mutação cria rede descendente independente e preserva intacta a rede parental.
6. Distinguir em logs uma ação neural de uma ação sugerida/reproduzida pela memória.
7. Verificar que replay desligado mantém a ação neural original.
8. Verificar que replay ligado registra origem, ID do padrão, contexto, ação substituída e consequência.
9. Testar se o mesmo padrão contexto-ação é recuperado apenas sob a regra de quantização declarada.
10. Testar contextos próximos, mas não idênticos, para documentar ausência/presença de generalização.
11. Demonstrar que três sucessos validam somente o padrão armazenado, não uma habilidade causal universal.
12. Confirmar que falhas e refutação alteram apenas estatísticas da memória, não os pesos.
13. Medir retenção de comportamento após remover/desligar a memória externa.
14. Comparar indivíduo antes/depois da vida e descendente mutado, separando plasticidade e evolução.
15. Executar avaliação de transferência em cenário novo sem acesso à memória de origem.
16. Testar se o indivíduo pode aprender durante a vida sem depender de morte, reprodução ou mutação.
17. Correlacionar qualquer atualização de peso futura com experiência, regra de atualização, magnitude, versão e resultado.
18. Impedir que métricas de sucessos armazenados sejam reportadas como treinamento neural quando não houve alteração do cérebro.

## 5. Prioridade sugerida

1. Expor no diagnóstico se os parâmetros mudaram durante a vida e por qual mecanismo.
2. Manter separados os resultados de memória externa, replay, plasticidade e seleção evolutiva.
3. Definir explicitamente se e qual forma de plasticidade individual o projeto deseja; não introduzir backpropagation ou reforço por padrão sem decisão arquitetural.
4. Se plasticidade for adicionada, exigir mecanismo local/online, estabilidade, limites de atualização, retenção e reversibilidade testáveis.
5. Avaliar aprendizagem com controles que separem mudança dentro da vida, herança, mutação e seleção.
6. Não chamar validação de padrão contexto-ação de compreensão ou generalização sem testes correspondentes.

## 6. Limites desta rodada

- Inspeção estática de `domain/brain.py`, `domain/individual.py`, `engine/episode.py`, `memory/learning_memory.py` e `evolution/mutation.py`.
- A busca por consumidor de atualização de pesos no fluxo principal não substitui instrumentação dinâmica; a conclusão é limitada aos caminhos e implementações inspecionados.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
