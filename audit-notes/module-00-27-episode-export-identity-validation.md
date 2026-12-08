# Módulo 0.27 — validação de identidade na exportação episódica

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base:** `c85e087df7e89bc26fe710049a2fe0e8c2e30f42`  
**Escopo:** impedir que `EpisodeMemoryRepository.export_json()` exporte registros sem a validação de identidade já aplicada na busca e no ajuste tardio.

## Achado confirmado

`search()` chama `_validate_loaded_experiment()` em cada linha devolvida; `apply_discovery_reward()` valida antes de alterar um episódio. `export_json()` carregava as linhas diretamente do SQLite e serializava os campos sem validar `experiment_id`. Portanto, um repositório vinculado a A podia exportar linha adulterada/misturada de B, e uma linha legada sem identidade podia sair por uma rota que não respeitava `allow_legacy`.

## Correção

`export_json()` agora chama `_validate_loaded_experiment(item.get("experiment_id"))` para cada registro selecionado antes de decodificar os campos JSON e produzir o documento. O export continua somente leitura e não modifica banco ou registros.

- Registro de outro experimento é rejeitado sempre, inclusive quando `allow_legacy=True`.
- Registro sem `experiment_id` em repositório vinculado é rejeitado por padrão; com `allow_legacy=True`, permanece exportável e mantém o campo ausente.
- Repositórios standalone sem `experiment_id` continuam compatíveis e preservam o comportamento legado.
- Filtros de exportação continuam limitando o conjunto de registros selecionados; a validação incide sobre cada linha que efetivamente seria exportada.

## Testes e verificações

- Testes focados (`test_episode_memory_repository.py`, `test_core_service.py`, `test_event_envelope.py`): **89 passed**.
- Regressões adulteram linhas em banco temporário para testar mismatch, identidade ausente, persistência da permissão explícita de legado e continuidade da rejeição de outro namespace mesmo com essa permissão.
- Testes existentes mantêm cobertura de exportação standalone determinística, filtros e round-trip.
- Suíte completa: **2.314 passed, 33 subtests passed**.
- `python3 -m compileall -q src tests`: aprovado.
- `git diff --check`: aprovado.
- Nenhum banco ou histórico do projeto foi alterado.

## Limites e estado da Fase 0

A correção valida a identidade por linha na fronteira de exportação. Ela não valida o conteúdo interno/opaco de `record_json`, nem define migração de esquema para eventos internos; essa lacuna de envelope/importação permanece separada no achado integrado 0.23. **A Fase 0 continua aberta.**

**Próxima unidade sugerida:** auditar a validação estrutural e semântica do `record_json` nos caminhos de importação/exportação, incluindo compatibilidade com registros legados sem metadados e rejeição observável de versões/envelopes incompatíveis, sem ampliar para aceitação/aprendizagem da Fase 2.
