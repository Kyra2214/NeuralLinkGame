# Implementação dos achados da auditoria comparativa — Resumo final

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** `004c4e9a` (HEAD da branch do Manus `fix/key-door-chat-stall-audit-2026-12-07` no início do trabalho; sem avanço verificado até o push final)
**Relatório comparativo:** `RELATORIO-FINAL-AUDITORIA-COMPARATIVA.md` (nesta pasta)
**Relatórios por módulo (na branch):** `audit-notes/musa-comparative-findings-2026-12-08/module-01-*.md` … `module-38-*.md`

## Commits (13 — pushes únicos finais nos módulos 01–13, conforme mudança de plano do usuário; a partir do módulo 14, push por módulo, conforme a missão de fechamento integral; módulos 21–29, push por módulo, conforme a missão de consolidação)

| Commit | Conteúdo |
|---|---|
| `2746e354378a81285de04bb6f7c41196441d5ea2` | Módulo 01 — sanitização coletiva unificada por classe de acesso |
| `f9b3c97a9e09a410995fcb6de72110065d78f0b8` | Módulos 02–08 — `pending_rewards`, phase-solution, célula-objetivo, penalizações de caminho, `AccessClass` efetiva, contratos de interface, comunicação cooperativa |
| `824aa6a462f0d2496432f6d89e1bccabf2d1db3a` | Preenchimento do SHA `f9b3c97a…` nos relatórios dos módulos 02–08 (uma linha por relatório) |
| `077d22ed071a8b4b5d7b8e0d5d83defed242ba96` | Módulos 09–12 — INDIVIDUAL com falha segura, verificação de conteúdo do EventBus, representações espaciais alternativas, segredo semântico cooperativo |
| `08bc95e8eb117bb21434180b6a9b8e4528b6f260` | Módulo 13 — redação do payload secreto no journal do EventBus (recusas só metadados, snapshot com exclusão, restore sem ressurreição) |
| `499e1166fbb8891ef34024846a905d0dd23bf2d5` | Preenchimento do SHA `08bc95e8…` no relatório do módulo 13 (uma linha) |
| `75617c1c7eef0c0d3b2af305225929f965263c10` | Módulo 14 — redação de conteúdo secreto em mensagens de erro do EventBus (mensagem estruturada só de metadados; `str(exc)` nunca entra em registro; `handler_name` sem `repr`) |
| `45b8ae063ce93839fbd4759eeb7bb2cf9a26f965` | Módulo 15 — fila de retry do EventBus (repr e `to_dict()` redigidos, re-assinatura atualiza a autorização, retenção limitada com registro de descarte) |
| `a4cc42b7f0ddf07e49e2544e63e397a410558daf` | Módulo 16 — EpisodeRecorder (eventos gravados pela visão redigida por metade; leitura de arquivos legados restrita e marcada; esquema do registro v2) |
| `5391e53019027e7683314e9b26fc9c606925b087` | Módulo 17 — `World.recent_events` com autorização no ponto de acesso (visão redigida por padrão; `recent_events_for(allowed_access)`; leitores legítimos com autorização declarada) |
| `79b65ba05044c6fac7d1a5b89506d82ea097a66b` | Módulo 18 — `dispatch_pending()` devolve a visão autorizada do chamador (padrão fechado; `dispatch_pending_for()`; ramo `step_limit` com `_EVALUATOR_ACCESS`) |
| `d1e16a080b0b1533c3b8051419aafc45f033fb75` | Módulo 19 — identificadores do envelope: classificação explícita por valor, redação de identificadores na visão legível, classe efetiva (conteúdo ∪ envelope) na entrega, retenção e restauração |
| `8d63a5e4ff16ae65c6c6c0b944699dd5b42caf51` | Módulo 20 — auditoria de todas as fronteiras de dados: acesso a entidades com autorização declarada (`entities`/`get_entity()`/`get_transform()` fechados por padrão), identificadores de payload classificados por valor (regra 9) |
| `ceaa3fd62279153d8faa86dc2c84a9c9516f1880` | Módulo 21 — classificação de conteúdo consistente entre envelope e payload (coordenadas em texto/nome/proveniência, pares repartidos, ticks monótonos; `discovery_id` opaco) |
| `000991fdecc4317d3ac562400df105c1f38ee8ba` | Módulo 22 — endurecimento estrutural do canal cooperativo (faixa [−1, 1] imposta, gate com tick/ordem e correlação conjunta) |
| `28f4795cffa4d1d8cebbfc253d16224056bdda94` | Módulo 23 — autorização não-autodeclarada nos pontos de acesso total (capability do avaliador em subscribe/dispatch/assinatura) |
| `5a9c2ec462be20545785bf3bc7881830018204fe` | Módulo 24 — visibilidade por envelope em leitura coletiva (read_all_messages com reader_id, snapshot cooperativo por destinatário) |
| `98336e324f0fcc0392c6fb0721a57952457ecb39` | Módulo 25 — trajetória, estado final e repositórios legados de episódios (redação do ponto final/posição final em episódios vencidos) |
| `56796c2e2386fd4c338b085343767e3b491fdf62` | Módulo 26 — vitória e herança por eliminação (tick fora da consequência, claim sem discovery_id, get_known_cells com leitor, features do mapa quantizadas) |
| `12e9799abe510587e13d40d3e754c4ad11574652` | Módulo 27 — vínculo de persistência e recuperação a experimento/mapa (snapshot com carimbo, journal vinculado ao bus, repositórios sem escopo falham fechados, recipient_id no envelope) |
| `71cc15f81b0bace1fa9c5115d9262f1f820bb52a` | Módulo 28 — portão de interface no replay episódico (assinatura carimbada no registro e na coluna, decide() alimenta o portão) |
| `ad538b5ef4d343f18f51dab71a228e65ccdfd4c3` | Módulo 29 — World.snapshot() redigido por padrão (snapshot_for integral só para o avaliador) e retenção em memória delimitada (C3/C4) |
| `f020cf924df9aec549b539f7e4bd4cfc43cd4d05` | Módulo 33 — CollectiveMemory.search()/export_json() brutos exigem a capability do avaliador (C-NV1 CONFIRMADO e corrigido; `knowledge_version` continua só-hash; laboratório apresenta a sua capability) |
| `217e01805739169b4b3653838421f8a71bc528b5` | Módulo 34 — checkpoint legado sem experiment_id recusado em produção; adoção explícita com carimbo (N1 CONFIRMADO e corrigido; list_checkpoints() já não quebra com legados) |
| `754beca990e760f016614d76def9df4dce37357e` | Módulo 30 — A-NV1 REFUTADO (cérebro real não aprende o codebook de peso constante sem B na entrada); correção do falso positivo do gate do módulo 22 (senders=) |
| `213e56c2114696579e6e5844b451a70eba0cf673` | Módulo 31 — B-NV1 REFUTADO (agregados neutros, sem gradiente para B) |
| `2be612584f66ba1928a6a4f95f02a4edaafac4c1` | Módulo 32 — B-NV2 REFUTADO como ameaça mediada (canal existe como capacidade, produtor honesto não o usa) |
| `a preencher no push final` | Módulos 35–38 — N2 CONFIRMADO e corrigido (experiência de episódios vencidos redigida na leitura); N3 CONFIRMADO (latente, sem escopo) e corrigido (escopo obrigatório na CollectiveMemory); N4 REFUTADO (sem gradiente para B no mapa 400×400); módulo 38 (teto do registo de descartes + migração não destrutiva de legados + residuais documentados) — UM ÚNICO push final com tudo (mudança de plano do usuário, 2026-12-08) |
| `b7dc9c601f551f3cfb953aa9a0d355dab07f0856` | Preenchimento dos SHAs nos relatórios dos módulos 21–29 (push complementar único, só documentação) |

O plano original era um push por módulo. O usuário mudou o plano em
2026-12-08: implementar todos os módulos localmente e fazer **um único
push no final**. O push do módulo 01 já tinha sido concluído quando a
mudança chegou, por isso o push final contém só os módulos 02–08
(55 arquivos). Não foi aberto PR e não houve merge. `main` não foi
alterada; a branch do Manus não foi alterada.

## Módulos concluídos

