"""Interface ``Serializavel``: contrato para objetos convertíveis em dicionário."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class Serializavel(ABC):
    """Interface (apenas métodos abstratos) implementada por Mensagem, Pontuacao e Veredito.

    A gravação em JSON (Semana 3) usará exclusivamente este contrato, sem precisar
    conhecer as classes concretas.
    """

    @abstractmethod
    def para_dict(self) -> dict[str, Any]:
        """Representa o objeto como dicionário com tipos básicos (compatível com JSON)."""

    @classmethod
    @abstractmethod
    def de_dict(cls, dados: dict[str, Any]) -> "Serializavel":
        """Reconstrói o objeto a partir do dicionário gerado por ``para_dict``."""
