# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** `main`  
**Último checkpoint publicado:** `9ffc461f5a796fc0ffbec793ac1938e9f87b035a`

## Estado real

- Repositório: `Kyra2214/NeuralLinkGame`; roadmap oficial: `docs/ROADMAP.md`, fases 0 a 23.
- Fases 0 a 15: implementação-base escrita em diferentes graus; integração e validação final permanecem pendentes conforme o roadmap.
- Fase 16: curriculum com variações, rotas alternativas, mapas inéditos, divisão de conjuntos, scheduler integrado, preservação dos cérebros entre fases, registro explícito de habilidades, reintrodução programada, retenção, transferência e detector de dependência de mapas memorizados implementados em código. A curadoria dos metadados e a validação empírica ainda faltam.
- Fase 17: implementados saúde/inventário, armadilhas contact/proximity/timed, teletransportadores perigosos com cooldown/rearmamento, rotas cíclicas, caixas carregáveis/empurráveis, ações de regra pickup/drop/push/neutralize, portas condicionais por chave e transporte com soltura automática.
- Fase 17 pendente: cenários de referência de exploração e retorno, além da validação combinada das habilidades antigas em fases compostas.
- Fases 18 a 23 ainda não iniciadas.
- Nenhum teste, build ou validação foi executado durante a implementação. Todos permanecem reservados para a etapa final.
- Percentual global não calculado.

## Último submódulo publicado

Documentação nova: `docs/ADVANCED_CHALLENGES.md`.

Arquivos principais alterados na Fase 17:
- `domain/interactions.py`: saúde, inventário, CarrySlot/Carryable/Pushable, armadilhas e teletransportadores.
- `domain/individual.py` e `domain/individual_snapshot.py`: componentes de saúde/inventário e persistência compatível.
- `engine/carry.py`: pegar, carregar, soltar e empurrar com limites de proximidade/impulso.
- `engine/scenario.py`: teletransporte, dano de armadilhas, regras de neutralização e ações de interação.
- `engine/phase_loader.py`, `engine/scenario_rules.py`, `engine/objectives.py`: criação e integração dos novos elementos/regras/objetivos.
- `domain/elements.py` e `domain/phase_validation.py`: catálogo e validação das novas propriedades/ações.
- `docs/ADVANCED_CHALLENGES.md`, `docs/ROADMAP.md`, `CHANGELOG.md`, `README.md`.

## Próxima ação

Continuar a Fase 17 criando cenários de referência que exijam exploração, retorno ao início e combinação de habilidades antigas; depois avançar para a Fase 18. Não executar testes/builds/validações antes de implementar 100% do roadmap.

## Regras permanentes

- Trabalhar somente na branch `main`; não fazer force push nem sobrescrever trabalho.
- Atualizar roadmap, changelog e retomada a cada submódulo.
- Criar commits separados por submódulo e continuar imediatamente.
- Não gerar ZIP.
- Não declarar funcionamento validado sem execução comprovada.
