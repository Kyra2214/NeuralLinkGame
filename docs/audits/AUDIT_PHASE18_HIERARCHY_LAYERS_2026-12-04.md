# CP-116: hierarquia de entidades, camadas e referências

**Data:** 2026-12-04  
**Branch:** `main`  
**Base:** CP-115

## Implementação

- A lista plana foi substituída por árvore expansível: blocos sem grupo no nível raiz; grupos como nós com filhos; seleção de grupo em unidade.
- Camadas podem ser reordenadas sem mover blocos no espaço; a camada Principal permanece no topo.
- Exclusão de camada exige confirmação e move os blocos para Principal; a Principal não pode ser removida.
- Exclusão de blocos remapeia IDs de referências ainda válidas para os novos índices.
- Referências a entidades removidas são substituídas por sentinelas `__missing__:` em vez de apontarem silenciosamente para outro bloco.
- O inspetor da hierarquia mostra alerta e contagem de referências quebradas, incluindo pares de teletransportadores incompletos.
- O validador final da fase continua sendo a autoridade para rejeitar referências inválidas.

## Cobertura adicionada

- Testes JUnit para remapeamento de referências, marcação de alvos removidos, pares de teletransportadores incompletos e operações de camada.
- Contrato Python para árvore, reordenação, exclusão e avisos.
- Nenhum teste/build executado.

## Limites

- A hierarquia agrupa por `group_id`; ainda não há subgrupos arbitrários/aninhados.
- A exclusão de camada move os blocos para Principal; não há diálogo de escolha de destino.
- IDs de entidades continuam sendo derivados da ordem atual do bloco; exclusões são remapeadas, mas importações externas com referências inválidas continuam exigindo correção explícita.
- A camada Principal não pode ser reordenada nem excluída.

**Próximo submódulo:** ajuda contextual, documentação navegável e revisão final da Fase 18.
