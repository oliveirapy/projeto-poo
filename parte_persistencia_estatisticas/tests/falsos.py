"""Objetos falsos simples usados nos testes de estatísticas, registro e menu."""

from dataclasses import dataclass
from enum import Enum


class Classificacao(Enum):
    """Classificações possíveis de um veredito falso."""

    LEGITIMA = "legitima"
    SUSPEITA = "suspeita"
    SPAM = "spam"


class Canal(Enum):
    """Canais possíveis de uma mensagem falsa."""

    EMAIL = "email"
    SMS = "sms"
    COMENTARIO = "comentario"


@dataclass(frozen=True)
class PontuacaoFalsa:
    """Pontuação de um filtro: nome, valor e motivo."""

    filtro: str
    valor: float
    motivo: str = "motivo de teste"


class VereditoFalso:
    """Veredito com a mesma interface usada pelas classes do projeto."""

    def __init__(self, classificacao: Classificacao, pontuacoes: list[PontuacaoFalsa]):
        self.classificacao = classificacao
        self.pontuacoes = pontuacoes

    @property
    def total(self) -> float:
        return sum(p.valor for p in self.pontuacoes)

    def motivos(self) -> list[str]:
        return [f"{p.filtro}: {p.motivo}" for p in self.pontuacoes if p.valor > 0]

    def para_dict(self) -> dict:
        return {
            "classificacao": self.classificacao.name,
            "total": self.total,
            "pontuacoes": [
                {"filtro": p.filtro, "valor": p.valor, "motivo": p.motivo}
                for p in self.pontuacoes
            ],
        }


class MensagemFalsa:
    """Mensagem mínima: id, remetente, canal e texto."""

    def __init__(self, id: str, remetente: str, canal: Canal, texto: str = "texto"):
        self.id = id
        self.remetente = remetente
        self._canal = canal
        self._texto = texto

    def canal(self) -> Canal:
        return self._canal

    def texto_analisavel(self) -> str:
        return self._texto


def veredito_spam() -> VereditoFalso:
    """Veredito SPAM com dois filtros acionados."""
    return VereditoFalso(
        Classificacao.SPAM,
        [PontuacaoFalsa("Palavras-chave", 3.0), PontuacaoFalsa("Links suspeitos", 2.0)],
    )


def veredito_legitimo() -> VereditoFalso:
    """Veredito LEGITIMA sem nenhum filtro acionado."""
    return VereditoFalso(Classificacao.LEGITIMA, [PontuacaoFalsa("Palavras-chave", 0.0)])
