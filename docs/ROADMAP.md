# NeuralLinkGame: roadmap

Este roadmap organiza o desenvolvimento em etapas verificáveis. Fases documentais não significam que funcionalidades já estejam implementadas.

## Fase 0: concepção e especificação

- [x] Registrar a visão e o objetivo do projeto.
- [x] Registrar agente individual, evolução populacional e memória coletiva.
- [x] Registrar o primeiro experimento da bola e da linha de chegada.
- [x] Registrar a progressão inicial de desafios.
- [x] Registrar a pontuação proposta.
- [x] Registrar a diretriz de implementação autoral.
- [x] Definir o princípio de indivíduo modular, com corpo, colisor, sensores, ações e cérebro independentes.
- [x] Definir o círculo como primeiro corpo e a origem local (0, 0), com colisor circular ao redor.
- [x] Definir o editor visual de fases como parte central do projeto.
- [ ] Definir formalmente uma descoberta válida.
- [ ] Definir o ciclo de vida de uma experiência e de uma descoberta.
- [ ] Definir como e quando o conhecimento coletivo será compartilhado.
- [ ] Aprovar a arquitetura neural inicial.
- [ ] Aprovar o método inicial de aprendizado e evolução.
- [ ] Especificar o formato dos arquivos de fase e os componentes configuráveis.
- [ ] Especificar o modelo de objetivos, condições e eventos das entidades.

**Saída:** especificação técnica suficientemente clara para iniciar o primeiro protótipo.

## Fase 1: ambiente de jogo mínimo e base do editor

- [ ] Criar estrutura inicial do projeto Python.
- [ ] Implementar mundo bidimensional e sistema de coordenadas.
- [ ] Implementar composição de entidades por componentes.
- [ ] Implementar Transform com origem local e posição no mundo.
- [ ] Implementar o círculo como primeiro corpo.
- [ ] Implementar colisor circular separado da representação visual.
- [ ] Implementar percurso e linha de chegada.
- [ ] Implementar colisões e condições de término.
- [ ] Implementar observações do ambiente e ações disponíveis.
- [ ] Implementar execução determinística com semente configurável.
- [ ] Criar visualização simples.
- [ ] Registrar eventos de cada episódio.
- [ ] Criar a base visual do editor em grade.
- [ ] Permitir posicionar, selecionar, mover e girar elementos do cenário.
- [ ] Permitir configurar propriedades básicas dos elementos.
- [ ] Salvar e carregar fases em formato próprio documentado.

**Saída:** ambiente mínimo executável e primeira versão funcional do fluxo de criação e edição de fases.

## Fase 2: cérebro neural autoral

- [ ] Definir representação de entradas e saídas.
- [ ] Implementar neurônios e funções de ativação.
- [ ] Implementar conexões e pesos.
- [ ] Implementar propagação de sinais.
- [ ] Definir e implementar o mecanismo de ajuste/aprendizado escolhido.
- [ ] Criar serialização e restauração do estado neural.
- [ ] Criar experimentos para verificar o funcionamento matemático.

**Saída:** um agente neural recebe observações e produz ações.

## Fase 3: agente e aprendizado individual

- [ ] Conectar o agente ao ambiente por interfaces de observação e ação.
- [ ] Implementar ciclo observar, decidir, agir e receber consequência.
- [ ] Registrar experiências.
- [ ] Implementar a pontuação inicial.
- [ ] Distinguir descoberta nova, conhecimento reutilizado, erro e morte.
- [ ] Medir conclusão, tempo e quantidade de ações.
- [ ] Executar episódios repetidos e comparar resultados.

**Saída:** um indivíduo pode aprender e seu progresso pode ser medido.

## Fase 4: população e gerações

- [ ] Implementar população configurável, começando com 10 indivíduos.
- [ ] Executar indivíduos no mesmo desafio sob condições comparáveis.
- [ ] Implementar avaliação de desempenho.
- [ ] Definir e implementar seleção.
- [ ] Implementar reprodução e mutação.
- [ ] Avaliar se e quando haverá cruzamento de parâmetros.
- [ ] Preservar diversidade populacional.
- [ ] Registrar linhagem, geração e métricas.
- [ ] Comparar gerações para medir evolução.

**Saída:** uma população evolui de geração em geração sem depender de um único agente.

## Fase 5: memória coletiva persistente

