# Auditoria inicial da Fase 18: editor avançado e experiência de criação

**Data:** 2026-12-04  
**Branch:** `main`  
**Checkpoint:** CP-106  
**Base:** CP-105

## Escopo

Inspeção do editor Android `PhaseEditorScreen` e do modelo imutável `EditorDraft`, com foco no primeiro requisito da Fase 18: hierarquia/lista de entidades.

## Implementação CP-106

- Adicionada a faixa horizontal **Hierarquia de entidades**, com uma entrada para cada bloco da fase e índice/tipo visíveis.
- Selecionar uma entrada ativa a ferramenta Selecionar, destaca o bloco no canvas e carrega seus valores no inspetor de propriedades.
- Itens de camadas ocultas ou bloqueadas aparecem indisponíveis para seleção, respeitando as regras já existentes do rascunho.
- Adicionado contrato automatizado em `tests/test_android_ui_contract.py`; não executado nesta etapa.

## Capacidades existentes confirmadas

O editor já contém canvas com zoom/pan, seleção de blocos/células, movimentação, rotação, duplicação, clipboard, undo/redo, camadas com visibilidade/bloqueio, paleta sobre o canvas, catálogo declarativo e painel de propriedades para os elementos atualmente suportados.

## Lacunas da Fase 18

- Hierarquia ainda é uma lista plana de blocos; não há árvore de parentesco/grupos.
- Painel de camadas existe, mas ainda não é um painel de composição/reordenação avançada.
- Alinhamento/distribuição, grupos/prefabs e duplicação/rotação de grupos ainda não foram encontrados.
- Desenho dedicado de caminhos/paredes, edição visual de sensores/áreas de percepção e editor visual de gatilhos/conexões ainda não foram encontrados.
- Ferramenta de teste da fase dentro do editor, com pausa/reinício/inspeção de entidades, permanece pendente.
- Ajuda contextual e integração visual de algumas operações permanecem pendentes.

## Decisão

CP-106 entrega o primeiro incremento da Fase 18: lista de entidades selecionável e conectada ao inspetor. Não altera o formato persistido da fase nem o runtime. A Fase 18 permanece parcial (`[~]`) e continuará pelos requisitos seguintes, sem declarar concluído o editor.

**Próximo submódulo:** auditoria/implementação de alinhamento, distribuição e operações de grupo no editor.
