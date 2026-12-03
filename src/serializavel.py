"""Interface ``Serializavel``: conversão de objetos de/para dicionários."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class Serializavel(ABC):
    """Interface (só métodos abstratos) para objetos persistíveis em JSON.

    Implementada por ``Mensagem``, ``CaixaDeEntrada``, ``Pontuacao`` e
    ``Veredito``. O dicionário devolvido por :meth:`para_dict` deve conter
    apenas tipos aceitos pelo módulo ``json`` (str, int, float, bool, None,
    list e dict).
    """

    @abstractmethod
    def para_dict(self) -> dict[str, Any]:
        """Converte o objeto em um dicionário pronto para JSON."""

    @classmethod
    @abstractmethod
    def de_dict(cls, dados: dict[str, Any]) -> Serializavel:
        """Reconstrói o objeto a partir de um dicionário.

        Deve lançar ``ErroValidacao`` se ``dados`` estiver incompleto ou
        inválido.
        """
