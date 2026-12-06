# Auditoria Final Independente — NeuralLinkGame

**Data:** 2026-12-06
**Repositório:** `Kyra2214/NeuralLinkGame`
**Branch auditada:** `audit/second-independent-2026-12-06`
**SHA auditado na entrada do Módulo 13:** `a5fc59abffe14c5dfc39cfbb757f68aae3c4e0b8`
**Escopo:** Módulo 13/13 — auditoria cruzada, consolidação final e validação da suíte.

## 1. Integridade do estado auditado

A branch remota foi consultada com `git fetch --all --prune` e `git ls-remote`. O ref remoto `origin/audit/second-independent-2026-12-06` apontou para `a5fc59abffe14c5dfc39cfbb757f68aae3c4e0b8`. O checkout local foi criado como branch de rastreamento da branch remota existente; nenhuma branch adicional foi criada. `HEAD` local e upstream coincidiram, e a árvore estava limpa.

Foram lidos integralmente `REGRAS_DO_PROJETO.md`, `README.md`, `SEGUNDA_AUDITORIA_INDEPENDENTE_2026-12-06.md`, `PROGRESSO_SEGUNDA_AUDITORIA_2026-12-06.md` e `audit-notes/module-01.md` até `audit-notes/module-12.md`. Os 12 relatórios anteriores estavam presentes e publicados na branch. Nenhuma alteração em produção, testes oficiais, regras ou configurações foi feita nesta etapa.

## 2. Metodologia do fechamento

O fechamento confrontou cada conclusão dos módulos anteriores com as regras normativas, verificou referências cruzadas e separou achados canônicos de reexames ou duplicidades. A revisão deu atenção especial a sensores e exposição indireta de B; exploração, pressão e penalidades; memória, mensagens e aceitação; pontuação, eventos persistidos e recompensas tardias; evolução e seleção; checkpoints e recovery; configurações e CLIs; e falhas parciais com reutilização de diretórios.

Foram repetidas verificações de estado Git, comparação de alterações em `src`, `tests` e `REGRAS_DO_PROJETO.md`, busca dos símbolos críticos e compilação. Foram executadas sondas finais por inspeção dos caminhos já documentados. As sondas dos módulos anteriores foram tratadas como evidência individual e não foram somadas como testes únicos quando havia sobreposição.

## 3. Situação dos 13 módulos

| Módulo | Situação final | Evidência principal |
|---|---|---|
| 1 — Documentação e contratos | Parcialmente conforme | `audit-notes/module-01.md`; DOC-01 a DOC-05 |
| 2 — Mundo, terreno e movimentação | Parcialmente conforme | `audit-notes/module-02.md`; M2-01 |
| 3 — Sensores, observação e planejamento | Parcialmente conforme | `audit-notes/module-03.md`; M3-01, M3-02 |
| 4 — Exploração, pressão e penalidades | Parcialmente conforme | `audit-notes/module-04.md`; A14–A17 |
| 5 — Descoberta global, memória e conhecimento | Parcialmente conforme | `audit-notes/module-05.md`; A18–A20 |
| 6 — Pontuação, ranking e seleção | Parcialmente conforme | `audit-notes/module-06.md`; A21–A27 |
| 7 — Evolução, reprodução e herança | Parcialmente conforme | `audit-notes/module-07.md`; A28–A29 |
| 8 — Persistência, checkpoints e isolamento | Parcialmente conforme | `audit-notes/module-08.md`; A30–A32 |
| 9 — Executor A→B | Parcialmente conforme | `audit-notes/module-09.md`; A33 |
| 10 — Ranking e seleção | Parcialmente conforme | `audit-notes/module-10.md`; A34 |
| 11 — Validação de `max-steps` | Conforme nos cenários auditados | `audit-notes/module-11.md`; nenhum achado novo |
| 12 — Configurações, CLI e exemplos | Parcialmente conforme | `audit-notes/module-12.md`; A35–A39 |
| 13 — Auditoria cruzada e consolidação | Concluído; diagnóstico final não conforme integralmente | Este relatório |

O resultado global não é conformidade integral. A suíte aprovada demonstra que os testes existentes passam na revisão executada; não elimina os defeitos e riscos reproduzidos por sondas independentes nem as limitações de cobertura descritas abaixo.