| Módulo | Achado | Solução (uma linha) | Testes novos |
|---|---|---|---|
| 01 (A) | Sanitização da memória coletiva por nomes, com listas divergentes | Ponto único de decisão (`memory/access_policy.py`): denylist unificada + allowlist pública + default-deny; os dois sanitizadores antigos delegam a ele | 25 |
| 02 (B) | `pending_rewards()` devolvia o payload bruto (state/action/cell/goal_distance/next_observation) | Retorno sanitizado no ponto de acesso; payload completo só no banco (arquivo de auditoria); o log de recompensas tardias não carrega mais a célula | 6 |
| 03 (C) | `next_observation` da vitória gravado na consequência `phase-solution` | Origem removida no `EpisodeRunner`; guarda de fronteira em `report_discovery` descarta `next_observation` de qualquer produtor futuro | 2 |
| 04 (D) | Célula-objetivo registrada como visita comum e herdada | Células secretas definidas genericamente pelos alvos dos objetivos da fase: visita não registrada, descoberta suprimida, herança filtrada, aceite de oferta recusado | 5 |
| 05 (E) | `apply_progress_feedback` (±1 por distância a B) e `report_wrong_path` (−1 por "caminho errado") latentes | Remoção, não trava por exceção: os dois métodos foram removidos e `consume` ignora eventos `path.wrong`/`progress.feedback` | 4 |
| 06 (F) | `AccessClass` só rótulo — nenhum consumidor filtrava | `EventBus` fail-closed por padrão (só PUBLIC sem declaração explícita); `ScoreTracker.consume` projeta payloads para campos contábeis; import/snapshot já validados e só verificados | 7 |
| 07 (G) | `InterfaceContract` só consultado em snapshots | Interface carregada e comparada por assinatura (sha256) em `attach_brain`, `observe()`, `expand_brain`, snapshots e replay; cérebro sem interface recusado salvo flag explícito | 11 |
| 08 (H) | Payload cooperativo opaco — contrato só versão/largura/texto livre | Contrato obrigatório com uma dimensão declarada por float; rótulos que denotam segredo recusados; igualdade exata no encode; features de oferta de mapa pulam célula secreta | 9 |
| 09 | `AccessClass.INDIVIDUAL` atravessava `sanitize_for_agent()` (fora de `_RESTRICTED_CLASSES`); marcador de classe desconhecido/inválido falhava aberto para PUBLIC | Decisão única de entrega `is_deliverable()` (classe + dono); INDIVIDUAL só entregue quando `owner_id == recipient_id`, sem contexto bloqueia; marcador inválido descarta o dicionário inteiro e classifica como `MISSION_SECRET` em `sanitize_for_agent()`, `classify_field()` e `classify_payload()`; `world_knowledge` passa a usar a decisão única | 17 |
| 10 | EventBus confiava na classificação declarada pelo produtor — nenhum teste de conteúdo na entrega | `_deliver` classifica o conteúdo com `classify_payload()` (reuso, sem segunda classificação) e recusa quando a classe do conteúdo excede o teto do handler; recusa silenciosa, registrada no journal como `ContentRefused`, distinguível de erro de handler | 14 |
| 11 | `_payload_cell_is_secret()` só reconhecia `payload["cell"]["x"]/["y"]`; `block_id "7:200"` atravessava o sanitizador; `knowledge_key` com coordenadas idem | Extração única de coordenadas (`block_id "x:y"`, `knowledge_key`, cell como lista/tupla/string, aninhado) usada pelo filtro de herança e pelo semeamento do mapa individual; sanitizador trata valor `"x:y"` sob chave espacial como coordenada e descarta `knowledge_key` coordenada; `"12:30"` em texto livre não é redigido | 15 |
| 12 | Rótulo `cooperative_signal_0` não prova segredo semântico — esteganografia aprendida estaticamente indecidível | Gate comportamental de correlação (B em 8 posições × 2 seeds, 384 amostras; adversário linear detectado com \|r\| = 1,0) + quantização do canal na grade 0,05 (~5,4 bits/float), vinculada ao contrato | 10 |
| 13 | Journal do EventBus vazava o payload secreto: recusa guardava o WorldEvent inteiro, `content_refusals` o expunha, `failures_snapshot()` o serializava e o restore o ressuscitava (módulo 10 PARCIAL por isso); o journal de falhas de handler idem | Recusas SÓ METADADOS (`ContentRefusal`, sem campo de evento); `.failures` e retorno de `retry_failed()` devolvem visões redigidas por metade; snapshot exclui falhas de conteúdo não-PUBLIC (`excluded_secret_failures`) e o restore descarta payload secreto inclusive de snapshots legados | 12 |
| 14 | `DispatchFailure.error_message` recebia `str(exc)` direto: exceção de handler com coordenadas/payload secreto vazava por `.failures`, `to_dict()`, snapshot, restore e retorno do retry — a afirmação do módulo 13 era falsa por esse caminho; `repr(handler)` também podia incorporar estado secreto | Mensagem de erro estruturada só de metadados confiáveis (tipo da exceção, handler por `__qualname__` sem `repr`, evento, sequência, tick, classes declarada/de conteúdo); `str(exc)` nunca entra em registro; redação por metade no evento; restore fail-closed reconstrói a mensagem a partir dos metadados (snapshots legados não ressuscitam o segredo). Redigir o texto foi rejeitado com contraexemplo: as regras de texto do módulo 01 não cobrem `"goal_distance 307"` nem `"137 211"` | 11 |
| 15 | Fila interna de retry do EventBus: `__repr__` de `WorldEvent`/`DispatchFailure` e `DispatchFailure.to_dict()` expunham o payload secreto; re-assinatura com conjunto menor era ignorada (o retry entregava o segredo com o conjunto antigo); falha secreta retida sem limite (sem teto de tentativas; sem handler, sumia sem registro; autorização declarada perdida sumia silenciosamente) | Repr e `to_dict()` redigidos por metade; `subscribe` atualiza o conjunto na re-assinatura (a declaração mais recente é a autorização vigente); autorização reavaliada a cada tentativa; retenção de conteúdo não-PUBLIC limitada — descarte com registro SÓ METADADOS (`SecretFailureDrop`: handler ausente, autorização perdida, 3 tentativas falhadas); falha PUBLIC sem handler fica retida e continua retryável; restore descarta artefato de redação (`{"redacted": True}`) | 15 |
| 16 | EpisodeRecorder guardava envelopes completos no arquivo de auditoria (`recording.py:51,186–189`): evento PUBLIC declarado com `goal_distance`/célula de B ia inteiro para o JSON, o SQLite e o HTML do observatório | Redação por metade na escrita (visão redigida pública `redacted_event()`, mesma política do journal, módulos 13/15; fronteira é a classe do CONTEÚDO); esquema do registro v2; leitura canônica `load_episode_record()` redige arquivos legados (v1) e os marca (`legacy_unredacted`); `read_episode` e `load_life_history` ligados à política; replay e importação aceitam v1+v2; arquivos antigos não reescritos | 18 |
| 17 | `World.recent_events` (e retornos de `finish_step`/`step`/`dispatch_reported_events`) devolviam WorldEvents inteiros a qualquer leitor direto | Visão redigida por metade por padrão (só conteúdo PUBLIC); regra de entrega do EventBus exposta como `authorized_event_view()`; `recent_events_for(allowed_access)` para leitores declarados — runner/objetivos/cenário com o conjunto completo (avaliador), `ContactSensor` com o mínimo `{RESTRICTED, MISSION_SECRET}` (conteúdo de `collision.resolved` é MISSION_SECRET pelo vetor `"normal"`); `WorldPort.recent_events_for()` no contrato | 13 |
| 18 | `dispatch_pending()` devolvia os WorldEvents inteiros a qualquer chamador do barramento — bypass em processo da regra de entrega (módulos 06/10) | Retorno com a visão autorizada por padrão (só conteúdo PUBLIC; `authorized_event_view()` reutilizada); `dispatch_pending_for(allowed_access)`; despacho interno completo `_dispatch_pending_full()` só para `World` (`_recent_events`); ramo `step_limit` do runner declara `_EVALUATOR_ACCESS`; entrega aos handlers inalterada | 18 |
| 19 | Identificadores do envelope (`experiment_id`, `episode_id`, `actor_id`, `target_id`, `decision_id`, `action_id`, `provenance`) não eram classificados — um identificador que codificasse B atravessava todas as fronteiras fechadas para o payload (visão, repr, journal, gravação, entrega) | Classificação explícita por valor (`classify_identifier()` — reuso dos parsers do módulo 11, da varredura do módulo 01 e da denotação do módulo 08); redação de identificadores na visão legível (`None`/marcador `"[redacted]"`); classe efetiva (conteúdo ∪ envelope) na entrega, retenção e restauração; leitura de legados redige identificadores (`redact_recorded_event()`) | 23 |
| 20 | `entities`/`get_entity()`/`get_transform()` expunham B sem autorização (a exclusão era só por sensor); identificadores de payload (`entity_id: "goal"`) continuavam PUBLIC | Acesso a entidades com autorização declarada (`entities` fechada por padrão, variantes `_for`, `WorldPort` estendido; avaliador migrado com `_EVALUATOR_ACCESS`); regra 9 — identificadores de payload classificados por valor sob chaves de identidade (`classify_identifier`); auditoria de todas as fronteiras (eventos desconhecidos sob a mesma política, memória coletiva indireta, mapas/herança, export/import, recuperação) | 49 |
| 21 | A mesma string `"spatial-cell:map:1:137:211"` era MISSION_SECRET no envelope mas PUBLIC em `discovery_id`/`note`/`text` do payload; escalares repartidos `{"u":137,"v":211}` e agregados `{"avg_x":137.0,"avg_y":211.0}` passavam; nomes de eventos (`cell.137.211.entered`) e provenance (`maps/137/211`, `137 211`, `sector-137-211`) em claro; ticks arbitrários verbatim | UMA classificação reutilizada (`memory/access_policy.py`): detecção de coordenadas estendida a todos os campos de texto/nome/proveniência e a pares repartidos em campos irmãos; `discovery_id` classificado por valor; nomes de evento com coordenadas recusados no `publish`; tick monótono por bus; produtor validado emite referência opaca (`discovery-ref:<digest>` + `discovery_kind`) | 21 |
| 22 | Gate de correlação do módulo 12 cego a códigos XOR/paridade de peso constante (136 amostras, max \|r\| = 3,9e-18), com repetição 3× e espalhamento em 2 dims (receptor decodifica a célula exata, 17/17); canal de ordem/tempo invisível ao gate; grade 0,05 = 5,36 bits/float (célula exata em 2 mensagens); faixa não limitada | Faixa [−1, 1] imposta no canal (`clip_cooperative_payload`, antes da quantização, no `TeamMessage` e no codec); gate estendido com `tick_conditioned_spread` (limiar 0,05) e `max_joint_correlation` (limiar 0,30); grade 0,05 mantida (reduzi-la quebraria valores legítimos) — capacidade residual documentada; esteganografia adaptativa declarada indecidível | 14 |
| 23 | `_dispatch_pending_full()` devolvia o evento secreto integral a qualquer detentor do bus; `subscribe(allowed_access=FULL)` auto-autorizava; sensores com o World real podiam chamar `recent_events_for(FULL)`; qualquer produtor assinava DEBUG/MISSION_SECRET | Capability do avaliador (`EvaluatorAuthorization`, selada, sobrevive a copy/pickle) exigida nos pontos de acesso total: subscribe com classe acima de PUBLIC, `_dispatch_pending_full`, assinatura de classe restrita; autorização revalidada a cada entrega/retry; `World`/`EpisodeRunner`/`LiveRun`/`CoreService` apresentam a sua própria; `collision.resolved` dividido por metades (participantes PUBLIC, geometria na consequência) | 18 |
| 24 | `read_all_messages` lia tudo sem identidade (terceiro lia mensagens INDIVIDUAL alheias e linha legada MISSION_SECRET); `TeamCommunicationBus.snapshot()`/`_messages` expunham todos os payloads sem filtro por destinatário | Leitura coletiva e snapshot cooperativo respeitam a visibilidade por envelope (a mesma decisão única de entrega do módulo 09, reutilizada): `read_all_messages` exige `reader_id`; `snapshot()` sem destinatário devolve só metadados; variante interna sem filtro só para o arquivador durável | 10 |
| 25 | Registro canónico de episódio vencido expunha B exato (`trajectory[-1]` e `individual_state.final.position` = objetivo); `load_episode_record` não tocava trajetória/estado final; `search()`/`export_json()` devolviam `record_json` v1 cru; `read_episode` devolvia documentos pré-envelope como estavam | Uma redação em `recording.py`, reutilizada na escrita (v2), na leitura e no repositório: último ponto da trajetória removido e posição final marcada `{"redacted": True}` quando o resultado é `"success"` ou desconhecido (falha fechada); marcador `redaction` torna a leitura idempotente; arquivos históricos não reescritos | 13 |
| 26 | `phase-solution` validada devolvia `phase_state "won"` + tick da vitória via `query_for_agent`, e `pending_rewards()` devolvia o claim +2 com o mesmo `discovery_id`; em mapa 3×3, `get_known_cells` (sem leitor) devolvia 8 visitadas ⇒ B é a 9ª, e o mapa individual alimentava o cérebro com 20 floats da forma do conjunto conhecido | `sanitize_for_agent` remove `"tick"` de qualquer `"consequence"` (genérico); `pending_rewards()` sem `discovery_id` (e o log também); `get_known_cells` exige `reader_id` e só devolve as células do próprio leitor sem capability do avaliador; 16 features de forma do mapa quantizadas a 4 níveis (3×3 e 5×5 fecham em 1 vector) | 13 |
| 27 | `World.restore` repunha o mundo de outro mapa/experimento sem vínculo; journal do EventBus restaurado noutro experimento re-entregava evento PUBLIC a handler de mesmo `__qualname__`; repositórios sem `experiment_id` não validavam namespace; INDIVIDUAL no EventBus sem `recipient_id` nem cheque de destinatário | Snapshots carimbados (world_id, experimento/episódio/fase/revisão, digest sha256) com restauro cruzado recusado e journal de restores; journal carimbado com `bus_id` (restauro noutro bus recusado; carimbo de experimento usa a visão redigida); repositórios sem escopo falham fechados; `recipient_id` no envelope + regra owner==recipient na entrega (auditor = capability sem recipient); retry regista descarte também pela classe declarada | 20 |
| 28 | Portão de interface do módulo 07 vazio no caminho episódico: `decide()` não passava `interface_signature=` na chamada episódica, episódios nunca carregavam a assinatura no nível superior, nenhum teste cobria `EpisodicReplayPolicy` com assinatura — e o coordenador deixa o replay ligado por padrão | Assinatura fiada no caminho episódico: `EpisodeRecorder.finish()` carimba o envelope, `EpisodeResult` carrega o campo, `decide()` passa a assinatura; repositório com coluna `interface_signature` (esquema v2 → v3, migração incluída) e `search()` devolve-a no nível superior; import aceita exports {1, 2, 3} e preserva o carimbo | 16 |
| 29 | `World.snapshot()` integral continha B em (137, 211) verbatim (segunda porta do módulo 20); `bus._queue`, `bus._failures[0].event` e `world._recent_events` guardam o evento integral | `snapshot()` padrão devolve a visão redigida (entidades de objetivo excluídas, `redacted=True`, não restaurável); `snapshot_for(authorization)` integral só para o avaliador; chamadores legítimos fixados (`SimulationRunner`, `ManualPhaseSession`); retenção em memória delimitada com os seus limites observáveis testados (fila drena, tuplo por tick, falha secreta sai após 3 tentativas) — fronteira do processo documentada, não declarada fechada | 11 |
| 33 (C-NV1) | `CollectiveMemory.search()`/`export_json()` devolviam o acervo integral (payload com state/action/consequence — células e ticks do caminho —, evidência, histórico, claims) sem nenhuma autorização; a sonda leu 86 registros brutos `candidate` enquanto `query_for_agent()` devolvia 0 — a separação operador/indivíduo do módulo 20 era só convenção | Gate por capability selada do avaliador (módulo 23) em `search()`/`export_json()`; `knowledge_version` continua aberta (só o hash, 20 hex); `ExperimentRepository` detém a sua capability e apresenta-a no snapshot de conhecimento; testes migrados (2 sítios `search()`, 9 `export_json()`, stub do repositório exige `authorization`) | 5 |
| 34 (N1) | `CoreService` construía o repositório de checkpoints com `allow_legacy=True`: um checkpoint legado (v1, sem experiment_id, população de exp-A) era aceite por um repositório de exp-B e `load_latest()` escolhia-o como o mais recente (geração 5 > 0); bónus: `list_checkpoints()` não capturava `PersistenceError` e um único legado quebrava a listagem, `latest_checkpoint_id()` e `restore_interrupted_run()` no modo estrito | Produção com `allow_legacy=False`; adoção explícita `adopt_legacy_checkpoint()` com carimbo (`adopted_from_legacy`, `adopted_experiment_id`, proveniência) e vínculo para a frente (o próximo `save()` já nasce vinculado); arquivo em disco não reescrito; `list_checkpoints()` lista legados como inválidos com erro | 7 |
| 30 (A-NV1) | Cérebro real aprenderia o codebook de peso constante do módulo 22 por treino/evolução? | REFUTADO: com B observável, backprop/Adam (16,12) decodifica 8/8 (MSE 0,0834); com entrada só local, MSE fica no piso teórico 0,8056 e a saída não varia com B (spread 0,0); evolução end-to-end (pop 6, 4 gerações) não supera o controlo silenciado (+0,007). Correção lateral: o gate do módulo 22 tinha um falso positivo (spread agregava emissores) — `senders=` calcula a dispersão por (emissor, tick) | 5 |
| 31 (B-NV1) | Agregados/estatísticas revelariam B por correlação ao longo de um episódio? | REFUTADO: o produtor concreto (transition-evidence → context_aggregates) emite só linhas neutras (11.924 mensagens, recompensas só 0,0); a assinatura dominante ocorre em 299 células e em 361/361 posições; features() plano (mean_reward 0,000). Razão estrutural: discovery.new exige is_new E validação independente — mutuamente exclusivos | 4 |
| 32 (B-NV2) | Produtor mediado por World codificaria B na escolha de quando publicar? | REFUTADO como ameaça mediada: o produtor honesto produz o mesmo padrão temporal nas 8 posições de B; o adversário com B injectado decodifica 8/8 (o canal existe como capacidade, 1 bit/tick, mas é inutilizável sem B nas entradas). Vista sanitizada de objective-completion sem tick confirmada | 3 |
| 35 (N2) | Replay do episódio vencido ensinaria B ao herdeiro? | CONFIRMADO e corrigido: o herdeiro do mesmo indivíduo, cérebro fresco, vencia 3/3 com 2981/2981 decisões replayadas (controlo sem replay 0/3; outro indivíduo 0 replays). Leitura do repositório episódico redige as observações da experiência de episódios vencidos (módulo 25, estendido) — herança sem trajetória vencedora; bytes armazenados intactos; replay do operador intacto. Migração intencional de 1 teste do módulo 28 (episódio semeado "success" → "failure") | 7 |
| 36 (N3) | Mistura de dados entre experimentos via CollectiveMemory? | REFUTADO com escopo (reabertura cruzada, leitor sem escopo, marcação retroativa e import cruzado recusados — isolamento por ficheiro + carimbo); CONFIRMADO (latente) sem escopo: dois leitores sem escopo no mesmo ficheiro misturavam. Construtor exige experiment_id ou allow_unscoped=True explícito; 59 construções de teste migradas; docs atualizados | 6 |
| 37 (N4) | Eliminação útil no mapa de produção (400×400)? | REFUTADO: features de forma idênticas a partir de ~1,5u de B (alcance 1,6u, quantizadas); a contagem difere em 1/16M sem gradiente; episódios COM buraco vs. SEM buraco bit-idênticos por semente (0/12 vitórias em ambos); mapa 3×3 continua com 1 vector | 4 |
| 38 (residuais) | Fronteira do processo e ficheiros legados em disco | DELIMITADO + FERRAMENTA: limites do módulo 29 re-verificados; registo de descartes sem teto → anel de 1000 (vivo e restauro); migração não destrutiva de legados (original no arquivo restrito 0o600/0o700 + cópia redigida + manifesto); residuais confirmados e documentados (pares x1/x2 PUBLIC, escalar 307 PUBLIC, penúltimo ponto a 1,60u de B). Propostas pendentes: apagar originais arquivados; reescrever linhas legadas do SQLite | 11 |

