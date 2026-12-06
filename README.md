# NeuralLinkGame

![NeuralLinkGame](src/neural_link_game/assets/brand.svg)

**Um laboratório autoral de aprendizado neural e evolução artificial por meio de jogos.**

NeuralLinkGame é um projeto experimental em Python cujo objetivo é desenvolver, do zero, agentes capazes de aprender a resolver desafios progressivamente mais complexos em ambientes de jogo.

A proposta combina três ideias centrais:

- **Aprendizado individual:** cada agente aprende com suas próprias tentativas e experiências.
- **Evolução populacional:** indivíduos são avaliados, selecionados e dão origem a novas gerações.
- **Conhecimento coletivo persistente:** descobertas úteis são registradas em uma memória compartilhada e não desaparecem quando o indivíduo que as encontrou é eliminado.

O projeto começa com um ambiente mínimo: uma bola precisa encontrar a linha de chegada em um percurso desconhecido. Depois, os desafios evoluem para mapas variáveis, armadilhas, obstáculos, inimigos, teletransportes, enigmas, objetos manipuláveis e objetivos de longo prazo.

O protótipo atual combina um núcleo Python de simulação, percepção, redes neurais, população/evolução e memória com uma interface Android Kotlin/Compose conectada por uma fachada JSON. O foco principal é o motor/cérebro: receber um objetivo e permitir que os agentes descubram como agir, sem receber trajetórias ou estratégias prontas. O editor e a visualização são ferramentas de laboratório, não o produto final.

## Regras fundamentais do projeto

As regras obrigatórias para missão sem pistas, punições, bônus, prioridade entre missão e pesquisa e obediência permanente estão em [REGRAS_DO_PROJETO.md](REGRAS_DO_PROJETO.md). Esse documento deve ser consultado antes de qualquer alteração que afete o comportamento ou a avaliação dos indivíduos.

## Princípios

1. **Implementação autoral:** o núcleo neural, o aprendizado, a evolução, a memória e a lógica dos experimentos serão desenvolvidos neste projeto.
2. **Sem copiar implementações:** projetos e artigos externos podem ser estudados como referências conceituais, mas não serão usados para copiar ou adaptar código.
3. **Bibliotecas auxiliares não são o cérebro:** ferramentas gerais podem apoiar matemática e visualização, mas não substituirão os mecanismos centrais que queremos construir.
4. **Conhecimento não morre com o indivíduo:** uma descoberta válida permanece registrada mesmo que seu autor tenha desempenho ruim ou seja eliminado.
5. **Progressão gradual:** cada etapa acrescenta capacidades e mantém verificações das habilidades anteriores.
6. **Experimentos reproduzíveis:** sementes aleatórias, parâmetros, gerações, resultados e versões de conhecimento deverão ser registrados.
7. **Decisões documentadas:** escolhas ainda não definidas serão marcadas como propostas, não como decisões finais.
8. **Indivíduo modular:** corpo, colisor, sensores, movimento e cérebro serão componentes independentes conectados por interfaces. O primeiro corpo será um círculo com origem local (0, 0) e colisor circular ao redor.
9. **Cenário separado do agente:** entidades do jogo terão propriedades, regras e objetivos próprios; a rede neural individual controla somente o indivíduo ao qual pertence.

## Estado atual

Referência de runtime: commit `b82e99b2e3b9fce42c406f96fb9766050867dcd1` (2026-12-06); a reconciliação documental desta fase ocorre na branch `audit/phase-3-document-reconciliation-2026-12-06`. F1.A.1, F1.A.3 e F1.A.4 estão integrados. O CI aprovou 662 testes Python e 14 subtests, compilou o APK debug e publicou o artefato. Isso não equivale a testes JUnit/Kotlin, validação em aparelho, benchmark físico ou comprovação de aprendizagem.

O estado por fase, com implementação, testes e lacunas separados, está em [docs/STATUS.md](docs/STATUS.md). A matriz é a fotografia atual; checklists antigos de `docs/PROJECT.md` foram preservados para rastreabilidade.

## Documentação

A documentação está consolidada em [docs/INDEX.md](docs/INDEX.md), e a fotografia atual das 25 fases está em [docs/STATUS.md](docs/STATUS.md), com os núcleos [PROJECT](docs/PROJECT.md), [EDITOR](docs/EDITOR.md), [ENGINE](docs/ENGINE.md), [OPERATIONS](docs/OPERATIONS.md), [HISTORY](docs/HISTORY.md), [DECISIONS](docs/DECISIONS.md) e [AUDITS](docs/AUDITS.md).

## Tecnologias previstas

- Python como linguagem principal.
- NumPy como possível apoio para operações numéricas.
- SQLite (biblioteca padrão do Python) para experiências individuais e descobertas coletivas.
- Matplotlib ou ferramenta equivalente para gráficos e métricas.

As dependências serão avaliadas antes da adoção. Nenhuma biblioteca de alto nível deverá substituir a implementação autoral dos mecanismos centrais de aprendizado ou evolução.

## Independência e propriedade intelectual

O objetivo é produzir código original, escrito para este repositório. Materiais externos servem para estudo de conceitos e fundamentos. Não serão incorporados trechos de código de terceiros sem decisão explícita e análise de licença.

As licenças das dependências e eventuais obrigações aplicáveis serão verificadas e documentadas. O código original deste repositório é distribuído sob a licença MIT; consulte `LICENSE`.

## Escopo inicial

O primeiro protótipo não tentará jogar títulos comerciais. Ele usará um ambiente próprio, controlado e simples, permitindo observar e medir como os agentes aprendem.

O objetivo de longo prazo é investigar até onde uma população de agentes com aprendizado próprio e memória coletiva consegue evoluir ao enfrentar tarefas variadas, sem receber soluções prontas.

## Plataformas

Android: protótipo de laboratório com núcleo Python (Chaquopy) e interface Kotlin/Compose. O CI compila o APK debug; testes em aparelho e validação física continuam pendentes. Veja `docs/OPERATIONS.md`.

---

Projeto em desenvolvimento. Consulte [STATUS](docs/STATUS.md) para o estado real por fase, [PROJECT](docs/PROJECT.md) para visão e roadmap, [OPERATIONS](docs/OPERATIONS.md) para testes/builds e [RESUME_SESSION.md](RESUME_SESSION.md) para a próxima retomada.


## Experimentos controlados

> Regra do projeto: experimentos existem só em documentos, nunca no código (ver `docs/ENGINE.md`).



## Observatório do mapa espacial

Gere uma visualização HTML somente leitura das células observadas, trajetórias e posições registradas no banco global do experimento 2+X:

```bash
PYTHONPATH=src python -m neural_link_game.examples.render_spatial_map \
  --database artifacts/<experimento>/memory/heritage.sqlite3 \
  --output artifacts/<experimento>/spatial-map.html
```

O observatório é exclusivo do pesquisador e não fornece o mapa global aos cérebros. Consulte [a documentação do observatório](docs/ENGINE.md) para filtros, interpretação e atualização.
