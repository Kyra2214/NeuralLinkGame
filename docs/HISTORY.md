# History

> Arquivo de rastreabilidade histórica. Para o estado atual do produto, use [STATUS.md](STATUS.md). Registros antigos de CP e CI não são pendências atuais sem nova verificação.

> Documento consolidado. As seções abaixo preservam os documentos que formavam este grupo.


---

## Fonte consolidada: `CORRECOES_CHAT_E_TURNOS.md`

# NeuralLinkGame: correções do chat e dos turnos

**Base:** CP-045 (turn-cost); M3 e M4 escritos no CP-046
**Origem:** leitura do código. Nada foi executado, medido ou validado. Tudo é hipótese até haver execução comprovada.

## Módulos

| Módulo | Itens | Estado (CP-045) |
|---|---|---|
| M1. Medição | baseline, comparação final, decisão sobre V5 | Pendente |
| M2. Custo por tick | V1, V2, V3, V4 | Escrito, testes escritos e NÃO executados |
| M3. Ciclo de vida da mensagem | C3, C1, C2 | Escrito (CP-046), testes escritos e NÃO executados |
| M4. Histórico do chat | C4 | Escrito (CP-046), testes escritos e NÃO executados |

## Ordem e dependências

1. **M1 (baseline)**: registrar tempo por rodada, leituras e escritas antes de qualquer outra mudança nova.
2. **M2**: já escrito. Falta apenas executar os testes na validação final.
3. **M3**: C3 primeiro (confirmar o caminho do serviço ao vivo), depois C1 e C2 juntos. Não apagar o chat no serviço antes de C3.
4. **M4**: independente, pode ser feito a qualquer momento depois de M1.
5. **M1 (comparação)** e decisão sobre V5.

Dependência técnica: C1 (TTL de 2 ticks) torna o modo `batch` inútil, por isso C2 (`continuous`) tem que entrar junto. M3 também se apoia em V3 (leitura única por rodada, M2) para distribuir mensagens em memória.

## Regra desejada para o chat (vale para todos os módulos)

1. Um indivíduo publica uma informação no chat.
2. No turno seguinte, ou no máximo 2 turnos depois, a mensagem é apagada.
3. Se os outros indivíduos não a pegaram, a culpa não é do chat.
4. Quando o DB geral for salvo, pelo menos 1 indivíduo (quem deu a informação) tem aquela informação.

## Cuidados com as regras do projeto (valem para todos os módulos)

- Não declarar nada como validado sem execução comprovada.
- Manter código e documentação separados: nenhum ID de experimento ou checkpoint entra em `src/`, `tests/`, `scripts/` ou `android/`. Rodar `scripts/check_code_docs_separation.py` antes do checkpoint.
- Mudanças em `episode.py` afetam checkpoints antigos: manter compatibilidade (como feito no CP-040) e não alterar o tamanho da entrada da rede.
- Registrar o resultado de cada módulo em roadmap, changelog e `RESUME_SESSION.md`.

---

## M1. Medição

**Estado:** pendente. Nenhuma medição foi feita.
**Objetivo:** ter números antes e depois, para saber se M2, M3 e M4 ajudaram, e decidir se V5 vale a pena.

### Baseline (antes de mexer em M3 e M4)

- Rodar `python -m neural_link_game.lab.storage_benchmark --directory <pasta>`.
- Ler o campo `storage` do quadro ao vivo numa execução real.
- Registrar: tempo por rodada, leituras e escritas.
- Observação: M2 (V1 a V4) já está escrito. Se possível, medir com e sem M2 para isolar o ganho dele.

### Comparação final

- Repetir as mesmas medições depois de M3 e M4.
- Comparar com o baseline. Sem execução comprovada, nada é declarado como ganho.

### V5. Modo cooperativo é sequencial

- `_step_cooperative` não usa `parallel`.
- Só mexer **depois de medir**. A ordem fixa existe para não depender de thread.
- Decisão: se a medição mostrar que o modo cooperativo domina o tempo da rodada, abrir um módulo próprio. Caso contrário, deixar como está.

### Testes

Nenhum teste novo neste módulo. É medição, não código.

---

## M2. Custo por tick (V1 a V4)

**Estado:** escrito no CP-044/CP-045. Testes escritos e NÃO executados: `tests/test_turn_cost.py`, `tests/test_chat_round_cache.py`.
**Objetivo:** reduzir trabalho repetido por tick sem mudar o comportamento.

### V1. `observe()` duplicado por tick

- O runner chama `episode.observe()` (`engine/population_runner.py`, `_step_member` e `_step_cooperative`) e depois `episode.step()`, que chama `self.observe()` de novo (`engine/episode.py:345`).
- Efeito: sensores calculados 2 vezes por tick.
- Correção: guardar a observação do tick (por exemplo `_last_observation` com o tick) e reaproveitar em `step()`.
- Atenção: em modo cooperativo, o `step` recebe a observação já capturada. Confirmar que reaproveitar não muda quem recebe o quê (ver `test_shared_objective_tick.py`).

### V2. Leitura do chat 3 vezes por tick

- Com `continuous`, `_ingest_collective_messages()` roda em `observe()` (linha ~231), em `decide()` (linha ~804) e de novo no segundo `observe()` do `step`.
- Correção: no máximo 1 leitura por indivíduo por tick.

### V3. Uma consulta ao DB por indivíduo por tick

- Cada indivíduo faz seu próprio `SELECT` no chat.
- Correção: ler 1 vez por rodada (dentro do `round()` do `WorldKnowledgeMemory`) e distribuir as mensagens aos indivíduos em memória, respeitando `recipient_id`.

### V4. `transition-evidence` com um INSERT por tick

- Publicada em todo tick com `reward != 0` (`engine/episode.py`, ~linha 642).
- Correção: acumular em buffer e gravar em lote no fim da rodada. O `round()` já agrupa numa transação; o ganho vem de menos operações.

### Testes

- `step()` reaproveita a observação e o resultado é igual ao de antes (mesma semente, mesmas ações).
- Uma única leitura de chat por indivíduo por tick.
- Conferir `test_shared_objective_tick.py` depois de V1.

### Pendente neste módulo

- Executar os testes na validação final.
- Confirmar que o buffer de V4 é descarregado no fim da rodada, inclusive em fim de vida antecipado, para não perder evidência (relevante para M3).

---

## M3. Ciclo de vida da mensagem (C3, C1, C2)

**Estado:** escrito no CP-046; testes em `tests/test_message_lifecycle.py`, NÃO executados. O TTL conta rodadas (não a coluna `tick`, que é por vida); ver o Changelog.
**Objetivo:** implementar a regra de 1 a 2 turnos: o remetente guarda a informação, os outros recebem a cada rodada, e a mensagem é apagada logo depois.
**Ordem interna:** C3, depois C1 e C2 juntos.

