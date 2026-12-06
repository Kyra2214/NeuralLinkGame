# Relatório consolidado — pendências arquiteturais

**Data:** 2026-12-06  
**Repositório:** `NeuralLinkGame`  
**Branch:** `main`  
**Base desta revisão:** commit atual do checkout no momento da criação do relatório  
**Fontes principais:** `docs/STATUS.md`, `docs/AUDITS.md`, `docs/DECISIONS.md`, `docs/PROJECT.md`, `docs/OPERATIONS.md` e código/testes atuais.

## 1. Escopo e regra de interpretação

Este relatório consolida somente pendências que afetam decisões de arquitetura, contratos, integração ou validação necessária para declarar o produto concluído. Ele separa implementação escrita de comportamento comprovado. A existência de código, teste escrito ou tela declarada não equivale a integração executada, eficácia comportamental ou validação em aparelho.

`docs/STATUS.md` continua sendo a matriz canônica por fase, mas sua fotografia registrada ainda aponta para o commit `ad11534`. O checkout auditado já avançou além desse commit, incluindo a remoção do modo de memória `legacy` do executor A→B e a reconciliação de documentação. Portanto, os itens abaixo devem ser lidos junto com as correções posteriores registradas em `CHANGELOG.md`, `RESUME_SESSION.md` e no topo de `docs/AUDITS.md`.

## 2. Resumo executivo

O núcleo Python possui uma arquitetura funcional ampla e evidência de suíte automatizada verde em uma execução anterior. As principais pendências não são, neste momento, um defeito concreto já reproduzido no núcleo; são decisões de contrato, integração Android, evidência experimental e preparação de distribuição.

As pendências de maior prioridade para uma declaração de conclusão são:

1. atualizar a fotografia canônica de `docs/STATUS.md` para o commit atual e reconciliar contagens/evidências;
2. decidir o destino de `phase_payload` e das duas APIs públicas potenciais identificadas na auditoria estática;
3. demonstrar experimentalmente retenção, transferência, generalização, aprendizagem A→B, cooperação e influência causal da memória;
4. executar JUnit/Kotlin, instrumentação, instalação e validação em aparelho Android;
5. concluir benchmark físico, calibração dos perfis móveis, serviço em primeiro plano e recuperação sob encerramento do processo;
6. fechar release assinada, SBOM transitivo/inventário nativo e política de licenças efetivamente empacotadas.

Nenhum desses itens autoriza inferir uma falha de produção sem execução correspondente. Eles bloqueiam a afirmação de produto finalizado ou release validada.

## 3. Decisões arquiteturais abertas

### 3.1 `phase_payload` — contrato externo ainda não decidido

**Local:** `src/neural_link_game/persistence/phase_codec.py`.  
**Situação:** a função valida o envelope e devolve o payload bruto, mas não possui consumidor interno identificado; os consumidores conhecidos usam `encode_phase`/`decode_phase`.

**Decisão necessária:** escolher uma das alternativas, sem remoção por inferência:

- formalizar `phase_payload` como API pública, documentar seu contrato e criar teste de contrato real; ou
- marcar/depreciar e remover em mudança compatível, depois de verificar consumidores externos.

**Classificação:** decisão de API/compatibilidade, não defeito confirmado.

### 3.2 `ComponentHost.__contains__` — API pública potencial

**Local:** `src/neural_link_game/domain/components.py`.  
**Situação:** implementa `component_type in host`; não há consumidor interno inequívoco, mas o protocolo é plausível como conveniência pública.

**Decisão necessária:** manter como API pública e criar contrato/documentação quando houver consumidor real, ou declarar que não faz parte da API e removê-la em mudança própria.

**Classificação:** decisão de API, não código morto comprovado.

### 3.3 `IndividualSpatialMap.__len__` — API pública potencial

**Local:** `src/neural_link_game/engine/individual_map.py`.  
**Situação:** `len(mapa)` é semanticamente válido, mas não há uso interno inequívoco na auditoria estática.

**Decisão necessária:** manter e documentar como API, ou remover somente após confirmar que consumidores externos não dependem dela.

**Classificação:** decisão de API, não defeito confirmado.

### 3.4 Próximo submódulo de evolução

**Local:** `docs/STATUS.md`, seção F1.  
**Situação:** F1.A.1, F1.A.3 e F1.A.4 estão integrados; o próximo submódulo F1 ainda não foi definido.

**Decisão necessária:** escolher o próximo objetivo de evolução com critérios mensuráveis — por exemplo, benchmark multi-seed, estabilidade de ranking, retenção de elite ou generalização — antes de adicionar mais mecanismos.

**Classificação:** planejamento arquitetural/experimental.

## 4. Lacunas de integração do núcleo

### 4.1 Produtor semântico de `path.wrong`

