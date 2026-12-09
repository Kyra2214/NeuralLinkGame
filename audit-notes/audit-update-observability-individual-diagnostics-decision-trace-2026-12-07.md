# Auditoria de observabilidade, diagnóstico individual e reconstrução de decisões
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `cb11266496f8ef48cdc671e56ac9e19cc069557a`  
**Escopo:** inspeção estática da instrumentação do episódio, observabilidade de laboratório, execução ao vivo, recorder, serviço e telas Android. Nenhum código de produção ou teste foi alterado. Nenhum teste foi executado.

## 1. Resumo executivo

O NeuralLinkGame já registra uma quantidade significativa de dados:
- observações sensoriais por tick;
- ações efetivamente aplicadas;
- traces neurais quando o cérebro fornece `forward_with_trace`;
- ativações por camada;
- trajetória;
- eventos do mundo;
- estado inicial/final individual;
- resumo de mapa e penalidades;
- saída neural, ação aplicada, deslocamento, colisões e velocidade no quadro ao vivo;
- snapshots do cérebro, deltas de pesos e proveniência do experimento;
- replay de ações gravadas.

A tela de laboratório também já tem `IndividualInspector`, com seleção de geração/indivíduo, trajetória, observações, atividade neural e replay. Portanto, não é correto dizer que inexiste tela de inspeção individual. O comentário em `ObservabilitySection.kt` que diz que atividade neural/observações/replay ainda não têm tela está desatualizado: a tela fica em `IndividualInspector.kt`, chamada em `LabScreen.kt`.

O limite principal é a ausência de uma trilha universal e correlacionada que explique, em cada decisão, o que o indivíduo percebeu, que fontes de conhecimento estavam disponíveis, o que examinou, que opção escolheu, por que uma memória substituiu ou não a saída neural, qual ação foi executada e qual consequência foi percebida/aprendida. Há partes desses dados em campos diferentes, mas não um registro canônico que una a cadeia.

## 2. Achados

### O1. Recorder registra fatos, mas não uma decisão causal completa
**Severidade:** alta.

`EpisodeRecorder` armazena eventos, observações, ações, traces de rede e posições. Cada registro tem tick e identidade do indivíduo, mas não há no envelope do recorder uma identidade universal de decisão/ação que correlacione:
- observação usada pelo cérebro;
- trace correspondente;
- saídas neurais;
- ação final escolhida;
- intervenção de memória/planejamento;
- ação aplicada ao corpo;
- eventos e consequências gerados;
- observação seguinte.

A correlação atual depende principalmente de tick, indivíduo e ordem das listas. Isso não basta para distinguir duas decisões no mesmo tick, chamadas adicionais de observação/decisão, ações substituídas por memória ou múltiplas consequências de uma ação.

**Exigência:** IDs únicos de decisão e ação, e referências cruzadas em todos os registros derivados.

### O2. Dados da decisão neural e ação aplicada ficam separados sem explicação completa
**Severidade:** alta.

No quadro ao vivo, `_member_view()` expõe `neural_action`, `last_action`, `last_action_magnitude`, `last_displacement`, `memory_action_source` e `memory_action_record_id`. Isso ajuda a distinguir a saída neural da ação aplicada.

Entretanto, a explicação de como a ação final foi escolhida é parcial. O quadro não fornece a observação completa usada na decisão, as alternativas de memória consideradas, as razões de rejeição/aceite, os detalhes do contexto de recuperação nem a política que transformou a saída em ação física.

O recorder persistente guarda observação, ação aplicada e trace, mas não registra explicitamente em todos os casos a saída neural original e a decisão de substituição no mesmo envelope.

**Exigência:** registrar separadamente saída bruta do cérebro, candidatos de memória, decisão de política, ação final e execução física, com IDs correlacionados.

### O3. Diagnóstico individual é resumo de vida, não histórico temporal
**Severidade:** alta.

`EpisodeRunner.individual_diagnostics()` informa:
- células conhecidas e origem (memória/chat/próprio);
- células visitadas;
- ofertas de mapa pendentes;
- penalidades por tipo;
- regime de penalidade;
- resumo do planejamento.

Esse resumo é somente leitura e não consulta memória coletiva nem mapa global, o que é uma propriedade positiva.

