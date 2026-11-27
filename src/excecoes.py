"""Hierarquia de exceções próprias do SpamScan."""


class ErroSpamScan(Exception):
    """Raiz de todas as exceções do projeto."""


class ErroValidacao(ErroSpamScan):
    """Dados inválidos (campo vazio, tipo errado, valor fora do intervalo)."""


class ErroFiltro(ErroSpamScan):
    """Filtro mal configurado ou falha ao avaliar uma mensagem."""


class ErroPersistencia(ErroSpamScan):
    """Falha de leitura ou gravação (relançada com ``raise ... from``)."""
