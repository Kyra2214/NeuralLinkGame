# Módulo 0.18 — identidade e proveniência de snapshots e checkpoints

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** implementar o contrato mínimo de identidade/proveniência para snapshots individuais e checkpoints populacionais, sem antecipar o ciclo individual da Fase 2.

## Resultado

O contrato foi implementado de forma aditiva e compatível:

- `IndividualSnapshot` agora pode carregar `experiment_id`, `namespace` e `provenance`.
- `IndividualSnapshot.capture()` aceita esses campos sem alterar os chamadores legados.
- `FileIndividualRepository` pode ser vinculado a `experiment_id` e `namespace` e rejeita mismatches.
- `FileGenerationCheckpointRepository` pode ser vinculado ao `experiment_id` canônico do experimento.
- Checkpoints novos persistem `experiment_id` e uma proveniência mínima do produtor.
- Checkpoints vinculados rejeitam documentos de outro experimento antes da restauração.
- Dados legados sem identidade não são promovidos silenciosamente: só são aceitos quando o chamador escolhe explicitamente `allow_legacy=True`.
- O `CoreService` cria o repositório de checkpoints com o `experiment_id` da sessão e habilita somente a compatibilidade explícita necessária para retomada de históricos antigos.

## Origem canônica

No fluxo gerenciado, a origem canônica é o `experiment_id` da sessão/coordenador, que também determina `runs/<experiment_id>/`. O serviço injeta essa identidade ao construir `FileGenerationCheckpointRepository`. O diretório continua sendo exclusivo por experimento, mas a identidade agora também está no envelope do checkpoint e é verificada na leitura.

Snapshots standalone permanecem opcionais por compatibilidade: o produtor que conhece o experimento deve fornecer `experiment_id`, `namespace` e, quando aplicável, proveniência. Um repositório pode exigir esses campos; documentos antigos só podem ser lidos com `allow_legacy=True` explícito.

## Compatibilidade e limites

A migração é aditiva e não modifica bancos ou históricos existentes. Checkpoints e snapshots legados continuam representáveis, mas sua ausência de identidade não é tratada como prova de pertencimento ao experimento atual. O modo legado permite recuperação operacional, porém deixa a limitação explícita ao chamador.

Este módulo não implementa:

- o ciclo de exame, aceitação, rejeição, adiamento, incorporação e uso de conhecimento da Fase 2;
- a política vinculante de acesso para impedir orientação de B por APIs genéricas;
- a exigência universal de contexto em todo produtor genérico de eventos;
- um envelope universal já aplicado a todas as tabelas persistentes heterogêneas;
- atomicidade distribuída entre todos os arquivos de um experimento.

Essas lacunas permanecem abertas no portão da Fase 0 e serão tratadas em unidades separadas.

## Testes e verificações

Regressões adicionadas em `tests/test_persistence_evolution_gaps.py` cobrem:

1. round-trip de snapshot com identidade, namespace e proveniência;
2. rejeição de snapshot de outro `experiment_id`;
3. rejeição de snapshot legado sem autorização explícita;
4. leitura de snapshot legado com `allow_legacy=True`;
5. persistência de identidade e proveniência no checkpoint;
6. rejeição de checkpoint de outro experimento;
7. rejeição de checkpoint legado sem autorização;
8. recuperação explícita de checkpoint legado.

Resultados:

- testes focados: **47 passed**;
- suíte completa: **2.297 passed, 33 subtests passed** em 73,98 s;
- `compileall`: aprovado;
- `git diff --check`: aprovado.

## Estado do portão da Fase 0

A Fase 0 permanece aberta. Este módulo resolve a lacuna específica de identidade/proveniência em snapshots e checkpoints, mas não demonstra ainda os cinco contratos fundamentais em todos os fluxos reais. A próxima unidade deve tratar contexto obrigatório e classificação nos produtores genéricos, sem introduzir estados de aceitação da Fase 2.