Mas o diagnóstico é agregado no momento da consulta. O recorder só inclui `individual_diagnostics` na metadata ao finalizar o episódio, junto aos estados inicial/final. Não há uma série temporal padrão que permita saber em que tick o indivíduo recebeu determinada memória, começou a repetir, aceitou uma hipótese, mudou de plano ou deixou de explorar.

**Exigência:** manter snapshots/eventos diagnósticos por decisão, com custo controlado e sem expor B.

### O4. Tela de inspeção não mostra a cadeia completa
**Severidade:** alta.

`IndividualInspector.kt` apresenta:
- trajetória;
- tamanho e valores de observação;
- blocos sensoriais nomeados quando disponíveis;
- resumo de ativação por camada;
- últimas saídas disponíveis no resultado carregado;
- especificação e execução de replay.

Não apresenta uma timeline unificada de eventos, decisão neural versus ação final, fontes de memória, mensagens examinadas/aceitas/ignoradas, hipóteses, interação tentada, consequência, proveniência e mudança de conhecimento. Os dados de origem existem parcialmente em subsistemas distintos, mas a interface não os reúne.

A inspeção também não mostra o diagnóstico agregado `individual_diagnostics` persistido na metadata do episódio.

### O5. Consultas de observação e atividade retornam os primeiros registros da janela
<badge color="warning">Problema de diagnóstico</badge>

**Severidade:** alta.

Em `episode_observations()` e `neural_activity()`, a lista filtrada é ordenada por tick e selecionada com `items[:limit]`. Com limite padrão de 500 e episódio maior, a resposta contém os 500 registros mais antigos da janela, não os mais recentes.

A tela usa `lastOrNull()` dessa resposta. Portanto, em episódios longos, “último tick” pode ser o último dos primeiros 500, não o último tick real do episódio. O aviso de truncamento informa que a lista é parcial, mas não deixa claro que o recorte é o início da janela.

A trajetória tem política diferente: reduz pontos uniformemente e preserva primeiro/último ponto. Isso cria semânticas de truncamento diferentes entre abas.

**Exigência:** tornar explícita a política de seleção: início, fim, amostragem uniforme ou paginação por cursor. Para diagnóstico final, oferecer janela final por padrão e devolver `first_tick`, `last_tick`, `total`, `returned` e `truncated`.

### O6. Replay valida principalmente a sequência de ações, não a completude da trilha
**Severidade:** média-alta.

`replay_spec()` verifica se existem ações, se os ticks das ações são contíguos e se não há mistura de mais de um indivíduo; também exige seed. Não valida de forma equivalente:
- cobertura e continuidade das observações;
- cobertura dos traces;
- continuidade da trajetória;
- correlação observação/trace/ação;
- presença dos eventos e consequências;
- identidade única por decisão;
- consistência entre ação neural e ação aplicada.

O replay atual reproduz as ações gravadas. Ele não reexecuta o processo de decisão neural. A especificação `replayable` significa que o replay de ações tem pré-condições mínimas, não que toda a decisão cognitiva seja reproduzível.

### O7. Falta um contrato explícito para dados ausentes e cobertura de instrumentação
**Severidade:** média-alta.

Traces só são registrados quando o cérebro fornece `forward_with_trace`. Registros antigos podem não ter layout sensorial; nesse caso a API retorna `sensor_layout=None`, corretamente sem inventar rótulos.

Mas não há um manifesto de cobertura por episódio que distinga claramente:
- instrumentação não ativada;
- recurso não suportado pelo controlador;
- registro ausente por falha;
- registro parcial por interrupção;
- registro intencionalmente amostrado;
- registro completo.

Sem isso, “zero traces” pode ser interpretado como ausência de atividade neural, quando na verdade pode significar ausência de instrumentação.

**Exigência:** incluir política e cobertura de instrumentação, versão do schema, contagens esperadas/obtidas e motivo de ausência.

### O8. LiveRun coleta eventos em lista compartilhada sem sincronização explícita
**Severidade:** média-alta.

`LiveRun._attach_collectors()` inscreve callback wildcard por indivíduo e cada callback acrescenta à lista `_pending`. Em execução concorrente, a ordem de chegada depende do agendamento das threads. A auditoria de concorrência já identificou que a ordem não é canônica.

