# CP-115: playtest manual dentro do editor

**Data:** 2026-12-04  
**Branch:** `main`  
**Base:** CP-114

## Implementação

- O botão **Testar fase** inicia uma sessão temporária a partir do rascunho atual, sem salvar nem alterar o documento do projeto.
- O núcleo usa `PhaseLoader`, `ManualPhaseSession`, `PhysicsSystem`, `ScenarioSystem` e `ObjectiveSystem`.
- API: `phases.test.start/move/step/restart/inspect/stop`.
- A tela Android mostra grade e entidades com geometria de colisores, tick, estado da fase e objetivos.
- Controles: executar/pausar, um tick, reiniciar, deslocamento manual em passos de 0,25 unidade, inspeção de entidades e retorno ao editor.
- A inspeção inclui ID/tipo, posição, rotação, estado de cenário, componentes e dimensões/radius do colisor.

## Cobertura adicionada

- Testes Python para ciclo completo da sessão, movimento, step, inspeção, restart, stop e limites.
- Contrato Android para entrada, pausa, reinício e inspeção.
- Nenhum teste/build executado.

## Limites

- O modo Executar avança física/cenário/objetivos, mas não injeta movimento autônomo no agente.
- Controle manual é por deslocamento discreto, não joystick contínuo.
- A sessão é volátil e não persiste; alterações de teste não retornam ao rascunho.
- Inspeção é somente leitura; não há edição de componentes em runtime.

**Próximo submódulo:** hierarquia em árvore, reorganização de camadas e referências após exclusão.
