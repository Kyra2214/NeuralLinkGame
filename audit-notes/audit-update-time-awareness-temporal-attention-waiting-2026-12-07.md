# Auditoria de tempo, atenção temporal e percepção de mudanças
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `a5a8bca1a118d84dc62c6ae38c66299ac6130dae`  
**Escopo:** relógio, passo fixo, sensores, planejamento, eventos temporizados, limites de episódio e pausa/retomada. Inspeção estática; nenhum teste executado.

## 1. Resumo executivo

O motor mantém tempo lógico e tempo de simulação suficientes para física, duração máxima e mecanismos temporizados. Porém, a percepção neural padrão não inclui relógio, tempo decorrido, tempo restante, duração desde evento, fase temporal ou countdown. O mundo pode saber que uma armadilha está contando, que um teletransportador está em cooldown ou que o episódio está perto do limite sem que o indivíduo receba esses estados como observação.

A arquitetura também não oferece uma ação temporal explícita. O indivíduo produz dois valores motores; uma saída próxima de zero pode resultar em imobilidade, mas não expressa claramente “esperar”, “observar novamente”, “manter posição até condição” ou “agir no momento certo”.

## 2. Achados

### T1. Tempo lógico não é uma dimensão sensorial padrão
**Severidade:** alta.

`World.tick` avança a cada passo e `fixed_delta_seconds` define a duração simulada. O `SelfStateSensor` retorna velocidade e orientação; sensores padrão adicionais cobrem contato, raios e proximidade. Não há sensor padrão de tick, tempo decorrido, duração desde o último evento, tempo restante ou fase temporal.

O cérebro recebe o estado físico presente, não um relógio explícito. Em uma rede feedforward sem memória temporal explícita, não se deve presumir que consiga inferir há quanto tempo algo ocorreu.

### T2. Temporizadores do mundo são estados internos, não observações individuais
**Severidade:** alta.

`TrapState` mantém `elapsed_seconds`, `delay_seconds` e `armed`. `ScenarioSystem._process_traps()` acumula tempo e dispara quando o atraso é atingido. O indivíduo recebe o evento de disparo/dano depois da consequência, mas não o progresso do temporizador, o tempo restante ou a condição de rearme.

`TeleporterLink` mantém `last_trigger_tick`, `cooldown_steps` e `armed`. O cooldown é calculado internamente em ticks. Não há observação padrão do tempo restante para reativação.

### T3. Evento recente não equivale a memória de duração
**Severidade:** alta.

`ContactSensor` comprime colisão ou morte em um bit. O episódio grava eventos com ticks para diagnóstico, mas a presença de histórico no recorder não significa que a sequência temporal seja entregue ao cérebro. Não existe, no caminho sensorial padrão, uma representação geral de “quanto tempo desde X”, frequência, ordem de eventos ou intervalo entre ocorrências.

### T4. Espera deliberada não é distinguida de ausência de movimento
**Severidade:** alta.

A ação física padrão tem dois componentes motores. O indivíduo pode produzir valores próximos de zero e ficar parado, mas isso não identifica a intenção de esperar por temporizador, observar uma mudança, evitar perigo ou simplesmente não conseguir decidir. O avaliador também não tem um contrato universal para distinguir espera intencional, pausa investigativa, imobilidade por bloqueio e falha de ação.

### T5. Planejamento temporal é contado em ações, não em tempo decorrido
**Severidade:** média-alta.

`ContextualPlanning` usa horizonte máximo de dez ações e janela de penalidade de dez avaliações. Isso não corresponde a uma duração física estável: o tempo simulado por ação depende de `fixed_delta_seconds`. O indivíduo não declara prazo, duração esperada, evento temporal a aguardar ou condição de término baseada em relógio.

### T6. Limite de duração encerra a vida, mas não é uma oportunidade percebida
**Severidade:** média-alta.

`max_duration_seconds` é avaliado pelo executor com `world.tick * fixed_delta_seconds`. Ao atingir o limite, o episódio termina e emite `episode.timeout`. O limite não é entregue como sensor, e não há sinal de tempo restante para o indivíduo ajustar sua estratégia antes do encerramento.

### T7. Pausa e retomada preservam fração acumulada de tempo
**Severidade:** média, contrato ambíguo.

`SimulationRunner.pause()` altera o estado, mas não limpa o acumulador do relógio. `resume()` retoma a execução com a fração de tempo anterior ainda acumulada. `stop()` limpa o acumulador. Isso pode ser intencional para preservar continuidade, mas o contrato de pausa não explicita se o tempo parcial antes da pausa deve ser retomado ou descartado. É necessário fixar o comportamento esperado para pausa longa, suspensão do app e retorno em background.

### T8. Limite de passos por frame acumula atraso em vez de descartá-lo
**Severidade:** média.