O digest processa os eventos na ordem recebida e transforma apenas alguns tipos em linhas de chat do observador. O recorder individual mantém seu próprio registro, mas a trilha agregada ao vivo não tem sequência global determinística nem correlação com ID de decisão.

**Exigência:** sequência global/por indivíduo explícita, ordenação determinística por chave estável quando possível e sincronização apropriada para escrita concorrente.

### O9. Diagnóstico de indivíduo parado é heurístico e pode esconder ambiguidade
**Severidade:** média.

O quadro ao vivo classifica:
- `moving`;
- `zero_action`;
- `collision_blocked`;
- `no_displacement`;
- `not_observed`.

A classificação usa magnitude da ação aplicada, deslocamento e contatos físicos do último passo. É uma boa primeira triagem, mas `no_displacement` não identifica a causa. Pode envolver geometria/colisão não registrada, força insuficiente, saturação, restrição do corpo, integração física ou incompatibilidade entre ação e movimento.

Além disso, a UI de inspeção histórica não apresenta essa série de causas; o campo é oferecido pelo quadro ao vivo. O diagnóstico de uma falha antiga pode, portanto, perder o contexto que estava disponível durante a execução.

**Exigência:** preservar componentes físicos e decisões por tick, e chamar a classificação de hipótese diagnóstica, não causa comprovada, até haver evidência causal.

### O10. Estado de memória é reduzido a origem/ID no quadro ao vivo
**Severidade:** média-alta.

O quadro ao vivo apresenta `memory_action_source` e `memory_action_record_id`, mas não distingue:
- memória disponível;
- recuperada;
- examinada;
- aceita;
- incorporada;
- usada;
- resultado compatível/incompatível;
- ignorada/rejeitada.

Também não revela quais mensagens coletivas foram vistas, quais foram ignoradas e por quê. Isso impede investigar se o cérebro não aprendeu, se não teve acesso, se não recuperou, ou se escolheu não usar o conhecimento.

### O11. A observabilidade de proveniência não certifica cobertura por indivíduo
**Severidade:** média.

A proveniência do experimento registra versões, seeds, fases, configurações, versões de conhecimento e políticas de memória. Isso é útil para reprodutibilidade. Entretanto, não é um recibo de execução que confirme quais indivíduos realmente receberam cada recurso, qual sensor foi ativado, se o chat estava disponível em cada tick, se houve erro de recuperação ou se um snapshot herdado foi carregado com sucesso.

**Exigência:** associar configuração declarada à exposição efetiva por indivíduo/episódio.

### O12. O relatório de laboratório e a inspeção ao vivo têm níveis de detalhe diferentes
**Severidade:** média.

O quadro ao vivo contém velocidade, velocidade física, contatos, causa de parada, magnitude de ação e decisão de memória. A inspeção persistida concentra-se em trajetória, observações, trace, pesos e replay. Parte dos dados ricos disponíveis durante a execução não é persistida como timeline equivalente.

Isso dificulta comparar o mesmo indivíduo antes/depois, retomar investigação após reinício do app e provar a causa de um comportamento observado ao vivo.

### O13. A tela de proveniência contém comentário desatualizado
**Severidade:** baixa.

O comentário de `ObservabilitySection.kt` diz que atividade neural, observações e replay ainda não têm tela, mas `LabScreen.kt` chama `IndividualInspector`, que oferece esses recursos. É uma inconsistência documental que pode confundir manutenção futura.

## 3. O contrato de observabilidade recomendado

Cada decisão deve produzir um registro correlacionável, sem depender apenas da ordem das listas:

1. **Contexto:** experimento, geração, indivíduo, vida/episódio, tick e versão do schema.
2. **Percepção:** observação exata, layout semântico dos sensores, qualidade/ausência e fontes observáveis.
3. **Conhecimento disponível:** memórias locais/herdadas/coletivas que estavam acessíveis, com proveniência e restrições de acesso.
4. **Consulta/atenção:** itens recuperados e examinados, sem inferir aceite.
5. **Decisão:** saída neural bruta, candidatos, políticas, plano e decisão final (aceitar, ignorar, rejeitar, adiar ou usar).
6. **Ação:** ação solicitada, ação aplicada, ferramenta/alvo quando houver e resultado de execução.
7. **Consequência:** eventos resultantes, estado anterior/posterior, ator/alvo e observabilidade.
8. **Aprendizagem:** evidência registrada, confiança, consolidação e eventual publicação/herança.
9. **Cobertura:** o que foi instrumentado, amostrado, omitido, falhou ou não se aplica.

