"""Hierarquia de exceções do SpamScan.

Todas herdam de :class:`ErroSpamScan`, o que permite capturar qualquer erro
do sistema com um único ``except ErroSpamScan`` sem engolir erros de
programação (``TypeError``, ``KeyError`` etc.).

    ErroSpamScan
    ├── ErroValidacao     dados inválidos (mensagem, pontuação, peso...)
    ├── ErroFiltro        filtro mal configurado ou falha ao avaliar
    └── ErroPersistencia  falha de leitura/gravação de arquivos
"""


class ErroSpamScan(Exception):
    """Raiz da hierarquia de exceções do projeto."""


class ErroValidacao(ErroSpamScan):
    """Dado inválido recebido por uma classe de domínio.

    Exemplos: conteúdo de mensagem vazio, remetente inválido, peso de filtro
    menor ou igual a zero.
    """


class ErroFiltro(ErroSpamScan):
    """Filtro mal configurado ou falha ao avaliar uma mensagem.

    Costuma ser lançada com ``raise ErroFiltro(...) from erro_original`` para
    preservar a causa da falha.
    """


class ErroPersistencia(ErroSpamScan):
    """Falha ao ler ou gravar arquivos (inexistente, corrompido, permissão).

    Costuma ser lançada com ``raise ErroPersistencia(...) from erro_original``.
    """
