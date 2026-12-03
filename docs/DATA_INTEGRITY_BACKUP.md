# Integridade, backup e restauração

## Escopo da primeira entrega da Fase 21

- JsonIntegrityScanner percorre JSONs de fases, gerações, conhecimento e experimentos, reportando arquivos ilegíveis, sintaxe inválida e valores não finitos; fases são também decodificadas e submetidas ao PhaseValidator.
- Bancos SQLite encontrados nas áreas monitoradas são abertos em modo somente leitura e verificados com PRAGMA integrity_check e foreign_key_check. A varredura é somente leitura: nunca remove ou repara arquivos automaticamente.
- ProjectBackup cria um ZIP portátil com manifesto e SHA-256 por arquivo, preservando diretórios de fases, gerações, conhecimento e experimentos.
- ProjectBackup.inspect valida tipo/schema, lista completa, caminhos, tamanhos e checksums antes de qualquer restauração.
- ProjectBackup.restore prepara os arquivos em staging e recusa sobrescrever arquivos existentes por padrão. A opção overwrite=True exige decisão explícita do chamador.
- O backup rejeita symlinks e caminhos absolutos/traversal.

## Uso

```python
from neural_link_game.persistence.backup import ProjectBackup
from neural_link_game.persistence.integrity import JsonIntegrityScanner

backup = ProjectBackup("./meu-projeto")
backup.create("./backups/antes-do-experimento.nlgbak")

report = JsonIntegrityScanner("./meu-projeto").scan()
if not report.is_valid:
    for issue in report.issues:
        print(issue.path, issue.code, issue.message)

# Primeiro inspecione o backup. A restauração não sobrescreve por padrão.
backup.inspect("./backups/antes-do-experimento.nlgbak")
backup.restore("./backups/antes-do-experimento.nlgbak")
```

## Limites conhecidos

- O scanner cobre JSONs e integridade estrutural SQLite; a validação semântica do banco de conhecimento (regras de descoberta, evidências e recompensas) ainda precisa de verificadores de domínio específicos. Arquivos binários do laboratório precisam de verificadores próprios.
- Backup é acionado explicitamente pela API; agendamento automático e política de retenção ficam para submódulos posteriores.
- Não foi executado teste, benchmark ou restauração real nesta etapa. Os testes foram escritos e ficam reservados para a validação final.
- O scanner identifica integridade sintática e valores JSON não finitos, mas não substitui validação semântica específica de fase, checkpoint ou conhecimento.


## Recuperação de gerações interrompidas

EvolutionCoordinator aceita RunRecoveryJournal opcional. Com um repositório de checkpoints configurado, grava a fronteira de geração antes de iniciar o lote, registra falhas capturadas durante a execução e avança o ponteiro somente depois de salvar o checkpoint da geração seguinte. Se o processo for encerrado abruptamente, o diário permanece com status running e aponta para o checkpoint anterior à execução.

Na retomada, configure o mesmo diário no coordenador e chame restore_interrupted_run(phase). A restauração utiliza a verificação SHA-256 do FileGenerationCheckpointRepository e exige a mesma fase e revisão. A retomada recomeça da fronteira da geração, não do tick exato de cada indivíduo. Isso evita fingir que existe checkpoint intraepisódio quando ele ainda não foi implementado.

O diário registra falhas e exceções da execução do lote. Falhas posteriores ao lote deixam a execução marcada como running, permitindo a mesma retomada conservadora a partir da fronteira íntegra.


## Orçamento e recuperação de execução

ExecutionBudget permite limitar passos de população, tempo de parede, quantidade de workers e memória residente amostrada. O limite de memória é verificado antes/depois de cada tick; ao exceder, a geração parcial não é avaliada nem reproduzida. Ao atingir o limite antes de todos os episódios terminarem, o coordenador interrompe a geração com TimeoutError e não avalia nem reproduz uma população parcial. Com RunRecoveryJournal configurado, a falha fica registrada e a geração pode ser reiniciada a partir do checkpoint de fronteira. O teto de memória é operacional e amostrado, não uma quota rígida do kernel; alocações transitórias dentro de um tick podem ultrapassar o limite antes da verificação seguinte.

## Broad phase de colisões

PhysicsSystem calcula AABBs dos círculos e retângulos e usa sweep-and-prune no eixo X, filtrando sobreposição no eixo Y. Somente pares candidatos seguem para os resolvedores geométricos já existentes. last_candidate_pairs e last_possible_pairs ficam disponíveis para instrumentação. A correção geométrica permanece na narrow phase; medições de desempenho e comparação com o algoritmo anterior ficam reservadas à validação final.


## Auditoria lógica da memória coletiva

CollectiveMemoryIntegrityAuditor verifica o schema versionado, integridade SQLite, referências, hashes de contexto/registro e hashes das evidências. JsonIntegrityScanner delega a auditoria lógica quando identifica as tabelas da memória coletiva. Toda a leitura ocorre em modo somente leitura; nenhuma descoberta, evidência, validação ou recompensa é reparada ou descartada automaticamente.