**Total de testes novos: 472 (284 dos módulos 01–20 + 21 do módulo 21 + 14 do módulo 22 + 18 do módulo 23 + 10 do módulo 24 + 13 do módulo 25 + 13 do módulo 26 + 20 do módulo 27 + 16 do módulo 28 + 11 do módulo 29 + 5 do módulo 30 + 4 do módulo 31 + 3 do módulo 32 + 5 do módulo 33 + 7 do módulo 34 + 7 do módulo 35 + 6 do módulo 36 + 4 do módulo 37 + 11 do módulo 38).**

> Nota: os módulos 30–32 foram publicados após os módulos 33–34 (a ordem dos
> commits na branch é 33, 34, 30, 31, 32 — cada commit é autocontido e os
> SHAs estão na tabela acima).

## Testes executados

```text
cd ~/workspace/nlg-musa-worktree
PYTHONPATH=src /home/hatch/workspace/nlg-musa-venv/bin/python -m pytest -q
# 2755 passed, 68 subtests passed, 0 falhas (após o módulo 29; verificado pelo implementador)
# 2807 passed, 68 subtests passed, 0 falhas (após os módulos 35–38, 2026-12-09:
# base 2779 + 28 testes novos dos módulos 35–38; uma falha intermédia
# — test_code_docs_separation, marcadores "EXP1/EXP2" no teste do módulo 36
# — corrigida renomeando os marcadores; suíte re-rodada e verde)
```