## 4. Classificação consolidada dos achados

As categorias usadas são as previstas no protocolo: **CONFIRMADO**, **PARCIALMENTE CONFIRMADO**, **NÃO REPRODUZIDO**, **DUPLICADO**, **SUPERADO** e **INCONCLUSIVO**. “Confirmado” significa que o comportamento ou a inconsistência foi reproduzido com evidência; não significa necessariamente violação normativa automática. Os IDs históricos foram preservados.

### 4.1 Achados A01–A39

| ID | Módulo | Descrição resumida | Classificação | Impacto nas regras | Evidência |
|---|---:|---|---|---|---|
| A01 | 2 | Escala de movimento por mini-célula | NÃO REPRODUZIDO | Nenhuma violação observada nos cenários executados | `module-02.md` reprodução de movimento |
| A02 | 3 | Exposição de B por sensores/caminhos alternativos | PARCIALMENTE CONFIRMADO | Pode contrariar missão sem pistas fora do caminho normal | `module-03.md`; M3-01/M3-02 |
| A03 | 1–12 | ID histórico sem evidência original publicada suficiente | INCONCLUSIVO | Não é possível confirmar ou descartar sem o relatório histórico completo | Protocolos referenciam A01–A13, mas a árvore publicada não contém a evidência original |
| A04 | 1–12 | ID histórico sem evidência original publicada suficiente | INCONCLUSIVO | Não classificável com segurança | Mesmo limite documental de A03 |
| A05 | 1–12 | ID histórico sem evidência original publicada suficiente | INCONCLUSIVO | Não classificável com segurança | Mesmo limite documental de A03 |
| A06 | 1–12 | ID histórico sem evidência original publicada suficiente | INCONCLUSIVO | Não classificável com segurança | Mesmo limite documental de A03 |
| A07 | 1–12 | ID histórico sem evidência original publicada suficiente | INCONCLUSIVO | Não classificável com segurança | Mesmo limite documental de A03 |
| A08 | 1–12 | ID histórico sem evidência original publicada suficiente | INCONCLUSIVO | Não classificável com segurança | Mesmo limite documental de A03 |
| A09 | 3 | Divergência entre observação neural e observação persistida | NÃO REPRODUZIDO | Caminhos examinados preservam a observação usada na decisão | `module-03.md` e 19 testes focados |
| A10 | 1–12 | ID histórico sem evidência original publicada suficiente | INCONCLUSIVO | Não classificável com segurança | Mesmo limite documental de A03 |
| A11 | 1–12 | ID histórico sem evidência original publicada suficiente | INCONCLUSIVO | Não classificável com segurança | Mesmo limite documental de A03 |
| A12 | 1–12 | ID histórico sem evidência original publicada suficiente | INCONCLUSIVO | Não classificável com segurança | Mesmo limite documental de A03 |
| A13 | 1–12 | ID histórico sem evidência original publicada suficiente | INCONCLUSIVO | Não classificável com segurança | Mesmo limite documental de A03 |
| A14 | 4 | Pressão global durante exploração nova para o indivíduo | CONFIRMADO | Tensão com a proteção de exploração válida sem descoberta global | `module-04.md`, sonda de 150 passos |
| A15 | 4 | Descoberta próxima da origem reduz pressão ao intervalo de um tick | CONFIRMADO | Penalidade de -10 pode dominar exploração válida e bônus inicial | `module-04.md`, episódio integrado |
| A16 | 4 | D9 e -50 aplicados na mesma sequência estacionária | CONFIRMADO | Possível duplicação de punição pelo mesmo comportamento | `module-04.md`, teste e sonda com score -51 |
| A17 | 4 | Microdeslocamento acima do limiar evita -50 sem progresso | PARCIALMENTE CONFIRMADO | Brecha condicional contra inatividade; aplicabilidade ao cérebro padrão não provada | `module-04.md`, controlador customizado |
| A18 | 5 | Agregação semântica sem escopo de fase/revisão/experimento | PARCIALMENTE CONFIRMADO | Risco condicional de mistura se o banco for reutilizado | `module-05.md`, assinatura arredondada |
| A19 | 5 | Mensagem semântica interpretada sem validação/aceite | CONFIRMADO | Conhecimento não validado pode influenciar memória/sensores | `module-05.md`, ingestão real do `EpisodeRunner` |
| A20 | 5 | Leitor genérico reapresenta chat antigo com cursor zero e TTL ausente | PARCIALMENTE CONFIRMADO | Replay condicional; não reproduzido na configuração A→B auditada | `module-05.md`, banco reaberto |
| A21 | 6 | Penalidade não aparece necessariamente em eventos de `EpisodeResult` | CONFIRMADO | Perda de rastreabilidade de score e eventos | `module-06.md` |
| A22 | 6 | `apply_progress_feedback` aceita direção incompatível | CONFIRMADO | API permite feedback semanticamente inconsistente | `module-06.md` |
| A23 | 6 | Proteção de -30 depende da etiqueta canônica | PARCIALMENTE CONFIRMADO | Alias genérico pode contornar a suspensão do -30 | `module-06.md`; reexame em `module-12.md` |
| A24 | 6/10 | Evaluator genérico score-first por padrão | CONFIRMADO | Risco de política; não prova violação automática das regras | `module-06.md`, `module-10.md` |
| A25 | 6 | Empate completo depende da ordem de entrada | CONFIRMADO | Determinismo depende do contrato de desempate | `module-06.md` |
| A26 | 6/9 | A→B usa seleção própria score-first | CONFIRMADO | Política de seleção diverge do evaluator genérico; distância a B não foi usada | `module-06.md`, `module-09.md` |
| A27 | 6/9 | Recompensa tardia ocorre após seleção no A→B e antes no fluxo genérico | CONFIRMADO | Pode alterar sobrevivência dependendo do executor | `module-06.md`, `module-09.md` |
| A28 | 7 | `expand_brain` aceita dimensão inválida ou erro incidental | CONFIRMADO | Contrato de API inconsistente | `module-07.md` |
| A29 | 7 | Genealogia aceita geração/identidades/relações inválidas | CONFIRMADO | Integridade de dados persistidos comprometida em entrada não confiável | `module-07.md` |
| A30 | 8 | Snapshot aceita NaN, infinito e geração negativa | CONFIRMADO | Estado restaurado pode violar invariantes físicos e de progresso | `module-08.md` |
| A31 | 8 | Checkpoint inválido é listado como válido e impede fallback | CONFIRMADO | Resume pode falhar mesmo com checkpoint íntegro anterior | `module-08.md` |
| A32 | 8 | Recovery aceita reconciliação em geração negativa | CONFIRMADO | Diário pode registrar progresso impossível | `module-08.md` |
| A33 | 9 | Exceção na criação deixa artefatos e bloqueia reutilização | CONFIRMADO | Falha operacional sem resumo, cleanup ou retomada interna | `module-09.md` |
| A34 | 10 | Tipos não comparáveis em `survival_ratio` geram `TypeError` incidental | CONFIRMADO | Rejeição de configuração não é uniforme | `module-10.md` |
| A35 | 12 | Metadata textual `"false"` habilita `GoalVectorSensor` | CONFIRMADO | Violação direta da regra de missão sem pistas | `module-12.md`, fase temporária |
| A36 | 12 | `ranking_mode=stable` perdido no checkpoint da próxima geração | CONFIRMADO | Resume pode alterar silenciosamente a política e o sobrevivente | `module-12.md` |
| A37 | 12 | `--output` colide e substitui banco ou log | CONFIRMADO | Artefato persistido é corrompido/substituído sem aviso | `module-12.md`, duas sondas temporárias |
| A38 | 12 | Booleano aceito como intervalo temporal | CONFIRMADO | Um step avança 1 s em vez de 1/60 s | `module-12.md` |
| A39 | 12 | `storage_benchmark` termina com traceback para faixa inválida | CONFIRMADO | Contrato de erro da CLI é inconsistente | `module-12.md` |

