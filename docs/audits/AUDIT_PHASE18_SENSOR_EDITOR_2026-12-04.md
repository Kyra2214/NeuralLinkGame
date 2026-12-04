# CP-113: edição visual de sensores e áreas de percepção

**Data:** 2026-12-04  
**Branch:** `main`  
**Base:** CP-112

## Implementação

- Inimigos selecionados oferecem **Editar sensor visualmente**.
- O canvas mostra raio de detecção e cone de campo de visão orientado pela rotação do inimigo.
- O modo **Raio** permite arrastar no mapa para ajustar a distância de detecção; **Campo de visão** ajusta o ângulo do cone.
- A prévia atualiza em tempo real. Aplicar persiste `detection_range` e `fov_degrees` via `EditorDraft.updateBlock()`; cancelar descarta os valores provisórios.
- A ferramenta Sensor é contextual e não aparece na paleta geral.

## Cobertura adicionada

- Testes JUnit para atualização e limites de raio/FOV.
- Contrato Python para controles, prévia de canvas e persistência.
- Nenhum teste/build executado.

## Limites

- Edição visual está implementada para sensores de inimigos; sensores de outros tipos de entidade e gatilhos de zona serão tratados no submódulo de eventos.
- O raio/FOV não faz teste de oclusão ou previsão de visibilidade através de paredes.
- A rotação do inimigo define a direção central do cone; o usuário ajusta o ângulo, não a orientação do corpo, neste modo.

**Próximo submódulo:** editor visual de gatilhos e conexões entre eventos.
