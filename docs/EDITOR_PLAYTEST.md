# Playtest manual de fases dentro do editor

O botão **Testar fase** abre uma sessão temporária baseada no rascunho atual, sem exigir salvar a fase e sem alterar o arquivo do projeto.

## Controles

- **Executar/Pausar:** avança a simulação em ticks; pausar interrompe novos passos.
- **+ 1 tick:** avança exatamente um tick manual.
- **Reiniciar:** restaura o snapshot inicial da sessão e zera o tick.
- **Controle manual:** move o agente em incrementos de 0,25 unidade; cada movimento executa a atualização de física, cenário e objetivos.
- **Inspecionar entidades:** seleciona uma entidade e mostra ID, tipo, posição, estado de cenário e componentes.
- **Objetivos:** exibe o estado atual de cada objetivo.
- **Editor:** encerra a sessão temporária e retorna ao mesmo rascunho.

## Serviço

A API interna expõe:

- `phases.test.start`: cria sessão a partir do documento `draft` ou de uma fase salva.
- `phases.test.move`: deslocamento manual do agente, com limites do mundo.
- `phases.test.step`: avanço de 1 a 500 ticks.
- `phases.test.restart`: restaura a sessão.
- `phases.test.inspect`: retorna snapshot e entidade selecionada.
- `phases.test.stop`: encerra e remove a sessão.

As sessões vivem apenas na instância do serviço; não são persistidas. O teste usa o mundo, física, sistema de cenário e objetivos do núcleo. Não é um modo de jogo final nem substitui validação automatizada.

## Limites

- O controle manual aplica deslocamento por passo; não há animação contínua de joystick.
- O modo Executar avança sistemas e eventos, mas não injeta movimento autônomo no agente.
- O inspetor expõe geometria de colisores e componentes, mas não oferece edição de componentes durante a execução.
- A sessão temporária não grava alterações de volta no rascunho.
