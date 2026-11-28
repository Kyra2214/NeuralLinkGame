# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** `main`  
**Último checkpoint publicado:** `8f61f3679916973604c1a386b875f613989ed34f`

## Estado real

- Repositório: `Kyra2214/NeuralLinkGame`; roadmap oficial: `docs/ROADMAP.md`, fases 0 a 23.
- Fases 0 a 15: implementação-base escrita em diferentes graus; integração e validação final permanecem pendentes conforme o roadmap.
- Fase 16: curriculum com variações, rotas alternativas, mapas inéditos, divisão de conjuntos, scheduler integrado, preservação dos cérebros entre fases, registro explícito de habilidades, reintrodução programada, retenção, transferência e detector de dependência de mapas memorizados implementados em código. A curadoria dos metadados e a validação empírica ainda faltam.
- Fase 17: implementados saúde/inventário, armadilhas contact/proximity/timed, teletransportadores perigosos com cooldown/rearmamento, rotas cíclicas, caixas carregáveis/empurráveis, ações de regra pickup/drop/push/neutralize, portas condicionais por chave e transporte com soltura automática.
- Fase 17: adicionados `create_exploration_return_phase()` e `create_compound_interaction_phase()` em `examples/reference_maps.py`. O segundo combina chave/porta, neutralização, transporte e chegada. Esses cenários ainda não foram executados. Pendente validação combinada das habilidades antigas em fases compostas.
- Fase 18: editor ampliado com hierarquia, alinhamento/distribuição, desenho de caminhos/parede, rotas de patrulha visuais, edição e preview de sensores/regras, playtest em janela filha com pause/reset/step/inspeção, biblioteca de miniaturas/metadata, organização, import/export, prefabs e templates. A compatibilidade de schemas está preparada por registry, sem migrações concretas para versões ainda inexistentes. Nenhuma UI foi executada.
- Fase 19: laboratório conectado ao EvolutionCoordinator; registra metadata/configuração, parâmetros, código/conhecimento, métricas individuais, trajetórias, eventos de descoberta, observações, ativações neurais, snapshots de pesos, deltas entre gerações e snapshots de memória coletiva. Criados painel Tk, séries históricas, comparação, export JSON/CSV e replay por seed/revisão/fingerprint da fase. Ainda sem execução.
- Fases 20 a 23 ainda não iniciadas.
- Nenhum teste, build ou validação foi executado durante a implementação. Todos permanecem reservados para a etapa final.
- Percentual global não calculado.

## Último submódulo publicado

Documentação nova/atualizada: `docs/ADVANCED_CHALLENGES.md`, `docs/EDITOR.md`, `docs/OBSERVABILITY.md`.

Arquivos principais alterados na Fase 17:
- `domain/interactions.py`: saúde, inventário, CarrySlot/Carryable/Pushable, armadilhas e teletransportadores.
- `domain/individual.py` e `domain/individual_snapshot.py`: componentes de saúde/inventário e persistência compatível.
- `engine/carry.py`: pegar, carregar, soltar e empurrar com limites de proximidade/impulso.
- `engine/scenario.py`: teletransporte, dano de armadilhas, regras de neutralização e ações de interação.
- `engine/phase_loader.py`, `engine/scenario_rules.py`, `engine/objectives.py`: criação e integração dos novos elementos/regras/objetivos.
- `domain/elements.py` e `domain/phase_validation.py`: catálogo e validação das novas propriedades/ações.
- `editor/model.py`, `editor/tk_editor.py`, `editor/library.py`, `editor/library_ui.py`, `rendering/window.py`, `engine/application.py`, `domain/sensors.py`, `engine/phase_loader.py`.
- `lab/repository.py`, `lab/replay.py`, `lab/dashboard.py`, `lab/metadata.py`, `lab/tk_dashboard.py`, `lab/__main__.py`.
- `engine/recording.py`, `engine/episode.py`, `evolution/coordinator.py`, `memory/collective_memory.py`, `domain/brain.py`.
- `docs/ADVANCED_CHALLENGES.md`, `docs/EDITOR.md`, `docs/OBSERVABILITY.md`, `docs/ROADMAP.md`, `CHANGELOG.md`, `README.md`.

## Próxima ação

Fases 17 e 18 possuem implementação-base escrita, com itens de integração/validação ainda parciais. Continuar pela Fase 20 (novos corpos e sensores), sem executar testes/builds/validações antes de implementar 100% do roadmap.

## Regras permanentes

- Trabalhar somente na branch `main`; não fazer force push nem sobrescrever trabalho.
- Atualizar roadmap, changelog e retomada a cada submódulo.
- Criar commits separados por submódulo e continuar imediatamente.
- Não gerar ZIP.
- Não declarar funcionamento validado sem execução comprovada.
