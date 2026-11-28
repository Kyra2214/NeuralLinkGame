# Física 2D: modelo inicial

## Modelo implementado

- Integração semi-implícita: velocidade recebe aceleração e a posição recebe a velocidade atualizada.
- `PhysicsBody` mantém massa, velocidade, aceleração, restituição, atrito e estado estático.
- `CircleCollider` é independente do visual e acompanha o Transform.
- `RectangleCollider` usa coordenadas locais e suporta rotação do Transform para testes círculo-retângulo.
- Colisões iniciais: círculo-círculo, círculo-retângulo e círculo-limites do mundo.
- Resolução por correção posicional e impulso normal; colisão círculo-círculo também aplica impulso tangencial de atrito.
- Zonas circulares emitem `zone.enter`, `entity.died` (perigo) e `goal.reached` (objetivo).
- `PhysicsSystem.reset_entity` restaura Transform, velocidade, aceleração, direção e contatos de zona do indivíduo.

## Limites conhecidos

- Não há detecção contínua de colisão; velocidades muito altas podem atravessar objetos finos.
- Não há colisão retângulo-retângulo nem malha poligonal.
- O solver faz uma passagem por pares por passo; empilhamentos complexos ainda não são objetivo desta versão.
- As zonas são circulares. Zonas retangulares e objetivos compostos pertencem às fases de entidades/objetivos.
- O estado de morte é comunicado por evento; o sistema de objetivos será responsável por definir o ciclo de vida completo da tentativa.

## Cenários reservados para validação final

As fábricas em `engine/physics_scenarios.py` preparam cenários de círculo-círculo, círculo-parede, limites do mundo e zona de perigo. Não foram executadas nesta etapa porque a instrução do projeto reserva testes e validações para o final do roadmap.
