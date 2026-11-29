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

Esses valores são orientação inicial. Não usar esta seção como especificação de produção. Existe uma única medição de física em aparelho Android (ver "Medições registradas"); não há ainda benchmarks de RAM, renderização, rede neural, sensores nem volume de dados.

## Medições registradas

Aparelho do desenvolvedor (modelo não registrado), Termux, Python 3.14.10, 2026-11-28. Comando: `python -m neural_link_game.lab.benchmarks --entities 200 --steps 300`.

| Versão | Tempo por passo (física) |
| --- | --- |
| Antes da CP-012 (laço O(n²) na fase estreita) | 27,7 ms (8,30 s em 300 passos) |
| Depois da CP-012 (somente candidatos do broadphase) | 7,4 ms (2,22 s em 300 passos) |

Escopo e limites: 200 agentes circulares parados, em grade com espaçamento de 3,0 e raio de colisão de 0,45; sem paredes, retângulos, limites do mundo ou zonas; 0 pares candidatos de 19.900 possíveis no último passo, portanto sem resolução de contatos. Mede só `PhysicsSystem.update`: não inclui rede neural, sensores, objetivos, memória, evolução nem renderização. Uma execução por versão, sem controle de temperatura ou de carga do aparelho. Serve para comparar versões do código, não como desempenho de jogo.

## Limites e controle

ExecutionBudget permite configurar max_population_steps, max_wall_seconds, max_workers, max_population_size, max_entities_per_world e max_memory_bytes por execução. O limite de memória é amostrado antes e depois de cada tick da população: Linux consulta RSS em /proc, Windows consulta Working Set e macOS usa o pico de RSS reportado pelo sistema. Ao exceder, a geração parcial não é avaliada nem reproduzida. Esse mecanismo é um teto operacional amostrado, não um limite rígido do sistema operacional: alocações transitórias dentro de um tick podem ultrapassar o valor antes da próxima amostragem. Plataformas sem medidor suportado recusam executar com max_memory_bytes configurado.

`hard_memory_limit_bytes` aplica um limite rígido pelo sistema operacional (`core/hard_memory_limit.py`), complementar ao teto amostrado: no Linux usa `RLIMIT_AS`, que limita o espaço de endereçamento **virtual** (não o RSS), exige valor acima da memória virtual atual do processo e é restaurado ao fim da execução; no Windows usa Job Object com `JOB_OBJECT_LIMIT_PROCESS_MEMORY` (memória commit), que não pode ser removido do processo atual; em macOS e demais plataformas a aplicação é recusada com `HardMemoryLimitUnavailable`. Alocações recusadas chegam como `MemoryError`; o `PopulationRunner` encerra a geração com `stop_reason="hard_memory_limit"`, sem avaliá-la nem reproduzi-la. Por limitar espaço virtual, o valor deve ter folga (threads, mmaps, bibliotecas). O caminho Windows foi escrito sem execução em Windows e a efetividade em Linux/Windows não foi medida. Os dados brutos não são removidos por política automática; o usuário mantém controle sobre retenção e backup.

## Plano de medição

A validação final deverá repetir a medição acima com agentes em movimento e executar neural_link_game.rendering.benchmarks (física + renderer) e neural_link_game.lab.benchmarks (somente física) e registrar:
- CPU, RAM máxima e tempo por geração em populações pequenas, médias e grandes (`neural_link_game.lab.episode_benchmarks` mede sensores + rede neural + motor por indivíduo; resultados em aparelho ainda não registrados);
- custo da broad phase e quantidade de pares candidatos;
- custo de renderização por quantidade de entidades;
- tamanho por episódio, geração, trace e snapshot;
- duração de backup e auditoria em bancos pequenos e grandes;
- comportamento ao atingir limites e ao restaurar um checkpoint.
