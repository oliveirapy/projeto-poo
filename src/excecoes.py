"""Hierarquia de exceções próprias do SpamScan.

    ErroSpamScan (raiz)
    ├── ErroValidacao    -> dados inválidos (atributos, argumentos, dicionários)
    ├── ErroFiltro       -> filtro mal configurado ou falha ao avaliar
    └── ErroPersistencia -> falha de leitura/gravação (usada a partir da Semana 3)
"""
from __future__ import annotations


class ErroSpamScan(Exception):
    """Raiz de todas as exceções do projeto; permite capturar qualquer erro do sistema."""


class ErroValidacao(ErroSpamScan):
    """Um dado informado é inválido (tipo errado, vazio, fora do intervalo etc.)."""


class ErroFiltro(ErroSpamScan):
    """Um filtro está mal configurado ou falhou ao avaliar uma mensagem."""


class ErroPersistencia(ErroSpamScan):
    """Falha ao ler ou gravar dados em arquivo (relançada com ``raise ... from``)."""