### Estado atual

| Caminho | Quando o chat é apagado | Quando os indivíduos leem |
|---|---|---|
| Modo 2+X (`examples/run_a_to_b_population.py`, ~linha 700) | A cada 100 rodadas (`population_steps % 100`): arquiva, vivos leem em lote, apaga | Só no fechamento do ciclo (`batch`) |
| Serviço ao vivo (`service/live_run.py`) | **Nunca** (`clear_messages` só é chamado no exemplo acima) | `continuous` se a decisão por chat estiver ligada; senão `off` |

- A regra de 1 a 2 turnos não está implementada em nenhum dos caminhos.
- No serviço ao vivo, `collective_messages` só cresce durante a geração.
- Apagar cedo é seguro para quem nasce depois: os IDs nunca reiniciam e cada indivíduo lê por cursor (`after_message_id`). O recém-nascido começa em `latest_message_id`.

### C3. Remetente grava localmente antes de publicar (fazer primeiro)

- Garantir que toda mensagem que vira informação do indivíduo seja registrada no DB dele antes de `publish_message`.
- No serviço ao vivo, definir de onde vem esse registro e fazer o mesmo.

Pontos a verificar:

- Em `engine/episode.py` (`report_discovery`, ~linha 1560), o remetente grava em `individual_memory.record_knowledge(...)` **antes** de publicar no chat. Isso atende o item 4 da regra.
- `individual_memory` só é atribuído em `examples/run_a_to_b_population.py` (linha ~219). No serviço ao vivo não encontrei nenhuma atribuição, então o bloco de gravação local é pulado.
- Ainda não confirmei por qual outro caminho o serviço ao vivo leva a descoberta ao DB geral (talvez `discovery_classifier`). **Verificar antes de apagar o chat no serviço.**
- Outras mensagens: `transition-evidence` já passa por `semantic_memory.record_outcome` (local). Falta conferir `interaction-result` e `repeated-cell-warning`.

### C1. Apagar por tick (TTL de 2 ticks)

- Em `memory/world_knowledge.py`, criar `clear_messages_older_than(map_id, tick)`:
  - SQL: `DELETE FROM collective_messages WHERE map_id=? AND tick < ?`
  - Usar o `tick` da mensagem (coluna já existe).
- Chamar no fim de cada rodada, dentro do `round()`, com `tick_atual - 2`.
- Antes de apagar, arquivar com `_archive_collective_chat`. Hoje ele só existe no exemplo; mover para um ponto comum.
- O TTL deve ser parâmetro (padrão 2), não constante solta.

### C2. Receber a cada rodada (2+X)

- Com TTL de 2, o modo `batch` nunca receberia nada. No 2+X, trocar `collective_receive_mode` para `continuous` (linha ~258 do exemplo).
- As mensagens `area-discovery` pendentes (`_pending_collective_map_messages`) já são copiadas para o indivíduo na leitura, então apagar a linha do chat depois não perde a pendência.

### Testes

- Mensagem publicada no tick *t* some no tick *t + TTL + 1*.
- Indivíduo que leu a mensagem antes de ser apagada mantém a informação.
- Remetente tem a informação no DB mesmo se ninguém leu.
- Recém-nascido não recebe mensagens antigas (cursor continua correto após apagar).

### Cuidados

- Mudanças em `episode.py` afetam checkpoints antigos: manter compatibilidade e não alterar o tamanho da entrada da rede.
- Não apagar o chat no serviço ao vivo antes de C3 estar resolvido.

---

## M4. Histórico do chat (C4)

**Estado:** escrito no CP-046 (`read_recent_messages`, opção A); testes em `tests/test_message_lifecycle.py`, NÃO executados.
**Objetivo:** `collective_chat_history` deve devolver as mensagens mais recentes, não as mais antigas.
**Dependência:** nenhuma. Fica ainda mais relevante depois de M3, porque com TTL a janela do chat é curta.

### C4. Corrigir `collective_chat_history`

- Hoje `read_collective_messages(after_message_id=0, limit=limit)` lê em ordem crescente e devolve as `limit` mensagens **mais antigas**.
- Opção A: `ORDER BY message_id DESC LIMIT ?`, depois reordenar em memória para ordem crescente.
- Opção B: ler a partir de `latest_message_id - limit`.
- Manter o formato de retorno atual (ordem crescente) para não quebrar quem consome.

### Testes

- `collective_chat_history` devolve as mensagens mais recentes.
- Com menos mensagens que o `limit`, devolve todas, em ordem crescente.

### Cuidados

- Registrar em roadmap, changelog e `RESUME_SESSION.md`.


## Adendo de validação — 2026-12-03

As notas que marcavam os testes Python como não executados são históricas. Os testes do repositório foram executados pela suíte completa no CI #270: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)). O CI não mede latência em aparelho nem comprova que decisões por chat melhorem o desempenho dos agentes; essas conclusões exigem experimentos próprios.

---

## Fonte consolidada: `EXP-003-A-TO-B-2PLUSX.md`

# EXP-003: A → B com arquitetura 2+X

## Finalidade

Registro documental do terceiro experimento A→B. Este documento preserva apenas observações e conclusões úteis para comparação e planejamento. **Nenhum banco, habilidade, descoberta, evidência, mensagem ou memória deste experimento deve ser carregado em experimentos futuros.**

## Configuração

- Objetivo: encontrar B partindo de A.
- Arquitetura de memória: 2+X.
- População ativa: 5 indivíduos.
- Limite global: 5.000 rodadas da população.
- Limite de vida: 400 passos por indivíduo.
- Limite de pontuação para eliminação: -30.
- Ambiente: mapa A→B de 400 × 400.
- Resultado: B não foi encontrado durante esta execução.

## Resultado observado

- 5.000 rodadas globais concluídas.
- 81 vidas criadas.
- 76 vidas encerradas.
- 5 indivíduos ainda ativos no encerramento da execução.
- Houve indivíduos com exploração e pontuações elevadas, enquanto outros permaneceram com pouca descoberta pontuável.
- O comportamento foi heterogêneo entre indivíduos e linhagens.

Os valores de descobertas apresentados nos relatórios eram incrementos por intervalo, não necessariamente totais acumulados. Pontuação, células novas, descobertas e deslocamento são métricas diferentes e não devem ser tratadas como equivalentes.

## Observações sobre a memória

A inspeção do banco durante a análise identificou registros de consolidação das vidas encerradas e dados locais nos bancos dos cinco indivíduos ativos. A integridade SQLite foi reportada como íntegra na inspeção.

O mecanismo `LearningMemoryRepository` registra associações entre contexto sensorial, vetor de ação e consequências/recompensas. Contextos são assinados após arredondamento dos valores sensoriais; ações são registradas com duas casas decimais. Padrões podem ser validados após pelo menos três sucessos e mais sucessos que falhas.

