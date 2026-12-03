# EXP-005: mapas comportamentais

Branch: `experiment/exp-005-five-scenarios`

## Geometria comum

- Cada fase mede 100 x 100 mini células.
- A interpretação visual é 10 x 10 quadrados grandes, cada um subdividido em 10 x 10 mini células.
- A começa em (3, 50) e B fica em (97, 50), em lados opostos.
- O objetivo ambiental é alcançar B. Nenhuma rota ou sequência de movimentos é fornecida.
- Os limites externos fecham o tabuleiro, sem bloquear o corredor interno.

## Cinco cenários oficiais

1. `open`: campo aberto, apenas A, B e limites externos.
2. `walls`: três barreiras internas alternadas, com desvios possíveis.
3. `door_switch`: barreira transversal, porta fechada e dispositivo de proximidade. Ao entrar na zona do dispositivo, a regra do cenário abre a porta.
4. `guard`: vigia com patrulha entre dois pontos.
5. `combined`: paredes, porta/dispositivo, vigia e perseguidor juntos.

O módulo também oferece `create_exp005_pursuer_map()` como mapa auxiliar isolado para depuração do perseguidor. Ele não é um sexto cenário oficial.

## Integração do perseguidor

O comportamento de perseguição aceita `target_entity_id="$agent"`, resolvido dinamicamente para o indivíduo ativo. Isso permite que o mesmo mapa seja reutilizado por vidas/indivíduos diferentes, em vez de perseguir um ID fixo da primeira vida.

## Limite desta entrega

Esta entrega cria e valida estruturalmente os mapas e a resolução do alvo dinâmico. Ela ainda não implementa o executor de cinco cenários, limite de gerações, 10.000 passos por vida, piso de -30 ou encerramento imediato ao encontrar B. Esses itens pertencem à etapa de execução EXP-005 e não devem ser considerados testados por esta entrega de mapas.