`SimulationClock.advance()` limita o número de passos por frame, preservando o restante no acumulador. Isso evita perda de tempo simulado, mas, se o dispositivo não alcançar a taxa necessária, pode gerar uma fila persistente de passos atrasados e comportamento de catch-up. Não há política explícita de desaceleração, descarte controlado ou sinalização de atraso para o controlador/UI.

### T9. Tempo físico e tempo de parede não têm contrato único de observabilidade
**Severidade:** média.

O caminho por ticks avança tempo simulado sem depender do tempo de parede; o caminho por frames acumula elapsed_seconds. A configuração grava fixed_delta e limite de duração, mas não foi identificado um contrato comum que registre tempo simulado, tempo de parede, atraso acumulado e velocidade efetiva de execução para cada experimento. Comparações entre execução acelerada e execução em tempo real precisam declarar qual relógio governa cada métrica.

## 3. Contrato temporal necessário

- Expor apenas informações temporais permitidas ao indivíduo: tempo decorrido, intervalos observados, duração desde eventos que ele percebeu e timers visíveis/descobertos.
- Não expor automaticamente timers privados, cooldowns ocultos ou prazo de missão se isso revelar informação privilegiada.
- Distinguir relógio global do mundo, relógio local do indivíduo, duração de episódio e tempo de parede.
- Registrar evento com sequência, tick, timestamp simulado, actor/target e relação com evento anterior.
- Permitir que o indivíduo escolha observar, esperar, manter uma ação, interromper espera ou agir sob condição.
- Distinguir espera intencional de bloqueio, inatividade, ausência de comando e incapacidade motora.
- Permitir hipóteses temporais: “depois de X”, “durante Y”, “a cada Z”, “enquanto condição C”.
- Aprender periodicidade e duração com evidência, tolerância e incerteza, sem converter uma única ocorrência em regra.
- Definir semântica de pausa, suspensão, retomada e atraso do relógio em todos os executores.
- Manter temporizadores de cenário como fatos do mundo; só disponibilizar ao indivíduo os estados que ele pode observar ou descobrir.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Confirmar que sensores padrão não recebem acidentalmente tempo restante, cooldown ou informação privilegiada de missão.
2. Adicionar uma fonte temporal observável e verificar que o cérebro recebe valores coerentes com o tick e delta configurados.
3. Verificar que duração desde um evento só é calculada depois que o indivíduo teve oportunidade de percebê-lo.
4. Criar duas armadilhas temporizadas com atrasos distintos e confirmar que o indivíduo não recebe o estado interno sem observação autorizada.
5. Permitir observar pistas públicas de timer e verificar atualização de contagem após cada tick.
6. Verificar cooldown de teletransportador sem revelar destino ou informação secreta.
7. Distinguir espera intencional, comando zero, bloqueio físico e falha de decisão nos registros.
8. Testar espera por condição temporal e cancelamento voluntário da espera.
9. Confirmar que o horizonte de planejamento declara se é contado em ações, ticks ou segundos.
10. Comparar o mesmo cenário em dois fixed_delta_seconds e validar equivalência temporal quando essa for a intenção.
11. Testar timeout com sinal de prazo percebido e sem vazamento de coordenadas/objetivo.
12. Pausar com acumulador parcial, aguardar tempo de parede e retomar; verificar contrato determinístico.
13. Testar pause/resume/stop/reset e suspensão do processo com acumulador não zero.
14. Forçar backlog maior que max_steps_per_frame e verificar política de catch-up e métricas de atraso.
15. Comparar execução por advance_ticks e advance_frame com mesmo tempo simulado.
16. Verificar que métricas de tempo de parede não são confundidas com tempo simulado.
17. Testar periodicidade com ruído, atrasos variáveis, eventos perdidos e mudança de frequência.
18. Confirmar que uma ocorrência temporal isolada não valida uma regra periódica.
19. Restaurar checkpoint no meio de um timer e confirmar continuidade ou reinicialização conforme política documentada.
20. Verificar que a ordem de eventos temporais permanece estável em execução serial, paralela e replay.

## 5. Prioridade sugerida

1. Definir os relógios e a semântica de pausa/retomada.
2. Criar um contrato sensorial temporal com controle de acesso e proveniência.
3. Tornar espera/observação uma decisão distinguível de movimento zero.
4. Registrar eventos e consequências com intervalos e sequência temporal.
5. Instrumentar timers/cooldowns observáveis sem expor estados ocultos.
6. Integrar duração, espera e previsões ao planejamento.
7. Validar com testes de determinismo, checkpoint, replay e execução acelerada.

## 6. Limites desta rodada

- Inspecionados diretamente: `domain/sensors.py`, `engine/clock.py`, `engine/runner.py`, `core/config.py`, `engine/episode.py`, `engine/individual_planning.py`, `evolution/planning.py`, `engine/scenario.py`, `domain/interactions.py`, `engine/phase_loader.py`, `service/grid_phase.py` e testes de relógio, timeout e armadilha temporizada.
- Achados baseados em implementação e contratos atuais; não foram feitas simulações adicionais.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
