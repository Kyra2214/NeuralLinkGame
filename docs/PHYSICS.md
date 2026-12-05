# Física 2D: modelo inicial

## Modelo implementado

- Integração semi-implícita: velocidade recebe aceleração e a posição recebe a velocidade atualizada.
- `PhysicsBody` mantém massa, velocidade, aceleração, restituição, atrito e estado estático.
- Contatos simultâneos com duas ou mais faces dos limites do mundo são resolvidos no mesmo subpasso, evitando que corpos permaneçam parcialmente fora ao atingir um canto.
- `CircleCollider` é independente do visual e acompanha o Transform.
- `RectangleCollider` usa coordenadas locais e suporta rotação do Transform para testes círculo-retângulo.
- Colisões implementadas: círculo-círculo, círculo-retângulo, retângulo-retângulo e limites do mundo para ambos os corpos. O contato círculo-retângulo calcula a menor distância nos segmentos das arestas em coordenadas do mundo, preservando a penetração com rotação e escala não uniforme.
- Resolução por correção posicional e impulso normal; colisão círculo-círculo também aplica impulso tangencial de atrito.
- Broad phase sweep-and-prune por AABB reduz os pares candidatos antes da narrow phase; `last_candidate_pairs` e `last_possible_pairs` expõem a redução para diagnóstico.
- Zonas circulares emitem `zone.enter`, `entity.died` (perigo) e `goal.reached` (objetivo).
- `PhysicsSystem.reset_entity` restaura Transform, velocidade, aceleração, direção e contatos de zona do indivíduo.

## Limites conhecidos

- A detecção é discreta com subpassos limitados a 0,2 unidade de deslocamento estimado; isso reduz tunneling, mas não equivale a CCD analítica e ainda requer validação em velocidades extremas.
- Não há malha poligonal arbitrária nem solver de empilhamento complexo.
- O solver faz uma passagem por pares por passo; empilhamentos complexos ainda não são objetivo desta versão.
- As zonas são circulares. Zonas retangulares e objetivos compostos pertencem às fases de entidades/objetivos.
- O estado de morte é comunicado por evento; o sistema de objetivos será responsável por definir o ciclo de vida completo da tentativa.

## Cenários reservados para validação final

As fábricas em `engine/physics_scenarios.py` preparam cenários de círculo-círculo, círculo-parede, limites do mundo e zona de perigo. Não foram executadas nesta etapa porque a instrução do projeto reserva testes e validações para o final do roadmap.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.
