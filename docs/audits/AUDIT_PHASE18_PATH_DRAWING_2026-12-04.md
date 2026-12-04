# CP-111: desenho contínuo de caminhos

**Data:** 2026-12-04  
**Branch:** `main`  
**Base:** CP-110

## Implementação

- `EditorDraft.addPathSegment(from, to, thickness)` cria um segmento contínuo entre os centros de duas células.
- Comprimento, ângulo e offsets são calculados a partir dos pontos; o caminho pode ser horizontal, vertical ou diagonal.
- A operação valida espessura, limites físicos, A/B, colisões, camada ativa e limite de blocos.
- A ferramenta Caminho usa toque para criar um segmento curto e arraste para criar o segmento reto entre células.
- A espessura fica configurável antes do desenho. A ferramenta Parede já desenha retângulos por arraste.

## Cobertura adicionada

- Testes JUnit para segmentos horizontais, diagonais, limites e sobreposição.
- Contrato Python para ligação entre gesto de desenho e método do rascunho.
- Nenhum teste/build executado.

## Limites

- O desenho cria segmentos retos independentes; não há ferramenta de curva livre, polilinha contínua com múltiplos vértices em um único gesto ou união automática de segmentos.
- A edição visual de rotas de patrulha e sensores/áreas de percepção permanece pendente.

**Próximo submódulo:** edição visual de rotas de patrulha.