O sensor de habilidades consulta padrões validados e fornece sinais relacionados à confiança e à ação ao sistema sensorial do indivíduo. Isso estabelece um caminho de informação entre memória e rede neural, mas não demonstra, por si só, quanto esses sinais influenciaram as decisões ou o resultado global.

Um padrão observado no banco possuía 258 registros positivos e nenhuma falha. Esses registros não devem ser interpretados automaticamente como 258 experimentos independentes: podem representar ocorrências repetidas do mesmo contexto e ação.

## Hipóteses e limites

- A diferença de comportamento entre indivíduos pode estar relacionada a oportunidades de exploração, contexto inicial, memória e variação das redes. A causa não foi isolada.
- Foi relatada percepção de execução significativamente mais rápida em relação a uma execução anterior, mas não houve benchmark controlado. Não atribuir o ganho exclusivamente à arquitetura 2+X.
- A ausência de descoberta de B não permite concluir que indivíduos estavam tomando decisões erradas com base na posição oculta de B. A posição e a direção de B não fazem parte do conhecimento disponível aos indivíduos.
- Este experimento não demonstra, isoladamente, aprendizagem geral, superioridade de uma linhagem ou eficácia causal da memória de habilidades.

## Uso como referência

Este documento pode orientar perguntas, métricas e desenho de experimentos posteriores. Não é uma fonte de memória para os agentes.

**Regra de isolamento:** cada experimento novo começa com bancos e memória vazios. Não importar bancos SQLite, heranças, habilidades, descobertas, evidências, mensagens, logs de execução ou estados individuais de EXP-003. Somente documentação humana de observações pode servir como referência de planejamento.

## Encerramento

EXP-003 cumpriu sua função exploratória: permitiu observar a arquitetura 2+X com cinco indivíduos e identificar aspectos do mecanismo de memória que merecem avaliação futura. O objetivo A→B não foi concluído nesta execução.

---

## Fonte consolidada: `EXP-004-A-TO-B-2PLUSX-10-INDIVIDUOS.md`

# EXP-004: A → B com arquitetura 2+X e 10 indivíduos

## Finalidade

Registro documental do quarto experimento A→B. O objetivo foi observar a execução da arquitetura de memória 2+X com uma população ativa de dez indivíduos, alterando somente o tamanho da população em relação ao EXP-003.

Este documento preserva observações e conclusões humanas para orientar o desenho de experimentos futuros. **Não é memória dos agentes e não deve ser importado por eles.**

## Configuração

- Objetivo: encontrar B partindo de A.
- Arquitetura de memória: 2+X.
- População ativa: 10 indivíduos.
- Limite global: 5.000 rodadas da população.
- Limite de vida: 400 passos por indivíduo.
- Limite de pontuação para eliminação: -30.
- Ambiente: mapa A→B de 400 × 400.
- Ponto de nascimento A: (0, 200).
- Objetivo B definido pelo ambiente: (300, 200).
- Semente: 7 (padrão do executor).
- Resultado: B não foi encontrado nesta execução.

A posição de B é usada pelo ambiente para verificar a vitória, mas não deve ser usada para julgar a direção, a qualidade ou a intenção das decisões individuais. Os indivíduos não recebem localização, direção, distância ou rota até B.

## Resultado final

- 5.000 rodadas globais concluídas.
- 162 vidas criadas.
- 152 vidas encerradas antes da vitória.
- 10 indivíduos ativos no encerramento.
- Encerramento por limite global de rodadas (`max_population_steps`).
- Nenhum indivíduo encontrou B.

O encerramento de uma vida ao atingir 400 passos é o limite normal de duração configurado, não significa necessariamente eliminação por pontuação. A eliminação por pontuação ocorre ao atingir o limite de -30.

## Comparação com EXP-003

| Indicador | EXP-003 | EXP-004 |
|---|---:|---:|
| Arquitetura | 2+X | 2+X |
| População ativa | 5 | 10 |
| Rodadas globais | 5.000 | 5.000 |
| Vidas criadas | 81 | 162 |
| Vidas encerradas | 76 | 152 |
| Ativos no encerramento | 5 | 10 |
| B encontrado | Não | Não |

A quantidade de vidas criadas e encerradas dobrou junto com a população ativa. Esse resultado é compatível com o dobro de indivíduos participando dos mesmos 5.000 ciclos globais. Por si só, não demonstra aumento de eficiência de aprendizagem, melhoria da memória ou maior probabilidade de encontrar B.

## Observações de comportamento e linhagens

A execução apresentou grande heterogeneidade. Alguns indivíduos e linhagens acumularam pontuação e descobertas com consistência, enquanto outros tiveram pouca atividade pontuável ou encerraram a vida com pontuação negativa.

Entre os indivíduos ativos no encerramento, destacaram-se:

- **000152**, geração 1, descendente de 000095: +288 pontos.
- **000151**, geração 2, descendente de 000138: +152 pontos.
- **000150**, geração 2, descendente de 000138: +134 pontos.
- **000155**, geração 3, descendente de 000144: +108 pontos.
- **000156**, geração 3, descendente de 000144: +74 pontos.

As linhagens 000095 → 000152, 000138 → 000150/000151 e 000144 → 000155/000156 permaneceram representadas entre os indivíduos ativos no fim da execução. Isso é uma observação genealógica, não prova de superioridade hereditária nem de causalidade da memória.

Os relatórios intermediários mostraram descendentes de várias gerações e indivíduos de novas linhagens com resultados variados. Também houve indivíduos que atravessaram células sem receber pontuação de descoberta por elas.

## Como interpretar as métricas

Os campos exibidos no terminal não são equivalentes:

- **Pontos:** pontuação atual acumulada pelo indivíduo durante sua vida.
- **Descobertas:** incremento de descobertas pontuáveis no intervalo do relatório, não necessariamente o total da vida.
- **Células novas:** células que o indivíduo atravessou desde o relatório anterior; uma célula pode ser nova para ele e já ser conhecida pela população.
- **Deslocamento:** distância percorrida no intervalo do relatório.
- **Curiosidade:** métrica interna do arquivo de curiosidade, não é sinônimo de descoberta ou recompensa.

A regra de recompensa observada no código do experimento é +2 pela primeira descoberta global de cada célula e 0 quando a célula já foi descoberta pela população. O indivíduo recebe seu próprio resultado de recompensa, sem receber uma explicação sobre o conhecimento global da população.

Os totais de “células novas” dos indivíduos não podem ser somados para obter o número de células globalmente descobertas. Da mesma forma, os incrementos de descobertas exibidos nos relatórios não devem ser somados sem consultar a fonte global deduplicada.

## Limitações e conclusões

