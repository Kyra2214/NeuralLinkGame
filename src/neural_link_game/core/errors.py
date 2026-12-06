"""Erros tipados do domínio e da infraestrutura."""


class NeuralLinkGameError(Exception):
    """Classe-base para erros esperados da aplicação."""


class ConfigurationError(NeuralLinkGameError, ValueError):
    """Configuração inválida ou incompatível."""


class ContractError(NeuralLinkGameError, TypeError):
    """Implementação incompatível com um contrato do projeto."""


class PersistenceError(NeuralLinkGameError):
    """Falha ao ler, escrever ou migrar dados persistidos."""


class UnsupportedSchemaVersion(PersistenceError):
    """O documento usa uma versão de esquema não suportada."""


class BackupError(NeuralLinkGameError, ValueError):
    """Backup inválido, inseguro ou fora dos limites (esperado; não é falha de programação)."""


class ProjectUpdateError(NeuralLinkGameError, ValueError):
    """Seleção de migração ou restauração de projeto recusada (esperado)."""


class BinaryIntegrityError(NeuralLinkGameError, ValueError):
    """Entrada recusada ao gerar o manifesto de artefatos binários (esperado)."""