`ScoreTracker` aceita o evento `path.wrong`, mas a auditoria não encontrou um produtor atual para `report_wrong_path()`. Colisão, repetição ou obstáculo não devem ser convertidos automaticamente em erro de caminho, porque não provam consequência semântica.

**Pendência:** definir qual regra/entidade conhece uma consequência de caminho errado e conectar esse produtor com teste de integração. Até lá, o evento permanece uma capacidade explícita disponível, não uma falha do motor.

### 4.2 Influência causal da memória nas decisões

A memória semântica, habilidades e sinais coletivos já podem entrar na observação e a ação continua sendo produzida pela rede neural. Ainda não há prova causal ponta a ponta de que uma informação armazenada altera uma decisão futura de forma útil, sem injeção de trajetória, comando ou rota.

**Pendência:** protocolo controlado com seeds, grupo de controle, memória presente/ausente, observação comparável, ação, consequência e análise estatística. Teste unitário de dimensão ou presença de sensor não substitui esse experimento.

### 4.3 Herança, retenção e consolidação

A infraestrutura de herança sob demanda, consolidação incremental e memória 2+X existe e possui testes. Permanecem sem prova experimental suficiente a retenção útil ao longo de gerações, a transferência para contextos novos, a ausência de contaminação indevida de linhagem e o custo de manter o conhecimento consolidado.

**Pendência:** experimento multi-geração controlado com comparação sem memória, memória herdada e memória coletiva; registrar taxa de retenção, desempenho, evidências importadas, tamanho dos bancos e tempo por rodada.

## 5. Pendências comportamentais e de pesquisa

Estas pendências não devem ser resolvidas apenas adicionando mais código sem protocolo de medição.

- **Aprendizagem A→B:** a execução headless, população e evolução existem; ainda falta demonstrar melhora sustentada e reprodutível em múltiplas seeds.
- **Generalização:** ainda não está demonstrado que o comportamento aprendido transfere para mapas, posições, obstáculos ou objetivos não vistos.
- **Transferência e especialização:** curriculum e cooperação possuem infraestrutura, mas faltam experimentos que mostrem retenção, especialização causal e transferência útil.
- **Cooperação eficaz:** mensagens, papéis, objetivos compartilhados e máscaras existem; falta medir se a cooperação melhora o resultado em relação a controles individuais e comunicação inerte.
- **Regressão multi-geração:** elitismo e mutação têm regressões automatizadas, mas a eficácia da preservação genética em aprendizagem real ainda exige benchmark multi-seed.
- **Recompensa retroativa tardia:** a infraestrutura de validação tardia existe; falta medir se a recompensa melhora seleção/aprendizagem sem introduzir viés ou dupla contagem.
- **Custo de memória e chat:** há mecanismos de TTL, arquivamento, cursor e depósito; falta medir custo por tick/rodada e o efeito de receber conhecimento no comportamento.

## 6. Pendências Android e validação física

### 6.1 Testes Kotlin/JUnit e instrumentação

O repositório contém testes Kotlin/JUnit, mas o workflow atual não os executa. Também não há evidência de testes instrumentados ou instalação automatizada em aparelho.

**Pendência:** incluir execução de JUnit/Kotlin no CI, executar instrumentação quando aplicável e registrar os resultados separados dos testes Python.

### 6.2 Validação em aparelho real

Ainda não há validação física de rotação, tamanhos de tela, acessibilidade, consumo de energia, serviço em primeiro plano, permissões de notificação, `specialUse`, desempenho térmico ou recuperação após encerramento pelo sistema.

**Pendência:** validar em pelo menos uma matriz de aparelhos/versões Android autorizada, preservando logs, versão, ABI, APK e condições de execução.

### 6.3 Editor, laboratório e integração visual

O editor avançado, galeria, laboratório, comparação de experimentos, rotas, sensores, grupos, prefabs, camadas e playtest estão implementados em parte no Android. A existência dessas telas não comprova usabilidade, consistência visual, acessibilidade ou fluxo completo em dispositivo.

**Pendência:** teste visual/funcional em aparelho, incluindo criação, edição, salvamento, reabertura, undo/redo, rotação, seleção múltipla, camadas, playtest e comparação de resultados.

### 6.4 Perfis móveis e `ExecutionBudget`

Os perfis Econômico, Equilibrado e Desempenho e os limites adaptativos estão integrados, mas os números são heurísticos. O limite rígido de memória por plataforma e o efeito de Battery Saver/temperatura ainda precisam de calibração real.

**Pendência:** benchmarkar os perfis em aparelhos, comparar PSS/RSS, workers, população, latência, energia e temperatura; então ajustar os limites com evidência.

## 7. Desempenho, portabilidade e distribuição

### 7.1 Benchmark em aparelhos