1. **O objetivo não foi concluído:** B não foi encontrado em 5.000 rodadas.
2. **População maior não significou vitória:** dobrar a população dobrou o número de vidas criadas e encerradas, mas não levou à descoberta de B.
3. **Não há comparação causal isolada de aprendizagem:** população foi a única variável planejada para mudar, mas dois experimentos não bastam para concluir que 5 ou 10 indivíduos seja melhor em eficiência, exploração ou aprendizagem.
4. **Não há métrica global consolidada neste registro:** os relatórios fornecidos não permitem afirmar o total exato de células únicas descobertas pela população. Isso exigiria consultar o registro global do experimento, que não é preservado como memória para execuções futuras.
5. **Não avaliar decisões com informação oculta:** posições e deslocamentos não podem ser classificados como bons ou ruins pela proximidade com B, pois essa informação não pertence ao conhecimento dos indivíduos.
6. **Arquitetura espacial posterior não foi testada:** esta execução ocorreu antes da integração de herança espacial completa e escolha neural voluntária de mensagens do chat. Portanto, não serve como validação dessas funcionalidades.

## Uso como referência

Este documento pode orientar perguntas, métricas e planejamento de novos experimentos. Não deve ser carregado como memória, evidência, habilidade ou conhecimento dos indivíduos.

**Regra de isolamento:** cada experimento novo começa com bancos e memória vazios. Não importar bancos SQLite, heranças, habilidades, descobertas, evidências, mensagens, logs de execução ou estados individuais de EXP-004. Somente esta documentação humana de observações pode ser consultada como referência de planejamento.

## Encerramento

EXP-004 ampliou a população ativa de cinco para dez indivíduos e permitiu observar mais vidas e linhagens durante o mesmo limite de rodadas globais. A execução terminou sem encontrar B. O principal resultado comparativo foi o aumento proporcional de vidas criadas/encerradas, sem evidência suficiente de melhora na eficiência de descoberta ou na aprendizagem.

---

## Fonte consolidada: `HISTORY.md`

# Ciclo de vida do experimento A-B

A implementação do experimento está sendo dividida em etapas para manter a
semântica das regras verificável.

## Regras confirmadas

- Cinco indivíduos ativos em paralelo.
- Cada vida começa com pontuação de sobrevivência 0.
- A vida termina quando a pontuação chega a -30 ou menos, ou quando completa
  1.000 passos individuais, o que ocorrer primeiro.
- A chegada ao ponto B prevalece sobre uma condição de morte ocorrida no mesmo
  passo.
- Um substituto deve nascer no ponto A e consultar a memória coletiva acumulada.
- O experimento só termina quando um indivíduo alcançar B.
- 300 passos retos é a referência geométrica ideal, não uma rota ensinada.

## Etapa 1: política de encerramento

O módulo `neural_link_game.evolution.lifecycle` define uma política pura e
determinística para avaliar as condições de fim de vida. Ela distingue
pontuação, passos individuais e vitória, e prioriza a vitória quando eventos
coincidem.

A política foi integrada ao ciclo de passo de `EpisodeRunner`. O executor dedicado
mantém cinco vidas ativas, persiste cada episódio encerrado e cria um substituto
no ponto A. A primeira vitória encerra o experimento inteiro.

## Etapas seguintes

1. Validar os testes de feedback e consulta entre vidas no Termux.
2. Executar primeiro um diagnóstico com limite global para observar mortes,
   renascimentos e consulta da memória.
3. Depois executar sem limite global até a primeira vitória.
4. Analisar o número de vidas, os passos da vitória e a qualidade do replay.

## Validação

Os testes da política e do feedback estão em
`tests/test_individual_lifecycle.py` e `tests/test_progress_feedback.py`.
A validação da integração continua pendente no ambiente local do usuário.


## Etapa 2: feedback de progresso e executor contínuo

Implementação adicionada em 2026-11-29:

- Cada passo vale **+1** quando a distância euclidiana até B diminui; caso contrário,
  vale **-1**. A comparação usa a posição anterior e a posição resultante do passo.
- O feedback é registrado no histórico do `ScoreTracker` como
  `progress.feedback` e entra na recompensa da transição episódica.
- A política de vida encerra o episódio em `score_floor` ao chegar a -30 ou em
  `step_limit` ao completar 1.000 passos. A chegada continua tendo prioridade.
- O novo executor `run_a_to_b_population` mantém cinco vidas ativas. Quando uma
  termina, salva o episódio e cria imediatamente um substituto em A.
- O banco episódico é compartilhado entre as vidas. O replay pode consultar
  transições positivas de episódios encerrados por falha, sem exigir que o
  episódio anterior tenha vencido. Transições com recompensa negativa são
  preservadas no banco, mas não são reproduzidas como ações recomendadas.
- A memória coletiva e a memória episódica são persistidas em SQLite. Os bancos
  ficam no diretório local de artefatos, não dentro do repositório Git.
- O limite global de execução é opcional. Sem ele, o executor continua até a
  primeira vitória; pode ser interrompido manualmente.

### Comando de execução no Termux

```bash
cd ~/NeuralLinkGame-git
git pull --ff-only origin main
export PYTHONPATH=src
python -m pytest tests/test_progress_feedback.py tests/test_individual_lifecycle.py -v
python -m neural_link_game.examples.run_a_to_b_population --seed 7
```

Para uma execução limitada de diagnóstico, pode-se acrescentar
`--max-population-steps 10000`. Esse limite é externo e não substitui os limites
de vida de cada indivíduo.

### Limites conhecidos desta etapa

O replay episódico usa correspondência exata de observação por padrão
(`maximum_state_distance=0.0`). Isso é conservador e pode fazer com que poucas
transições sejam reutilizadas. O banco guarda experiências positivas e negativas;
o mecanismo atual só seleciona transições com recompensa não negativa para
reprodução. Isso não equivale ainda a aprendizado dos pesos da rede, reprodução
genética ou uma política geral capaz de abstrair estados semelhantes.

**Validação pendente:** os novos testes e a execução contínua ainda precisam ser
rodados no Termux. Nenhum resultado de execução é declarado nesta atualização.


## Regra confirmada: recompensa coletiva por descoberta inédita

A recompensa de descoberta pertence à população, não a cada indivíduo:

- Ao entrar em uma célula de 1×1 ainda não registrada, o indivíduo
  comunica a descoberta espacial à memória coletiva.
- A primeira vida que registra aquela célula no contexto do experimento recebe
  **+2**. A memória coletiva identifica a célula por suas coordenadas e deduplica
  usando fase, revisão e contexto.
- Qualquer outro indivíduo que encontrar a mesma descoberta recebe **0** por
  ela. O próprio descobridor também não pode receber os +2 novamente ao
  reencontrá-la.
- Cada indivíduo continua recebendo seu feedback de movimento separadamente:
  **+1** quando reduz a distância até B e **-1** quando não reduz.
