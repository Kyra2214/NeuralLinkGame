# Integridade, backup e restauração

## Escopo da primeira entrega da Fase 21

- JsonIntegrityScanner percorre JSONs de fases, gerações, conhecimento e experimentos, reportando arquivos ilegíveis, sintaxe inválida e valores não finitos. A varredura é somente leitura: nunca remove ou repara arquivos automaticamente.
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

- A primeira versão cobre arquivos JSON das áreas de dados declaradas; banco SQLite e arquivos binários do laboratório precisam de exportadores/verificadores próprios.
- Backup é acionado explicitamente pela API; agendamento automático e política de retenção ficam para submódulos posteriores.
- Não foi executado teste, benchmark ou restauração real nesta etapa. Os testes foram escritos e ficam reservados para a validação final.
- O scanner identifica integridade sintática e valores JSON não finitos, mas não substitui validação semântica específica de fase, checkpoint ou conhecimento.
