# Fases demonstrativas

O conjunto inicial é instalado por `neural-link-game init --examples` ou `neural-link-game examples`. A instalação é idempotente: fases com os mesmos IDs não são sobrescritas.

| Fase | Elementos e componentes demonstrados | Objetivo didático |
|---|---|---|
| `reference-simple-route` | Início, chegada, paredes e obstáculos retangulares | Navegação básica com obstáculos e objetivo de alcançar a saída |
| `reference-alternative-route` | Parede rotacionada, zona de dano e objetivo de chegada | Escolha de rota alternativa e percepção de perigo |
| `reference-exploration-return` | Chave/coletável, paredes, obstáculo e grafo com pré-requisito | Explorar área distante, coletar item e retornar |
| `reference-compound-interaction` | Chave, porta condicional, regra de inventário, inimigo patrulheiro, caixa transportável e saída | Resolver objetivos dependentes, neutralizar ameaça e transportar objeto |

## Instalação

```bash
neural-link-game init --project-dir ./meu-projeto --examples
```

## Inspeção

Liste as fases encontradas:

```bash
neural-link-game gallery --project-dir ./meu-projeto
```

Valide uma fase específica:

```bash
neural-link-game validate-phase ./meu-projeto/phases/reference-compound-interaction.json
```

A presença de um exemplo demonstra a estrutura de autoria e os contratos de dados. Ela não comprova que um agente neural já aprendeu a resolver o desafio. Execução, treinamento e avaliação empírica pertencem à validação final e aos protocolos de pesquisa.


## Adendo de validação — 2026-12-03

A suíte Python passou no CI #270 (491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados). A ressalva principal deste documento continua válida: a existência e validação estrutural de uma fase não demonstram que um agente neural aprendeu a resolvê-la.