Balanço: base da branch de correção 2.342 passed (auditoria
comparativa) − 7 casos removidos como mudança intencional de
comportamento (métodos removidos no módulo 05, incluindo 4 casos
parametrizados) + 284 testes novos = **2.619 passed**. Nenhum teste
existente foi alterado só para passar: as alterações em testes
existentes estão documentadas em cada relatório de módulo como
mudanças intencionais de comportamento (cérebros carimbados com a
interface, contratos declarados nas publicações de teste, asserções de
ausência onde havia asserção de exposição). Os módulos 09–12 não
alteraram nenhum teste existente. O módulo 13 alterou **uma** asserção
de um teste do módulo 10 como mudança intencional — a asserção que
consagrava o vazamento (`content_refusals[0].event.payload`, teste 10
de `test_musa_eventbus_content_check.py`) virou asserção de ausência
de payload no registro; ver o relatório do módulo 13. O módulo 16
alterou **duas** parametrizações de testes existentes como mudança
intencional — a versão de esquema rejeitada passa de 2 para 3
(`test_episode_replay.py` e `test_episode_memory_repository.py`),
porque a versão 2 passa a ser suportada (eventos redigidos na escrita);
ver o relatório do módulo 16. O módulo 17 alterou **um** helper de
teste existente como mudança intencional — `_events` em
`test_interactions_scenario_sensors_physics.py` passou a declarar
autorização completa no ponto de leitura (3 testes liam o payload de
`collision.resolved`, cujo conteúdo é MISSION_SECRET pelo vetor
`"normal"`); nenhuma asserção foi alterada; ver o relatório do
módulo 17. O módulo 20 alterou **três** arquivos de teste existentes
como mudança intencional — as fixtures de `test_musa_recent_events.py`
e `test_musa_dispatch_pending_return.py` passaram a usar conteúdo
genuinamente PUBLIC (`zone_id: "door-1"` em vez de `"goal"`, que a
regra 9 passou a classificar como MISSION_SECRET) e o harness de
`test_objective_conditions.py:99` passou a declarar autorização
(`get_entity_for`); nenhuma asserção de comportamento foi
enfraquecida; ver o relatório do módulo 20.

## Os 12 testes de regressão obrigatórios da missão

| # | Exigência | Evidência |
|---|---|---|
| 1 | B não cruza nenhum caminho de memória coletiva | Módulos 01, 02, 04 — sondas de payload sanitizado, herança filtrada |
| 2 | Campos desconhecidos não furam a classificação de acesso | Módulo 01 (default-deny) e 06 (EventBus fail-closed) |
| 3 | `pending_rewards()` não expõe informação privilegiada | Módulo 02 — 6 testes |
| 4 | `next_observation` não transmite dado secreto | Módulo 03 — 2 testes |
| 5 | Células secretas não são herdadas | Módulo 04 — 5 testes |
| 6 | Vitória não injeta conhecimento privilegiado em gerações posteriores | Módulos 02+03+04 — registro de vitória sem célula/`next_observation`; resta só o escalar +2 e `phase_state: "won"` |
| 7 | Exploração sem aproximar de B não sofre penalidade indevida | Módulo 05 — 20 passos laterais, sem eventos de penalidade, escore 0 |
| 8 | Mensagens e vetores cooperativos não transmitem B | Módulo 08 — 9 testes |
| 9 | EventBus respeita a autorização de acesso | Módulo 06 — 7 testes |
| 10 | Snapshots e recuperação mantêm isolamento e classificação | Módulos 06 (guardas de import/snapshot verificadas) e 07 (snapshot verifica a interface do cérebro) e 13–20 (journal, erro, retry, gravação, leitura ao vivo, retorno do despacho, identificadores do envelope e acesso a entidades redigidos por conteúdo/valor; arquivos legados lidos como restritos; tipos desconhecidos sob a mesma política; export/import e recuperação preservam a classificação) — RESOLVIDO para os journals, a gravação, o `recent_events`, o `dispatch_pending()`, os identificadores do envelope e os identificadores de payload; residual: nome do evento, sequência e tick continuam visíveis |
| 11 | Contratos semânticos impedem transferências incompatíveis | Módulo 07 — 11 testes |
| 12 | Conhecimento público continua disponível e utilizável | Módulos 01 (allowlist pública), 04 (células legítimas herdadas), 08 (troca legítima funciona) |