### 4.2 Achados com IDs complementares e documentais

| ID | Módulo | Descrição resumida | Classificação | Impacto | Evidência |
|---|---:|---|---|---|---|
| M2-01 | 2 | Centro físico de bloco rotacionado diverge do centro geométrico | CONFIRMADO | Colisão pode ocorrer fora da geometria declarada | `module-02.md`, diferença `(+0,5; -1,0)` |
| M3-01 | 3 | Zona `GOAL` com tipo textual alternativo é detectada por raio | PARCIALMENTE CONFIRMADO | Caminho alternativo expõe direção/distância de B | `module-03.md` |
| M3-02 | 3 | Snapshot reativa `GoalVectorSensor` sem autorização da fase | CONFIRMADO | Caminho de restauração fornece direção/distância de B | `module-03.md` |
| DOC-01 | 1 | README aponta fotografia de estado para commit incorreto | CONFIRMADO | Reduz reprodutibilidade documental | `module-01.md` |
| DOC-02 | 1 | SHA declarado e SHA efetivamente publicado são confundidos | CONFIRMADO | Ambiguidade de versão auditada | `module-01.md` |
| DOC-03 | 1 | Decisão documenta cinco indivíduos, executor usa dez | CONFIRMADO | Reproduções e carga podem divergir | `module-01.md` |
| DOC-04 | 1/6 | Campo legado `repeated_cell=-30` parece aplicável | PARCIALMENTE CONFIRMADO | Consumidor externo pode reintroduzir semântica suspensa | `module-01.md`, `module-06.md` |
| DOC-05 | 1/4 | Help da CLI descreve semântica obsoleta para `contextual` | CONFIRMADO | Contrato público contradiz runtime e regras | `module-01.md`, `module-04.md` |

