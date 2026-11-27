"""Interface Serializavel: contrato de conversão de objetos de/para dicionários."""

from abc import ABC, abstractmethod
from typing import Any


class Serializavel(ABC):
    """Interface (apenas métodos abstratos) para objetos persistíveis em JSON.

    Implementada por Mensagem, Pontuacao e Veredito. O dicionário devolvido por
    para_dict() só deve conter tipos aceitos pelo módulo json (str, números,
    bool, None, listas e dicionários).
    """

    @abstractmethod
    def para_dict(self) -> dict[str, Any]:
        """Converte o objeto em um dicionário pronto para virar JSON."""

    @classmethod
    @abstractmethod
    def de_dict(cls, dados: dict[str, Any]) -> "Serializavel":
        """Reconstrói o objeto a partir de um dicionário.

        Deve lançar ErroValidacao se os dados estiverem incompletos ou inválidos.
        """
