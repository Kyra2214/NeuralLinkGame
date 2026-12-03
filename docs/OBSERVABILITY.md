# Laboratório de experimentos e observabilidade

## Iniciar um experimento

O coordenador evolutivo pode gravar cada geração em `<project-dir>/experiments/<experiment_id>/`. A metadata inicial registra versão do código, fingerprint da fase, seed e parâmetros da simulação, topologia neural, seleção, mutação, diversidade, estagnação e fingerprint da memória coletiva.

```python
from neural_link_game.lab import ExperimentRepository
from neural_link_game.evolution.coordinator import EvolutionCoordinator

repository = ExperimentRepository(project_dir)
coordinator = EvolutionCoordinator(
    checkpoint_repository=checkpoint_repository,
    collective_memory=collective_memory,
)
coordinator.start_experiment(
    repository,
    experiment_id="labyrinth-baseline",
    name="Baseline: labirinto",
    initial_population=population,
    notes="Primeira execução reproduzível",
)
final_population, cycles = coordinator.run_generations(
    population,
    generation_count=50,
    seed=2026,
)
coordinator.finish_experiment()
```

Também é possível fornecer `experiment_repository` e `experiment_id` diretamente ao construtor do coordenador, desde que o manifesto já tenha sido criado.

## Dados registrados

Cada geração contém:
- score, conclusão, sobrevivência, diversidade e ranking;
- métricas individuais: passos/ações, tempo, distância, colisões, caminhos errados e mortes;
- descobertas novas e conhecidas, com indivíduo, geração, tick, contexto e evidências;
- trajetórias completas;
- snapshots de pesos/biases e topologia de cada cérebro;
- deltas de parâmetros entre cada descendente e seus progenitores diretos;
- referência ao registro bruto do episódio, que contém observações sensoriais, ações e ativações/pre-ativações de cada camada;
- snapshot versionado da memória coletiva, com evidências, validações, confiança, origem e recompensas.

O registro do episódio inclui seed, passo temporal fixo, limite de passos, ID/revisão da fase, fingerprint SHA-256 do conteúdo, versão do código, versão da memória coletiva, indivíduo, cérebro, geração e configuração da rede. A gravação de ativações neurais por tick aumenta o volume dos arquivos.

## Diagnóstico individual (vida)

`EpisodeRunner.individual_diagnostics()` devolve, somente para leitura, o que esta vida sabe e sofreu: células conhecidas por origem (`memory`: herança e memória própria; `chat`: oferta coletiva aceita; `own`: visitada nesta vida; vale a origem da primeira informação), células visitadas, ofertas espaciais pendentes, penalidades por tipo (contagem e total), regime de penalidades e resumo do planejamento. O resultado vai para o metadata `individual_diagnostics` do registro do episódio e para `life_ended`/`recent_lives` do executor. Não consulta nem altera o mapa global, a memória coletiva ou o cérebro; a visualização da população e o observatório do mapa espacial permanecem inalterados.

## Painel

O painel do laboratório será implementado na interface Android (Fase 24) sobre `ExperimentDashboard` e `ExperimentRepository`, que fornecem experimentos, geração/população, métricas individuais, histórico de score/conclusão, descobertas e origens, comparação entre experimentos, inspeção de episódios/pesos, exportação JSON/CSV e reprodução de episódio.

## Reprodução determinística

`EpisodeReplay` recebe o registro bruto e a `PhaseDocument` correspondente. Exige correspondência de `phase_id`, revisão e fingerprint SHA-256, então reaplica as ações gravadas com a seed e o passo temporal registrados. Quando a trajetória original é fornecida, compara coordenadas com tolerância numérica de (10^{-9}).

A reprodução aplica os comandos registrados, incluindo decisões originalmente provenientes de memória coletiva/episódica. Ela não recalcula as decisões neurais nem substitui a execução com o cérebro original; os traces e snapshots originais permanecem disponíveis para inspeção.

## Exportação e retenção

- `ExperimentRepository.export_json(...)` exporta manifesto, gerações e episódios brutos.
- `export_raw_csv(...)` exporta métricas tabulares individuais por geração.
- `export_episode_json(...)` exporta um episódio isolado.
- Os arquivos de pesos ficam em `brains/`, os registros em `episodes/`, snapshots de conhecimento em `knowledge/`.

Não há compactação automática nem exclusão automática de dados brutos. O usuário controla a retenção do laboratório.

## Limites

- O histórico expõe melhor score e taxa de conclusão; demais séries ficam disponíveis na API para novas visualizações.
- A comparação mostra metadados e séries lado a lado em relatório estruturado, sem análise estatística inferencial.
- A reprodução é determinística por ações gravadas, seed e versão exata da fase; divergências de versão de código podem alterar a física, e são registradas no artefato.
- A gravação ainda não foi executada ou validados. Testes/builds/validação continuam reservados para o final do roadmap.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.
