"""``Pontuacao``: resultado de um único filtro sobre uma mensagem."""
from __future__ import annotations

from typing import Any

from src.dominio.serializavel import Serializavel
from src.excecoes import ErroValidacao
from src.utilitarios import exigir_numero, exigir_texto


class Pontuacao(Serializavel):
    """Pontos atribuídos por um filtro, com o motivo. Objeto imutável (valor)."""

    def __init__(self, filtro: str, valor: float, motivo: str = "") -> None:
        self._filtro = exigir_texto(filtro, "filtro")
        self.__valor = exigir_numero(valor, "valor da pontuação", minimo=0.0)  # privado (name mangling)
        self._motivo = exigir_texto(motivo, "motivo", permitir_vazio=True)

    @property
    def filtro(self) -> str:
        """Nome do filtro que gerou a pontuação."""
        return self._filtro

    @property
    def valor(self) -> float:
        """Pontos atribuídos (>= 0)."""
        return self.__valor

    @property
    def motivo(self) -> str:
        """Explicação legível do resultado."""
        return self._motivo

    @property
    def ativou(self) -> bool:
        """Verdadeiro se o filtro encontrou algum indício (valor > 0)."""
        return self.__valor > 0

    def __str__(self) -> str:
        detalhe = f" — {self._motivo}" if self._motivo else ""
        return f"{self._filtro}: +{self.__valor:.1f}{detalhe}"

    def __repr__(self) -> str:
        return f"Pontuacao({self._filtro!r}, {self.__valor}, {self._motivo!r})"

    def __eq__(self, outro: object) -> bool:
        if not isinstance(outro, Pontuacao):
            return NotImplemented
        return (self._filtro, self.__valor, self._motivo) == (
            outro._filtro, outro.__valor, outro._motivo)

    def __hash__(self) -> int:
        return hash((self._filtro, self.__valor, self._motivo))

    def __lt__(self, outro: "Pontuacao") -> bool:
        if not isinstance(outro, Pontuacao):
            return NotImplemented
        return self.__valor < outro.__valor

    def para_dict(self) -> dict[str, Any]:
        return {"filtro": self._filtro, "valor": self.__valor, "motivo": self._motivo}

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> "Pontuacao":
        try:
            return cls(dados["filtro"], dados["valor"], dados.get("motivo", ""))
        except (KeyError, TypeError) as exc:
            raise ErroValidacao(f"dados de Pontuacao inválidos: {exc!r}") from exc
