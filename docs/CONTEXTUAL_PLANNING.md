# Planejamento contextual em ciclos de 10 turnos

## Estado

`evolution/planning.py` e `evolution/repetition.py` são módulos puros. O pacote 6 os liga ao
`EpisodeRunner` por `engine/individual_planning.py`, de forma opt-in
(`EpisodeRunner.contextual_planning_enabled`, padrão desligado; executor: `--contextual-planning`).
Escrito e coberto por `tests/test_individual_planning.py`; nenhum experimento foi executado.

## Integração ao episódio (pacote 6)

- **Saída `plan_mode`:** uma saída neural extra, depois da decisão do chat espacial quando esta existe
  (`extra_output_size`). Faixas da saída `tanh`: [-1, -1/3) explorar; [-1/3, 1/3] livre; (1/3, 1] seguir
  caminho conhecido/verificar. Ligar o recurso muda o tamanho da rede.
- **Alvo:** célula a 3 passos na direção da ação do cérebro (sem comando de movimento, não há alvo).
  O estado do alvo (conhecido/desconhecido) vem só do mapa individual da vida. Evidência de destino
  conhecido só existe no modo `seguir caminho conhecido` com alvo conhecido.
- **Janela e replanejamento:** plano de 10 passos; novo plano quando a janela acaba, o modo muda ou o alvo
  é alcançado. Trocar de plano é livre e não zera a sequência improdutiva.
- **Avaliação por passo:** `RepetitionTracker` (D9) + `ContextualPlanning`, com o conhecimento do momento.
  A novidade da célula é medida antes de a visita entrar no mapa. Informação nova: item coletado, porta
  aberta ou entidade ativada pelo próprio indivíduo.
- **Penalidade:** `-1` após 10 repetições comprovadas consecutivas, aplicada por `ScoreTracker.apply_penalty`
  com o evento auditável `aimless_repetition`. Independe do `penalty_regime`; para evitar somar com as
  regras antigas, use o regime `contextual`.
- **Registro de fim de vida:** `planning_summary` (planos por modo, replanejamentos, motivos das avaliações,
  penalidades e ticks) vai para o metadata `contextual_planning` do registro do episódio e para os
  registros `life_ended`/`recent_lives` do executor.
- **Limitações:** `served_known_need` e `responded_to_observed_threat` ainda não são produzidos (ficam
  falsos); a ação executada pode diferir da neural quando uma memória reproduz outra ação, mas o plano
  usa a direção da decisão neural.

## Princípios

- O indivíduo escolhe livremente seus objetivos intermediários.
- Ele declara uma intenção para até 10 turnos.
- Pode substituir o plano a qualquer momento, sem punição por mudar de ideia.
- Ao terminar a janela, precisa declarar uma nova intenção antes da próxima ação.
- O plano é uma previsão/intenção, não uma ordem rígida. O indivíduo pode reagir a acontecimentos inesperados.
- Não é obrigatório investigar portas, objetos, criaturas, recursos ou qualquer descoberta.
- O motor não pode usar a posição de B, distância até B, direção de B ou qualquer dado oculto para avaliar planos.
- A avaliação usa somente observações, consequências e referências de conhecimento disponíveis ao próprio indivíduo.

## Critério contextual

Uma ação é considerada justificada quando, conforme a evidência fornecida pelo ambiente/controlador:

- segue um plano cujo destino ainda é desconhecido para aquele indivíduo, considerando apenas as mensagens e evidências que ele já recebeu;
- segue um plano para destino conhecido sustentado por referências de conhecimento acessíveis ao indivíduo;
- explora uma área desconhecida ou produz informação nova;
- atende uma necessidade conhecida;
- responde a uma ameaça observada.

Assim, atravessar células conhecidas/vermelhas para alcançar uma região desconhecida não é punido. Ir a uma região conhecida pode ser válido se houver uma razão aprendida, como fugir de um perigo ou atender uma necessidade. A cor/estado de descoberta não é, por si só, uma medida de perigo.

## Penalidade por andar a esmo

A penalidade exige evidência explícita de repetição de comportamento conhecido e improdutivo. Ausência de descoberta, ausência de recompensa ou uma ação isolada sem progresso não bastam.

