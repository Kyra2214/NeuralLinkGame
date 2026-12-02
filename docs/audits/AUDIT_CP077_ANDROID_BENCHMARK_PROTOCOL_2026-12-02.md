# Auditoria CP-077: protocolo de benchmark Android

**Projeto:** NeuralLinkGame  
**Data:** 2026-12-02  
**Branch:** main  
**Estado:** protocolo documental preparado; medições físicas pendentes.

## Entrega

Foi criado o documento docs/ANDROID_BENCHMARK_PROTOCOL.md, com:

- matriz mínima de três classes de aparelhos (entrada, intermediário e alto desempenho);
- cenários controlados para forward da MLP, sensores/raios, física/colisões e geração completa;
- execução com tela apagada pelo serviço foreground e cenário de recuperação após encerramento do processo;
- 3 aquecimentos e pelo menos 10 medições por cenário;
- métricas P50/P95, throughput, duração da geração, PSS/RSS, consumo de bateria e estado térmico;
- critérios para selecionar hotspots e só então avaliar portabilidade Kotlin;
- critérios de segurança para ANR, checkpoint, orçamento e temperatura.

## Restrição de evidência

Nenhum aparelho físico foi medido nesta etapa. Não há resultados P50/P95, throughput, consumo ou ranking de hotspots. CP-077 permanece [~]: protocolo pronto, execução pendente. A implementação não deve afirmar que a MLP, raios ou física são gargalos antes da medição.

## Próximo passo

Quando houver aparelhos físicos disponíveis, executar a matriz e preencher evidências no protocolo. Somente hotspots comprovados e com contribuição material devem seguir para implementação Kotlin; manter Python como referência e exigir paridade numérica/determinismo por seed.
