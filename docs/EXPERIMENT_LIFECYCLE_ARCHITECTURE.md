# Ciclo de vida temporal de experimentos

## Diagnóstico confirmado

A execução anterior possuía três relógios implicitamente confundidos: a vida de um
indivíduo, o limite de passos de uma população e a barreira de reprodução genética.
`PopulationRunner.run_batch()` parava quando não havia membros ativos; `LiveRun`
tratava a mesma condição como fim de geração. A fila de nascimento, o intervalo
entre nascimentos, o relógio global persistido e um modo de conclusão por missão não
existiam. Checkpoints só eram aceitos no tick inicial de uma geração, portanto a
pausa descartava uma execução parcial.

## Decisão de compatibilidade

O fluxo de geração por barreira permanece disponível para experimentos existentes.
O ciclo temporal é uma camada explícita: ele não recria a população inteira, não
reinicia episódios sobreviventes e não transforma uma morte individual em fim de
experimento. Os campos de duração são mutuamente exclusivos e serão transportados
como configuração do manifesto, serviço e Android.

## Auditoria de 2026-12-07

Os três defeitos adicionais foram confirmados. O limite de `generations` comparava
o índice da coorte atual com o limite, embora a coorte inicial seja a geração 0;
isso podia encerrar uma configuração de uma geração no marco errado. A contagem
agora usa somente `completed_generations`, incrementada quando a coorte realmente
fica sem vidas, e não descarta nascimentos que já estejam na fila.

O `TemporalLiveRun` também reinicializava o scheduler e não tinha uma representação
serializada da população em andamento. O estado persistido agora contém o scheduler
com relógio, fila, contadores, linhagens e coortes concluídas, além de um snapshot
da `Population`. Ao reabrir, o serviço valida o tipo e a fase do snapshot, reidrata
os dois objetos juntos e religa apenas as referências de runtime (memórias e
classificadores que contêm locks). Sobreviventes, episódios, IDs e progresso não
são recriados. Um snapshot parcial não é tratado como checkpoint de início de
geração.

No modo `until_completion`, o alvo Android deixou de iniciar silenciosamente em 1:
ele acompanha a população configurada enquanto o usuário não editar o campo, e
uma edição explícita permanece como alvo do manifesto. O serviço contabiliza apenas
sucessos de missão; mortes não contam e substitutos continuam sujeitos ao mesmo
alvo. Essa semântica é a de indivíduos avaliados que precisam concluir, não a de
um primeiro sucesso.

Uma morte antes dos nascimentos iniciais restantes não fecha a coorte: requests
programados para a geração 0 continuam pertencendo a ela nos ticks 5, 10, 15 e 20.
Se o limite de gerações for alcançado enquanto já houver um request futuro, o
evento permanece no estado persistido; atingir o limite não é motivo para truncar
a fila.

## Desenho

`BirthScheduler` é o núcleo determinístico e serializável. Ele mantém o relógio
global, fila FIFO, sequência de eventos, ticks programados, contagem por linhagem,
geração temporal e histórico de mortes/nascimentos. O primeiro nascimento é no tick
0; os demais nascimentos iniciais usam intervalo de cinco ticks. Substituições são
acrescentadas ao fim da fila, respeitando o intervalo quando há eventos simultâneos.
Uma nova coorte temporal só começa quando não resta vivo da coorte anterior e o
nascimento seguinte é liberado.

`PopulationRunner.add_member()` permite integrar um nascimento sem descartar
sobreviventes, codecs cooperativos ou memórias compartilhadas. `PopulationBreeder`
recebe uma operação unitária de reposição que aplica a mesma mutação/topologia do
fluxo genético existente e preserva a linhagem pelo `parent_ids`; nenhum dado de
coordenada, distância, direção, rota, recompensa de aproximação ou sensor de B é
introduzido.

A camada de serviço usará o scheduler como fonte de verdade para o lifecycle. A
persistência deve salvar o estado serializado de cada tick, incluindo fila, relógio,
IDs, geração temporal, progresso de missão e estado de pausa; a retomada deve
reidratar o scheduler antes de liberar qualquer evento. O modo barreira continua
salvando os checkpoints de geração existentes.

## Modos de duração

- `global_steps`: encerra somente ao atingir o limite global, nunca por população
  momentaneamente vazia.
- `generations`: encerra ao atingir a quantidade de coortes temporais configurada,
  aguardando eventos de nascimento já pendentes.
- `until_completion`: não possui limite de passos; encerra apenas quando a quantidade
  configurada de indivíduos avaliados pelo sistema alcançar B. Morte não é sucesso.

## Identidade e genealogia

`birth_tick`, `birth_sequence` e `temporal_generation` são metadados cronológicos;
`generation` genética e ranking continuam conceitos separados. IDs temporais usam
linhagem hierárquica (`1`, `1.1`, `1.2`, `2.1`, `3.2`) e o primeiro nascimento de
uma coorte não recebe privilégio de liderança.

## Estado de pausa

A pausa é um estado persistido, não a simples ausência de chamadas. O estado deve
ser gravado atomicamente após cada transição de tick e antes de responder a
`live_abort`/retomada; eventos já consumidos não podem ser duplicados e eventos
pendentes não podem ser descartados.

## Riscos e validações

Os testes determinísticos cobrem tick 0, intervalo cinco, mortes simultâneas, FIFO,
população vazia com fila, os três modos, ausência de vazamento sobre B,
serialização/retomada e integração do runner. A revisão estática deve procurar
qualquer uso de objetivo em observações, qualquer recriação de runner que perca
sobreviventes e qualquer persistência apenas em memória.
