# Auditoria de determinismo, reprodutibilidade e equivalência entre execuções
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base de referência:** `bbdd228766ea509de664bf6228e651c923f9e8fa`  
**Escopo:** inspeção estática de seeds, geradores pseudoaleatórios, população, reprodução evolutiva, metadados, gravação e replay. Nenhum código de produção foi alterado. Nenhum teste foi executado nesta etapa.

## 1. Resumo executivo

O NeuralLinkGame já tem componentes reproduzíveis importantes: inicialização neural com seed explícita, mutação de parâmetros e topologia com geradores locais derivados de seed, seleção determinística a partir de avaliação ordenada, física com ordenação explícita em partes críticas e replay de episódios baseado nas ações gravadas.

Mas existem três níveis diferentes que hoje podem ser confundidos:

1. **Repetibilidade de componente:** a mesma operação isolada com a mesma entrada e seed tende a produzir a mesma saída.
2. **Reprodução de episódio:** reaplicar as ações registradas ao mesmo mundo/fase para verificar o resultado físico.
3. **Reprodução integral de experimento:** recriar população, decisões neurais, eventos, mensagens, memória, seleção, herança, mutações e gerações, produzindo o mesmo histórico.

O código oferece suporte parcial aos dois primeiros níveis. Não foi identificado um contrato que garanta o terceiro nível de ponta a ponta.

## 2. Seeds e fluxos aleatórios

### 2.1 Inicialização neural

- `PopulationFactory.create()` usa seed raiz e inicializa cada cérebro com `seed + index`.
- `NeuralNetwork` usa `random.Random(seed)` para inicializar parâmetros.
- O cérebro registra sua seed e `clone()` preserva pesos/biases e seed.
- A configuração da população registra `seed`, `simulation_seed` e `brain_seeds` separadamente.

**Conclusão:** inicialização neural é determinística para a mesma configuração, ordem de criação e implementação.

### 2.2 Mutação e topologia

- `ParameterMutation.mutate()` cria `random.Random(seed)` local e usa sequência determinística para seleção de parâmetros e ruído gaussiano.
- `EvolvableTopologyMutator.mutate()` também usa gerador local, lista ordenada de operações/candidatos e seed explícita.
- `PopulationBreeder.breed()` usa `random.Random(seed)` para escolher pais; deriva seed de mutação a partir de geração e índice do filho; deriva seed de topologia somando constante.
- A operação registra parent ID, seed de mutação, número de parâmetros alterados e operação topológica.

**Conclusão:** os mecanismos de reprodução inspecionados possuem entradas aleatórias explícitas e locais. Com população, avaliação, políticas, ordem e seed idênticas, a reprodução deve ser reproduzível.

### 2.3 RandomStreamFactory

Existe `RandomStreamFactory`, que deriva fluxos nomeados por BLAKE2, evitando dependência do hash aleatório entre processos. Porém a busca de referências no repositório encontrou uso direto apenas na própria implementação, exportação pública, documentação e teste. Não foi encontrado consumidor no fluxo principal de execução/evolução.

O motor ainda usa vários `random.Random(seed)` independentes em classes específicas. Isso é determinístico localmente, mas não constitui uma política central de streams nomeados. A introdução futura de aleatoriedade num subsistema pode exigir coordenar manualmente a derivação de seed e evitar colisões/reuso acidental.

### 2.4 Seed de simulação e seed de evolução

O projeto distingue a seed usada para criar cérebros/reprodução da `SimulationConfig.seed`. A fábrica aceita `simulation_config` separado e registra ambos os valores.

Isso é válido, mas a identidade experimental precisa registrar inequivocamente:
- seed raiz do experimento;
- seed de simulação de cada episódio;
- seed de inicialização de cada cérebro;
- seed de seleção/reprodução por geração;
- seed de cada mutação/topologia;
- seed de controladores aleatórios e subsistemas estocásticos;
- versão do algoritmo que deriva cada seed.

Hoje parte desses dados está em metadados da população ou histórico do nascimento, mas não há um manifesto universal de todos os fluxos consumidos.

## 3. Ordenação e determinismo da evolução

- A avaliação produz ranking; seleção exige que cada membro apareça uma vez e que o ranking esteja ordenado.
- A seleção preserva a ordem do ranking para sobreviventes e usa a ordem original da população para eliminados.
- O breeder seleciona pais a partir de uma lista de IDs produzida pelo mecanismo de diversidade e usa pesos posicionais decrescentes.
- A fábrica cria filhos em ordem de índice; os seeds de mutação dependem desse índice.
- Física ordena explicitamente IDs de entidades em alguns percursos e pares de colisão.
- O digest de eventos entre mundos, contudo, depende da ordem de chegada dos callbacks paralelos (documentado na auditoria de concorrência anterior).

**Risco de reprodutibilidade:** se a ordem de entrada da população, lista de pais, roster, sensores, eventos ou mensagens mudar, o mesmo número de seed pode gerar uma sequência diferente. A seed isolada não identifica a experiência sem o estado ordenado que a consumiu.

