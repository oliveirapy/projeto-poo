"""``CaixaDeEntrada``: coleção de mensagens e dos vereditos já emitidos."""
from __future__ import annotations

from typing import Iterator

from src.dominio.mensagem import Canal, Mensagem
from src.dominio.veredito import Classificacao, Veredito
from src.excecoes import ErroValidacao
from src.utilitarios import exigir_texto


class CaixaDeEntrada:
    """Guarda mensagens recebidas e os vereditos associados a elas.

    * Composição com ``Mensagem``: a caixa é a única dona da lista de mensagens e só
      a expõe como tupla (cópia); ao ser descartada, leva as mensagens junto.
    * Associação com ``Veredito``: guarda o veredito de cada mensagem pelo id.
    """

    def __init__(self, nome: str = "Caixa de entrada") -> None:
        self._nome = exigir_texto(nome, "nome da caixa")
        self._mensagens: list[Mensagem] = []
        self._vereditos: dict[int, Veredito] = {}

    @property
    def nome(self) -> str:
        return self._nome

    @property
    def mensagens(self) -> tuple[Mensagem, ...]:
        """Cópia imutável das mensagens (a lista interna nunca é exposta)."""
        return tuple(self._mensagens)

    @property
    def vereditos(self) -> tuple[Veredito, ...]:
        """Vereditos já registrados (cópia imutável)."""
        return tuple(self._vereditos.values())

    def adicionar(self, mensagem: Mensagem) -> None:
        """Adiciona uma mensagem; rejeita objetos de outro tipo e ids repetidos."""
        if not isinstance(mensagem, Mensagem):
            raise ErroValidacao(f"esperada Mensagem, recebido {type(mensagem).__name__}")
        if mensagem in self:
            raise ErroValidacao(f"mensagem #{mensagem.id} já está na caixa")
        self._mensagens.append(mensagem)

    def buscar(self, id_: int) -> Mensagem:
        """Retorna a mensagem de id ``id_`` ou levanta ``ErroValidacao``."""
        for mensagem in self._mensagens:
            if mensagem.id == id_:
                return mensagem
        raise ErroValidacao(f"não existe mensagem #{id_} na caixa")

    def remover(self, id_: int) -> Mensagem:
        """Remove (e devolve) a mensagem; descarta também o veredito dela."""
        mensagem = self.buscar(id_)
        self._mensagens.remove(mensagem)
        self._vereditos.pop(id_, None)
        return mensagem

    def por_canal(self, canal: Canal) -> tuple[Mensagem, ...]:
        """Mensagens de um canal (usa ``canal()``, método polimórfico)."""
        if not isinstance(canal, Canal):
            raise ErroValidacao(f"esperado Canal, recebido {type(canal).__name__}")
        return tuple(m for m in self._mensagens if m.canal() is canal)

    def ordenadas(self) -> list[Mensagem]:
        """Mensagens em ordem cronológica (usa ``Mensagem.__lt__``)."""
        return sorted(self._mensagens)

    def registrar_veredito(self, id_mensagem: int, veredito: Veredito) -> None:
        """Associa um veredito a uma mensagem existente."""
        if not isinstance(veredito, Veredito):
            raise ErroValidacao(f"esperado Veredito, recebido {type(veredito).__name__}")
        self.buscar(id_mensagem)  # garante que a mensagem existe
        self._vereditos[id_mensagem] = veredito

    def veredito_de(self, id_mensagem: int) -> Veredito | None:
        """Veredito da mensagem, ou ``None`` se ainda não foi analisada."""
        return self._vereditos.get(id_mensagem)

    def por_classificacao(self, classificacao: Classificacao) -> tuple[Mensagem, ...]:
        """Mensagens já analisadas com a classificação indicada."""
        return tuple(m for m in self._mensagens
                     if (v := self._vereditos.get(m.id)) is not None
                     and v.classificacao is classificacao)

    def __len__(self) -> int:
        return len(self._mensagens)

    def __iter__(self) -> Iterator[Mensagem]:
        return iter(tuple(self._mensagens))

    def __contains__(self, item: object) -> bool:
        return item in self._mensagens

    def __str__(self) -> str:
        return f"{self._nome}: {len(self)} mensagem(ns), {len(self._vereditos)} analisada(s)"

    def __repr__(self) -> str:
        return f"CaixaDeEntrada(nome={self._nome!r}, mensagens={len(self)})"
