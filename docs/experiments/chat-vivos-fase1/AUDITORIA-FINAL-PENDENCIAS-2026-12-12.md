# AUDITORIA FINAL — Ataque a todas as pendências (2026-12-11 → 12)

**Autorização:** Alexandre, 2026-12-11 21:01 ("Depois ataque todas as pendências" — depois do push, remoto `b9498b81`).
**Branch:** `fix/chat-vivos-2026-12-10` · **HEAD inicial:** `ba314e41` · **HEAD final:** ver `git log -1` (este relatório é o último commit).
**Protocolo:** execução contínua — sem pedir autorização entre itens; interrupção só para decisão indispensável, risco de regra oficial, corrupção/conflito ou mudança de escopo. Nada de push, merge, PR ou CI. `REGRAS_DO_PROJETO.md` intocado (diff vazio desde `ba314e41` — nenhuma decisão nova foi tomada, logo nada havia a registar).

## 1. O que foi feito

Oito investigadores em paralelo (somente leitura), um por item, cada um com documento de proposta próprio, seguido de uma onda de implementação independente de decisão (testes-sonda) e da suíte completa.

| Item | Documento | Commit | Estado |
|------|-----------|--------|--------|
| 1+2 — Decisões 1 e 2 + G2/G3 | `PROPOSTA-DECISOES-1-2-G2-G3-2026-12-11.md` | `e4d05d31` | Preparado, segurado |
| 3 — Decisão 3 + H-G3/D8 | `PROPOSTA-DECISAO-3-HG3-D8-2026-12-11.md` | `d7c8ab93` | Preparado, segurado |
| 4 — Decisão 5 + C-B1/C-B2 | `PROPOSTA-DECISAO-5-CB1-CB2-2026-12-11.md` | `5327c357` | Desenho + sondas; segurado |
| 5 — Decisão 6 + H-G5/H-G6/H-G7 | `PROPOSTA-DECISAO-6-HG5-HG6-HG7-2026-12-11.md` | `a187adc5` | Preparado, segurado |
| 6 — Decisão 7 + D4/D9 | `DIAGNOSTICO-DECISAO-7-D4-D9-2026-12-11.md` | `c0ce95a5` | Diagnóstico; segurado |
| 7 — Decisão 8 + C-B11 | `PROPOSTA-DECISAO-8-CB11-2026-12-11.md` | `00b773d5` | Preparado, segurado |
| 8 — Coorte travada (5 opções) | `DECISAO-COORTE-OPCOES-APROFUNDADAS-2026-12-11.md` | `bec2612b` | Pronto para decisão |
| 9 — Rede de segurança no nascimento | `PROPOSTA-REDE-SEGURANCA-NASCIMENTO-2026-12-11.md` | `aff47511` | Desenho; segurado |
| Sondas (itens 1+2/3/5/8) | 4 ficheiros de teste novos, 33 testes | `8f5874b2` | **Concluído** |

**Trabalho paralelo alheio:** durante a onda, outro processo commitou `38c8b438` (seis dossiês `DECISAO-*.md` de 2026-12-12 sobre as mesmas decisões, de outra conversa) — registado, não sobrescrito nem rebaseado. Os dossiês irmãos foram só amostrados (grep de conclusões): convergem em linhas gerais com os desta onda (mesmos achados; recomendações marcadas como técnicas, não decisões), mas não foram reconciliados em detalhe — em particular as variantes de derivação do desfecho (F1) e `objective_id` (F3) da decisão 5, e a unificação do cursor da decisão 8, devem ser reconciliados antes de apresentar as decisões a Alexandre. Os dois docs de auditoria intencionalmente não commitados (`AUDITORIA-COMPLETA`, `AUDITORIA-GRUPOS-B-C`) continuam como estavam.

## 2. Suíte completa

- **Tentativa 1:** morta por SIGTERM aos ~41 min, sem saída capturada. Registada como tentativa interrompida e relançada do zero, conforme o protocolo.
- **Tentativa 2** (log `~/workspace/suite-pendencias-2026-12-12.log`, HEAD `8f5874b2`, intacto durante a corrida): **3.205 passed, 1 skipped, 68 subtests passed, 0 failed, 0 errors, exit 0, 3.014,66 s (0:50:14)**.
- **Reconciliação:** 3.172 (suíte verde C+B1) + 33 sondas novas = 3.205. Nenhuma falha nova, nenhuma regressão.

## 3. Achados novos desta onda (não corrigidos — registados nos documentos)

