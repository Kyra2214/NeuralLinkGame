# Módulo 28 — Portão de interface no replay episódico

**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** `71cc15f81b0bace1fa9c5115d9262f1f820bb52a`
**Data:** 2026-12-08
**Problema:** G-1 (`consolidacao-04-integracao-manus-musa.md`, §1.4)
**Status:** RESOLVIDO

## Problema original

O relatório do módulo 07 afirma que o episódio "nunca reproduz registro sem
carimbo", mas o portão de interface não estava fiado no caminho episódico:

- Em `decide()` (`engine/episode.py:1569-1574`), a chamada episódica **não
  passava `interface_signature=`** (só a coletiva, `:1534`, com
  `interface_signature=self.observation_interface_signature()`).
- Nenhum código carimbava episódios com a assinatura:
  `EpisodicReplayPolicy.select_action` (`memory/decision.py:133`) lê
  `episode.get("interface_signature")` no nível superior do dicionário, mas
  `EpisodeMemoryRepository.search()` devolvia dicionários cujas chaves são
  as colunas da tabela — nenhuma `interface_signature`. O único carimbo
  existente era em registros de descoberta (`episode.py:2577`,
  `details["interface_signature"]`), que alimenta o caminho coletivo via
  `collective_memory.py:397-399`, não o episódico.
- Consequência: no caminho episódico o parâmetro caía no default `None` e
  `episode.get("interface_signature")` era sempre `None` — `None == None`
  passava sempre. O portão era **vazio**: episódios gravados sob qualquer
  interface (ou sem nenhuma) eram elegíveis a replay, exatamente o que o
  módulo 07 afirma impedir.
- Nenhum teste cobria `EpisodicReplayPolicy` com `interface_signature`:
  `tests/test_musa_interface_contracts.py:159-180` testa só
  `MemoryReplayPolicy`; `tests/test_replay_policies.py` não menciona a
  assinatura.
- Exposição real: o replay episódico é **ligado por padrão no coordenador**
  — `evolution/coordinator.py:83` (`memory_replay_enabled: bool = True`) e
  `:416-417` (instala `EpisodicReplayPolicy` quando habilitado). O executor
  A→B de referência desliga-o explicitamente
  (`examples/run_a_to_b_population.py:445`,
  `episode.episodic_replay_policy = None`) e o `CoreService` usa
  `memory_replay_enabled=False` (`service/core_service.py:956`), de modo
  que os fluxos gerenciado e A→B não estão expostos — mas qualquer uso
  direto do coordenador com o default está, e o faz sem nenhum teste que
  vigie o portão.

## Causa raiz

O mecanismo do portão (comparação de assinaturas em `select_action`) existia
nos dois caminhos, mas só o caminho coletivo era alimentado: a assinatura
nunca era gravada no episódio (nem no envelope `record_json`, nem numa
coluna do repositório) e nunca era passada na chamada episódica de
`decide()`. O portão comparava `None` com `None`.

## Reprodução (antes de corrigir)

Sonda `/tmp/m28_probe.py`. Antes de qualquer correção, os 3 checks estavam
**REPRODUZIDO**:

- **A:** `select_action` sem `interface_signature` reutiliza um episódio sem
  carimbo (o portão na política funciona com assinatura, mas ninguém a passa).
- **B:** `search()` devolve o episódio sem `interface_signature` no nível
  superior; o `record_json` gravado não carimba a assinatura.
- **C (fim a fim):** um `EpisodeRunner` com cérebro stub (ação neural
  `(0.0, 0.0)`), repositório com um episódio de sucesso sem carimbo e
  `EpisodicReplayPolicy(0.0)` — `decide()` devolve `(1.0, 0.0)`, a ação do
  episódio estrangeiro, em vez da ação neural.

Depois da correção: B e C estão **FECHADO** (o episódio vivido carimba o
envelope e a linha; `decide()` devolve a ação neural `(0.0, 0.0)` para o
episódio sem carimbo). O check A continua a reutilizar no nível cru da
política **por desenho**: é o comportamento legado preservado do módulo 07
(chamador legado sem assinatura + registro legado sem carimbo, `None ==
None`); o que mudou é o chamador — o episódio sempre fornece a sua
assinatura, por isso o caminho episódico nunca passa por A.