- Descobertas diferentes continuam sendo avaliadas e registradas separadamente.

O teste de regressão
`test_spatial_discovery_reward_is_paid_only_once_across_individuals`
verifica que duas vidas que entram na mesma célula recebem o feedback de
movimento individual, mas somente a primeira recebe os +2 da descoberta.

### Reinício limpo do experimento

Para começar uma nova rodada sem apagar nem reutilizar a memória da execução
anterior, use novos caminhos para o banco coletivo, o banco episódico e o
resultado:

```bash
python -m pytest tests/test_progress_feedback.py tests/test_individual_lifecycle.py -v
python -m neural_link_game.examples.run_a_to_b_population \
  --seed 7 \
  --output artifacts/a-to-b-population-run-02.json \
  --memory-dir artifacts/a-to-b-memory-run-02
```

A execução continua com cinco indivíduos ativos e renascimento automático até
a primeira vitória. O limite opcional `--max-population-steps` permanece
disponível apenas para diagnósticos limitados.


## Esclarecimento: vida e pontuação são mecanismos independentes

Regra operacional reafirmada em 2026-11-29:

- **Vida** é o ciclo de existência de um indivíduo: nasce em A, conta seus
  próprios passos e termina ao completar 1.000 passos, mesmo que tenha pontuação
  muito positiva.
- **Pontuação** é o mecanismo de desempenho e eliminação antecipada: começa em
  zero, recebe o feedback definido pelo experimento e elimina o indivíduo ao
  chegar a -30 ou menos. Pontuação positiva não acrescenta passos à vida.
- As condições são independentes e ligadas por OU: 1.000 passos **ou** score
  menor ou igual a -30. A vitória em B prevalece se ocorrer no mesmo passo.
- O executor agora exibe separadamente os passos atuais de cada vida e sua
  pontuação, evitando confundir rodada global, idade da vida e score.

Foi acrescentado um teste de integração que começa com score +978, confirma que
a vida continua no passo 999 e encerra exatamente no passo 1.000 sem alterar a
pontuação. A execução dos testes no Termux ainda depende do usuário.


## Primeira execução observada: cinco indivíduos, mortes e renascimentos

**Data/hora reportada:** 2026-11-29 02:49:35Z
**Executor:** execução local reportada pelo usuário no Termux; não é CI.
**Escopo:** observação do executor contínuo, sem relato de vitória ou encerramento do experimento.

O usuário reportou 28 marcos, da rodada 100 até a rodada 2.800, mantendo cinco indivíduos ativos. O contador de vidas criadas passou de 8 na rodada 100 para 25 na rodada 2.800. Os vetores de passos e pontuações foram exibidos separadamente, confirmando que idade da vida e pontuação são grandezas independentes.

### Marcos observados

| Rodada | Vidas criadas | Passos das cinco vidas | Pontuações das cinco vidas |
|---:|---:|---|---|
| 100 | 8 | [100, 100, 28, 28, 58] | [56, 282, 54, -16, 100] |
| 200 | 9 | [200, 200, 128, 80, 158] | [68, 566, 316, 166, 282] |
| 300 | 9 | [300, 300, 228, 180, 258] | [78, 850, 584, 438, 464] |
| 400 | 9 | [400, 400, 328, 280, 358] | [134, 978, 846, 710, 652] |
| 500 | 9 | [500, 500, 428, 380, 458] | [276, 972, 962, 808, 836] |
| 600 | 9 | [600, 600, 528, 480, 558] | [416, 898, 1022, 876, 1020] |
| 700 | 9 | [700, 700, 628, 580, 658] | [556, 824, 1122, 876, 1208] |
| 800 | 9 | [800, 800, 728, 680, 758] | [698, 750, 1224, 826, 1300] |
| 900 | 9 | [900, 900, 828, 780, 858] | [838, 676, 1324, 776, 1288] |
| 1.000 | 11 | [0, 0, 928, 880, 958] | [0, 0, 1426, 726, 1270] |
| 1.100 | 13 | [100, 100, 28, 980, 58] | [160, 154, -20, 676, 134] |
| 1.200 | 16 | [200, 200, 90, 30, 158] | [376, 298, 234, -28, 414] |
| 1.300 | 17 | [300, 300, 190, 98, 258] | [646, 466, 478, -20, 596] |
| 1.400 | 17 | [400, 400, 290, 198, 358] | [728, 644, 552, -18, 802] |
| 1.500 | 17 | [500, 500, 390, 298, 458] | [756, 810, 738, -14, 990] |
| 1.600 | 17 | [600, 600, 490, 398, 558] | [680, 984, 876, -12, 890] |
| 1.700 | 17 | [700, 700, 590, 498, 658] | [648, 1158, 976, -12, 866] |
| 1.800 | 17 | [800, 800, 690, 598, 758] | [616, 1166, 1008, -12, 866] |
| 1.900 | 17 | [900, 900, 790, 698, 858] | [580, 1144, 908, -12, 866] |
| 2.000 | 19 | [0, 0, 890, 798, 958] | [0, 0, 832, -12, 866] |
| 2.100 | 21 | [100, 100, 990, 898, 20] | [216, 268, 832, -12, 20] |
| 2.200 | 22 | [200, 200, 90, 998, 120] | [434, 552, 58, -12, 250] |
| 2.300 | 23 | [300, 300, 190, 98, 220] | [482, 724, -12, 162, 486] |
| 2.400 | 25 | [400, 400, 48, 198, 320] | [502, 808, 44, 354, 716] |
| 2.500 | 25 | [500, 500, 148, 298, 420] | [602, 710, 144, 552, 866] |
| 2.600 | 25 | [600, 600, 248, 398, 520] | [702, 662, 244, 740, 908] |
| 2.700 | 25 | [700, 700, 348, 498, 620] | [802, 662, 344, 934, 1008] |
| 2.800 | 25 | [800, 800, 448, 598, 720] | [902, 662, 444, 1132, 994] |

### Interpretação e limites

- O aumento do contador de vidas e os retornos a zero passos/zero pontuação mostram que houve renascimentos enquanto a população continuou com cinco vagas ocupadas.
- Na rodada 1.000, duas posições aparecem com vida recém-iniciada (0 passos, 0 pontos), compatível com encerramentos pelo limite de 1.000 passos.
- Foram observadas pontuações próximas do piso, como -28 na rodada 1.200. Esse indivíduo ainda estava ativo nos marcos seguintes e sua pontuação melhorou; portanto, estar próximo de -30 não significa morte automática.
- A sequência também contém uma pontuação de -20 na rodada 1.100 que depois aparece como uma nova vida com 234 pontos e 90 passos na rodada 1.200. Os marcos espaçados não mostram o instante exato do encerramento, mas são compatíveis com eliminação por pontuação e renascimento nesse intervalo.
- Não houve relato de chegada a B até a rodada 2.800. A execução, portanto, demonstra ciclo de vida/renascimento, mas ainda não demonstra conclusão do objetivo nem aprendizado dos pesos neurais.
- Pontuações superiores a 1.000 são possíveis porque o score acumula feedback ao longo dos passos; não é um contador de idade nem está limitado a 1.000.

