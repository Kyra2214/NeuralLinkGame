# CP-110: biblioteca de prefabs reutilizáveis

**Data:** 2026-12-04  
**Branch:** `main`  
**Base:** CP-108/109

## Implementação

- Criado `FilePrefabRepository`, persistindo modelos versionados em `<project_root>/prefabs/<slug>.json`.
- Adicionadas operações de núcleo `prefabs.list/get/save/delete`, incluídas automaticamente em `api.info`.
- A validação geométrica acontece na camada de serviço com os validadores de bloco/colisão do editor; a persistência não depende do módulo de serviço.
- O Android oferece salvar seleção como modelo, abrir a biblioteca, inserir por toque na âncora da grade e excluir com confirmação.
- A inserção usa a camada ativa do destino, preserva propriedades/rotação/offsets, remapeia IDs de grupos e pares de teletransportadores e aplica validação de colisões/limites/A-B.
- Ao salvar, vínculos diretos de teletransportadores são convertidos em `pair_id`; o par precisa estar completo na seleção. Referências externas são recusadas.
- `prefabs/` já é incluída no backup e no NLGBundle.

## Cobertura adicionada

- Testes Python para ciclo de vida do repositório, duplicatas, IDs inseguros, sobreposição, pares de teletransportadores e preservação de grupos.
- Testes JUnit para inserção por âncora, IDs de grupo/par independentes e rejeição de par incompleto.
- Contrato Python para os controles e fluxo de inserção Android.
- Nenhum teste, build ou execução em aparelho foi realizada nesta etapa.

## Limites

- Prefabs preservam dimensões e offsets originais; não há escala automática ao inserir.
- Inserção é feita na camada ativa do destino; não recria a estrutura de camadas da origem.
- Referências externas e vínculos de teletransporte fora da seleção não são aceitos.
- O formato do prefab está na versão 1; migração de schema será adicionada quando houver alteração incompatível.

**Próximo submódulo:** desenho dedicado de caminhos/paredes e edição visual de sensores/áreas de percepção.
