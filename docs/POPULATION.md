# População e execução de indivíduos

## Modelo

`Population` reúne `PopulationMember` independentes. Cada membro possui:
- identidade estável;
- brain_id próprio e rede neural independente;
- EpisodeRunner e World próprios;
- geração, lista de progenitores e histórico de episódios;
- estado de eliminação reservado ao ciclo de seleção.

A fábrica rejeita IDs de população inválidos e dimensões neurais incompatíveis com os sensores. O padrão é dez indivíduos, conforme a referência inicial do projeto. Cada membro também registra geração, progenitores, histórico de episódios e flag de eliminação.

## Seeds e condições comparáveis

Todos os membros recebem a mesma fase, revisão, configuração temporal e seed de simulação. A inicialização dos cérebros usa seeds distintas e determinísticas: `population_seed + índice`. Assim, o cenário parte de condições comparáveis, enquanto cada cérebro começa com parâmetros independentes.

## Execução

`PopulationRunner.step_all()` avança um passo de cada episódio ativo, em ordem estável. Cada indivíduo tem seu próprio mundo, eventos, objetivos, física, score e buffer de experiência.

`run_batch()` executa até todos os episódios terminarem ou atingir o limite opcional de passos da população. Pode usar execução sequencial ou um pool de threads reutilizado e encerrado com segurança. O número padrão de workers é limitado a quatro e nunca excede o tamanho da população; o limite por episódio e o teto opcional de passos da população restringem o trabalho. Cada episódio também respeita `max_steps_per_episode`.

A execução paralela por threads é opcional. A simulação lockstep sequencial é o caminho determinístico de referência; threads não compartilham o estado dos mundos.

## Visualização

`PopulationViewer` cria uma grade de painéis, um por indivíduo, e avança todos em lockstep. Mostra status, tick, score, passos, distância, colisões, histórico e geração. Clicar em um painel seleciona/destaca aquele indivíduo. Os estados ativo, concluído, falhou, morto, timeout e eliminado são distinguidos no modelo/contadores.

Teclas:
- SPACE: pausar/continuar;
- seta direita: avançar um passo quando pausado;
- R: reiniciar os episódios mantendo os cérebros atuais.

## Uso

Abrir uma população visual a partir de uma fase salva:

```bash
python -m neural_link_game.rendering.population_cli \
  --project-dir . --phase-id ID_DA_FASE --population-size 10 --seed 0
```

Adicionar `--parallel` para avançar episódios em threads.

Execução headless por código:

```python
population = PopulationFactory().create(
    phase,
    population_size=10,
    seed=0,
)
summary = PopulationRunner(population).run_batch(parallel=True)
```

## Limites atuais

- A geração inicial não tem progenitores; parent_ids está vazio. A reprodução e o preenchimento da árvore genealógica entram na Fase 14.
- A flag de eliminação e os contadores existem, mas a regra que elimina membros será definida no sistema de seleção.
- O histórico fica na memória da sessão; checkpoints persistentes da população ainda precisam ser implementados.
- Não existe evolução automática ainda: cada cérebro é independente, mas não sofre mutação ou cruzamento nesta fase.
- UI e execução paralela ainda não foram testadas; validação permanece reservada para a etapa final.
