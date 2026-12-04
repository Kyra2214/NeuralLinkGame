# CP-112: edição visual de rotas de patrulha

**Data:** 2026-12-04  
**Branch:** `main`  
**Base:** CP-111

## Implementação

- Adicionado modo de edição visual de rota para obstáculos móveis e inimigos.
- O editor inicia a edição a partir do bloco selecionado e carrega os pontos existentes.
- Toques na grade acrescentam pontos em ordem; o canvas desenha a prévia em tempo real, com linhas e marcadores.
- Controles permitem desfazer o último ponto, limpar a lista, cancelar ou aplicar.
- A aplicação usa `EditorDraft.updateBlock()`, preservando o contrato de no mínimo dois pontos distintos para obstáculos móveis e inimigos em patrulha.
- A ferramenta de rota é contextual e não aparece como ferramenta autônoma na paleta; ela é iniciada no inspetor do bloco.

## Cobertura adicionada

- Testes JUnit para rota de obstáculo móvel, rota de patrulha com pontos distintos e recusa de pontos fora da grade.
- Contrato Python para modo, prévia e aplicação no canvas.
- Nenhum teste/build executado.

## Limites

- A edição é por sequência de toques; ainda não é possível arrastar/reordenar marcadores existentes diretamente.
- A rota é validada por limites e regras do bloco, mas não faz roteamento automático ao redor de paredes/obstáculos.
- O comportamento físico da patrulha ainda precisa ser validado em execução.

**Próximo submódulo:** edição visual de sensores e áreas de percepção.
