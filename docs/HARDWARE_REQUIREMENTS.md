# Requisitos de hardware e limites operacionais

## Requisitos conhecidos

- Python 3.11 ou superior, conforme pyproject.toml.
- Dependências externas obrigatórias: nenhuma na configuração atual do pacote.
- SQLite é fornecido pela biblioteca padrão do Python.
- Renderização/editor usam as dependências opcionais documentadas pelos módulos correspondentes.

## Perfil mínimo provisório para desenvolvimento

Os valores abaixo são recomendações conservadoras para abrir o projeto, editar fases e executar experimentos pequenos. Não são requisitos medidos nem promessa de desempenho:

- CPU x86-64 ou ARM64 moderna, com 2 núcleos disponíveis.
- 4 GB de RAM disponíveis para o sistema e aplicação.
- 1 GB de espaço livre para código, ambiente virtual e pequenos artefatos.
- Sistema operacional com suporte ao Python 3.11: Windows, Linux ou macOS.

## Perfil recomendado provisório para laboratório

Para populações maiores, traces neurais por tick e experimentos longos:

- 4 ou mais núcleos disponíveis.
- 8 a 16 GB de RAM.
- SSD com espaço dimensionado pela retenção dos episódios e snapshots.
- Armazenamento separado para backups.

Esses valores são orientação inicial. O projeto ainda não possui benchmarks de CPU/RAM, renderização, física ou volume de dados. Não usar esta seção como especificação de produção.

## Limites e controle

ExecutionBudget permite configurar max_population_steps, max_wall_seconds, max_workers, max_population_size, max_entities_per_world e max_memory_bytes por execução. O limite de memória é amostrado antes e depois de cada tick da população: Linux consulta RSS em /proc, Windows consulta Working Set e macOS usa o pico de RSS reportado pelo sistema. Ao exceder, a geração parcial não é avaliada nem reproduzida. Esse mecanismo é um teto operacional amostrado, não um limite rígido do sistema operacional: alocações transitórias dentro de um tick podem ultrapassar o valor antes da próxima amostragem. Plataformas sem medidor suportado recusam executar com max_memory_bytes configurado. Os dados brutos não são removidos por política automática; o usuário mantém controle sobre retenção e backup.

## Plano de medição

A validação final deverá executar neural_link_game.lab.benchmarks e registrar:
- CPU, RAM máxima e tempo por geração em populações pequenas, médias e grandes;
- custo da broad phase e quantidade de pares candidatos;
- custo de renderização por quantidade de entidades;
- tamanho por episódio, geração, trace e snapshot;
- duração de backup e auditoria em bancos pequenos e grandes;
- comportamento ao atingir limites e ao restaurar um checkpoint.
