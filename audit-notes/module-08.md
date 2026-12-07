# Auditoria independente — Módulo 8
## Persistência, checkpoints e isolamento

**Data:** 2026-12-06  
**Repositório:** `Kyra2214/NeuralLinkGame`  
**Branch de auditoria:** `audit/second-independent-2026-12-06`  
**SHA de entrada verificado:** `200a02fe4dd440d134d4e224e1b85b701fae16a3`  
**Status:** concluído e publicado documentalmente  
**Conclusão:** parcialmente conforme; os caminhos focalizados de persistência, backup, atomicidade, manifestos, checkpoints, recovery e isolamento passaram os testes selecionados, mas foram reproduzidas lacunas de validação e de seleção de checkpoints estruturalmente inválidos.

## 1. Escopo

Foram auditados exclusivamente os caminhos do Módulo 8: snapshots individuais, repositórios JSON, checkpoints de geração, hash de integridade, migrações, publicação atômica, diário de recovery, restauração de geração, manifestos de experimento, isolamento de diretórios, backup/restauração de projeto e scanner de integridade JSON/SQLite.

Não foram auditados os Módulos 9–13. A execução normal A→B foi usada apenas quando necessária para verificar o isolamento e a restauração de persistência do serviço; não foi feita auditoria do comportamento missionário do executor A→B.

Nenhum código de produção, teste oficial, regra ou configuração foi alterado. As sondas foram executadas em diretórios temporários fora do repositório.

## 2. Arquivos e funções examinados

- `persistence/generation_checkpoint_repository.py`: save/load/list/latest, SHA-256 e reconstrução da população.
- `persistence/run_recovery.py`: diário durável, início/conclusão/falha/reconciliação.
- `persistence/individual_repository.py` e `domain/individual_snapshot.py`: round-trip e restauração de snapshots.
- `persistence/atomic_publish.py`: publicação sem sobrescrita e fallback atômico.
- `persistence/backup.py`: manifesto, hashes, limites, snapshot SQLite, restauração e traversal.
- `persistence/migrations.py`: migração v1→v2 sem sobrescrever origem.
- `persistence/integrity.py`: scanner de JSON, números não finitos e SQLite.
- `evolution/coordinator.py`: gravação/restauração de checkpoint e recovery interrompido.
- `service/core_service.py`: `experiments.resume`, diretórios `runs/<experiment_id>` e exclusão isolada.
- `lab/repository.py`: manifestos e registros de experimentos.

## 3. Comandos e testes executados

Bateria focalizada inicial:

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m pytest -q -p no:cacheprovider \
  tests/test_run_recovery.py \
  tests/test_run_recovery_failure_on_fresh_journal.py \
  tests/test_atomic_publish.py \
  tests/test_atomic_publish_edges.py \
  tests/test_document_migrations.py \
  tests/test_json_integrity_scanner.py \
  tests/test_checkpoint_execution_settings.py \
  tests/test_generation_checkpoint_duration.py \
  tests/test_persistence_evolution_gaps.py -k 'checkpoint or snapshot or genealogy or migration'
```

Resultado: **16 passed, 49 deselected em 0,69 s**.

Bateria ampliada:

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m pytest -q -p no:cacheprovider \
  tests/test_persistence_evolution_gaps.py \
  tests/test_project_integrity.py \
  tests/test_project_restore_flow.py \
  tests/test_missing_project_and_late_directories.py \
  tests/test_cli_expected_errors.py \
  tests/test_run_recovery.py \
  tests/test_run_recovery_failure_on_fresh_journal.py \
  tests/test_atomic_publish.py \
  tests/test_atomic_publish_edges.py \
  tests/test_document_migrations.py \
  tests/test_json_integrity_scanner.py \
  tests/test_checkpoint_execution_settings.py \
  tests/test_generation_checkpoint_duration.py \
  tests/test_persistence_migrations_main.py
```

Resultado: **184 passed em 2,28 s**.

Bateria de serviço e isolamento:

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m pytest -q -p no:cacheprovider \
  tests/test_core_service.py \
  tests/test_experiment_repository.py \
  tests/test_project_integrity.py \
  tests/test_project_restore_flow.py \
  tests/test_missing_project_and_late_directories.py