## Tabela atualizada dos achados (comparativa §3)

Só mudam os achados tocados pelos módulos 01–17. Os demais mantêm o
estado da auditoria comparativa.

### §3.1 — Vazamento de B, sensores e sanitização

| Achado | Antes | Depois | Evidência |
|---|---|---|---|
| Sanitização do chat coletivo (aliases) | PARCIAL | **RESOLVIDO** | Módulo 01 — mecanismo mudou (classificação + default-deny), não só a lista. Residual: coordenadas em prosa sem delimitadores, divididas entre campos ou escalar único sob chave desconhecida não são redactadas (documentado no relatório do módulo) |
| Sanitização da `CollectiveMemory` | PENDENTE | **RESOLVIDO** | Módulo 01 — `_agent_safe_payload` delega ao ponto único |
| `pending_rewards()` devolve payload bruto | PENDENTE | **RESOLVIDO** | Módulo 02 |
| `next_observation` da `phase-solution` | PENDENTE | **RESOLVIDO** | Módulo 03 |
| Célula-objetivo herdada no acervo espacial | PENDENTE | **RESOLVIDO** | Módulo 04. Residual: linhas legadas podem restar no banco compartilhado; nenhum caminho de produção as entrega (bancos históricos não são reescritos) |
| `apply_progress_feedback` (±1 por distância a B) | PENDENTE | **RESOLVIDO** | Módulo 05 — método removido |
| `report_wrong_path` (−1 por "caminho errado") | PENDENTE | **RESOLVIDO** | Módulo 05 — método removido |
| Política positiva por classe de acesso (`AccessClass`) | PARCIAL | **RESOLVIDO** | Módulos 06, 09, 10. Residual: `DEBUG` segue sem política própria de assinatura; `read_all_messages` (arquivamento/operador) não aplica visibilidade por envelope |
| `World.recent_events` devolvia WorldEvents inteiros a qualquer leitor direto | PENDENTE (não identificado na comparativa; encontrado na missão de fechamento) | **RESOLVIDO** | Módulo 17 — visão redigida por metade por padrão (só conteúdo PUBLIC); `recent_events_for(allowed_access)` com a regra de entrega do EventBus; runner/objetivos/cenário com o conjunto completo (avaliador), `ContactSensor` com o mínimo `{RESTRICTED, MISSION_SECRET}`. Residual: `world.events` continua dando acesso direto ao barramento (`subscribe`/`publish` e o método privado `_dispatch_pending_full()` — módulo 18); acesso a entidades resolvido no módulo 20; ver Limitações |
| `dispatch_pending()` devolvia os eventos despachados ao chamador, sem filtro por consumidor | PENDENTE (não identificado na comparativa; encontrado na missão de fechamento) | **RESOLVIDO** | Módulo 18 — retorno com a visão autorizada por padrão (só conteúdo PUBLIC; `authorized_event_view()` reutilizada); `dispatch_pending_for(allowed_access)`; despacho interno completo `_dispatch_pending_full()` só para `World`; ramo `step_limit` declara `_EVALUATOR_ACCESS`; entrega aos handlers inalterada; nenhum teste existente alterado. Residual: `world.events` continua acessível diretamente (o atributo em si não é barreira); identificadores do envelope resolvidos no módulo 19 |
| Identificadores do envelope (`experiment_id`, `episode_id`, `actor_id`, `target_id`, `decision_id`, `action_id`, `provenance`) não eram classificados — um identificador que codificasse B atravessava todas as fronteiras fechadas para o payload | PENDENTE (não identificado na comparativa; encontrado na missão de fechamento) | **RESOLVIDO** | Módulo 19 — classificação explícita por valor (`classify_identifier()` — reuso dos parsers do módulo 11, da varredura do módulo 01 e da denotação do módulo 08); redação de identificadores na visão legível (`None`/marcador `"[redacted]"`); classe efetiva (conteúdo ∪ envelope) na entrega, retenção e restauração; leitura de legados redige identificadores. Residual: nome do evento, sequência e tick continuam visíveis (ordem/tempo necessários à auditoria); identificadores de *payload* resolvidos no módulo 20 (regra 9); ver Limitações |
| `entities`/`get_entity()`/`get_transform()` expunham B sem autorização (a exclusão era só por sensor); identificadores de payload (`entity_id: "goal"`) PUBLIC pela política de conteúdo | PENDENTE (não identificado na comparativa; encontrado na missão de fechamento, módulo 20) | **RESOLVIDO** | Módulo 20 — `entities` fechada por padrão; `get_entity`/`get_transform`/`set_transform`/`remove_entity` recusam B com `ValueError` observável; variantes `_for` com autorização declarada; `is_goal_entity()` como definição única; `WorldPort` estendido; avaliador (física, objetivos, cenário) migrado com `_EVALUATOR_ACCESS`; regra 9 classifica identificadores de payload por valor (`entity.created` de B passa a MISSION_SECRET). Residual: `world.events` continua acessível diretamente; `_recent_events` e a fila de retry guardam eventos inteiros em memória (fronteira do processo); ver Limitações |
| Contratos semânticos de sensores/ações (`InterfaceContract`) | PARCIAL | **RESOLVIDO** | Módulo 07. Residual: o vocabulário de papéis do codec não entra na assinatura |
| Payload cooperativo opaco | PENDENTE | **RESOLVIDO (parcial — mitigação comportamental + quantização; sem prova de segredo total contra codificador adaptativo)** | Módulos 08 e 12. Residual: segredo semântico total contra codificador adaptativo não é provado — gate de correlação + quantização (grade 0,05) mitigam; ver Limitações |
| Conteúdo `INDIVIDUAL` entregue a outro agente | PENDENTE | **RESOLVIDO** | Módulo 09 — `is_deliverable()`; sem contexto de dono, bloqueia. Residual: a propriedade é inferida do envelope (`recipient_id`); remetente que enderece conteúdo INDIVIDUAL próprio a outro agente autoriza a entrega pelo envelope |
| Classe de acesso desconhecida/inválida falha aberta para PUBLIC | PENDENTE | **RESOLVIDO** | Módulo 09 — marcador inválido descarta o dicionário e classifica como `MISSION_SECRET` |
| EventBus confia na classificação declarada pelo produtor | PENDENTE | **RESOLVIDO** | Módulo 10 — verificação de conteúdo por entrega com `classify_payload()`; recusa registrada como `ContentRefused`. O módulo 10 ficou PARCIAL até o módulo 13 corrigir o journal (abaixo); depois do 13, RESOLVIDO. Residual: `collision.resolved` recusado ao coletor ao vivo (`"normal": [x, y]` é vetor numérico) |
| Journal do EventBus vazava o payload secreto (recusa, snapshot, restore) | PENDENTE (não identificado na comparativa; encontrado na revisão do módulo 10) | **RESOLVIDO** | Módulo 13 — recusas SÓ METADADOS (`ContentRefusal`, sem campo de evento); `.failures` e retorno de `retry_failed()` redigidos por metade; snapshot exclui falhas de conteúdo não-PUBLIC; restore descarta segredo inclusive de snapshots legados. O módulo 13 ficou PARCIAL até o módulo 14 corrigir o vazamento por `str(exc)` (abaixo); depois do 14, RESOLVIDO. Residual: o registro interno ainda guarda o evento inteiro em memória (fronteira do processo; módulo 15 limitou a retenção e fechou repr/`to_dict`, ver linha abaixo); a leitura ao vivo saiu desta lista no módulo 17 (ver linha abaixo) |
| Mensagem de erro do EventBus com `str(exc)` vazava segredo | PENDENTE (não identificado na comparativa; encontrado na revisão do módulo 13) | **RESOLVIDO** | Módulo 14 — mensagem de erro estruturada só de metadados (`str(exc)` descartado, nunca redigido); nome de handler seguro sem `repr`; restore reconstrói a mensagem a partir dos metadados. Residual: o texto livre da exceção não é preservado em lugar nenhum (ver Limitações) |
| Fila interna de retry do EventBus: repr/`to_dict()` vazavam o segredo; re-assinatura com conjunto menor era ignorada; falha secreta retida sem limite | PENDENTE (não identificado na comparativa; encontrado na revisão dos módulos 13/14) | **RESOLVIDO** | Módulo 15 — repr e `to_dict()` do registro redigidos por metade; `subscribe` atualiza o conjunto na re-assinatura; autorização reavaliada a cada tentativa; retenção de conteúdo não-PUBLIC limitada (descarte com registro SÓ METADADOS `SecretFailureDrop`: handler ausente, autorização perdida, 3 tentativas falhadas); falha PUBLIC sem handler retida e retryável. Residual: o registro interno ainda guarda o evento inteiro em memória (fronteira do processo) e uma falha secreta sem nenhum retry continua retida até que alguém chame `retry_failed()` (ver Limitações) |
| EpisodeRecorder guardava envelopes completos no arquivo de auditoria (JSON, SQLite, HTML do observatório) | PENDENTE (não identificado na comparativa; encontrado na revisão do módulo 13, documentado como caminho aberto) | **RESOLVIDO** | Módulo 16 — eventos gravados pela visão redigida por metade (mesma política do journal; fronteira é a classe do conteúdo); esquema do registro v2; leitura canônica redige arquivos legados (v1) e os marca (`legacy_unredacted`); `read_episode` e `load_life_history` ligados à política; replay e importação aceitam v1+v2. Residual: arquivos legados continuam com o segredo em disco (não reescritos, por princípio); `discovery_id` ("spatial-cell:{x}:{y}") continua em claro por desenho (identidade pública, módulos 06/11; a célula-objetivo nunca vira descoberta, módulo 04); a trajetória vitoriosa permite inferir a vizinhança de B (ver Limitações) |
| Mensagem de erro do EventBus vazava segredo (`str(exc)` em `DispatchFailure.error_message`; `repr(handler)` podia incorporar estado) | PENDENTE (não identificado na comparativa; encontrado na missão de fechamento) | **RESOLVIDO** | Módulo 14 — mensagem estruturada só de metadados; `str(exc)` nunca entra em registro; `handler_name` por `__qualname__` sem `repr`; restore fail-closed. Contrapartida: o texto livre da exceção não é preservado em lugar nenhum |
| Célula secreta em representações espaciais alternativas (`block_id`, `knowledge_key`, cell como lista/string) | PENDENTE | **RESOLVIDO** | Módulo 11 — extração única de coordenadas no filtro de herança, no semeamento e no sanitizador. Residual: texto livre `"7:200"` sem chave espacial não é redigido (indistinguível de horário) |
| Vitória vira `discovery.new` +2 gravado com reward e herdado | PENDENTE | **PARCIAL** | Módulos 02+03+04 — o conteúdo (onde é B) não é mais herdado; o escalar +2 e `phase_state: "won"` continuam sinalizando *que* houve vitória |
| Canal de oferta espacial | PENDENTE | **RESOLVIDO** | Módulos 04+08 — aceite recusa segredo; features pulam segredo; canal adormecido em produção (nunca populado por código de produção) |
| `WorldBoundarySensor`, `LearnedSkillSensor`, `ChatMemory` legado, `interpret()` com confiança 1,0, publicação só-de-aliases | PENDENTE / NÃO COMPROVADO | sem mudança | Fora do escopo dos módulos A–H |

