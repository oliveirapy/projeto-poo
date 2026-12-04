"""``Veredito`` e ``Classificacao``: decisão final sobre uma mensagem."""
from __future__ import annotations

from enum import Enum
from typing import Any, Iterable

from src.dominio.pontuacao import Pontuacao
from src.dominio.serializavel import Serializavel
from src.excecoes import ErroValidacao
from src.utilitarios import exigir_inteiro, exigir_numero, exigir_texto


class Classificacao(Enum):
    """Possíveis resultados da análise."""

    LEGITIMA = "legítima"
    SUSPEITA = "suspeita"
    SPAM = "spam"


class Veredito(Serializavel):
    """Soma as pontuações dos filtros e classifica a mensagem.

    Composição: as ``Pontuacao`` pertencem ao ``Veredito`` (são guardadas numa tupla
    própria e só existem como parte dele).
    """

    PONTUACAO_MAXIMA = 100.0
    LIMIAR_SUSPEITA_PADRAO = 30.0
    LIMIAR_SPAM_PADRAO = 60.0

    def __init__(
        self,
        mensagem_id: int | str,
        pontuacoes: Iterable[Pontuacao],
        limiar_suspeita: float = LIMIAR_SUSPEITA_PADRAO,
        limiar_spam: float = LIMIAR_SPAM_PADRAO,
    ) -> None:
        if isinstance(mensagem_id, str):
            self._mensagem_id = exigir_texto(mensagem_id, "id da mensagem")
        else:
            self._mensagem_id = exigir_inteiro(mensagem_id, "id da mensagem", minimo=1)
        itens = tuple(pontuacoes)
        for item in itens:
            if not isinstance(item, Pontuacao):
                raise ErroValidacao(f"esperada Pontuacao, recebido {type(item).__name__}")
        self._pontuacoes = itens
        self._limiar_suspeita, self._limiar_spam = self.validar_limiares(limiar_suspeita, limiar_spam)

    @staticmethod
    def validar_limiares(suspeita: float, spam: float) -> tuple[float, float]:
        """Exige ``0 < suspeita < spam <= 100``."""
        suspeita = exigir_numero(suspeita, "limiar de suspeita", minimo=0.0, minimo_exclusivo=True)
        spam = exigir_numero(spam, "limiar de spam", maximo=Veredito.PONTUACAO_MAXIMA)
        if not suspeita < spam:
            raise ErroValidacao("limiar de suspeita deve ser menor que o limiar de spam")
        return suspeita, spam

    @property
    def mensagem_id(self) -> int | str:
        """Id da mensagem analisada."""
        return self._mensagem_id

    @property
    def pontuacoes(self) -> tuple[Pontuacao, ...]:
        """Pontuações de todos os filtros (tupla imutável)."""
        return self._pontuacoes

    @property
    def limiar_suspeita(self) -> float:
        return self._limiar_suspeita

    @property
    def limiar_spam(self) -> float:
        return self._limiar_spam

    @property
    def total(self) -> float:
        """Soma das pontuações, limitada a 100."""
        soma = sum(p.valor for p in self._pontuacoes)
        return round(min(soma, self.PONTUACAO_MAXIMA), 2)

    @property
    def classificacao(self) -> Classificacao:
        if self.total >= self._limiar_spam:
            return Classificacao.SPAM
        if self.total >= self._limiar_suspeita:
            return Classificacao.SUSPEITA
        return Classificacao.LEGITIMA

    def motivos(self) -> list[str]:
        """Motivos dos filtros que pontuaram, do mais para o menos relevante."""
        ativas = sorted((p for p in self._pontuacoes if p.ativou), reverse=True)
        return [f"{p.filtro} (+{p.valor:.1f}): {p.motivo}" for p in ativas]

    def __str__(self) -> str:
        linhas = [f"Mensagem #{self._mensagem_id}: {self.classificacao.value.upper()} "
                  f"({self.total:.1f}/{self.PONTUACAO_MAXIMA:.0f})"]
        linhas += [f"    - {m}" for m in self.motivos()] or ["    - nenhum indício encontrado"]
        return "\n".join(linhas)

    def __repr__(self) -> str:
        return (f"Veredito(mensagem_id={self._mensagem_id}, total={self.total}, "
                f"classificacao={self.classificacao.name})")

    def __eq__(self, outro: object) -> bool:
        if not isinstance(outro, Veredito):
            return NotImplemented
        return (self._mensagem_id, self._pontuacoes, self._limiar_suspeita, self._limiar_spam) == (
            outro._mensagem_id, outro._pontuacoes, outro._limiar_suspeita, outro._limiar_spam)

    def __hash__(self) -> int:
        return hash((self._mensagem_id, self._pontuacoes))

    def __lt__(self, outro: "Veredito") -> bool:
        """Ordena do menos para o mais perigoso (pelo total)."""
        if not isinstance(outro, Veredito):
            return NotImplemented
        return self.total < outro.total

    def para_dict(self) -> dict[str, Any]:
        return {
            "mensagem_id": self._mensagem_id,
            "pontuacoes": [p.para_dict() for p in self._pontuacoes],
            "limiar_suspeita": self._limiar_suspeita,
            "limiar_spam": self._limiar_spam,
        }

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> "Veredito":
        try:
            return cls(
                dados["mensagem_id"],
                [Pontuacao.de_dict(p) for p in dados["pontuacoes"]],
                dados.get("limiar_suspeita", cls.LIMIAR_SUSPEITA_PADRAO),
                dados.get("limiar_spam", cls.LIMIAR_SPAM_PADRAO),
            )
        except (KeyError, TypeError) as exc:
            raise ErroValidacao(f"dados de Veredito inválidos: {exc!r}") from exc