**Ponto ainda não comprovado:** equivalência exata de execução serial e paralela. Os episódios trabalham em mundos separados, o que favorece equivalência comportamental, mas eventos globais, memória compartilhada, mensagens e consolidação podem ser sensíveis à ordem.

## 4. Replay de episódio: o que realmente reproduz

`EpisodeReplay.replay()`:
1. valida tipo e versão do documento;
2. valida ID/revisão da fase e fingerprint SHA-256 quando presente;
3. ordena ações por tick e rejeita ticks ausentes/duplicados;
4. reconstrói `SimulationConfig` com seed, delta fixo e limite de passos;
5. aplica as ações gravadas ao `EpisodeRunner`;
6. compara opcionalmente a trajetória original com a trajetória reproduzida.

Isso é um **replay de ações**, não uma reexecução autônoma do cérebro. Ele verifica se o mundo/física reproduz o resultado a partir dos comandos gravados. Não recalcula as decisões neurais nem demonstra que o cérebro, sensores e memórias tomariam as mesmas decisões.

O replay não compara de forma abrangente:
- eventos originais versus eventos reproduzidos;
- observações originais versus observações reproduzidas;
- traces neurais originais versus novos traces;
- estado interno de memória individual/coletiva;
- decisões de aceite, publicação e interpretação;
- estado final completo do mundo/entidades;
- linhagem, seleção e decisões de reprodução.

### 4.1 Parâmetro temporal ausente no replay

O gravador salva `max_duration_seconds` nos metadados do episódio. O replay reconstrói `SimulationConfig` com seed, `fixed_delta_seconds` e `max_steps_per_episode`, mas não passa `max_duration_seconds`.

Se um episódio terminou pelo limite temporal, a reprodução pode não respeitar a mesma condição de encerramento. É uma divergência concreta entre configuração registrada e configuração reconstruída.

### 4.2 Compatibilidade de código

O episódio grava `code_version="0.1.0"`, e o metadata builder do experimento também fixa `code_version="0.1.0"`. O replay não compara essa versão com a versão atual do motor nem rejeita replay de implementação incompatível.

O fingerprint da fase protege o conteúdo da fase, não a implementação da física, sensores, regras, score ou serialização.

## 5. Identidade dos registros e comparação byte a byte

- `EpisodeRunner` cria `episode_id` com `uuid4()`.
- IDs aleatórios são úteis para identidade única, mas tornam registros completos diferentes entre duas execuções equivalentes.
- O recorder armazena seed, versão de código, fase, observações, ações, traces, eventos, trajetória e estados inicial/final.
- Portanto, é possível comparar conteúdo semântico após normalizar IDs e metadados voláteis, mas igualdade byte a byte do JSON não é um critério adequado de equivalência de experimento.

**Direção:** separar identidade de execução (UUID) de identidade determinística do conteúdo (hash canônico dos parâmetros/estado). Um hash de conteúdo deve excluir campos voláteis e declarar explicitamente o que normaliza.

## 6. Metadados insuficientes para reprodução integral

O manifesto atual registra muitos parâmetros importantes, incluindo fase/fingerprint, seeds principais, rede, políticas de seleção/mutação, orçamento, vida e retenção de memória. Ainda assim:

- `code_version` é literal fixo, não commit SHA ou build ID real;
- não há versão global do contrato de aleatoriedade/derivação de seeds;
- não há inventário completo dos streams aleatórios e de seus estados/consumo;
- não há fingerprint canônico de sensores, ordem, semântica por dimensão e configuração completa;
- não há manifesto universal de regras do cenário, componentes, catálogo, objetivos e propriedades fora do fingerprint da fase;
- não há versão/fingerprint de cada subsistema de física, score, descoberta, memória e consolidação;
- o replay não verifica compatibilidade do código e não reproduz a evolução da população.

A falta de algum campo não prova que os resultados estejam errados; limita a capacidade de explicar e reproduzir exatamente um resultado histórico.

## 7. Benchmarks e evidência experimental

- O benchmark multi-seed aceita seeds explícitas, rejeita duplicatas e guarda resultados por seed.
- Isso permite comparar variabilidade entre seeds, em vez de depender apenas de uma média agregada.
- Os benchmarks de episódio usam a mesma seed nas repetições, o que ajuda a comparar custo de execução, mas não é um teste de igualdade dos estados finais.
- Não foi encontrada, na cobertura inspecionada, uma suíte de equivalência completa entre duas execuções independentes de experimento ou entre modo serial e paralelo.
- Testes de replay existentes cobrem ação gravada, ticks, fase/fingerprint, score e trajetória. Eles não provam reprodução das decisões neurais ou do ciclo evolutivo.

Médias de benchmark, tendência de aprendizado e sucesso por seed são métricas descritivas; não provam que a implementação seja determinística nem que uma mudança de motor seja causalmente responsável por melhoria.