O protocolo define cenários de MLP, sensores, física e geração completa, com aquecimento, P50/P95, throughput, memória, bateria e temperatura. Nenhum resultado físico foi coletado na fotografia consolidada.

**Pendência:** executar o protocolo em três classes de aparelho antes de portar hotspots ou declarar desempenho.

### 7.2 Paridade Python/Kotlin

Existem vetores de paridade Python para MLP e raios. Ainda falta consumidor Kotlin, paridade de física/colisões e uma estratégia de PRNG portável para determinismo entre linguagens.

**Pendência:** executar os vetores no lado Kotlin, comparar tolerâncias, adicionar física e decidir/implementar uma fonte de aleatoriedade reproduzível entre Python e Kotlin.

### 7.3 Release, assinatura e SBOM

O CI demonstra APK debug, não release assinada. A configuração de assinatura e ABIs está escrita, mas não há evidência de keystore de release, build release, publicação ou verificação final do artefato.

O gerador SBOM atual ainda não exporta completamente o grafo transitivo nem as versões gerenciadas por BOM; o inventário nativo real por ABI também não foi executado.

**Pendência:** gerar release em ambiente seguro, assinar, verificar manifesto/checksums, produzir SBOM transitivo e inventário nativo por ABI, e revisar licenças dos componentes efetivamente empacotados.

### 7.4 Serviço em primeiro plano e recuperação

O serviço, notificação e retomada por checkpoint estão escritos, mas não validados sob encerramento pelo sistema, falta de notificação, rotação, pressão de memória ou retomada real.

**Pendência:** teste em aparelho com interrupções controladas, recuperação, consistência de checkpoint e limpeza de recursos.

## 8. Pendências de editor e domínio avançado

Mesmo com o runtime implementado em parte, ainda precisam de validação ou integração completa:

- combinações de corpos, sensores, colisores e regras não cobertas;
- oclusão, perseguição, combate e mapas compostos;
- edição/inspeção visual completa de grafos de objetivos;
- mais elementos e propriedades avançadas no editor;
- ângulos arbitrários, camadas e referências após exclusão;
- paridade entre fase criada no editor, fase reaberta e fase executada;
- acessibilidade e comportamento em diferentes densidades/tamanhos de tela.

Esses itens são principalmente lacunas de integração e validação, não indicação automática de defeito no código atual.

## 9. Itens históricos que não são pendências atuais

Os seguintes temas foram investigados ou corrigidos e não devem ser reabertos como defeitos sem nova evidência:

- modo de arquitetura de memória `legacy` do executor A→B: removido do `main`, de `_make_life` e dos testes; o contrato atual é 2+X;
- escala de movimento mini-grid, identidade de evidências, importação/promoção de memória, herança lazy, consolidação incremental, origem ausente, backups e erros esperados de CLI: correções registradas;
- falhas históricas dos workflows antigos que não foram reproduzidas no checkout atual;
- lacunas de cobertura dinâmica: baixa cobertura é sinal de investigação, não prova de defeito;
- build Android bloqueado no sandbox por ausência de SDK/localização válida: limitação de infraestrutura, não defeito confirmado do app;
- `penalty_regime="legacy"`: é regime de penalidade suportado e não deve ser confundido com a antiga arquitetura de memória.

## 10. Ordem recomendada de fechamento

1. Atualizar `docs/STATUS.md` com o commit atual e reconciliar as contagens/evidências de CI.
2. Fechar as três decisões de API (`phase_payload`, `ComponentHost.__contains__`, `IndividualSpatialMap.__len__`) com ADR/teste/remoção deliberada.
3. Definir o próximo submódulo F1 e o protocolo de benchmark multi-seed.
4. Executar os protocolos de aprendizagem, memória, generalização, transferência e cooperação com controles.
5. Adicionar/rodar JUnit/Kotlin e instrumentação no CI.
6. Executar validação em aparelho, incluindo editor, serviço, recuperação, rotação, acessibilidade e perfis móveis.
7. Rodar benchmark físico e calibrar `ExecutionBudget`.
8. Fechar paridade Python/Kotlin, PRNG portável, release assinada, SBOM transitivo e inventário nativo.
9. Atualizar novamente `STATUS.md`, `OPERATIONS.md` e a auditoria final apenas com evidências executadas.

## 11. Critério de encerramento

A auditoria arquitetural só deve ser considerada encerrada quando cada item aberto tiver uma destas saídas explícitas:

- decisão aceita e contrato documentado;
- implementação integrada com teste executado;
- experimento executado com protocolo, seed e resultado;
- validação Android executada em CI/aparelho;
- ou decisão formal de manter a pendência fora do escopo da release.

Até lá, o estado correto é **núcleo Python amplamente implementado, integração Android e eficácia comportamental parcialmente validadas, release não concluída**.