A implementação inicial aplica `-1` após dez ações consecutivas marcadas como repetição conhecida sem propósito. O valor é configurável pelo experimento. Uma ação contextualizada interrompe a sequência. A penalidade não é aplicada por simples mudança de plano.

### Repetição comprovada (decisão D9)

`evolution/repetition.py` define o que o avaliador pode marcar como `repeated_known_unproductive_behavior`. É repetitiva a ação que **não** traz célula inédita para o próprio indivíduo, **não** produz informação nova, **não** é coerente com plano de destino conhecido e, ao mesmo tempo:

- (a) o indivíduo ficou parado sem comando de movimento; ou
- (b) reentrou em uma célula ocupada nos últimos 10 passos (passos parados ocupam a janela).

Classificações sem prova de repetição:

- comando de movimento sem mudança de célula (obstruído);
- deslocamento para célula já conhecida fora da janela de 10 passos (neutro).

Ação neutra ou obstruída **zera** a sequência, então são exigidas 10 repetições comprovadas consecutivas para aplicar `-1`. Explorar destino desconhecido só vale como propósito se a ação não for laço: `build_action_assessment` torna `consistent_with_plan` falso em laço, e o `ContextualPlanning` também ignora a rota desconhecida quando a repetição é marcada. Atravessar células conhecidas rumo a uma região desconhecida continua sem penalidade.

## Contrato de integração

O controlador/ambiente deve fornecer `PlanIntent` e `ActionAssessment`. O estado do destino pode ser atualizado no meio da janela quando o indivíduo recebe uma mensagem coletiva; uma área só deixa de ser desconhecida para ele depois que essa informação chega ao seu conhecimento:

- `PlanIntent.purpose`: descrição genérica da intenção, sem lista fechada de objetivos.
- `target_ref` e `target_knowledge`: destino e estado conhecido/desconhecido segundo o conhecimento do indivíduo.
- `evidence_refs`: referências de conhecimento que justificam um destino conhecido.
- `ActionAssessment`: coerência com o plano, exploração de desconhecido, informação nova, necessidade atendida, ameaça observada, repetição improdutiva e, quando necessário, estado atualizado do destino.

A memória coletiva central não pode ser consultada como se o indivíduo soubesse tudo que está armazenado nela. Mensagens não recebidas não podem justificar punição.

O avaliador não recebe coordenadas do objetivo oculto nem pode inferir intenção a partir delas. Os campos de avaliação precisam ser produzidos a partir do contexto perceptível ao indivíduo, não de uma análise privilegiada do pesquisador.

## Pontuação de descoberta

Este componente não altera a pontuação global de descoberta. A regra existente permanece: `+2` somente na primeira descoberta global de cada bloco; blocos já anunciados não geram nova recompensa. A avaliação contextual é uma dimensão separada.

## Próxima etapa de integração

Antes de ativar em um experimento:
1. Ligar a declaração de intenção à interface de decisão do indivíduo, sem depender de LLM ou linguagem natural.
2. Ligar as evidências de contexto ao conhecimento individual/coletivo que foi efetivamente entregue ao indivíduo.
3. Garantir que o avaliador nunca receba estado privilegiado do ambiente.
4. Integrar a penalidade ao `ScoreTracker` por evento auditável.
5. Manter o recurso opt-in e testar em um experimento novo, com banco e memória zerados.

## Mapa parcial disponível ao planejador

O planejador deve consultar somente `EpisodeRunner.spatial_map_knowledge`. Esse mapa combina o legado espacial dos ancestrais, as células alcançadas pelo próprio indivíduo e as mensagens de descoberta que ele decidiu aceitar. Mensagens `area-discovery` recebidas ficam pendentes até uma decisão explícita por `accept_collective_map_message(message_id)` ou `ignore_collective_map_message(message_id)`.

O mapa global do observatório nunca pode ser usado como entrada do planejador individual. Uma informação recebida e ainda não aceita não pode justificar um destino conhecido nem alterar a avaliação contextual.


## Estado no executor A→B (2026-12-03)

Embora `EpisodeRunner` mantenha o recurso experimental desligado por padrão em usos genéricos, o executor de população A→B agora o ativa sempre. Não existe mais argumento CLI para ligar/desligar planejamento contextual no experimento A→B. O modo de penalidade permanece uma configuração separada; a ativação do planejador não altera por si só o regime de penalidades legado.
