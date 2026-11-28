# NeuralLinkGame

**Um laboratório autoral de aprendizado neural e evolução artificial por meio de jogos.**

NeuralLinkGame é um projeto experimental em Python cujo objetivo é desenvolver, do zero, agentes capazes de aprender a resolver desafios progressivamente mais complexos em ambientes de jogo.

A proposta combina três ideias centrais:

- **Aprendizado individual:** cada agente aprende com suas próprias tentativas e experiências.
- **Evolução populacional:** indivíduos são avaliados, selecionados e dão origem a novas gerações.
- **Conhecimento coletivo persistente:** descobertas úteis são registradas em uma memória compartilhada e não desaparecem quando o indivíduo que as encontrou é eliminado.

O projeto começa com um ambiente mínimo: uma bola precisa encontrar a linha de chegada em um percurso desconhecido. Depois, os desafios evoluem para mapas variáveis, armadilhas, obstáculos, inimigos, teletransportes, enigmas, objetos manipuláveis e objetivos de longo prazo.

Um diferencial planejado é o **editor visual de fases**, no qual será possível montar cenários em uma grade, posicionar e girar elementos e configurar entidades, regras e objetivos sem alterar o código do cérebro neural.

## Princípios

1. **Implementação autoral:** o núcleo neural, o aprendizado, a evolução, a memória e a lógica dos experimentos serão desenvolvidos neste projeto.
2. **Sem copiar implementações:** projetos e artigos externos podem ser estudados como referências conceituais, mas não serão usados para copiar ou adaptar código.
3. **Bibliotecas auxiliares não são o cérebro:** ferramentas gerais podem apoiar matemática, renderização e visualização, mas não substituirão os mecanismos centrais que queremos construir.
4. **Conhecimento não morre com o indivíduo:** uma descoberta válida permanece registrada mesmo que seu autor tenha desempenho ruim ou seja eliminado.
5. **Progressão gradual:** cada etapa acrescenta capacidades e mantém verificações das habilidades anteriores.
6. **Experimentos reproduzíveis:** sementes aleatórias, parâmetros, gerações, resultados e versões de conhecimento deverão ser registrados.
7. **Decisões documentadas:** escolhas ainda não definidas serão marcadas como propostas, não como decisões finais.
8. **Indivíduo modular:** corpo, colisor, sensores, movimento e cérebro serão componentes independentes conectados por interfaces. O primeiro corpo será um círculo com origem local (0, 0) e colisor circular ao redor.
9. **Cenário separado do agente:** entidades do jogo terão propriedades, regras e objetivos próprios; a rede neural individual controla somente o indivíduo ao qual pertence.

## Estado atual

- [x] Conceito inicial definido.
- [x] Regras iniciais de pontuação registradas.
- [x] Memória coletiva independente dos indivíduos definida.
- [x] Diretriz de desenvolvimento autoral estabelecida.
- [x] Princípio de indivíduo modular documentado.
- [x] Editor visual de fases definido como parte central da visão.
- [x] Especificação funcional e técnica inicial registrada em `docs/FOUNDATION_SPEC.md`.
- [ ] Arquitetura técnica executável implementada.
- [ ] Primeiro ambiente de jogo implementado.
- [ ] Primeiro agente neural implementado.
- [ ] Primeira população e ciclo de gerações implementados.
- [ ] Editor visual implementado.

**Situação:** Fase 0 documental concluída. A fundação Python da Fase 1 está escrita. A engine 2D, a base de física e a interface inicial do editor visual estão em implementação; o cérebro neural ainda não foi implementado.

## Documentação

- [Especificação funcional e técnica](docs/FOUNDATION_SPEC.md)
- [Arquitetura inicial](docs/ARCHITECTURE.md)
- [Editor visual](docs/EDITOR.md)
- [Catálogo de elementos](docs/ELEMENT_CATALOG.md)
- [Entidades do cenário](docs/SCENARIO_ENTITIES.md)
- [Objetivos e lógica de fases](docs/OBJECTIVES.md)
- [Ambiente de treinamento de referência](docs/REFERENCE_ENVIRONMENT.md)
- [Sensores e observações](docs/SENSORS.md)
- [Cérebro neural](docs/NEURAL_NETWORK.md)
- [Aprendizado individual](docs/INDIVIDUAL_LEARNING.md)
- [População e execução](docs/POPULATION.md)
- [Dependências e licenças](docs/DEPENDENCIES.md)
- [Visão do projeto](docs/PROJECT_VISION.md)
- [Roadmap](docs/ROADMAP.md)
- [Notas de arquitetura e decisões](docs/DESIGN_NOTES.md)

## Tecnologias previstas

- Python como linguagem principal.
- NumPy como possível apoio para operações numéricas.
- Pygame como possível apoio para o ambiente visual.
- SQLite como possível armazenamento local de experiências e descobertas.
- Matplotlib ou ferramenta equivalente para gráficos e métricas.

As dependências serão avaliadas antes da adoção. Nenhuma biblioteca de alto nível deverá substituir a implementação autoral dos mecanismos centrais de aprendizado ou evolução.

## Independência e propriedade intelectual

O objetivo é produzir código original, escrito para este repositório. Materiais externos servem para estudo de conceitos e fundamentos. Não serão incorporados trechos de código de terceiros sem decisão explícita e análise de licença.

As licenças das dependências e eventuais obrigações aplicáveis serão verificadas e documentadas. Este repositório ainda não declara uma licença de código aberto.

## Escopo inicial

O primeiro protótipo não tentará jogar títulos comerciais. Ele usará um ambiente próprio, controlado e simples, permitindo observar e medir como os agentes aprendem.

O objetivo de longo prazo é investigar até onde uma população de agentes com aprendizado próprio e memória coletiva consegue evoluir ao enfrentar tarefas variadas, sem receber soluções prontas.

---

Projeto em estágio inicial. As decisões técnicas serão refinadas antes da implementação.
