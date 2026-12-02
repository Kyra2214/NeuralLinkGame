# Auditoria CP-074: armazenamento Android e pacotes NLGBundle

**Projeto:** NeuralLinkGame  
**Data:** 2026-12-02  
**Branch:** `main`  
**Escopo:** concluir a integração inicial de armazenamento privado e transferência de pacotes portáteis pela interface Android.

## Objetivo

Permitir que o usuário preserve e transporte fases, experimentos, gerações, conhecimento e checkpoints sem conceder acesso amplo ao armazenamento do dispositivo e sem permitir que o núcleo escreva fora do diretório privado do aplicativo.

## Implementação

### Armazenamento privado

- A raiz continua sendo `filesDir/nlg-project`, criada pela `CoreBridge`.
- O núcleo mantém as áreas gerenciadas `inbox/` e `exports/`.
- Nenhuma permissão ampla de armazenamento foi adicionada ao manifesto.

### Importação

1. A aba **Dados** abre o seletor `OpenDocument`.
2. A ponte copia o conteúdo da URI concedida para um nome aleatório em `inbox/`.
3. A ponte chama `bundles.verify`.
4. Somente após resposta positiva, chama `bundles.import`.
5. A cópia temporária é removida em bloco `finally`, inclusive quando verificação ou importação falha.
6. O núcleo continua responsável por validação do formato, integridade, caminhos seguros e recusa de colisões/sobrescritas.

### Exportação

1. A aba **Dados** abre o seletor `CreateDocument`.
2. A ponte chama `bundles.export` para gerar o pacote em `exports/`.
3. O caminho relativo retornado é resolvido e canonicalizado.
4. A ponte exige que o caminho final permaneça dentro da raiz privada.
5. O arquivo é copiado para a URI escolhida pelo usuário.

### Camadas alteradas

- `CoreBridge.kt`: cópia SAF, verificação antes da importação, exportação e confinamento de caminhos.
- `NlgRepository.kt`: delegação das operações de bundle.
- `NlgViewModel.kt`: ações assíncronas e atualização da galeria/lista após importação.
- `ui/App.kt`: nova aba Dados e contratos de seleção de arquivos.
- `ui/DataScreen.kt`: tela de importação/exportação.
- `docs/ROADMAP.md`, `docs/ANDROID.md`, `CHANGELOG.md`, `RESUME_SESSION.md`: registro da etapa.

## Commits

- `b8e93004` expõe operações de bundle no repositório.
- `eaff047b` adiciona transferência SAF na ponte Android.
- `14247598` corrige retenção do contexto da aplicação para os streams.
- `d0eb0057` conecta as operações à camada de repositório.
- `f361aa82` adiciona ações ao ViewModel.
- `10981163` cria a tela Dados.
- `45fb2966` integra a aba à navegação Compose.
- `78e55000` normaliza os resultados da ponte SAF como `Result<JSONObject>` na camada de repositório.
- `0b4f4b67`, `b0eb151b`, `848b2680`, `90d03471` atualizam documentação e retomada.

## Limites e validação

- Implementação estática publicada diretamente em `main`.
- Nenhum teste foi executado nesta etapa.
- Nenhum build Gradle/APK foi executado nesta etapa.
- Nenhum teste de importação/exportação em aparelho foi executado.
- Não declarar CP-074 validada até o marco final, depois de 100% do roadmap.
- O CI #208 anterior continua sendo a evidência de estabilidade da base anterior, não valida os commits CP-074.

## Próximo passo

Continuar a próxima pendência da Fase 24 no roadmap, preservando a regra de não executar testes/builds durante a implementação. A validação integrada será feita somente ao final do roadmap.
