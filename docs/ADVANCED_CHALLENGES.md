# Desafios avançados e interações

Este documento descreve os comportamentos adicionados para a Fase 17. A configuração de cada desafio continua declarativa no documento de fase; o motor executa as regras sem acoplar a lógica ao cérebro.

## Armadilhas e saúde

Elementos `trap` e `damage_zone` aceitam `damage`, `trigger`, `trigger_range` e `delay_seconds`. Os modos disponíveis são:

- `contact`: aplica dano ao tocar na zona;
- `proximity`: aplica dano ao entrar no alcance configurado;
- `timed`: acumula tempo enquanto o agente permanece na zona e aplica dano ao atingir o atraso.

Indivíduos possuem `Health` com vida inicial 3. O dano é aplicado uma vez por ativação; armadilhas de contato/proximidade rearmam depois que o agente sai do alcance. Armadilhas temporizadas são de disparo único nesta versão. O estado de saúde e o inventário fazem parte dos snapshots do indivíduo.

## Rotas cíclicas, inimigos e teletransporte

Obstáculos móveis e inimigos em patrulha aceitam `loop: true` para percorrer os pontos da rota em ciclo, retornando ao primeiro ponto; sem essa opção, mantêm o comportamento de ida e volta. Inimigos também mantêm os comportamentos `patrol`, `pursue` e `guard`, com estados de cenário.

Teletransportadores devem apontar para outro teletransportador existente. O destino pode declarar `dangerous: true`; ao chegar nele, o agente recebe evento de teletransporte e é derrotado. `cooldown_steps` e rearmamento após sair das zonas evitam teletransporte repetido enquanto o agente permanece sobre os pads.

## Inventário e portas condicionais

Coletar uma chave adiciona seu `key_id` ao inventário do indivíduo. Uma porta com `key_id` não abre sem a chave correspondente. A fase deve conter uma entidade `key` com o mesmo identificador. Regras podem usar a condição `has_item` para abrir a porta quando a chave já estiver no inventário.

Exemplo de regra em uma porta:

```json
{
  "condition": {"type": "has_item", "item_id": "blue-key"},
  "actions": [{"type": "open_door", "door_entity_id": "door-blue"}],
  "once": true
}
```

## Pegar, carregar, soltar e empurrar

O elemento `crate` é um objeto físico móvel, com suporte a `auto_pickup` e `maximum_impulse`. `CarrySystem` oferece operações de pegar, soltar e empurrar, sempre com limite de proximidade. Objetos carregados acompanham o indivíduo com offset configurável pelo componente.

As regras de cenário expõem ações `pickup`, `drop_carried` e `push`. A ação `neutralize` desativa um inimigo/entidade e registra sua derrota. Um objetivo `transport` pode exigir que uma caixa seja levada até uma entidade de destino; ao completar, o objeto carregado é solto automaticamente.

Exemplo de regra em uma caixa:

```json
{
  "condition": {"type": "proximity", "target_entity_id": "$agent", "radius": 1.0},
  "actions": [{"type": "pickup"}],
  "once": true
}
```

Exemplo de empurrão:

```json
{
  "condition": {"type": "proximity", "target_entity_id": "$agent", "radius": 1.0},
  "actions": [{"type": "push", "target_entity_id": "crate-01", "impulse": 2.0}],
  "once": true
}
```

## Enigmas simples e compostos

Enigmas simples podem combinar coleta de chave, condição de inventário e abertura de porta. Enigmas compostos usam `ObjectiveGraph` com pré-requisitos, grupos `all/any`, condições e objetivos de coleta, ativação, sobrevivência, eliminação, evitar e transporte. Isso permite sequências como explorar uma sala, coletar uma chave, neutralizar um guarda, carregar uma caixa até um mecanismo e retornar à saída.

## Limites ainda abertos

- A interação neural ainda não possui uma saída dedicada para comandos manuais de pegar/soltar/empurrar. Nesta etapa, as ações são acionadas por regras de fase ou coleta automática configurada.
- A neutralização é uma ação de regra; não há sistema de combate com armas, munição ou animação.
- O transporte exige que a fase declare explicitamente o objetivo e as entidades envolvidas.
- A combinação de habilidades antigas em mapas compostos e a navegabilidade física permanecem pendentes de validação final.
- Não foram executados testes ou builds nesta etapa.


## Adendo de validação — 2026-12-03

A suíte Python passou no CI #270 (491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados). Isso não comprova que a combinação de habilidades antigas, a navegabilidade física de todos os mapas compostos ou a resolução autônoma dos desafios tenha sido demonstrada em experimentos. Essas métricas permanecem pendentes.