Este registro reproduz os marcos informados pelo usuário. Não foram reportados comandos de teste automatizado nesta execução.

## Continuação da execução observacional: rodadas 2.900 a 5.100

**Data/hora da mensagem:** 2026-11-29 03:13:37Z.
**Executor:** execução local reportada pelo usuário no Termux; não é CI.
**Escopo:** continuação dos mesmos registros observacionais da execução A-B. Não foram reportados testes automatizados nem chegada ao ponto B.

| Rodada | Vidas criadas | Passos das cinco vidas | Pontuações das cinco vidas |
|---:|---:|---|---|
| 2.900 | 25 | [900, 900, 548, 698, 820] | [1002, 662, 544, 1314, 894] |
| 3.000 | 27 | [0, 0, 648, 798, 920] | [0, 0, 640, 1308, 836] |
| 3.100 | 29 | [56, 100, 748, 898, 20] | [72, 250, 540, 1306, 22] |
| 3.200 | 29 | [156, 200, 848, 998, 120] | [356, 518, 440, 1276, 182] |
| 3.300 | 32 | [256, 300, 948, 0, 220] | [596, 602, 340, 0, 368] |
| 3.400 | 33 | [356, 400, 48, 100, 320] | [684, 702, 48, 150, 502] |
| 3.500 | 33 | [456, 500, 148, 200, 420] | [784, 802, 224, 308, 482] |
| 3.600 | 33 | [556, 600, 248, 300, 520] | [754, 780, 436, 472, 464] |
| 3.700 | 33 | [656, 700, 348, 400, 620] | [668, 688, 650, 630, 460] |
| 3.800 | 33 | [756, 800, 448, 500, 720] | [668, 688, 856, 792, 560] |
| 3.900 | 33 | [856, 900, 548, 600, 820] | [668, 688, 968, 950, 660] |
| 4.000 | 34 | [956, 0, 648, 700, 920] | [668, 0, 978, 1110, 760] |
| 4.100 | 39 | [24, 12, 748, 800, 20] | [-22, 12, 1050, 1268, 0] |
| 4.200 | 41 | [92, 112, 848, 900, 70] | [184, 228, 1150, 1430, 162] |
| 4.300 | 42 | [192, 212, 948, 0, 170] | [428, 468, 1188, 0, 412] |
| 4.400 | 44 | [292, 312, 16, 100, 270] | [668, 708, -14, 104, 662] |
| 4.500 | 47 | [392, 412, 18, 200, 370] | [914, 948, -6, 276, 906] |
| 4.600 | 48 | [492, 512, 76, 300, 470] | [998, 1006, 156, 524, 964] |
| 4.700 | 48 | [592, 612, 176, 400, 570] | [1042, 1040, 380, 658, 1016] |
| 4.800 | 48 | [692, 712, 276, 500, 670] | [1050, 1068, 598, 722, 1024] |
| 4.900 | 48 | [792, 812, 376, 600, 770] | [1004, 1068, 816, 774, 968] |
| 5.000 | 48 | [892, 912, 476, 700, 870] | [1004, 1068, 1034, 674, 912] |
| 5.100 | 49 | [992, 12, 576, 800, 970] | [1004, 14, 1148, 656, 856] |

### Leitura dos novos marcos

- O contador de vidas criadas passou de 25 na rodada 2.900 para **49 na rodada 5.100**. Os registros continuam mostrando cinco posições ativas.
- Há novos renascimentos visíveis nos marcos: duas vidas com 0 passos na rodada 3.000; uma com 0 passos na rodada 3.300; uma com 0 passos na rodada 4.000; e uma com 0 passos na rodada 4.300. Os aumentos do contador entre checkpoints também mostram que ocorreram outras substituições entre as amostras.
- Na rodada 4.100, uma vida aparece com -22 pontos e continua ativa; na rodada 4.400, outra aparece com -14 e também continua ativa. Isso é compatível com o limite de eliminação definido como pontuação **menor ou igual a -30**, e não simplesmente pontuação negativa.
- Na rodada 5.100, uma vida tem 992 passos e 1004 pontos, enquanto outra tem 970 passos e 856 pontos. O limite de 1.000 passos continua sendo independente da pontuação positiva.
- Pontuação máxima observada nesta continuação: **1430** na rodada 4.200. Esse valor ultrapassa o máximo que seria possível acumular em 1.000 passos se a pontuação viesse exclusivamente de +1/-1 por passo.

### Inconsistência de pontuação a resolver antes de interpretar desempenho

O experimento foi descrito para a primeira fase com feedback de movimento: +1 quando a distância até B diminui e -1 caso contrário. Entretanto, os valores observados acima de 1.000 indicam que outras recompensas, em particular a recompensa de descoberta espacial (+2), continuam entrando no score do executor.

Portanto, esses scores não podem ser interpretados como resultado exclusivo do feedback de movimento. A memória ainda pode registrar descobertas espaciais, mas a regra da primeira fase precisa separar registro de descoberta de recompensa: **descobrir/registrar uma célula deve permanecer na memória coletiva, sem adicionar +2 à pontuação desta fase**, caso se mantenha a regra de feedback +1/-1 já definida. Essa correção de implementação ainda não foi aplicada nesta atualização.

Nenhuma chegada a B foi informada até a rodada 5.100. Os dados são observacionais e não demonstram, por si só, que os indivíduos aprenderam uma rota ou que o mecanismo de memória está produzindo melhoria causal.



## Memória espacial coletiva: primeira implementação

**Implementação:** banco SQLite `world-knowledge.sqlite3`, separado do histórico episódico e da memória de descobertas.

- Cada fato fica associado a mapa/revisão, camada e coordenada inteira (x, y).
- Atributos são extensíveis: cor, terreno, perigo, recurso, obstáculo, entidade observada e outros dados serializáveis em JSON.
- Cada evidência preserva indivíduo, geração, episódio, tick, confiança e horário.
- Os registros são append-only. Uma nova observação não apaga a anterior.
- A consulta retorna a visão mais recente por atributo e, opcionalmente, todo o histórico, permitindo identificar divergências.
- O executor A-B conecta o mesmo banco às cinco vidas e aos renascimentos.
- `EpisodeRunner.record_world_observation` grava observações; `query_world_cell_knowledge` permite a qualquer vida consultar uma célula conhecida.

### Exemplo de herança