```

Resultado: **77 passed em 3,10 s**. Há sobreposição intencional entre as baterias; os totais não devem ser somados como número de testes únicos.

## 4. Comportamentos aprovados nos cenários cobertos

- Checkpoints v2 são gravados com SHA-256 canônico, sem sobrescrever um ID existente, com arquivo temporário, `fsync` e publicação sem substituição.
- A restauração verifica envelope, identidade, schema, hash, fase/revisão, IDs duplicados, seed, configuração e reconstrução da população.
- Checkpoints legados sem duração preservam duração ilimitada; checkpoints atuais preservam `max_duration_seconds`.
- Configurações de execução e retenção presentes nos metadados são restauradas pelo coordenador.
- O diário de recovery mantém o checkpoint da geração interrompida, avança para o próximo ao concluir e permanece legível após falha em diário novo.
- A publicação atômica não sobrescreve destino existente, remove temporários em falhas e falha fechada quando não há mecanismo atômico sem sobrescrita.
- Migrações preservam a origem, recusam destino existente e não tentam adivinhar schemas desconhecidos.
- Backups verificam manifesto, hashes, tamanhos, caminhos, links simbólicos, limites e snapshots consistentes de SQLite; restauração em novo projeto e recusa de sobrescrita passaram.
- O scanner continua após arquivos inválidos e separa erros de sintaxe JSON, valores não finitos, leitura, SQLite físico e falhas lógicas.
- O serviço cria checkpoints, diário, memória e conhecimento sob `runs/<experiment_id>`. Resume em nova instância recupera o último ponto disponível; exclusão remove somente os documentos do experimento escolhido nos testes realizados.

## 5. Sondas independentes

A sonda temporária foi executada em `/tmp/module8-probes.txt`, com `PYTHONPATH=src`, usando diretórios temporários.

Resultados positivos: snapshots válidos foram serializados/restaurados; checkpoint válido foi criado; IDs e hashes foram verificados; diário válido rejeitou geração negativa em `begin_generation`; checkpoints válidos foram listados e carregados.

Resultados adversariais reproduzidos:

1. `IndividualSnapshot.from_dict()` aceitou `NaN` em posição, `Infinity` em massa e `generation=-1`. A leitura via `FileIndividualRepository.load()` usa esse mesmo parser; a gravação normal usa `allow_nan=False`, mas a entrada persistida malformada com tokens JSON aceitos pelo decoder não é rejeitada nessa fronteira.
2. Um checkpoint com envelope e SHA válidos, mas com cérebro estruturalmente inválido, foi marcado como `valid=True` por `list_checkpoints()`. `load()` rejeitou depois com `PersistenceError`. Com um checkpoint válido anterior presente, `load_latest()` escolheu o arquivo estruturalmente inválido mais recente e falhou, sem recuar automaticamente ao checkpoint anterior.
3. `RunRecoveryJournal.reconcile_completed_checkpoint(-1, ...)` aceitou a geração negativa quando o diário já estava em formato válido, gravando `last_completed_generation=-2` e um evento de reconciliação negativo. O caminho `begin_generation()` rejeitou corretamente geração negativa e booleano.

## 6. Reavaliação histórica

- O risco histórico de contenção SQLite observado em uma frente anterior do Módulo 5 não foi reproduzido nas baterias de persistência e nos testes de projeto executados. Isso não substitui um stress concorrente longo nem um kill real durante transação.
- A observação histórica de que checkpoints guardam a fronteira de geração, e não o `EpisodeRunner` parcialmente executado com relógios de pressão/D9, permanece tecnicamente aplicável: a restauração cria a população no início da geração e não foi demonstrada como continuação exata de uma vida interrompida. No escopo atual, isso é uma limitação/semântica documentada, não um novo defeito reproduzido.
- Os caminhos alternativos de restauração de sensores e o bypass de `GoalVectorSensor` registrados no Módulo 3 não foram reclassificados como achados novos; a persistência de snapshots foi exercitada apenas quanto a round-trip e integridade de dados neste módulo.
- Não houve evidência, nos testes de isolamento, de compartilhamento acidental entre dois experimentos ou de exclusão do diretório de outro experimento.
- Não foi identificado entre os registros históricos A01–A13 um achado específico de persistência que exigisse novo identificador. As referências históricas diretamente relacionadas a checkpoint/recovery eram limitações ou frentes não executadas; foram reexaminadas aqui com as evidências delimitadas acima.

## 7. Achados novos

### A30 — Snapshot individual aceita valores não finitos e geração negativa na leitura

**Classificação:** médio — integridade/robustez de estado persistido.  
**Status:** reproduzido.

`IndividualSnapshot.from_dict()` converte campos numéricos com `float()`/`int()`, mas não rejeita `NaN`, `Infinity` ou geração negativa. A sonda construiu snapshots válidos e alterou, um a um, posição para `NaN`, massa para `Infinity` e geração para `-1`; todos foram aceitos. O caminho normal de `save()` rejeita valores não finitos ao serializar com `allow_nan=False`, mas o carregador aceita um arquivo externo ou legado que contenha esses valores.

**Impacto:** estado físico não finito pode propagar-se à entidade restaurada e gerar comportamento inválido; geração negativa viola a semântica de progresso. Não foi executado um episódio completo com a massa/posição não finita para medir o efeito downstream.

### A31 — Listagem classifica checkpoint estruturalmente inválido como válido e `load_latest()` não faz fallback

**Classificação:** médio — disponibilidade e recuperação de estado.  
**Status:** reproduzido.

`list_checkpoints()` valida envelope, schema, identidade, fase/revisão e SHA, mas não tenta validar a estrutura completa dos membros e dos cérebros. Um documento com SHA correto e cérebro inválido foi listado como `valid=True`. Quando havia um checkpoint válido da geração anterior, o documento inválido mais recente foi escolhido por `load_latest()` e a restauração falhou com `PersistenceError`, sem selecionar o checkpoint íntegro anterior.

**Impacto:** corrupção estrutural ou documento incompatível pode impedir o resume mesmo quando existe um checkpoint anterior íntegro. O hash continua correto para o documento armazenado; o problema é a definição incompleta de validade usada na seleção.

### A32 — Reconciliação de recovery aceita geração negativa

**Classificação:** baixo — validação de estado do diário.  
**Status:** reproduzido.

Depois de iniciar um diário válido, `reconcile_completed_checkpoint(-1, "generation-0000")` foi aceito. O arquivo ficou com evento de reconciliação na geração `-1` e `last_completed_generation=-2`. O método irmão `begin_generation()` rejeita corretamente valores negativos e booleanos, mas a reconciliação não aplica a mesma validação.

**Impacto:** um evento de shutdown/recovery malformado pode fazer o diário registrar progresso impossível. No cenário sondado, o checkpoint referenciado continuou sendo uma string válida; não foi demonstrada perda de dados, mas o estado lógico fica inconsistente.

## 8. Limitações

A auditoria não simulou kill de processo em cada janela de `fsync`, queda de energia, filesystem sem `renameat2` em produção, concorrência real entre processos, corrupção parcial durante escrita SQLite ou restauração de um backup gigantesco. Os testes de atomicidade usam monkeypatch e diretórios temporários.

Não foi executada a suíte completa, Android, batch longo, recuperação após crash real ou experimento de continuidade de vida no meio de uma geração. Os resultados de isolamento são os dos testes de serviço e dos diretórios examinados, não uma prova universal contra qualquer consumidor externo.

O achado A31 usa um documento adulterado com SHA recalculado em sonda temporária. Isso representa documento estruturalmente incompatível produzido por uma migração, ferramenta ou fonte que conhece o formato; não é uma demonstração de quebra criptográfica do SHA-256.

## 9. Conclusão objetiva

O Módulo 8 está **parcialmente conforme**. Os caminhos normais focalizados de persistência, migração, backup, publicação atômica, recovery e isolamento passaram os testes oficiais executados. Entretanto, A30, A31 e A32 foram reproduzidos em entradas adversariais: snapshots aceitam valores físicos não finitos e geração negativa; a seleção de checkpoint considera apenas integridade do envelope/hash e pode escolher um documento estruturalmente inválido sem fallback; e a reconciliação aceita progresso negativo.

Nenhuma correção foi aplicada. O Módulo 8 foi documentado e publicado. A auditoria deve parar aqui; o Módulo 9 permanece pendente e não deve ser iniciado nesta sessão.