## Hardware

Consultar [Requisitos de hardware](HARDWARE_REQUIREMENTS.md). Os perfis são provisórios e explicitamente não medidos. A validação final deverá preencher os benchmarks antes de qualquer recomendação de produção.


## Harness de benchmark

O módulo neural_link_game.lab.benchmarks (núcleo, sem interface) mede o custo da física com populações sintéticas. O comando deve ser executado somente na etapa final de validação, por exemplo:

```bash
# física (núcleo):
python -m neural_link_game.lab.benchmarks --entities 100 --steps 300 --output benchmarks/physics.json
```

Não há resultados publicados ainda.


## Migração de documentos versionados

O módulo `neural_link_game.persistence.migrations` oferece migração explícita para:
- checkpoint de geração schema 1 para schema 2, incluindo digest SHA-256 do payload;
- snapshot individual schema 1 para schema 2, preservando o corpo circular legado e adicionando defaults do envelope atual.

Exemplo, sempre gravando em um novo destino:

```bash
python -m neural_link_game.persistence.migrations generations/legacy.json generations/migrated.json
```

A origem nunca é alterada. O destino existente é recusado. Schemas desconhecidos não são inferidos. A migração SQLite da memória coletiva schema 1→2 ocorre na inicialização do repositório, dentro de transação, adicionando claims de recompensa sem apagar descobertas/evidências. A migração SQLite ainda deve ser precedida por backup do banco. Outros formatos só devem ganhar migradores quando existir regra semântica e fixture legada representativa.


## Limites de armazenamento de backup

ProjectBackup aceita `max_file_bytes` e `max_total_bytes` (padrões de 512 MiB por arquivo e 2 GiB por backup). Os limites são conferidos antes da leitura e novamente sobre os snapshots produzidos, além de serem aplicados durante a inspeção do ZIP antes de extrair conteúdo. Entradas simbólicas no ZIP e staging simbólico são recusados. Esses limites protegem o armazenamento/extração, não representam um limite de RAM do processo.


## Integridade de artefatos binários

O módulo `neural_link_game.persistence.binary_integrity` cria e verifica manifestos SHA-256 para arquivos binários selecionados explicitamente. O verificador é somente leitura; não tenta reparar, substituir ou apagar artefatos.

Crie um manifesto informando cada caminho relativo ao projeto:

```bash
nlg binary-manifest --project-dir ./meu-projeto \
  --file assets/model.bin --file assets/brand.png
```

O manifesto padrão é salvo em `.neural_link_game/binary-manifest.json`. Para verificar:

```bash
nlg verify-binaries --project-dir ./meu-projeto
```

Também é possível informar `--output` e `--manifest`. Os caminhos precisam permanecer dentro do projeto; links simbólicos, traversal, arquivos ausentes, tamanho divergente e SHA-256 divergente são recusados/reportados. Limites padrão: 512 MiB por arquivo, 2 GiB no total, 20.000 entradas e 2 MiB para o manifesto. O manifesto atesta consistência em relação aos hashes nele registrados; não é assinatura digital nem prova de origem/autenticidade.

## Publicação sem sobrescrita (Android/Termux)

Backups, pacotes portáteis, manifestos binários, importações e atualizações gravam em arquivo temporário e publicam com `persistence/atomic_publish.link_or_copy_no_overwrite`. Ele usa `os.link` quando existe (atômico). No Python do Termux (3.14.10) `os.link` não existe; nesse caso o destino é criado com `O_EXCL` e o conteúdo é copiado, sem nunca sobrescrever (`FileExistsError` se já existir) e removendo o destino parcial em caso de falha. Nesse caminho a publicação não é atômica como o link físico: uma interrupção pode deixar o temporário no disco, mas não um destino parcial publicado como válido por este código.

## Benchmark de episódio completo

`neural_link_game.lab.episode_benchmarks` mede o ciclo real de um indivíduo (sensores, rede neural e motor) sobre uma fase de referência, com um `EpisodeRunner` por indivíduo e uma rede de pesos aleatórios reproduzíveis decidindo a ação a cada passo:

```bash
python -m neural_link_game.lab.episode_benchmarks --individuals 20 --steps 300 --output ~/bench_episode.json
```

Opções: `--phase` (`simple`, `alternative`, `exploration`, `compound`), `--hidden` (camadas ocultas, padrão `16,12`), `--seed`, `--repeats` (rodadas sem instrumentação; usa a mediana) e `--episode-max-steps` (ao terminar, o episódio é reiniciado e o reinício é cronometrado à parte). O custo total por passo vem de passagens sem instrumentação; a divisão por etapa vem de uma passagem extra com cronômetros nos métodos do motor, e o relatório informa a razão entre as duas. Mede um indivíduo por vez, sequencialmente: não mede paralelismo, backup nem I/O de persistência. É núcleo puro, sem dependência de interface.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.