I1 observa a célula (200, 0) e registra `color=green`. I1 morre. I2 nasce e consulta a mesma coordenada: recebe `green`, com I1 identificado como fonte. Se I2 encontrar `blue`, a visão atual passa a mostrar `blue`, mas o histórico mantém tanto o registro verde de I1 quanto o azul de I2.

**Limitação explícita:** a fase A-B atual não contém células coloridas ou terreno variável. A infraestrutura de memória e consulta foi conectada e possui testes automatizados adicionados, mas ainda não foi executada localmente pelo usuário. A captura automática de observações depende do sensor/adaptador de cada ambiente; a conversão desse conhecimento simbólico em entradas utilizáveis pela rede neural é a próxima etapa. Não afirmar que os indivíduos já mudaram o comportamento por causa dessa memória.


### Histórico de experiências por célula

A memória espacial agora pode associar a cada observação um resultado de experiência (por exemplo, +2 por descoberta ou -2 por não descoberta), direção de entrada e nota contextual. O resultado fica ligado à vida que o produziu e é consultável pelos herdeiros, mas não é aplicado automaticamente à pontuação deles. O histórico mantém resultados positivos e negativos para que cada indivíduo avalie autonomamente se deve seguir, evitar ou reexaminar uma rota.


### Comunicação ativa entre as cinco vidas

O runner A-B agora habilita `collective_communication_enabled`. Cada indivíduo publica a experiência de cada passo no banco coletivo e consulta mensagens novas antes de decidir. A evidência é indexada localmente por célula de origem e ação; ações com recompensa média positiva podem ser reutilizadas por outros indivíduos na mesma célula. Resultados negativos também são ingeridos e reduzem a média. A mensagem não transfere pontuação e não obriga a população a seguir uma rota. Como o escalonamento é sequencial, indivíduos posteriores na ordem da rodada podem receber uma experiência imediatamente; os anteriores a recebem na consulta seguinte. A implementação é uma política explícita de reutilização de ação, não aprendizado dos pesos da rede neural.


## Regra de pontuação revisada: descoberta e repetição de célula

Regra confirmada pelo usuário em 2026-11-29 e aplicada ao executor A-B:

- Cada indivíduo nasce com **0 pontos**.
- Entrar pela primeira vez em uma célula ainda desconhecida pela população registra uma descoberta global e concede **+2** somente ao primeiro descobridor.
- Se a célula já foi descoberta por qualquer indivíduo ou geração, entrar nela vale **0**. Não existe desconto automático de -1 por revisitar uma área conhecida.
- A contagem de passagens é individual e por célula. A terceira entrada do mesmo indivíduo na mesma célula aplica **-30**, uma única vez naquela vida/célula.
- Permanecer dentro da célula não aumenta a contagem: conta-se a entrada/transição entre células, não cada tick.
- A posição ou distância até B não participa da pontuação. B é consultado somente pelo sistema de objetivos para detectar a vitória.
- A descoberta fica na memória coletiva, portanto a próxima vida não recebe novamente os +2 pela mesma célula.

A implementação atual identifica descoberta espacial pela primeira entrada global na célula. O modelo de cores verde/vermelho como resultado explícito de exploração ainda será refinado quando o ambiente passar a produzir essas classificações; não se deve interpretar a cor como rota obrigatória.



### Penalidade severa e alerta coletivo por repetição

A terceira entrada do mesmo indivíduo na mesma célula aplica **-30 pontos** (antes -15), atingindo a magnitude do piso de sobrevivência. O evento é publicado no canal persistente como `repeated-cell-warning`, com coordenadas, número de entradas, penalidade, pontuação resultante e passo. Outros indivíduos podem ingerir o alerta e consultá-lo em `_collective_cell_warnings`; o aviso é evidência compartilhada, não uma ordem de movimento. A experiência também é refletida na mensagem `action-experience` do passo, permitindo que a comunicação coletiva deixe de recomendar ações associadas a recompensa negativa.

## EXP-001: pressão de exploração, seleção Alfa e mapas

Implementação adicionada em 2026-11-29 para a próxima execução do runner A-B.

### Pressão adaptativa por exploração

- Cada vida nasce no ponto A; a posição inicial de cada vida é guardada como origem.
- A cada checkpoint de 100 passos da vida, o tracker amostra a distância euclidiana entre A e a última célula verde conhecida. Não usa a posição final do turno.
- Se várias descobertas verdes ocorrerem no mesmo bloco, prevalece a última descoberta daquele bloco.
- Se não houver nova descoberta no bloco, o último ponto verde conhecido continua sendo a referência amostrada.
- O intervalo de pressão é a média das distâncias amostradas dividida por dois, arredondada para inteiro.
- A cada intervalo completo sem nova descoberta verde, aplica -10. No terceiro intervalo, o acumulado desta regra chega a -30 e a vida termina pelo piso de sobrevivência.
- Uma nova descoberta verde reinicia o contador sem descoberta e a sequência de penalidades.
- Antes da primeira descoberta verde não existe amostra individual; portanto, esta regra ainda não pune o indivíduo por ausência de histórico.

### Inatividade

Dez passos consecutivos sem deslocamento e com comando de ação nulo aplicam -50 uma única vez naquele período de inatividade. O piso de -30 encerra a vida no mesmo passo. A verificação exige simultaneamente ausência de movimento e ausência de comando para não confundir uma pausa isolada ou uma tentativa de movimento bloqueada com inatividade deliberada.

### Repetição e evidência coletiva

A terceira entrada na mesma célula durante uma vida, consecutiva ou não, aplica -30. O alerta coletivo inclui coordenadas, contagem, penalidade e um campo que informa se aquela vida observou ou não uma descoberta útil naquela célula. A conclusão é limitada à experiência daquela vida; não prova que a célula seja universalmente vazia.

### Seleção do Alfa

Quando uma vida termina pelo piso de pontuação, o runner escolhe entre os outros indivíduos vivos o de maior pontuação; em empate, prefere quem usou menos passos na vida atual. O substituto recebe uma cópia exata dos pesos e biases do cérebro do Alfa. O identificador do progenitor é registrado nos metadados do episódio. A memória coletiva e episódica continua compartilhada. Não há mutação genética nesta etapa.

### Mapas e logs

A cada 100 rodadas da população, o runner grava:
- `maps/timeline.jsonl`: fotografias históricas do mapa e posições;
- `maps/latest-observer-map.json` e `maps/latest-observer-map.svg`: mapa diagnóstico com A e B azuis, células de descoberta verdes, passagens vermelhas e identificadores dos indivíduos;
- `maps/latest-individual-maps.json` e `maps/individuals/*.svg`: mapas de passagem sem marcadores de A/B;
- `individual-logs.jsonl`: posição, pontuação, passos, última descoberta, média/intervalo de pressão e linhagem.

Os mapas são artefatos de diagnóstico; não são adicionados às observações sensoriais nem revelam A/B aos agentes. Os mapas individuais registram apenas passagens e posição atual, sem objetivo ou marcadores de descoberta.