## 5. Contagens e duplicidades

Considerando os 39 IDs A e os oito IDs complementares M/DOC, há **47 registros consolidados**: **29 CONFIRMADOS**, **6 PARCIALMENTE CONFIRMADOS**, **2 NÃO REPRODUZIDOS**, **10 INCONCLUSIVOS**, **0 DUPLICADOS** e **0 SUPERADOS** como classificação final independente. A contagem não transforma referências históricas em novos achados.

A02 é o achado histórico canônico para a exposição de B; M3-01 e M3-02 são decomposições documentadas de seus caminhos alternativos, não novos defeitos independentes. A24/SCO-03 e A27/SCO-04 representam o mesmo eixo de política/ordenação já reexaminado, sem novo ID. A26 e A27 foram reexaminados nos Módulos 9 e 10, mas não duplicados. A33 e A37 são distintos: o primeiro trata exceção durante criação e resíduos parciais; o segundo trata colisão de caminhos em execução normal. DOC-04 e A23 são relacionados, mas o primeiro é ambiguidade documental/serialização e o segundo é comportamento de API genérica.

Os nomes históricos por área (`MOV-*`, `SEN-*`, `OBS-*`, `EXP-*`, `MEM-*`, `SCO-*`) foram preservados nos relatórios dos módulos. Eles não foram convertidos artificialmente em A03–A13. Os problemas antigos explicitamente testados como eliminados ou não reproduzidos permanecem registrados como **SUPERADOS** ou **NÃO REPRODUZIDOS** nos relatórios de origem, mas não foram contados como novos registros duplicados nesta tabela.

## 6. Confronto com as regras fundamentais

O caminho normal A→B não fornece B ao cérebro por sensores padrão, não usa distância de B para score/ranking/seleção nos caminhos examinados e reconhece vitória pelo estado físico do episódio. Isso é compatível com missão sem pistas, exploração central e distinção entre descoberta individual e global.

A conformidade, contudo, não é integral. A35, M3-01 e M3-02 demonstram caminhos alternativos que expõem B; A14 e A15 mostram pressão global que pode penalizar exploração individual válida ou cobrar em frequência excessiva; A16 mostra sobreposição de D9 e -50; e A17 demonstra uma evasão condicional por microdeslocamento. A23 e DOC-04 mantêm risco residual em torno da suspensão da penalidade -30. A19 mostra aceitação sem validação no caminho semântico, contrariando a expectativa de conhecimento legitimamente aceito.

A herança de mapa não impõe rota nos caminhos avaliados. A herança e os experimentos permanecem separados nas configurações testadas, mas A18 e A20 demonstram que APIs genéricas dependem de escopo, cursor e ciclo de vida configurados corretamente. A36 demonstra que persistência pode alterar a política de seleção no resume. A31 e A33 demonstram que falhas parciais podem impedir recuperação ou reutilização segura.

