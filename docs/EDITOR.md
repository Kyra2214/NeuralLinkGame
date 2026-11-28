# Editor visual de fases

## Inicialização

A interface usa Tkinter, importado somente ao iniciar o editor. Em ambientes Python sem suporte Tcl/Tk, a interface não estará disponível até que o suporte do sistema seja instalado.

A partir da raiz do repositório, após instalar o pacote em modo de desenvolvimento:

```bash
python -m pip install -e .
python -m neural_link_game.editor --project-dir .
```

As fases são armazenadas em `<project-dir>/phases/<phase_id>.json`.

## Ferramentas implementadas

- Grade 2D com seleção de célula.
- Zoom com roda do mouse e pan com botão do meio.
- Modo de seleção e modo de posicionamento.
- Paleta inicial de tipos: círculo, parede, obstáculo, chegada, perigo, chave, porta, teletransportador e caminho.
- Seleção múltipla com Shift.
- Arrastar para mover, rotação de 90 graus com R.
- Encaixe na grade configurável; desligar o encaixe permite posicionamento livre.
- Duplicar (Ctrl+D), copiar (Ctrl+C), colar (Ctrl+V), excluir (Delete), desfazer (Ctrl+Z) e refazer (Ctrl+Y).
- Painel de propriedades com posição, rotação e propriedades JSON.
- Camadas com seleção, visibilidade e bloqueio.
- Criar fase, abrir por ID e salvar no repositório do projeto.

## Modelo de dados

O editor manipula `PhaseDocument` por meio de `PhaseEditorModel`. A interface gráfica não escreve JSON diretamente. O modelo valida IDs, camadas, transformações e propriedades; o codec e o repositório fazem a serialização versionada.

## Limites atuais

- A paleta cria tipos de entidade e propriedades iniciais; a biblioteca completa de elementos será construída na Fase 6.
- Ainda não há painel de objetivos, regras configuráveis, prefabs ou validação de referências entre entidades.
- O editor ainda não executa uma fase dentro do viewport; a integração de teste de fase virá depois do motor e dos objetivos.
- O comando de abrir solicita o ID da fase armazenada no projeto, não um caminho arbitrário.
- A interface não foi executada nem validada nesta etapa; os testes e a validação visual estão reservados para a fase final.