IDs mínimos: `decision_id`, `action_id`, `event_id`, `episode_id`, `individual_id`, com referências cruzadas. Eventos de mundo sem decisão associada continuam válidos; não inventar causalidade quando a correlação não existe.

O contrato não deve registrar B nem permitir que debug/observabilidade seja reintroduzido como percepção, memória, chat ou herança.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado nesta auditoria.

1. Criar uma decisão neural com saída diferente da ação aplicada por memória; validar ligação por IDs e preservar ambas.
2. Produzir duas decisões no mesmo tick; garantir que não se confundam.
3. Produzir várias consequências de uma ação; ligar todas à ação sem atribuir causalidade a eventos independentes.
4. Executar controlador sem `forward_with_trace`; declarar trace não suportado, não “atividade zero”.
5. Interromper episódio após observação e antes da ação; relatório deve declarar cobertura parcial.
6. Criar episódio com mais de 500 ticks; validar consulta final devolvendo os ticks mais recentes quando solicitados.
7. Validar paginação por cursor sem duplicar/perder observações em consultas sucessivas.
8. Criar ticks ausentes em observações, ações, traces e trajetória; relatório deve apontar cobertura específica de cada canal.
9. Criar layout sensorial com dimensão divergente; impedir rótulos silenciosamente incorretos.
10. Registrar memória disponível, examinada, rejeitada e usada; manter os estados distintos.
11. Executar dois indivíduos em paralelo com eventos simultâneos; preservar sequência e identidade sem corrupção da fila.
12. Produzir deslocamento zero sem contato; classificar como causa indeterminada, não causa física comprovada.
13. Produzir ação zero e colisão simultaneamente; preservar evidência bruta e não esconder múltiplas condições.
14. Persistir diagnóstico temporal e comparar quadro ao vivo com inspeção histórica após reinício.
15. Confirmar que debug/observabilidade não inclui B nem chega aos sensores, chat, memória ou herança.
16. Atualizar comentário de `ObservabilitySection.kt` para refletir a existência do `IndividualInspector`.
17. Fazer falhar uma consulta de inspeção e manter explícito quais canais carregaram, quais falharam e quais não foram solicitados.
18. Reproduzir ações com observações/traces incompletos; distinguir replay de ação possível de replay cognitivo completo.

## 5. Prioridade recomendada

1. Corrigir semântica de janela/paginação das observações e traces, com recorte final explícito.
2. Criar envelope universal de decisão/ação/consequência correlacionado por IDs.
3. Persistir timeline de diagnóstico individual, incluindo memória, interação, consequência e cobertura.
4. Expor na UI uma timeline única com distinção entre dados observados, inferências e dados ausentes.
5. Estender o manifesto de proveniência com exposição real por indivíduo.
6. Tornar ordenação/concorrência da coleta de eventos explícita.
7. Distinguir replay de ações, replay físico e reexecução cognitiva.
8. Corrigir o comentário desatualizado da seção de observabilidade.

A instrumentação deve ser somente leitura para o comportamento do indivíduo: ativar diagnóstico não pode alterar reward, seleção, sensores, memória, chat, herança nem decisões. O custo e a política de amostragem precisam ser registrados para que a própria observabilidade não distorça o experimento.

## 6. Limites desta auditoria

- Inspeção estática da branch indicada.
- Foram lidos o recorder, EpisodeRunner, LiveRun, consultas de laboratório, tela Android e testes relacionados.
- Nenhum teste foi executado nesta etapa.
- Nenhum cenário de concorrência ou truncamento foi reproduzido.
- Nenhum APK foi compilado.
- Nenhum código de produção ou teste foi modificado.
- Nenhum CI, PR ou merge.
- `main` permanece intocada.
