# NeuralLinkGame: notas de arquitetura e decisões

Este documento registra decisões confirmadas, propostas e perguntas em aberto. O objetivo é evitar que uma hipótese seja confundida com requisito aprovado.

## Decisões confirmadas

### D-001: implementação autoral

O código central será escrito para o NeuralLinkGame. Projetos externos podem ser estudados como referências conceituais, mas não serão copiados, adaptados ou incorporados como implementação-base.

### D-002: linguagem inicial

Python será a linguagem principal do primeiro ciclo de desenvolvimento.

### D-003: primeiro ambiente

O primeiro desafio será uma bola que precisa encontrar uma linha de chegada em um percurso desconhecido.

### D-004: população inicial de referência

O experimento populacional começará considerando 10 indivíduos. Esse número é um parâmetro inicial, não um limite fixo.

### D-005: pontuação inicial

- Descoberta nova e válida: +2.
- Uso de descoberta conhecida: 0.
- Erro de caminho: -1.
- Morte: -1.

A regra deverá preservar a distinção entre pontuação, conclusão do objetivo e eficiência.

### D-006: memória coletiva independente

Toda descoberta válida deve ser preservada independentemente do desempenho, pontuação, sobrevivência ou eliminação do indivíduo que a encontrou.

Exemplo: um agente pode cometer 500 erros e encontrar uma passagem correta. Mesmo que seu saldo seja negativo e ele seja eliminado, a descoberta permanece no acervo coletivo.

## Propostas técnicas ainda não aprovadas

### P-001: separar aprendizado individual e evolução populacional

O aprendizado individual ajusta o comportamento de um agente durante sua experiência. A evolução populacional seleciona indivíduos e produz novas gerações. A memória coletiva armazena fatos e experiências validadas.

Esses mecanismos devem ser modelados separadamente.

### P-002: descoberta contextual

Uma descoberta candidata pode ser representada por:

- contexto do ambiente;
- estado ou observação relevante;
- ação executada;
- consequência observada;
- condições em que o resultado se mostrou válido;
- origem e episódio;
- nível de confiança e histórico de validação.

A representação final depende do modelo de observação e ação.

### P-003: preservar histórico de conhecimento

Em vez de apagar uma descoberta que depois se mostre inválida, considerar manter seu histórico e atualizar seu status, registrando o contexto da refutação.

### P-004: avaliar mais de uma dimensão

Além da pontuação definida, acompanhar separadamente conclusão do objetivo, tempo, ações, mortes e generalização. Isso permitirá observar se a população está aprendendo a resolver o desafio, e não apenas acumulando pontos de exploração.

### P-005: simulação acelerada e visualização

Separar a lógica do ambiente da renderização pode permitir executar muitos episódios rapidamente e visualizar execuções selecionadas.

## Perguntas em aberto

1. A memória coletiva será compartilhada imediatamente durante uma geração ou somente entre gerações?
2. O conhecimento será compartilhado como fatos, rotas e experiências, ou também haverá compartilhamento de parâmetros neurais?
3. Como validar que uma descoberta é realmente nova, útil e reproduzível?
4. Como reconhecer que duas descobertas são equivalentes em contextos diferentes?
5. Qual mecanismo de aprendizado individual será implementado primeiro?
6. A evolução começará com topologia fixa ou poderá adicionar neurônios e conexões?
7. Como selecionar indivíduos sem eliminar diversidade cedo demais?
8. Qual será a representação geral de observações e ações para permitir desafios futuros?

## Registro de alterações

- 2026-11-28: documento inicial criado com princípios confirmados, propostas e perguntas em aberto.