1. **Decisão 5:** as listas fixas são **quatro**, não três (L4 `learning_effects`, 12 nomes, fora do âmbito do projetor). E `objective.failed/completed`, `phase.won/failed`, `goal.reached` são emitidos `MISSION_SECRET` — uma exclusão por classe de acesso excluiria exatamente os eventos que C-B2 quer publicar (tensão central R3). Mortes por piso de score (505/510) não geram `entity.died`; `phase.failed` em `finalize_pending_death` dispara depois do bloco de publicação do `step()`.
2. **Sonda do emissor:** sem `semantic_memory` no emissor, a `transition-evidence` automática nasce com `context_signature: None` e o recetor descarta-a como inválida — no experimento 12×12 (runner não liga a memória semântica), o teleporte **nem como nome nu** chega ao chat. Pior do que a auditoria registava. E `spatial_map_id` diverge entre episódio cru (`...:revision:1:grid:10`) e `wire_chat` (`...:revision:1`) — mensagens não cruzam entre fiados e não-fiados.
3. **Decisão 3:** a auditoria estava desatualizada — paredes inferidas **já viajam** na linhagem desde `e5935107` (H-G10); o que morre é chat e marcos. O portão de segredo atual não serve para marcos (GOAL/KEY/DOOR são células secretas): herdar marcos exige portão de identidade. Herdar DOOR neste mapa revela B por adjacência — nenhuma variante de herança de DOOR é segura aqui, e exigiria emenda a D3 (REGRAS §10.2) e §4.
4. **Decisão 6:** a base de contexto mudou de 24 para **32 entradas** (D5.4) — o diagnóstico da Onda 2 subestima a dificuldade atual (sondas a 32: 0/300 validadas). E o estrangulamento fecha os dois lados: `query()` usa a mesma identidade exata que `record_outcome()` — "contar herdada em uso" depende de afrouxar a identidade primeiro.
5. **Decisão 7:** decomposição por limites provados — ≥80,4% das mortes por piso exigem a inatividade −50 (a pressão sozinha não mata antes do tick 250); só 19,6% são compatíveis com morte só por pressão. Vida média 157,4 ticks vs cadeia realista 325–335. Gens 13–16: 120/120 nascem sabendo chave **e B**, 1 chave em 120 vidas. D10.1: `spatial-cell` +1 oficial e efetivo — mas o fallback `new_discovery=2` paga +2 a tipos sem valor oficial (ex.: `teleporter-link`), divergindo da REGRAS §3.1 regra 10 (impacto ≤ +2/experimento).
6. **Decisão 8:** são **três** semânticas de cursor, não duas (0 latente no `__init__`, latest no `wire_chat`, cursor do pai em `breed_replacement`, já provisório e documentado). Recém-nascido da geração 16 com cursor 0 re-ingeriria ≈62.193 mensagens (banco real: 68.682, 99,2% transition-evidence). Nenhuma variante vaza B.
7. **Coorte:** a Opção 1 exige a **remoção** do predicado antigo, não a convivência — com ele ativo, fecha a geração 1 após uma única morte e congela o contador (segundo travamento silencioso). Opção 1 limpa: gen 0 fecha no tick 298 com 29/30 sobreviventes vivos. Opção 2: população ≤ 10 vivos durante 86 dos 170 ticks da coorte. Nenhum W neutro na Opção 3.
8. **Rede de segurança:** `release()` consome o pedido e incrementa os contadores **antes** de `breed_replacement` correr — um nascimento falhado com skip sem reconciliação deixa um "fantasma" em `live_by_generation` que travaria a coorte até para pop=1 (o único caso que hoje funciona). Nascimento falhado não contamina herança nem chat, mas deixa DB individual órfão.

## 4. Decisões necessárias (só estas)

Nenhum item pôde avançar funcionalmente sem decisão — os investigadores foram unânimes: o implementável sem decisão era observabilidade e caracterização, já feito. As decisões, com opções prontas nos documentos:

1. **Coorte completa (decisão nova)** — o que significa: mortes acumuladas (1), coorte congelada (2), janela de tempo (3), abandonar GENERATIONS (4), e sucesso combinado (5a/5b). Sem ela, GENERATIONS com pop ≥ 2 nunca termina e o re-run 12×12 de 35 gerações continua bloqueado. As decisões 1 e 2 sozinhas não resolvem.
2. **Decisão 1 (G3)** — sucesso no temporal: 5 variantes (1A sucesso=morte com reposição; 1B arquiva sem reposição; 1C pai e continua vivo; 1D pai e sai; 1E conta para a coorte sem reposição). Inclui decidir a consolidação do DB individual do vencedor na herança (hoje nunca consolida).
3. **Decisão 2 (G2)** — teto do dreno: congelar a fila (2A), teto de ticks K (2B), teto de nascimentos N (2C), encerrar imediato (2D). Inclui o destino dos mortos sem sucessor.
4. **Decisão 3** — três perguntas independentes: chat viaja na linhagem? Marcos não-DOOR viajam? DOOR viaja (só com emenda a D3/§4 e vazamento por adjacência neste mapa)?
5. **Decisão 5** — confirmar o projetor genérico e as bifurcações F1–F6, sobretudo R3: re-derivar artefacto `PUBLIC` de eventos `MISSION_SECRET` por conteúdo projetado, com exclusão por campos.
6. **Decisão 6** — identidade de contexto (similaridade/bins/subconjunto/limiar 3→2/classe de situação) e, depois, contar herdada em uso (C1/C2; C3 viola a regra Fase B).
7. **Decisão 7** — valores de pontos/pressão: opções A–I com efeitos previstos; o botão que toca os ≥80% é a inatividade −50, mas o efeito em B não é mensurável neste dataset (falta o log de score por tick, medição M1).
8. **Decisão 8** — cursor do recém-nascido: 0, latest, pai (atual provisório), latest+baseline, ou ponto da última validação (não implementável como está).
9. **Rede de segurança** — variante de desenho (V0–V4) e políticas por classe de falha, com disjuntor obrigatório contra falha sistemática.

## 5. Conformidade

- Nenhuma decisão foi executada; nenhuma regra oficial alterada; nenhum teste enfraquecido; nenhum skip/mock/tolerância novo (as sondas afirmam o comportamento atual, com o gap quantificado).
- `route_planning` sempre ligado sem opção; seed 7 fixa; 2db+x respeitada (nenhum ficheiro de memória/DB tocado nesta onda; as propostas tratam-na explicitamente).
- Commits locais apenas; nada de push, merge, PR ou CI. O HEAD final está 9 commits à frente do remoto `b9498b81` (8 de docs + 1 de testes, mais o `38c8b438` alheio e este relatório).