**Validação pendente:** os arquivos e testes foram atualizados, mas ainda não houve execução do pytest nem uma nova execução populacional com esta versão. A regra de inatividade usa a janela explícita de dez passos descrita acima. A seleção Alfa clona o cérebro, sem mutação ou evolução adicional.

---

## Fonte consolidada: `HISTORY.md`

# EXP-001: Indivíduos, uma regra, A até B

- **Status:** configuração inicial executada; ciclo de vida com cinco indivíduos simultâneos especificado, implementação pendente.
- **Data:** 2026-11-29
- **Objetivo explícito:** "Saia do ponto A e chegue ao ponto B."

## Ambiente e regras confirmadas

| Parâmetro | Configuração |
|---|---:|
| Indivíduos simultâneos por geração | **5** |
| Mundo | 400 × 400 unidades |
| Ponto A | (0, 200) |
| Ponto B | (300, 200) |
| Distância geométrica A-B | 300 unidades |
| Passo fixo | 1/60 s |
| Velocidade máxima do corpo | 60 unidades/s |
| Deslocamento máximo nominal | 1 unidade por tick |
| Obstáculos | Nenhum |
| Objetivos | Um único objetivo REACH |
| Limite de passos por vida | **1.000** |
| Limite de pontuação de vida | **-30 pontos** |
| Condição de morte | Atingir -30 pontos ou completar 1.000 passos, o que ocorrer primeiro |
| Renascimento | Novo indivíduo no ponto A |
| Herança | Acesso à memória coletiva acumulada pelas gerações anteriores |
| Encerramento do experimento | Primeiro indivíduo que alcançar B |

A população opera com cinco indivíduos ativos simultaneamente. Quando um indivíduo morre por qualquer uma das duas condições, sua experiência deve ser preservada e um substituto deve nascer em A, mantendo a população-alvo de cinco indivíduos ativos. O experimento não tem limite de gerações definido nesta especificação: continua até alguém alcançar B ou até uma condição externa de interrupção.

O espaço de movimento é o mapa, sem corredor, trilha, waypoints ou rota prescrita. Todos recebem a mesma regra única. A memória coletiva é compartilhada como conhecimento e evidência, não como uma ordem para repetir cegamente o comportamento de outra geração.

## Referência de eficiência

O menor percurso geométrico entre A e B mede 300 unidades. Como o deslocamento máximo nominal é de uma unidade por tick, **300 passos retos** é a referência teórica de melhor caso. Desvios, mudanças de direção, aceleração insuficiente ou ações que não produzam deslocamento podem aumentar a quantidade de passos.

A referência de 300 passos é uma meta de comparação, não uma instrução entregue aos indivíduos. Eles não recebem uma rota nem a ordem de andar reto.

## Ciclo de vida esperado

1. Iniciar cinco indivíduos em A.
2. Cada indivíduo observa o ambiente e escolhe livremente suas ações.
3. Registrar ações, observações, consequências, pontuação e progresso.
4. Encerrar a vida individual quando a pontuação atingir -30 ou quando completar 1.000 passos.
5. Preservar as experiências do indivíduo eliminado na memória coletiva.
6. Criar um novo indivíduo em A, com acesso à memória coletiva, para recompor cinco indivíduos ativos.
7. Se qualquer indivíduo alcançar B, interromper novas ações e registrar o vencedor, sua geração, seus passos e o histórico de gerações.

A implementação deverá definir deterministicamente a ordem dos eventos quando morte e chegada ocorrerem no mesmo tick. A chegada ao objetivo deve ser verificada antes de qualquer substituição do indivíduo vencedor.

## O que o agente recebe

A única regra explícita do experimento é chegar ao ponto B. O indivíduo utiliza a suíte sensorial configurada pelo projeto e uma rede neural. O destino é uma entidade de objetivo do ambiente, não uma coordenada entregue diretamente como ação.

Não se deve confundir memória coletiva com aprendizado já implementado. A execução inicial abaixo usou pesos aleatórios e não demonstrou evolução entre gerações. O novo ciclo precisa implementar persistência, consulta e herança real das experiências antes de ser considerado funcional.

## Primeira execução local reportada: baseline preliminar

Esta execução anterior usou **um indivíduo e 10.000 passos**, portanto não corresponde às regras atuais. Ela permanece documentada como baseline histórica e não valida o ciclo de vida agora especificado.

**Ambiente:** Termux, Android aarch64, Python 3.14.10, pytest 9.2.0.
**Seed:** 7.
**Limite usado:** 10.000 passos.

### Testes de configuração

Comando:

```bash
python -m pytest tests/test_single_goal_experiment.py -v
```

Resultado reportado: **2 passed, 0 failed**, em 0,38 s. Foi reportado um aviso de depreciação do alias `CallSpec2` importado pelo plugin AnyIO.

### Execução do indivíduo

| Medida | Resultado |
|---|---:|
| Status | timeout |
| Motivo | step_limit |
| Passos executados | 10.000 |
| Posição inicial | (0,000; 200,000) |
| Posição final | (399,500; 0,111) |
| Ponto B | (300,000; 200,000) |
| Distância restante | 223,284 |
| Pontuação final | 0 |

O indivíduo não alcançou B. Os pesos da rede eram aleatórios e não foram atualizados. Esse resultado não mede aprendizado autônomo ou evolução.

## Critérios de validação da implementação do ciclo

- Exatamente cinco indivíduos ativos no início.
- Os cinco nascem em A e recebem somente a regra de alcançar B.
- Cada vida termina por -30 pontos ou 1.000 passos, sem confundir ticks globais com passos individuais.
- Cada morte preserva o histórico e gera um substituto em A.
- A população retorna a cinco indivíduos ativos após cada substituição.
- O novo indivíduo consegue consultar experiências positivas e negativas de gerações anteriores.
- Nenhum registro de memória é apagado na morte.
- A chegada de qualquer indivíduo encerra o experimento e registra o vencedor.
- A comparação registra passos efetivos; 300 passos retos é a referência teórica, não um caminho prescrito.
- O experimento pode ser interrompido externamente para segurança operacional, sem declarar isso como vitória.

## Próxima etapa

Implementar e testar o gerenciador de ciclo de vida e renascimento sobre a infraestrutura de população existente. A implementação deve separar pontuação de vida, contador individual de passos e tick global da simulação. Em seguida, integrar a memória coletiva persistente e o critério de vitória global.

## Arquivos relacionados

- Cenário: `src/neural_link_game/examples/reference_maps.py`, função `create_single_goal_400_phase`.
- Executor preliminar: `src/neural_link_game/examples/run_single_goal.py`.
- Testes de configuração: `tests/test_single_goal_experiment.py`.
- Visão de memória e sobrevivência: `docs/EDITOR.md`.
