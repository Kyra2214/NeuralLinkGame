# Módulo 0.28 — validação do envelope interno de `record_json`

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base:** `75854aec33f944a196fc02e2d371f97b2a24a228`  
**Escopo:** auditar e validar o JSON interno de registros episódicos nas fronteiras de importação e exportação, sem alterar a política de persistência direta nem introduzir interpretação/aprendizagem.

## Achado confirmado

`EpisodeMemoryRepository.import_json()` validava o documento externo e as colunas episódicas obrigatórias, mas copiava `record_json` sem verificar sequer se era JSON válido. `export_json()` também serializava o campo interno como opaco. Isso permitia importar/exportar envelope `episode_record` com versão não suportada, payload malformado ou metadados de episódio/indivíduo/fase em conflito com a linha externa. `EpisodeRecorder` já produz envelopes versionados através de `encode_document("episode_record", 1, payload)`, e o contrato de replay suporta a versão 1.

## Correção

Foi introduzida validação local, chamada tanto por `import_json()` quanto por `export_json()`:

- O conteúdo deve ser texto com JSON estrito cuja raiz seja um objeto. JSON sintaticamente inválido, constantes não padronizadas (`NaN`/`Infinity`) e raízes que não sejam objetos são recusados.
- Objetos legados sem marcador `kind` permanecem opacos e são preservados sem reescrita, desde que sejam objetos JSON válidos. Isso mantém os casos históricos/standalone usados pelo repositório, incluindo `{}` e objetos de extensão.
- Quando `kind` está presente, só se aceita `episode_record`, schema version inteiro 1 e `payload` objeto. `metadata` e os contêineres conhecidos (`events`, `observations`, `actions`, `network_traces`, `trajectory`, `individual_state`), quando presentes, precisam ter estrutura de objeto/lista esperada; elementos de listas conhecidas precisam ser objetos.
- Os campos de identidade presentes em `payload.metadata` (`episode_id`, `individual_id`, `phase_id`, `phase_version`) são comparados às colunas correspondentes da linha. Campos ausentes/nulos continuam permitidos em envelopes legados incompletos; divergências ou tipos inválidos são recusados.
- Campos adicionais do envelope/payload continuam sem reescrita ou descarte. O import mantém sua transação atômica: um registro inválido reverte também os registros válidos inseridos anteriormente na mesma importação.

## Testes e verificações

- Testes focados em `tests/test_episode_memory_repository.py` e `tests/test_event_envelope.py`: **85 passed**.
- Regressões cobrem JSON malformado/não estrito, raiz inválida, kind/versão/payload incompatíveis, contêiner estruturalmente inválido, conflito de cada identidade comparável, atomicidade da importação, rejeição na exportação, preservação de objeto opaco legado e envelope `episode_record` legado sem metadata.
- Suíte completa: **2.331 passed, 33 subtests passed**.
- `python3 -m py_compile src/neural_link_game/persistence/experience_repository.py tests/test_episode_memory_repository.py`: aprovado.
- `git diff --check`: aprovado.
- Nenhum banco ou histórico de experimento existente foi alterado; regressões usam bancos temporários.

## Limites e estado da Fase 0

A unidade valida a forma externa do envelope episódico e a consistência dos identificadores disponíveis, sem validar profundamente o esquema de cada evento/ação nem descartar conteúdo desconhecido. A persistência direta (`save_episode`) e ajustes tardios permanecem inalterados; registros malformados já presentes só são recusados quando atravessam importação/exportação. Envelopes sem `kind` são mantidos como compatibilidade opaca, não como prova de conformidade universal. A Fase 0 continua aberta, pois o relatório integrado 0.23 mantém outras lacunas fundamentais e esta unidade não demonstra validação universal downstream.

**Próxima unidade:** verificar o estado remoto e, após o push, continuar a próxima lacuna comprovada do portão integrado com escopo isolado. Não implementar aceitação, incorporação cognitiva ou aprendizagem da Fase 2.
