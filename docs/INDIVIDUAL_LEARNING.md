# Aprendizado individual e estado

## Ciclo

O `EpisodeRunner` executa um indivíduo por episódio. Em cada passo:
1. coleta a observação da SensorSuite;
2. envia o vetor ao cérebro conectado;
3. converte as duas saídas em ação direcional;
4. atualiza cenário, física e objetivos;
5. registra observação, ação e eventos;
6. calcula consequência incremental e armazena uma transição de experiência;
7. atualiza métricas e verifica encerramento.

O método `run_brain()` executa esse ciclo sem controlador externo. `run(controller)` continua disponível para controladores de referência.

## Pontuação e métricas

A política padrão mantém os valores definidos no projeto:
- descoberta nova: +2;
- descoberta conhecida: 0;
- caminho explicitamente marcado como errado: -1;
- morte: -1.

Colisões são contadas como métrica separada e **não** são automaticamente tratadas como erro de caminho. Um contato com parede, isoladamente, não prova que o indivíduo escolheu uma rota errada. O motor ou sistema de conhecimento deve emitir `path.wrong` quando houver evidência semântica de erro.

O ScoreTracker consome `discovery.new`, `discovery.known`, `path.wrong` e `entity.died`. O EpisodeRunner já produz automaticamente descobertas para nova célula, item coletado, porta aberta, entidade ativada, objetivo concluído e solução da fase. A novidade é classificada pela memória coletiva quando conectada; sem classificador, o produtor deve informar explicitamente `is_new`. `report_wrong_path()` publica erro semântico explícito, mas ainda não possui chamadores identificados no código. Colisão não é erro de caminho.

Métricas independentes: passos, tempo simulado, distância percorrida, colisões, erros explícitos, mortes e conclusão.

## Experiência e comparação

Cada passo gera uma transição com observação, ação, recompensa incremental, próxima observação e flag terminal. O buffer valida dimensões, finitude dos valores e ordem crescente dos ticks.

`EpisodeComparison` compara score, conclusão, passos e distância entre dois resultados. O fluxo de laboratório ainda precisará oferecer a interface para selecionar e comparar execuções. O núcleo de episódio expõe `report_discovery(...)` e `report_wrong_path(...)`. Os produtores automáticos cobrem interações e objetivos listados acima; outros eventos exigem regra semântica explícita. A validação de novidade/contexto continua pertencendo à memória coletiva.

## Estado individual

`IndividualStateCodec` captura e restaura:
- ID do indivíduo;
- posição, rotação e escala;
- velocidade máxima e direção de movimento;
- massa, velocidade, aceleração, restituição, atrito e estado estático;
- configuração e parâmetros do cérebro neural.

`IndividualSnapshot` e `FileIndividualRepository` já existentes gravam JSON versionado com substituição atômica, incluindo sensores, corpo, física, movimento, geração, score e referência opcional ao cérebro. Os parâmetros do cérebro são persistidos separadamente por `FileBrainRepository`. O registro do episódio contém snapshots inicial e final, com a referência `brain_id` quando fornecida.

A restauração exige um indivíduo já criado com os mesmos componentes-base e o mesmo ID. Sensores, visual/collider e identidade de fase não são reconstruídos por esse snapshot.

## Comparação antes/depois

`EpisodeComparison.from_results()` compara score, conclusão, passos e distância de dois resultados. Ainda não existe fluxo integrado no laboratório para selecionar execuções e apresentar essa comparação. A visualização de uma execução individual permanece na Fase 24.

## Reprodutibilidade

O runner mantém a fase e a configuração/semente do episódio. `reset()` recria o episódio com a mesma fase e configuração. A equivalência efetiva dos resultados ainda precisa de validação na etapa final.

## Limites conhecidos

- A cobertura automática de descobertas não é universal: eventos sem produtor semântico continuam exigindo chamada explícita. A memória coletiva faz classificação contextual e validação independente.
- O evento `path.wrong` possui API de publicação, mas nenhum chamador foi localizado na auditoria CP-100; colisões não o substituem.
- Comparação está disponível como estrutura de domínio, mas ainda não tem visualização.
- O visualizador de episódio será implementado na interface Kotlin/Compose (Fase 24).
- Testes e validação foram reservados para a etapa final, conforme a instrução de execução.


## Adendo de status — 2026-12-03

O código Android foi compilado nos CI #267–#270, mas não houve teste instrumentado nem validação do visualizador de episódio em aparelho. O ciclo de aprendizado e as métricas devem ser avaliados separadamente: a regressão multi-geração atual comprova execução e deslocamento dos descendentes, não melhora de desempenho ou aprendizagem do objetivo.