- [ ] Definir estrutura de uma descoberta: contexto, observação, ação, consequência e validade.
- [ ] Implementar identificação de duplicatas.
- [ ] Implementar validação e confiança de descobertas.
- [ ] Armazenar descobertas independentemente da pontuação e da vida do autor.
- [ ] Permitir consulta por outros agentes conforme política definida.
- [ ] Registrar origem e histórico de validação.
- [ ] Preservar descobertas úteis mesmo após eliminação do indivíduo.
- [ ] Implementar persistência em banco local.

**Saída:** conhecimento coletivo sobrevive a gerações e pode ser reutilizado.

## Fase 6: editor de fases e entidades configuráveis

- [ ] Expandir a paleta de elementos: caminhos, paredes, obstáculos e armadilhas.
- [ ] Implementar portas, chaves, teletransportadores e pontos de início/chegada.
- [ ] Implementar entidades com propriedades e objetivos próprios.
- [ ] Permitir configurar comportamentos simples de inimigos.
- [ ] Implementar condições de abertura, ativação e conclusão.
- [ ] Permitir combinar condições em objetivos compostos.
- [ ] Validar referências e dependências entre elementos da fase.
- [ ] Criar pré-visualização e teste de fase diretamente no editor.

**Saída:** o usuário consegue construir desafios variados sem modificar o código do motor ou do cérebro.

## Fase 7: variação de mapas e generalização

- [ ] Variar a posição da chegada.
- [ ] Gerar percursos diferentes com regras conhecidas.
- [ ] Avaliar mapas inéditos.
- [ ] Medir generalização, não apenas memorização.
- [ ] Reintroduzir desafios anteriores para detectar esquecimento.
- [ ] Ajustar dificuldade gradualmente.

**Saída:** agentes demonstram habilidades que não dependem de uma única configuração.

## Fase 8: obstáculos e perigos

- [ ] Introduzir armadilhas.
- [ ] Introduzir obstáculos estáticos e móveis.
- [ ] Introduzir caminhos que retornam ao início.
- [ ] Introduzir teletransportes com destinos variados.
- [ ] Registrar descobertas positivas e negativas.
- [ ] Considerar o contexto ao reutilizar conhecimento.

**Saída:** agentes navegam em ambientes com riscos e rotas alternativas.

## Fase 9: entidades e interação com o mundo

- [ ] Introduzir inimigos e comportamento observável.
- [ ] Implementar ações de combate adequadas ao ambiente.
- [ ] Introduzir objetos manipuláveis.
- [ ] Implementar pegar, soltar e arrastar.
- [ ] Criar tarefas que dependam de transportar objetos.
- [ ] Criar tarefas com múltiplas condições de conclusão.

**Saída:** agentes interagem com entidades e objetos, não apenas navegam.

## Fase 10: enigmas e planejamento de longo prazo

- [ ] Introduzir enigmas simples.
- [ ] Introduzir combinações de pistas e mecanismos.
- [ ] Criar objetivos com dependências entre etapas.
- [ ] Introduzir objetos necessários em locais distantes.
- [ ] Avaliar exploração, memória e planejamento.
- [ ] Criar tarefas que combinem navegação, combate e manipulação.

**Saída:** agentes resolvem tarefas compostas que exigem planejamento e memória.

## Fase 11: laboratório e observabilidade avançada

- [ ] Criar painel de população e gerações.
- [ ] Visualizar trajetórias e decisões.
- [ ] Exibir métricas históricas.
- [ ] Inspecionar descobertas e seus contextos.
- [ ] Comparar experimentos e parâmetros.
- [ ] Permitir reproduzir episódios por semente.
- [ ] Criar exportação de relatórios.

**Saída:** experimentos podem ser acompanhados, comparados e reproduzidos.

## Fase 12: expansão

- [ ] Avaliar novos formatos de corpo e conjuntos de capacidades.
- [ ] Avaliar novas famílias de ambientes.
- [ ] Avaliar evolução de topologia neural.
- [ ] Avaliar cooperação entre agentes.
- [ ] Avaliar tarefas com observações parciais.
- [ ] Avaliar aprendizado contínuo e transferência entre famílias de jogos.
- [ ] Documentar resultados e limites observados.

**Saída:** expansão guiada por evidências, sem comprometer a autoria do núcleo.

---

## Regras de execução

- Não marcar uma tarefa como concluída sem implementação e evidência verificável.
- Não tratar propostas como decisões aprovadas.
- Registrar mudanças de arquitetura e seus motivos em DESIGN_NOTES.md.
- Priorizar uma fase de cada vez.
- Não copiar código de outros projetos.
- Não introduzir uma biblioteca que substitua o cérebro ou o mecanismo de evolução que o projeto pretende desenvolver.
- Experimentos devem validar comportamento real, não apenas a existência dos arquivos.
