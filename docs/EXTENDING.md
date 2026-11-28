# Guia técnico de extensões

Este documento descreve os pontos de extensão existentes no NeuralLinkGame. A API ainda é experimental; extensões devem declarar as versões de Python e do schema de fase que suportam.

## Fronteiras arquiteturais

- `domain/`: modelos e regras puras do domínio, sem dependência de UI.
- `engine/`: ciclo de simulação, sistemas, episódios e coordenação.
- `editor/`: autoria, validação, biblioteca e serialização de fases.
- `neural/`: inferência e estruturas da rede neural autoral.
- `evolution/`: população, seleção, reprodução e mutação.
- `memory/`: memória episódica e conhecimento coletivo.
- `persistence/`: repositórios, migrações, checkpoints e recuperação.
- `lab/`: métricas, experimentos, replay, comparação e pesquisa.
- `cooperation/`: mensagens, papéis e objetivos compartilhados.
- `distribution/`: pacotes portáteis e fluxo de transporte.

Mantenha dependências apontando para dentro das camadas. O domínio não deve importar Tkinter, renderizadores ou componentes de interface.

## Adicionar uma entidade de cenário

1. Defina o tipo e suas propriedades no catálogo de elementos do domínio.
2. Descreva os dados persistidos no documento de fase.
3. Implemente o componente ou comportamento no motor.
4. Conecte o carregador de fases ao novo tipo.
5. Documente eventos, condições, ações e estados persistidos.
6. Inclua uma fase demonstrativa que exercite o caso.
7. Registre mudanças incompatíveis em uma nova versão de schema e em uma migração explícita.

Entidades do cenário não devem assumir o controle do cérebro do indivíduo. O agente recebe observações por sua interface sensorial e emite ações pelo contrato de movimento.

## Adicionar sensores ou corpos

Um perfil corporal declara dimensões e capacidades sensório-motoras. Sensores devem expor descritores estáveis e vetores com dimensão declarada. A rede neural recebe o vetor, não referências aos componentes concretos.

Ao alterar a dimensão de entrada ou saída, preserve a informação de topologia no checkpoint e defina como snapshots antigos serão carregados. Não presuma que pesos de topologias diferentes sejam diretamente intercambiáveis.

## Adicionar controladores e protocolos de pesquisa

Controladores devem consumir observações e devolver ações compatíveis com o corpo. Protocolos experimentais devem fixar, no mínimo, seeds, fase/revisão, tamanho de população, gerações e variante. Registre resultados negativos e limitações junto aos resultados positivos.

Comparações entre papéis são inicialmente descritivas. Não interprete diferença de score como evidência causal de especialização sem desenho experimental, controle de confundidores e análise estatística.

## Formato de fase

O documento usa JSON UTF-8 com envelope `kind`, `schema_version` e `payload`. Consulte [Formato de fase](PHASE_FORMAT.md). Não altere silenciosamente o significado de campos existentes.

- Campos opcionais novos devem ter defaults retrocompatíveis.
- Mudanças semânticas incompatíveis exigem incremento de schema.
- Migrações devem ser determinísticas, explícitas e não destrutivas.
- Arquivos desconhecidos ou versões futuras devem ser recusados, não reinterpretados.

## Persistência e extensões de dados

Use os repositórios de `persistence/` e `lab/` em vez de escrever diretamente em caminhos internos. Prefira gravação atômica, identificadores seguros e validação antes de substituir documentos. Nunca apague experimentos, evidências ou checkpoints como parte de uma migração automática.

## Distribuição de extensões

Uma extensão externa deve documentar:
- Nome, versão, mantenedor e licença.
- Versões de Python e NeuralLinkGame suportadas.
- Schemas de fase e formatos de dados que consome.
- Dependências e licenças transitivas.
- Dados que cria, modifica ou remove.
- Procedimento de instalação, atualização e reversão.

O projeto ainda não define um sistema de plugins carregados dinamicamente. Extensões devem ser integradas explicitamente até que um contrato de plugins seja aprovado.
