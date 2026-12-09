# Atualização da auditoria: fronteira de segurança do conhecimento coletivo e B
Data: 2026-12-07
Branch: `fix/key-door-chat-stall-audit-2026-12-07`

## Escopo

Inspeção estática do sanitizador de mensagens, validação de publicação, leitura histórica, depósito e testes de fronteira. Nenhum código de produção ou teste foi alterado. Nenhum teste foi executado nesta etapa. Nenhum CI, PR ou merge foi iniciado.

## 1. O sanitizador atual remove campos espaciais conhecidos, mas não aplica uma política semântica de B

`memory/world_knowledge.py::_sanitize_collective_payload()` remove recursivamente chaves presentes em `_COLLECTIVE_PRIVATE_KEYS`. A lista cobre ações, vetores genéricos, coordenadas `x/y`, posições, deslocamentos, células, direções, velocidade, rota e caminho. A sanitização é aplicada na publicação e também na leitura de mensagens antigas. O depósito durável também sanitiza os payloads antes de arquivá-los.

Isso é uma defesa útil, mas é uma lista de nomes de campos, não uma política que reconhece a semântica de objetivo oculto. Alguns nomes semanticamente equivalentes não estão na lista atual, incluindo:
- `goal_vector`, `goal_position`, `goal_direction`;
- `distance`, `target_distance`, `goal_distance`;
- `target_position`, `destination`, `waypoint`;
- `objective_location` e campos equivalentes aninhados.

Como o filtro compara nomes normalizados exatos, um produtor pode publicar um desses campos e ele permanecer no payload coletivo. Isso cria uma brecha entre a proteção de sensores/snapshots e a proteção do canal de comunicação/herança.

Não significa que a auditoria tenha observado uma mensagem real vazando B. Significa que o contrato atual não garante a proibição para todas as representações equivalentes.

## 2. O problema é maior que coordenadas literais

A regra do projeto proíbe entregar ao indivíduo informação privilegiada sobre B. Portanto, filtrar apenas `x/y` ou nomes que contenham `position` não basta. Um payload pode revelar B por:
- distância numérica;
- vetor ou direção relativa;
- identificador de destino que seja consultável;
- instrução de rota ou waypoint;
- descrição textual que codifique uma dica privilegiada;
- objeto de dados aninhado com outra nomenclatura.

A política deve ser definida pelo contrato de dados e pela origem/capacidade de acesso, não por uma blacklist cada vez maior de nomes. Debug/telemetria do observador deve ficar em canal separado e não serializável como percepção, chat, herança ou conhecimento consultável pelo cérebro.

## 3. Cobertura de testes existente

`tests/test_collective_memory_boundaries.py` já cobre:
- remoção recursiva de `action`, coordenadas `x/y`, posição e área;
- recusa de novas mensagens `area-discovery`;
- sanitização de mensagens antigas durante leitura;
- sanitização de eventos arquivados e herdados;
- proteção de consultas de descobertas coletivas contra estado/ação espacial.

Ainda não encontrei regressões para os aliases semânticos listados acima, para valores textuais que revelem rota/destino, nem para a passagem de uma dica privilegiada por todos os estágios chat → depósito → baseline → herança → sensor neural.

## 4. Regressões obrigatórias

- Tentar publicar `goal_vector`, `goal_position`, `goal_direction`, `distance`, `target_distance`, `goal_distance`, `target_position`, `destination`, `waypoint` e variantes aninhadas; nenhum conteúdo privilegiado pode chegar ao destinatário.
- Repetir o teste com campos desconhecidos que tenham classificação de segurança explícita, para provar que a política não depende apenas dos nomes atualmente conhecidos.
- Mensagem antiga injetada diretamente no banco deve ser neutralizada na leitura, no arquivamento, na linha de base e na herança.
- Debug do observador pode conter dados de B, mas esses dados nunca podem ser serializados para o estado do indivíduo, chat, depósito, herança ou entrada neural.
- Mensagens sem classificação de segurança suficiente devem ser retidas como não entregáveis até classificação, não presumidas seguras.
- O teste precisa usar um objetivo oculto e verificar a ausência de direção, distância, rota e identificadores consultáveis em todos os canais de aprendizagem.

## 5. Direção arquitetural

O envelope universal de experiência precisa carregar classificação de acesso/proveniência. Dados privados do ambiente e dados de debug devem ter tipo/capacidade diferente de conhecimento que pode ser compartilhado. A passagem para chat, depósito, memória herdada e sensores exige uma política positiva de autorização para cada campo/conteúdo, não apenas remoção de algumas chaves conhecidas.

A regra superior continua sendo: B pode ser usado pelo ambiente para avaliar conclusão, mas não pode orientar o cérebro por qualquer canal indireto.

**Conclusão:** a proteção atual já bloqueia diversas formas comuns de vazamento, mas a sanitização por blacklist não é uma garantia completa de sigilo de B. Essa fronteira precisa ser testada em toda a cadeia de persistência e herança antes de considerar a auditoria de proteção encerrada.
