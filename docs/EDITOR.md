# Editor visual de fases

## Inicialização

A interface usa Tkinter, importado somente ao iniciar o editor. Em ambientes Python sem suporte Tcl/Tk, a interface não estará disponível até que o suporte do sistema seja instalado.

A partir da raiz do repositório, após instalar o pacote em modo de desenvolvimento:

```bash
python -m pip install -e .
python -m neural_link_game.editor --project-dir .
```

As fases são armazenadas em `<project-dir>/phases/<phase_id>.json`. Prefabs e templates ficam em `prefabs/` e `templates/`; a organização por pasta/categoria/tags fica em `.neural_link_game/phase_index.json`.

## Ferramentas de composição

- Grade 2D com zoom, pan, seleção de célula, seleção múltipla e arrastar.
- Paleta completa do catálogo de elementos e posicionamento livre ou com encaixe na grade.
- Desenho de caminhos e paredes por dois pontos.
- Desenho visual de rotas de patrulha com múltiplos pontos e edição alternativa em JSON.
- Painel de hierarquia com camada, grupo, tipo e ID; seleção sincronizada com o viewport.
- Camadas com seleção, visibilidade e bloqueio.
- Painel de propriedades contextuais, incluindo transformações e propriedades JSON.
- Alinhamento de centros X/Y e distribuição X/Y para seleções.
- Agrupar/desagrupar, duplicar, copiar, colar, excluir, rotacionar, desfazer e refazer.
- Editor de objetivos e editor de regras/gatilhos em JSON, com conexões entre entidades desenhadas no viewport.
- Edição dos sensores do agente em metadata da fase; o viewport desenha os raios e áreas de percepção de inimigos selecionados.

## Biblioteca, prefabs e templates

A janela Biblioteca apresenta miniaturas simplificadas, dimensões, quantidade de entidades/objetivos, tipos de elementos e metadata. Permite abrir, importar e exportar fases. A organização do projeto aceita pastas relativas, categorias, tags e descrições.

`PrefabLibrary` salva grupos de entidades e instancia cópias com novos IDs, preservando referências internas entre entidades e remapeando IDs de grupo. `PhaseTemplateRepository` salva fases como templates para criar novas fases independentes.

`PhasePackageManager` exporta envelopes versionados e importa o schema atual ou payloads legados compatíveis. `PhaseMigrationRegistry` permite registrar migrações encadeadas quando um schema futuro for introduzido; não há migração automática inventada para versões antigas ainda não especificadas.

## Teste manual integrado

O botão **Testar fase** abre uma janela filha controlada por teclado, usando a cópia atual do documento, inclusive alterações ainda não salvas. Setas movem o agente; Espaço pausa/continua; R reinicia; ponto executa um passo único. O overlay exibe objetivos e um resumo das entidades. A janela compartilha o loop Tk principal do editor.

## Modelo de dados e validação

O editor manipula `PhaseDocument` por meio de `PhaseEditorModel`. A interface não escreve JSON diretamente. O modelo mantém undo/redo e valida as alterações estruturais; o validador de fase também verifica referências, objetivos, condições e ações antes de salvar ou iniciar o teste manual.

A configuração de sensores é armazenada em `phase.metadata["agent_sensors"]` e carregada por `PhaseLoader`. Tipos suportados: `self_state`, `rays`, `contact`, `goal_vector` e `proximity`.

## Limites ainda abertos

- A miniatura da biblioteca é uma prévia 2D simplificada, não uma captura renderizada em tempo real.
- O editor de objetivos e regras usa formulários/JSON; ainda não há grafo de nós com conexões editáveis por arrastar.
- A migração de schema está preparada como infraestrutura, mas depende de uma versão anterior real e de uma função de migração definida.
- O teste manual roda em janela filha, não no mesmo canvas de edição.
- A interface e os fluxos de importação/exportação ainda não foram executados; testes/builds/validação visual permanecem reservados para a etapa final.
