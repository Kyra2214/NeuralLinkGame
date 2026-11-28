# Formato de fase (schema 1)

O arquivo de fase é JSON UTF-8 e usa o envelope versionado comum do projeto.

## Envelope

```json
{
  "kind": "phase",
  "schema_version": 1,
  "payload": {}
}
```

## Payload

- `phase_id`: identificador estável, adequado para nome de arquivo.
- `name`: nome apresentado no editor.
- `revision`: revisão editável da fase.
- `schema_version`: versão do modelo de fase, que deve corresponder ao envelope.
- `size`: largura/altura em células e dimensões de cada célula em unidades do mundo.
- `layers`: camadas ordenadas com ID, nome, visibilidade e bloqueio.
- `entities`: entidades com ID, tipo, camada, Transform e propriedades específicas.
- `metadata`: metadados livres serializáveis em JSON.

## Transform

A posição representa a origem local (0, 0) da entidade no mundo. A rotação é expressa em radianos. A escala é adimensional e não pode ser zero.

## Regras de integridade

- IDs de entidade e camada são únicos dentro da fase.
- Toda entidade referencia uma camada existente.
- A fase precisa ter ao menos uma camada.
- Dimensões e células precisam ser positivas e finitas.
- Versões desconhecidas são rejeitadas; não há interpretação silenciosa.
- A gravação local usa arquivo temporário e substituição atômica.
- Arquivos são salvos em `<project_root>/phases/<phase_id>.json`.

## Compatibilidade

Mudanças incompatíveis exigirão nova versão de schema e migração explícita. O primeiro schema ainda não contém objetivos compostos, regras de entidades ou componentes avançados; esses campos serão acrescentados nas fases próprias com migração documentada.


`group_id` é opcional e permite agrupar entidades para seleção, duplicação e organização no editor. Arquivos anteriores sem esse campo continuam válidos.


O campo opcional `objectives` contém o grafo de objetivos. Arquivos anteriores sem esse campo são carregados com grafo vazio.
