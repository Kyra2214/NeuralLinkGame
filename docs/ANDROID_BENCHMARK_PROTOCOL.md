# Protocolo de benchmark Android NeuralLinkGame

**Estado:** protocolo preparado; nenhuma medição executada.  
**Data:** 2026-12-02  
**Dependência:** CP-076 (perfis adaptativos de recursos móveis).  
**Regra:** não alterar algoritmos nem portar hotspots antes de obter medições reproduzíveis em aparelhos reais.

## 1. Matriz mínima de aparelhos

Executar em pelo menos três classes físicas, sempre anotando modelo/SoC e versão Android:

| Classe | RAM física | Objetivo |
|---|---:|---|
| Entrada | 4 GB ou menor | verificar limites conservadores e estabilidade |
| Intermediário | 6–8 GB | calibrar perfil Equilibrado |
| Alto desempenho | 12 GB ou mais | identificar teto útil sem aquecimento excessivo |

Registrar também ABI, versão do app/commit, nível de API, estado da bateria, Battery Saver, espaço livre, temperatura térmica reportada pelo Android e se a tela está ligada ou apagada.

## 2. Cenários controlados

Usar a mesma fase versionada, mesma revisão, mesma semente e mesma configuração de simulação entre comparações. Não misturar resultados de fases com geometrias diferentes.

1. **MLP:** propagações forward repetidas com a mesma arquitetura e vetor de entrada; medir latência por chamada e throughput.
2. **Sensores/raios:** mesma posição, orientação, quantidade de raios e conjunto de obstáculos; medir tempo de observação por tick.
3. **Física/colisões:** mesma população, entidades e cenário; medir tempo por passo físico e custo de resolução de contatos.
4. **Geração completa:** executar população e fase idênticas, com os perfis Econômico, Equilibrado e Desempenho; medir duração total, passos da população, indivíduos/segundo e memória de pico.
5. **Segundo plano:** repetir uma geração com tela apagada e serviço foreground ativo; observar wake lock, notificação, consumo de bateria e estado térmico.
6. **Recuperação:** encerrar o processo durante uma geração e confirmar que a retomada começa no último checkpoint íntegro, sem contar a geração parcial como concluída.

## 3. Procedimento

- Fazer 3 execuções de aquecimento não contabilizadas por cenário.
- Fazer pelo menos 10 execuções medidas, sem alterar a semente/fase/configuração entre comparações.
- Alternar a ordem dos perfis para reduzir viés por temperatura acumulada.
- Deixar o aparelho retornar a uma condição térmica estável entre lotes.
- Não executar carregando em um lote e desconectado no outro; registrar a condição e manter igual.
- Registrar P50, P95, mínimo e máximo de latência; duração de geração; throughput; PSS/RSS disponível; limite de memória aplicado; temperatura térmica antes/depois; variação de bateria.
- Anotar falhas, orçamento excedido, ANR, encerramento pelo sistema e recuperação.

## 4. Critérios para escolher hotspots

Um hotspot só pode ser candidato a Kotlin quando:

- aparecer de forma consistente no P95 em mais de uma execução;
- representar parcela material do tempo total (meta inicial: pelo menos 15%);
- não for dominado por I/O, serialização, persistência ou espera do sistema;
- houver benchmark isolado e benchmark ponta a ponta;
- for possível definir paridade numérica, determinismo por seed e contrato de fallback Python.

Prioridade de medição: forward da MLP, sensores/raios, física/colisões e ciclo completo da geração. Não presumir que a MLP seja o gargalo antes de medir.

## 5. Segurança e aceitação

- Nenhum cenário pode ultrapassar silenciosamente o ExecutionBudget; exceder um limite deve impedir avaliação/reprodução parcial.
- Não aceitar ANR, corrupção de fase/experimento, perda do último checkpoint íntegro ou duplicação de geração.
- Não aceitar estado térmico severo sustentado como comportamento normal do perfil Desempenho.
- O serviço deve liberar o PARTIAL_WAKE_LOCK ao terminar/parar.
- Validar a recuperação com tela apagada e após encerramento do processo, distinguindo encerramento pelo sistema de force-stop explícito do usuário.
- Os perfis só deixam de ser heurísticos depois de calibração nas três classes de aparelho.

## 6. Planilha de evidências por execução

Registrar uma linha por cenário/perfil/aparelho com:

- aparelho, SoC, RAM, ABI, Android/API e commit;
- cenário, fase/revisão, seed, população, passos por episódio e perfil efetivo;
- max_workers, max_population_steps, max_wall_seconds, max_memory_bytes;
- P50/P95 de latência, duração de geração, passos e indivíduos/segundo;
- PSS/RSS inicial/final/pico, temperatura térmica inicial/final e bateria inicial/final;
- status, stop_reason, orçamento excedido, checkpoint restaurado e observações.

**Nenhuma linha de resultado foi preenchida nesta auditoria:** não há acesso a um aparelho físico de benchmark nesta etapa.
