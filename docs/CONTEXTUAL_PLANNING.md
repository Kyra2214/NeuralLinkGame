# Planejamento contextual em ciclos de 10 turnos

## Estado

Primeira implementação isolada na branch `feature/contextual-planning-10-turns`.
O componente ainda não está conectado ao loop de execução dos experimentos.
Essa separação é intencional: o EXP-004 em andamento não pode ser alterado.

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

Nenhuma mudança foi feita na branch ou configuração do EXP-004 em execução.

## Mapa parcial disponível ao planejador

O planejador deve consultar somente `EpisodeRunner.spatial_map_knowledge`. Esse mapa combina o legado espacial dos ancestrais, as células alcançadas pelo próprio indivíduo e as mensagens de descoberta que ele decidiu aceitar. Mensagens `area-discovery` recebidas ficam pendentes até uma decisão explícita por `accept_collective_map_message(message_id)` ou `ignore_collective_map_message(message_id)`.

O mapa global do observatório nunca pode ser usado como entrada do planejador individual. Uma informação recebida e ainda não aceita não pode justificar um destino conhecido nem alterar a avaliação contextual.