### §3.2 — Memória, decisão, aprendizagem em vida, hipóteses

| Achado | Antes | Depois | Evidência |
|---|---|---|---|
| Replay de memória substitui a decisão neural (`decide()`) | PENDENTE | **PARCIAL** | Módulo 07 — replay agora só sob a mesma assinatura de interface; o mecanismo de substituição continua existindo e a política é `None` em produção |
| Contradição sanitização × `MemoryReplayPolicy` | PENDENTE | **PARCIAL** | Módulo 07 — replay vinculado por assinatura; registros legados sem carimbo nunca são reproduzidos pelo episódio |
| Replay episódico substitui a decisão | PENDENTE | **PARCIAL** | Módulo 07 — mesma vinculação por assinatura; mecanismo intacto |
| Compatibilidade semântica | PARCIAL | **PARCIAL** | Módulo 07 — contratos consultados em todos os pontos; conteúdo semântico da memória continua agregado sem escopo (A18 intacto) |
| Demais achados de §3.2 | (como na comparativa) | sem mudança | Fora do escopo dos módulos A–H |

### §3.3 — Autonomia, planejamento, generalização, isolamento

| Achado | Antes | Depois | Evidência |
|---|---|---|---|
| Transferência — avaliação por contratos | PARCIAL | **RESOLVIDO** | Módulo 07 — contratos consultados; cérebro sem interface só conecta com `allow_legacy_interface=True` explícito no ponto de conexão |
| Cooperação — payload com contrato | PARCIAL | **RESOLVIDO** | Módulo 08 — contrato com dimensões declaradas e vinculado; sem destinatário ou confirmação (fora do escopo) |
| Demais achados de §3.3 | (como na comparativa) | sem mudança | Fora do escopo dos módulos A–H |

### Regressão confirmada na comparativa — NÃO tratada por esta missão

- **F3.17 — bypass de adoção retroativa de namespace no `CoreService`**
  (`allow_legacy_namespace_adoption=True`): nenhum módulo A–H tinha
  esse achado no escopo. Continua aberta e precisa de decisão separada.

### Critério global de aceite (20 critérios)

A comparativa registrava 1 confirmado, 13 parciais, 4 sem validação, 2
não implementados. Esta implementação não reavaliou os 20 critérios
um a um (isso exigiria re-executar a bateria de aceite do plano
mestre); o que mudou com evidência executável é o conjunto acima. O
veredicto da comparativa sobre a arquitetura — "camadas de proteção
sobre a mesma estrutura limitada; fases 1–7 com zero unidades" —
**não muda**: os módulos 01–08 fecham canais de vazamento de B, não
constroem aprendizagem em vida, planejamento, hipóteses ou
generalização.

## O que precisa ser integrado à branch do Manus

Os treze commits da branch `fix/musa-comparative-findings-2026-12-08`
(`2746e354…` + `f9b3c97a…` + `824aa6a4…` + `077d22ed…` + `08bc95e8…` +
`499e1166…` + `75617c1c…` + `45b8ae06…` + `a4cc42b7…` + `5391e530…` +
`79b65ba0…` + `d1e16a08…` (módulo 19) + `8d63a5e4…` (módulo 20)), cuja base é o
HEAD do Manus no início do trabalho (`004c4e9a`). Integração sugerida:
cherry-pick ou merge desses commits na branch do Manus (não há
PR aberto para esta branch). Antes de integrar, verificar se o Manus
avançou desde `004c4e9a` — se avançou, será necessário rebase e
re-execução da suíte completa, porque os módulos tocam arquivos
centrais (`engine/episode.py`, `domain/scoring.py`,
`memory/collective_memory.py`, `cooperation/*`, `engine/events.py`,
`engine/world.py`, `engine/objectives.py`, `engine/scenario.py`,
`domain/sensors.py`, `contracts.py`,
`memory/access_policy.py`).

Pontos de atenção na integração:

- **Módulo 05 remove métodos** (`apply_progress_feedback`,
  `report_wrong_path`) e muda o comportamento de `ScoreTracker.consume`
  para eventos `path.wrong` — qualquer código do Manus que passe a
  chamá-los quebrará em tempo de execução (falha alta, não silenciosa).
- **Módulo 07 muda a assinatura de conexão de cérebros**: cérebros sem
  interface passam a ser recusados salvo `allow_legacy_interface=True`
  explícito — código do Manus que crie cérebros sem carimbo e os anexe
  precisará carimbá-los ou declarar o flag.
- **Módulo 08 fecha o caminho legado sem contrato**: qualquer publicador
  direto no `TeamCommunicationBus` sem `payload_contract` passa a ser
  recusado; snapshots v1 com mensagem sem contrato não carregam mais.
- **Módulo 01/02 mudam asserções existentes** (dois testes atualizados
  como mudança intencional de comportamento — ver relatórios dos módulos).
- **Módulo 12 quantiza o payload cooperativo** (grade 0,05, piso do
  contrato): valores transmitidos são arredondados; código do Manus que
  dependa de floats cooperativos de alta precisão verá valores na grade.
- **Módulo 10 verifica o conteúdo na entrega do EventBus**: eventos
  cujo conteúdo excede o teto do handler são recusados (registrados como
  `ContentRefused`); produtores que publicam conteúdo restrito com classe
  declarada baixa deixam de entregar.
