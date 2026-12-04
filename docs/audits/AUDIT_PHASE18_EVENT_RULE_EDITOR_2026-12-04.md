# CP-114: editor visual de gatilhos e conexões entre eventos

**Data:** 2026-12-04  
**Branch:** `main`  
**Base:** CP-113

## Implementação

- Adicionados modelos Kotlin para condições, ações e regras de cenário, com serialização/deserialização no rascunho do editor.
- O inspetor oferece **Gatilhos e conexões** para cada entidade.
- O construtor visual cria/edita/remove regras com condições de proximidade, posse de item e recebimento de evento.
- Ações disponíveis: mudar estado, emitir evento, abrir/fechar porta, ativar/desativar entidade, coletar, soltar, empurrar e neutralizar.
- Regras preservam ações adicionais e payload JSON existentes ao editar a primeira ação.
- `grid_phase.py` agora propaga `properties.rules` para todos os tipos de entidade, inclusive parede/obstáculo/plataforma.
- O canvas desenha conexões tracejadas quando o nome de evento emitido por uma entidade corresponde a uma condição de evento de outra entidade; origem explícita é respeitada.
- A validação final continua usando `PhaseValidator`, que verifica condições, ações e referências de entidade.

## Cobertura adicionada

- Teste JUnit para round-trip de regras, múltiplas ações e payload JSON.
- Teste Python para preservação de regras em entidade genérica de grade.
- Contrato Python para construtor visual e conexões no canvas.
- Nenhum teste/build executado.

## Limites

- O construtor edita uma ação principal por vez; ações adicionais existentes são preservadas, mas não editadas individualmente.
- O grafo de eventos é representado por conexões tracejadas no canvas, sem layout automático, nós arrastáveis ou análise de ciclos.
- Referências inválidas são reportadas pela validação da fase ao salvar; não há resolução automática de IDs após exclusão/reordenação de entidades.

**Próximo submódulo:** ferramenta de teste da fase dentro do editor, com pausa, reinício e inspeção.