## 8. Achados priorizados

### D1. Não existe contrato de reprodução integral de experimento
**Severidade:** alta para validade científica e depuração.

A arquitetura tem componentes determinísticos, mas falta um protocolo que reconstrua e compare toda a cadeia: estado inicial → observação → decisão → ação → consequência → memória → comunicação → seleção → reprodução → próxima geração.

### D2. Replay é de ações, não de decisões neurais
**Severidade:** alta para depuração do comportamento.

O replay atual pode validar a física dado o comando registrado, mas não responde se o cérebro repetiria a decisão, se recebeu os mesmos sensores ou se consultou/aceitou a mesma memória.

### D3. Replay omite `max_duration_seconds`
**Severidade:** média, divergência de configuração concreta.

O gravador registra o limite temporal, mas a reconstrução não o aplica.

### D4. Versão de código não identifica o código real
**Severidade:** alta para reprodução histórica.

`0.1.0` fixo não identifica commit, build, dependências ou versão de contratos. O mesmo rótulo pode representar implementações diferentes.

### D5. Aleatoriedade não é centralizada por streams no motor
**Severidade:** média, risco de manutenção.

`RandomStreamFactory` está disponível, mas não foi encontrado uso no fluxo principal. Subsistemas usam `random.Random(seed)` localmente. A prática funciona em cada componente, mas exige coordenação manual e manifesto de seeds.

### D6. IDs voláteis impedem comparação byte a byte
**Severidade:** baixa para execução; média para ferramentas de comparação.

UUIDs de episódio são apropriados como identidade, mas devem ser normalizados/excluídos de fingerprints determinísticos.

### D7. Equivalência serial/paralela e entre processos não está comprovada
**Severidade:** alta para experimentos reproduzíveis.

A auditoria anterior já identificou ordem variável na agregação de eventos entre membros. Falta teste de equivalência de estados, evidências, mensagens, ranking e descendentes entre modos de execução.

## 9. Testes de regressão propostos

Nenhum teste abaixo foi executado nesta auditoria.

1. Criar duas populações independentes com mesma fase, configuração, seed e ordem; comparar parâmetros iniciais de todos os cérebros.
2. Repetir mutação de parâmetros com o mesmo pai/seed e comparar pesos, biases e contagem de mutações.
3. Repetir mutação topológica com o mesmo pai/seed e comparar operação, topologia e parâmetros.
4. Repetir reprodução de população com mesmo ranking/políticas/seed e comparar pais, IDs, pesos e histórico dos filhos.
5. Alterar somente a ordem de entrada da população; definir se o resultado deve permanecer equivalente ou se a ordem faz parte explícita do contrato.
6. Executar mesma população serial e paralelamente; comparar por indivíduo trajetória, score, eventos, observações, ações e estado final.
7. Repetir experimento completo em diretórios isolados com mesma seed; comparar checkpoints e relatórios após normalizar IDs voláteis.
8. Reproduzir replay de episódio encerrado por `max_duration_seconds`; exigir mesmo tick e status.
9. Corromper/alterar `code_version` no registro; exigir aviso ou bloqueio conforme política de compatibilidade.
10. Comparar eventos originais e reproduzidos, incluindo sequência, tick, payload e proveniência.
11. Comparar observações e traces neurais originais com nova inferência sob estado restaurado.
12. Reproduzir experimento com mensagens coletivas e memória; verificar que conteúdo, aceite, confiança e consolidação coincidem.
13. Verificar que todo subsistema estocástico declara e registra seu fluxo/seed, sem depender de seed global implícita.
14. Criar fingerprint canônico de configuração/estado que ignore UUIDs, timestamps e caminhos locais, mas inclua todas as entradas que alteram o comportamento.
15. Reiniciar a partir de checkpoint e comparar próxima geração com execução sem interrupção.
16. Executar o mesmo experimento em processos Python separados e verificar equivalência, sem depender de `hash()` aleatório do processo.

## 10. Ordem recomendada

1. Definir formalmente três garantias distintas: repetibilidade de componente, replay de ação e reprodução integral de experimento.
2. Completar metadados com commit/build real, configuração completa e versões dos contratos.
3. Corrigir a reconstrução de configuração do replay, incluindo limite temporal.
4. Adicionar comparação de eventos, observações e estado final ao replay.
5. Criar teste de equivalência serial/paralela e repetição multi-processo.
6. Só depois centralizar/normalizar streams aleatórios e introduzir fingerprints canônicos.
7. Construir replay de decisão neural apenas quando o contrato universal de memória, eventos e percepção estiver definido; replay neural sem restaurar essas fontes produziria falsa confiança.

## 11. Limites desta auditoria

- Inspeção estática dos arquivos da branch indicada.
- Não foram realizadas execuções duplicadas nem comparações de estados.
- Nenhum teste foi executado.
- Nenhum código de produção ou teste foi modificado.
- Nenhum CI, PR ou merge foi iniciado.
- `main` permanece intocada.
