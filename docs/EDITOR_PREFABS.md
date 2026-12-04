# Biblioteca de prefabs do editor

A biblioteca de prefabs permite salvar uma seleção de blocos como modelo reutilizável entre fases do mesmo projeto.

## Uso no Android

1. Defina e selecione um ou mais blocos no editor.
2. Use **Salvar como modelo** e informe um nome.
3. Abra **Modelos** para listar a biblioteca.
4. Toque em **Inserir** e depois toque na grade para escolher a âncora de inserção.
5. O modelo é colocado na camada ativa. A geometria, as propriedades e a composição interna são preservadas; colisões, limites da grade e A/B continuam sendo validados.
6. A exclusão de um modelo pede confirmação e não altera fases que já o utilizaram.

## Persistência e contrato

- Arquivos: `<project_root>/prefabs/<prefab_id>.json`.
- Schema independente: `schema_version = 1`.
- Identificador: slug seguro derivado do nome, limitado a 64 caracteres.
- O documento preserva dimensões-base, camadas e blocos, incluindo rotação, offsets, propriedades e `group_id`.
- Grupos internos recebem IDs novos ao inserir; IDs de pares de teletransportadores também são remapeados para que duas inserções não se misturem.
- Vínculos diretos de teletransportadores são convertidos em `pair_id` ao salvar. O par completo precisa estar selecionado; referências externas são recusadas.
- Cada `pair_id` deve aparecer exatamente duas vezes. Blocos sobrepostos ou metadados inválidos são recusados.
- A inserção usa a camada ativa do documento de destino, não importa camadas de origem.

## API do núcleo

- `prefabs.list`: lista IDs, nomes, dimensões e contagem de blocos.
- `prefabs.get`: retorna o documento completo de um modelo.
- `prefabs.save`: valida e salva um modelo; duplicatas exigem `overwrite=true`.
- `prefabs.delete`: remove um modelo por ID validado.

A pasta `prefabs/` já faz parte do escopo de backup e de NLGBundle. Modelos removidos não são apagados de fases previamente criadas.