- **Módulo 13 muda o tipo dos registros de recusa** (`DispatchFailure`
  com campo `event` → `ContentRefusal`, só metadados) e o conteúdo do
  snapshot de falhas (falhas de conteúdo não-PUBLIC excluídas, contadas
  em `excluded_secret_failures`): qualquer código que leia
  `refusal.event`, `snapshot["content_refusals"][*]["event"]` ou
  `snapshot["failures"]` esperando a falha secreta precisará usar os
  metadados. Uma asserção de teste do módulo 10 foi atualizada como
  mudança intencional (ver relatório do módulo 13).
- **Módulo 14 muda a mensagem de erro de falha de handler** (texto livre
  da exceção descartado; mensagem estruturada só de metadados) e o nome
  de handler registrado (qualname seguro, sem `repr`): qualquer código
  que leia `failure.error_message` esperando o texto da exceção verá só
  o diagnóstico estruturado.
- **Módulo 17 muda a leitura de eventos do mundo**: `World.recent_events`
  e os retornos de `finish_step()`/`step()`/`dispatch_reported_events()`
  passam a devolver a visão redigida por padrão (só conteúdo PUBLIC) —
  qualquer código do Manus que leia `recent_events` (ou o retorno de
  `finish_step`) esperando payload secreto verá `{"redacted": True}` e
  precisará declarar a autorização via
  `recent_events_for(allowed_access)`. `WorldPort` ganha o método
  `recent_events_for()`; sensores que leem eventos diretamente precisam
  declará-lo. Nenhum teste existente foi alterado pelo módulo 17 além
  do helper `_events` de `test_interactions_scenario_sensors_physics.py`
  (autorização declarada no ponto de leitura).
- **Módulo 15 muda a semântica de re-assinatura do EventBus**
  (`subscribe` do mesmo handler substitui o conjunto permitido — antes,
  a primeira assinatura vencia) e a retenção da fila de retry (falhas de
  conteúdo não-PUBLIC descartadas com registro `SecretFailureDrop` quando
  o handler some, quando a autorização se perde ou ao atingir 3
  tentativas falhadas; falhas PUBLIC sem handler ficam retidas). O
  snapshot ganha a chave aditiva `dropped_secret_failures` e o registro
  de falha ganha o campo aditivo `attempts`; a restauração descarta
  registros cujo payload/consequence seja exatamente o marcador
  `{"redacted": True}`. Nenhum teste existente foi alterado pelo módulo 15.
- **Módulo 18 muda o retorno de `dispatch_pending()`**: sem
  declaração, o chamador recebe a visão redigida por metade (só
  conteúdo PUBLIC) — qualquer código do Manus que chame
  `dispatch_pending()` esperando o payload secreto verá
  `{"redacted": True}` e precisará declarar a autorização via
  `allowed_access=` ou `dispatch_pending_for()`. A entrega aos
  handlers não muda. O ramo `step_limit` do runner já declara
  `_EVALUATOR_ACCESS`. Nenhum teste existente foi alterado pelo
  módulo 18.
- **Módulo 19 muda a entrega e a visibilidade de eventos com
  identificadores que codificam o segredo** (classe efetiva =
  conteúdo ∪ envelope): um handler — ou um leitor direto — sem
  autorização para a classe do envelope não recebe mais o evento
  inteiro (vira recusa de conteúdo registrada, com a classe efetiva),
  e a visão redigida passa a trazer `None`/marcador nos identificadores
  secretos. Código do Manus que publique identificadores com
  coordenadas ou rótulos de segredo (`"goal"`, `"cell:137:211"`) e
  espere vê-los em claro em visões não autorizadas, no journal ou na
  gravação verá a redação. Identificadores opacos não mudam. Nenhum
  teste existente foi alterado pelo módulo 19.
- **Módulo 20 fecha o acesso a entidades por padrão e classifica
  identificadores de payload por valor** (regra 9): qualquer código do
  Manus que leia `world.entities`, `get_entity("goal")` ou
  `get_transform("goal")` esperando a entidade-objetivo receberá a
  visão sem B ou `ValueError` — precisará declarar a autorização via
  `entities_for()`/`get_entity_for()` com o conjunto completo
  (avaliador). Código que publique `entity_id: "goal"` (ou outro
  identificador de B sob chave de identidade) e espere vê-lo em claro
  em visões não autorizadas, no journal ou na gravação verá a redação
  ou a recusa. Três testes existentes foram atualizados como mudança
  intencional (ver seção Testes executados).

## Conflitos e dependências

- **Nenhum conflito com a branch do Manus** até o push final dos
  módulos 09–12: o HEAD do Manus foi verificado antes do push e
  continuava em `004c4e9a`.
- **Correção de diagnóstico (módulos 10→11):** o relatório do módulo
  10 atribuiu ao EventBus a ausência de linhas de "descoberta" na
  visão ao vivo. O módulo 11 verificou que a causa é pré-existente à
  base `004c4e9a`: `_digest_events` só digere `discovery.new`, que
  nunca é publicado com a validação de duas fontes ligada (o primeiro
  observador recebe `discovery.known`; o segundo valida mas já não é
  "novo"). O reparo do produtor (evento sem `metadata` secreto) foi
  implementado e a entrega restaurada sem vazamento, mas as linhas
  continuam zeradas. Follow-up proposto, pendente de decisão do
  usuário: contar no digest a primeira visão por membro
  (`discovery.known` com `globally_validated=False`, com conjunto de
  células já vistas por membro).
- **Dependência documentada no módulo 01 e resolvida no 02**: o teste
  existente que consagrava a exposição de `cell` em
  `pending_rewards()` foi atualizado como mudança intencional (a
  asserção de exposição virou asserção de ausência).
- **Dependência entre módulos**: 02 dependia da política do 01;
  03 dependia do 02 para a cadeia de recompensa; 04 usou o mecanismo
  de células secretas que o 08 reutilizou nas features; 07 carimbou
  `interface_signature` nos registros que o 08 vincula no contrato
  cooperativo. A ordem 01→08 foi respeitada.
- **Os relatórios dos módulos 02–08 na branch** tiveram seus SHAs
  preenchidos pelo push complementar `824aa6a4…` (uma linha por
  relatório). Os relatórios dos módulos 09–12 na branch dizem "a
  preencher no push final": o SHA final
  (`077d22ed071a8b4b5d7b8e0d5d83defed242ba96`) só existiu depois do
  push, por isso ele foi preenchido nas cópias locais da worktree
  após o push — as cópias no GitHub ainda carregam o placeholder. Um
  push complementar de uma linha por relatório preencheria os SHAs no
  GitHub, se o usuário quiser.

## Limitações restantes (honestas)

1. **Esteganografia aprendida continua sem prova de segredo total**
   (módulos 08 e 12): o gate de correlação (B em 8 posições × 2 seeds,
   384 amostras; adversário linear detectado com |r| = 1,0) e a
   quantização (grade 0,05, ~5,4 bits/float) reduzem drasticamente a
   capacidade do canal e detectam codificação linear/simples, mas um
   código não-linear, dependente de estado ou distribuído ao longo de
   muitos ticks pode escapar; os 41 níveis restantes ainda carregam
   posição grosseira.
2. **O escalar +2 de vitória e `phase_state: "won"` continuam
   sinalizando que houve vitória** (módulos 02–04): o *que* aconteceu
   vaza; o *onde* não vaza mais.
3. **Linhas legadas de célula-objetivo podem restar no banco
   compartilhado** (módulo 04) e **arquivos de episódio legados
   continuam com o segredo em disco** (módulo 16): gravações novas já
   nascem redigidas (esquema v2) e a leitura dos arquivos antigos os
   trata como restritos e os marca — mas os bytes antigos não foram
   reescritos, por princípio. Bancos históricos não foram reescritos.
4. **−50 por inatividade e pressão −10 continuam** (fora do escopo do
   módulo 05; achados F3.1/F3.5, Fase 4 do plano).
5. **O replay continua podendo substituir a decisão neural** (módulo 07
   o vincula por assinatura; não muda a semântica de substituição).
   A política de decisão é `None` em produção.
6. **A regressão F3.17 (`allow_legacy_namespace_adoption=True`)
   continua aberta** — fora do escopo desta missão; revalidada
   presente no módulo 20 (`service/core_service.py:971`,
   `memory/world_knowledge.py:222–230`).
7. **Fases 1–7 do plano mestre continuam com zero unidades**: os
   módulos fecharam vazamentos; não construíram inteligência geral.
8. **Linhas de descoberta ao vivo ausentes** (módulos 10–11): causa
   pré-existente à base `004c4e9a` (ver Conflitos e dependências);
   follow-up pendente de decisão do usuário.
9. **Texto livre `"7:200"` sem chave espacial não é redigido**
   (módulo 11) e **`collision.resolved` é recusado ao coletor ao
   vivo** (módulo 10): limitações documentadas nos relatórios dos
   módulos.