## 7. Interações entre módulos

1. **Sensores e B:** A35 amplia A02 por uma entrada textual truthy; M3-01 e M3-02 cobrem tipos e restauração. O caminho normal seguro não elimina os caminhos alternativos.
2. **Exploração e penalidades:** A14/A15 conectam descoberta global e pressão; A16 conecta D9 e inatividade; A17 conecta o limiar geométrico a controladores customizados. O impacto é maior quando uma vida está em regime com D9 habilitado e sem descoberta global recente.
3. **Memória, mensagens e aceitação:** A18, A19 e A20 combinam escopo incompleto, ingestão sem aceite e replay potencial. A configuração A→B adiciona diretórios isolados, cursor de nascimento e TTL, reduzindo, mas não eliminando, o risco da API genérica.
4. **Pontuação, seleção e recompensas:** A21 perde parte da rastreabilidade; A24/A26 separam políticas; A27 muda o momento da recompensa. Em conjunto, a mesma evidência pode afetar executores diferentes em momentos diferentes.
5. **Evolução e persistência:** A28/A29 afetam fronteiras de contrato e genealogia; A30–A32 afetam estado persistido; A36 mostra que a política de ranking pode mudar no resume. Os testes passam, mas entradas adversariais não são uniformemente rejeitadas.
6. **Execução e artefatos:** A33 deixa resíduos após exceção; A37 permite colisões em execução normal. Ambos podem impedir reexecução limpa, mas são mecanismos distintos e não foram fundidos em um único achado.

## 8. Validação final da suíte

Comando principal:

```bash
PYTHONPATH=/tmp/module13-pytest:src PYTHONDONTWRITEBYTECODE=1 \
  python3 -m pytest -q -p no:cacheprovider
```

Resultado observado: **2212 passed, 33 subtests passed in 65.31s (0:01:05)**. Falhas: **0**. Testes ignorados/deselecionados: **0** na execução completa. Warnings reportados pelo comando: **nenhum**. O pacote `pytest` foi instalado apenas em `/tmp/module13-pytest`, fora do repositório; nenhum arquivo de dependência foi criado no projeto.

Verificação complementar:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m compileall -q src tests
```

Resultado: compilação aprovada, código de saída 0.

A primeira tentativa sem `pytest` não foi considerada resultado da suíte: falhou antes da coleta porque o módulo não estava instalado. A execução válida foi repetida após instalar a dependência fora do repositório.

## 9. Limitações restantes

A aprovação da suíte não prova ausência de defeitos, aprendizagem útil, melhoria causal de score, qualidade de trajetória, vitória em campanha evolutiva longa, validação Android, JUnit, teste em aparelho, benchmark físico ou ausência de corridas concorrentes. As sondas adversariais continuam delimitadas aos caminhos descritos nos módulos.

Os IDs A03–A08 e A10–A13 foram exigidos pelo protocolo, mas a árvore publicada não contém o relatório histórico completo que defina seus enunciados e evidências originais. Eles foram preservados como **INCONCLUSIVOS**, sem inventar descrições ou declarar conformidade.

Não foi executado kill real em todas as janelas de persistência, queda de energia, stress concorrente longo, campanha multi-seed prolongada ou experimento completo de aprendizagem. O relatório também não certifica que consumidores externos não utilizem APIs genéricas fora das configurações auditadas.

## 10. Conclusão técnica geral

Os 13 módulos foram documentados e revisados. O estado auditado passa integralmente a suíte automatizada disponível e mantém separação adequada entre código/testes e documentação, mas não atende integralmente às regras do projeto nem a todos os contratos de robustez examinados. Permanecem achados confirmados de exposição alternativa de B, pressão e penalidades, memória sem validação, política de seleção, integridade de estado, recuperação, artefatos de execução e contratos de CLI/configuração.

Este fechamento é um diagnóstico consolidado. Nenhum problema foi corrigido, nenhum teste foi alterado, nenhuma regra foi modificada e nenhum merge foi feito. A auditoria termina com a publicação deste relatório e a confirmação do estado remoto na mesma branch de auditoria.