## Solução

Fiar a assinatura no caminho episódico (decide → registro → replay), com
uma única fonte: a assinatura da interface de observação do episódio no
momento do fim (`observation_interface_signature()` — sensores + contrato
de ação + blocos extras; não muda no meio do episódio).

1. **Gravação — `engine/recording.py`:** `EpisodeRecorder.finish()` ganha
   `interface_signature=None` (validado: texto não vazio ou None) e guarda-o
   em `self._interface_signature`; `to_dict()` inclui
   `"interface_signature"` no envelope (dentro de `payload`, como os outros
   campos do registro). Episódios terminados sem carimbo carimbam `None`
   (explícito: sem carimbo).
2. **Episódio — `engine/episode.py`:**
   - `_finish()` passa `interface_signature=self.observation_interface_signature()`
     a `recorder.finish(...)`.
   - `EpisodeResult` ganha o campo `interface_signature: str | None = None`
     (último, com default — construções posicionais existentes não mudam);
     `result()` preenche-o com a assinatura do episódio.
   - `decide()`: a chamada episódica passa
     `interface_signature=self.observation_interface_signature()` — o portão
     do módulo 07 passa a ser alimentado onde o coordenador o deixa ligado.
3. **Repositório — `persistence/experience_repository.py`:**
   - Esquema do banco v2 → v3: nova coluna `interface_signature TEXT` em
     `individual_episodes` (migração em `_ensure_schema`: v1 acrescenta
     `experiment_id` + `interface_signature`; v2 acrescenta
     `interface_signature`; linhas antigas ficam com NULL — legado sem
     carimbo, que o portão nunca reutiliza para um episódio com assinatura).
   - `save_episode` grava `getattr(result, "interface_signature", None)`
     (validado; resultados antigos sem o campo gravam NULL).
   - `search()` devolve a coluna no nível superior (SELECT *) — é ela que
     `EpisodicReplayPolicy.select_action` lê. `export_json()` também a
     inclui; `import_json()` aceita explicitamente as versões de exportação
     `{1, 2, 3}` (`_EXPORT_SCHEMA_VERSIONS` — antes era `{1,
     _SCHEMA_VERSION}`, e o salto de versão teria rejeitado exports v2) e
     preserva o carimbo no INSERT (`item.get("interface_signature")`; um
     export v2 importa como NULL).
4. **Comportamento legado (preservado, como no módulo 07):** episódios sem
   carimbo (NULL) nunca são reutilizados por um episódio com assinatura
   (o chamador `decide()` sempre fornece a sua); o chamador legado sem
   assinatura continua a reutilizar registros legados sem carimbo
   (`None == None`) no nível cru da política. O caminho coletivo não muda.

## Arquivos alterados

Produção (3):

- `src/neural_link_game/engine/recording.py` — carimbo no `finish()` /
  `to_dict()`.
- `src/neural_link_game/engine/episode.py` — campo em `EpisodeResult`,
  carimbo em `_finish()`/`result()`, assinatura na chamada episódica de
  `decide()`.
- `src/neural_link_game/persistence/experience_repository.py` — esquema v3,
  coluna em `save_episode`, versões de exportação em `import_json`,
  preservação do carimbo no import.

Testes (2):

- `tests/test_musa_episodic_replay_interface_gate.py` — novo, 16 testes.
- `tests/test_episode_memory_repository.py` — migração intencional: pins de
  versão actualizados (banco `2` → `3`, export `2` → `3`, documento
  incompatível `3` → `4`).

Relatório: `audit-notes/musa-comparative-findings-2026-12-08/module-28-episodic-replay-interface-gate.md` (este ficheiro).

## Testes novos (16, todos a passar)

`tests/test_musa_episodic_replay_interface_gate.py`:

- Política (5): assinatura igual reutiliza; assinatura estrangeira recusada;
  episódio legado sem carimbo recusado para chamador assinado; episódio
  legado reutilizado para chamador legado (comportamento antigo preservado,
  documentado); episódio assinado recusado para chamador legado.
- Gravação (3): episódio real vivido carrega a assinatura em `result()` e
  no `record_json` (payload); `finish()` valida assinatura em branco;
  `finish()` sem assinatura carimba `None`.
- Repositório (4): `search()` devolve a assinatura no nível superior;
  gravação sem o campo guarda NULL; gravação rejeita assinatura em branco;
  banco v2 artesanal migra para v3 (linhas antigas NULL, metadata em "3").
- Fim a fim — `decide()` (4): só a assinatura igual reutiliza (ação
  `(1.0, 0.0)`); assinatura estrangeira recusada (ação neural `(0.0, 0.0)`,
  `last_memory_decision is None`); episódio legado sem carimbo recusado;
  `query_episodic_memory()` devolve o carimbo a `decide()`.

## Testes executados

- Sonda `/tmp/m28_probe.py`: B e C FECHADO após a correção (A é o
  comportamento legado documentado, não a vulnerabilidade).
- Novo ficheiro: 16 passed.
- Ficheiros afectados: 185 passed (repositório, recorder, trajetória,
  replay, políticas, contratos).
- Suíte completa: **2.744 passed, 68 subtests passed, 0 falhas** (262.26s, execução final limpa).

## Descobertas durante a migração (registadas como parte do módulo)

1. **`_SCHEMA_VERSION` era partilhado entre o banco e o formato de
   exportação.** Ao subir o banco para v3, `import_json` (que aceitava
   `{1, _SCHEMA_VERSION}`) passou a rejeitar exports v2 — 10 testes
   falharam com "Formato de exportação episódica incompatível". Correção:
   `_EXPORT_SCHEMA_VERSIONS = frozenset({1, 2, 3})` explícito no import, e
   o export passa a emitir 3 (os episódios agora carregam a assinatura).
2. **O `record_json` é um envelope (`kind`/`payload`/`schema_version`).**
   A sonda inicial lia `interface_signature` no nível superior do documento
   descodificado e concluía (erradamente) que o carimbo faltava — ele está
   em `payload.interface_signature`, onde `to_dict()` o põe. Corrigida a
   sonda, não o código.

## Limitações restantes

- **O portão cru da política mantém o legado `None == None`.** Um chamador
  que não passe assinatura continua a reutilizar registros sem carimbo —
  é o contrato do módulo 07 para código antigo, e o episódio não é esse
  chamador. Se um dia o replay for ligado a outro chamador que não fornece
  assinatura, o portão volta a ser vazio nesse caminho — o teste
  `test_legacy_episode_still_replays_for_legacy_caller` documenta-o.
- **A assinatura não cobre o vocabulário de papéis cooperativos** (módulo
  07, §8): um codec com o mesmo formato mas vocabulário diferente passa na
  verificação; a troca de vocabulário é um acordo de população imposto pelo
  coordenador. Fora do âmbito deste módulo.
- **`lab/replay.py` não consulta o portão.** O replay de laboratório
  reproduz as ações gravadas directamente do `record_json`, sem passar por
  `EpisodicReplayPolicy`. O carimbo está no envelope para auditoria, mas a
  verificação de compatibilidade na ferramenta de replay não foi alterada —
  o âmbito da tarefa é o caminho `decide → registro → replay` da política.
- **A interface é amostrada no fim do episódio.** Se a interface mudasse a
  meio do episódio (hoje não muda: sensores, contrato de ação e blocos
  extras são fixos), o carimbo do fim não descreveria os primeiros passos.
- **Episódios históricos sem carimbo nunca mais são reutilizados pelo
  episódio.** É o comportamento seguro pretendido (módulo 07), não uma
  regressão: foram gravados sem identificação de interface.

## Tabela (actualização)

| Item | Antes | Depois |
|---|---|---|
| G-1 — portão de interface no replay episódico | CONFIRMADO | **RESOLVIDO** |