10. **Fila interna de retry do EventBus e tuplo interno
    `_recent_events` guardam o evento inteiro em memória** (módulos
    13–15 e 20): nenhuma superfície legível o expõe
    (propriedade, retorno de retry, snapshot, restauração, repr,
    `to_dict()` — módulos 13/14/15) e a retenção de conteúdo não-PUBLIC
    agora é limitada (módulo 15: descarte com registro SÓ METADADOS
    quando o handler some, quando a autorização se perde ou ao atingir 3
    tentativas falhadas) — mas quem tiver acesso à memória do processo vê
    o payload, e uma falha secreta sem nenhum retry continua retida até
    que alguém chame `retry_failed()` (o bus não tem relógio para
    expirar sozinho). **Falhas de conteúdo secreto perdem o retry ao
    cruzar um snapshot** (contrapartida intencional da exclusão — o retry
    exige o barramento vivo).
11. **Fronteiras fora do escopo, com caminho aberto** (módulo 13,
    documentadas como follow-up, não corrigidas): identificadores do envelope (`actor_id`, `target_id`,
    `decision_id`, `action_id`) não são classificados — um identificador
    que codifique B não é barrado no journal, que redige payload e
    consequence, não a identidade. O `EpisodeRecorder` saiu desta lista
    no módulo 16 (eventos redigidos na escrita; legados lidos como
    restritos), o `world.recent_events` no módulo 17 (visão redigida
    por padrão; leitores legítimos com autorização declarada), o
    `dispatch_pending()` no módulo 18 (retorno com a visão autorizada
    por padrão; despacho interno completo só para o `World`) e os
    identificadores do envelope no módulo 19 (classificação explícita
    por valor; redação na visão legível; classe efetiva na entrega,
    retenção e restauração; leitura de legados redige identificadores)
    e os identificadores de payload no módulo 20 (regra 9:
    classificação por valor sob chaves de identidade; `entity.created`
    de B passa a MISSION_SECRET).
12. **Residuais do módulo 16** (ver o relatório do módulo):
    `discovery_id` ("spatial-cell:{x}:{y}") continua em claro por
    desenho (identidade pública, módulos 06/11; a célula-objetivo nunca
    vira descoberta, módulo 04); a trajetória de um episódio vitorioso
    permite inferir a vizinhança de B (dado do próprio indivíduo,
    necessário ao replay); quem ler o `record_json` direto do SQLite,
    sem passar por `load_episode_record`, recebe os bytes armazenados.
13. **Residuais do módulo 17** (ver o relatório do módulo):
    `world.events` continua dando acesso direto ao barramento
    (`subscribe`/`publish` e o método privado
    `_dispatch_pending_full()` — o retorno público de
    `dispatch_pending()` foi fechado no módulo 18, mas o atributo em
    si não é barreira); o tuplo interno `_recent_events` guarda os eventos inteiros em
    memória (fronteira do processo, como a fila de retry); o
    `ContactSensor` declara autorização MISSION_SECRET (mínimo que
    cobre `collision.resolved`, cujo conteúdo é MISSION_SECRET pelo
    vetor `"normal"` — a saída é um bit, mas estreitar exigiria
    redação por campo ou decisão de política sobre o vetor de
    colisão); o acesso a entidades saiu desta lista no módulo 20
    (`entities` fechada por padrão, variantes `_for` com autorização
    declarada); o nome do evento continua visível na
    visão redigida (revela *que* algo aconteceu, não *onde*).
    Identificadores do envelope resolvidos no módulo 19.
14. **Residuais do módulo 18** (ver o relatório do módulo):
    `world.events` continua acessível diretamente — Python não impõe
    privacidade, então `_dispatch_pending_full()` é convenção com
    dono documentado, não barreira de linguagem; identificadores do
    envelope resolvidos no módulo 19.
15. **Residuais do módulo 19** (ver o relatório do módulo):
    o nome do evento, a sequência e o tick continuam visíveis na visão
    redigida (ordem e tempo necessários à auditoria; o *onde* é
    redigido); identificadores de *payload* (`entity_id: "goal"`,
    `zone_id: "goal"`) resolvidos no módulo 20 (regra 9); uma falha de
    conteúdo PUBLIC com identificador secreto perde o identificador ao
    cruzar um snapshot (o retry entrega o evento com o identificador
    ausente); o evento interno continua íntegro em memória (fronteira
    do processo).
16. **Residuais do módulo 20** (ver o relatório do módulo):
    `world.events` continua dando acesso direto ao barramento (a
    barreira é a regra de entrega, não o atributo); `_recent_events` e
    a fila de retry guardam eventos inteiros em memória (fronteira do
    processo); arquivos legados do EpisodeRecorder continuam com o
    segredo em disco (não reescritos, por princípio); nome do evento,
    sequência e tick visíveis na visão redigida; `discovery_id`
    (`"spatial-cell:{x}:{y}"`) em claro por desenho; `objective_id`
    (`"reach-goal"`) e rótulos de escopo PUBLIC; escalar secreto solto
    sob chave que não é de identidade continua PUBLIC (limitação do
    módulo 01); `ContactSensor` continua precisando de MISSION_SECRET;
    F3.17 continua aberta.
17. **Residuais dos módulos 21–29** (ver os relatórios dos módulos):
    - M21: escalares repartidos sob chaves arbitrárias (`{"a":137,"b":211}`)
      e escalar solto 307 continuam PUBLIC; o ponto penúltimo da trajetória
      não foi tocado (só o final); identificadores opacos legítimos
      preservados por desenho.
    - M22: esteganografia adaptativa é indecidível — o gate detecta as três
      famílias reproduzidas (com tick) e códigos conjuntos (sem tick), mas
      não códigos sem repetição entre posições, de estatística acima de
      pares, nem códigos aprendidos por treino (A-NV1); a capacidade do
      canal (5,36 bits/float; célula exata em 2 mensagens) permanece; o
      clipping é silencioso.
    - M23: em Python não há privacidade real — código determinado em processo
      pode importar o emissor da capability; o portão fecha a
      auto-autorização pela API pública. Os pontos de acesso a entidades
      (`get_entity_for` etc.) ficaram fora do âmbito (mesma família,
      outra superfície); `require_context` continua sem exigir contexto
      por padrão.
    - M24: o arquivo integral continua a existir por desenho (arquivador
      durável); `_messages` acessível por atributo (convenção Python);
      broadcasts PUBLIC e a contagem continuam visíveis ao operador.
    - M25: o ponto penúltimo da trajetória fica a um passo de B; falha/timeout
      terminado exactamente sobre B mantém a posição; ficheiros históricos
      crus em disco por desenho; `EpisodeResult.trajectory` ao vivo não é
      redigido.
    - M26: `record_id` continua partilhado entre claim e descoberta
      (necessário para dedupe/contabilidade); o bit "vitória aconteceu"
      continua herdável por desenho; em mapas ≥ 7×7 a densidade quantizada
      ainda distingue o sector (5 grupos em 49); o mapa individual continua
      a guardar o conjunto exacto (só a entrega ao cérebro é quantizada).
    - M27: o vínculo do journal é contra o restauro no bus errado, não
      contra a falsificação (snapshots sem `bus_id` são aceites como legado);
      um bus reutilizado entre experimentos restauraria o journal anterior;
      o digest do snapshot cobre entidades, não componentes; reescrita
      opt-in de ficheiros legados não implementada (decisão pendente).
    - M28: o portão cru da política mantém o legado `None == None` para
      chamadores sem assinatura; a assinatura não cobre o vocabulário de
      papéis cooperativos; `lab/replay.py` não consulta o portão; a
      interface é amostrada no fim do episódio; episódios históricos sem
      carimbo nunca mais são reutilizados pelo episódio (pretendido).
    - M29: a fronteira do processo NÃO está fechada (`bus._queue`,
      `bus._failures`, `world._recent_events` e qualquer `WorldEvent` em
      memória guardam o conteúdo integral); o `repr` do snapshot integral
      imprime B (nenhuma trilha de produção o emite); o digest do snapshot
      redigido não vincula ao mundo real; teto de contagem de falhas não
      aplicado (quebraria o retry).
    - Exclusões mantidas (decisões pendentes do usuário): F3.17
      (`allow_legacy_namespace_adoption=True`); validação key-door da
      branch -v2; MASTER-PLAN (11 divergências da frente G registadas como
      proposta); itens NÃO VERIFICADOS (A-NV1, B-NV1, B-NV2, C-NV1, N1–N4).
