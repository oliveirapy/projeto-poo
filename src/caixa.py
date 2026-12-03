"""``CaixaDeEntrada``: coleção de mensagens a serem analisadas."""

from __future__ import annotations

from typing import Any, Iterable, Iterator

from src.dominio.mensagem import Canal, Mensagem
from src.dominio.serializavel import Serializavel
from src.excecoes import ErroValidacao


class CaixaDeEntrada(Serializavel):
    """Guarda as mensagens recebidas (composição com ``Mensagem``).

    As mensagens pertencem à caixa: a lista é privada e só é alterada por
    :meth:`adicionar` e :meth:`remover`. Atenção: como a classe define
    ``__len__``, uma caixa vazia é avaliada como ``False`` em ``if caixa:``.
    """

    def __init__(self, mensagens: Iterable[Mensagem] | None = None) -> None:
        """Cria a caixa, opcionalmente já com mensagens.

        Raises:
            ErroValidacao: se algum item não for ``Mensagem`` ou se houver
                ids repetidos.
        """
        self._mensagens: list[Mensagem] = []
        for mensagem in mensagens or ():
            self.adicionar(mensagem)

    def adicionar(self, mensagem: Mensagem) -> None:
        """Acrescenta uma mensagem ao final da caixa.

        Raises:
            ErroValidacao: se não for uma ``Mensagem`` ou se já existir uma
                mensagem com o mesmo id.
        """
        if not isinstance(mensagem, Mensagem):
            raise ErroValidacao("Só é possível adicionar objetos Mensagem.")
        if self.buscar(mensagem.id) is not None:
            raise ErroValidacao(
                f"Já existe uma mensagem com id {mensagem.id} na caixa."
            )
        self._mensagens.append(mensagem)

    def remover(self, id_mensagem: int) -> Mensagem:
        """Remove e devolve a mensagem com o id informado.

        Raises:
            ErroValidacao: se não houver mensagem com esse id.
        """
        mensagem = self.buscar(id_mensagem)
        if mensagem is None:
            raise ErroValidacao(
                f"Não existe mensagem com id {id_mensagem} na caixa."
            )
        self._mensagens.remove(mensagem)
        return mensagem

    def buscar(self, id_mensagem: int) -> Mensagem | None:
        """Devolve a mensagem com o id informado ou ``None`` se não existir."""
        for mensagem in self._mensagens:
            if mensagem.id == id_mensagem:
                return mensagem
        return None

    def por_canal(self, canal: Canal) -> list[Mensagem]:
        """Devolve, na ordem de chegada, as mensagens de um canal.

        Raises:
            ErroValidacao: se ``canal`` não for um :class:`Canal`.
        """
        if not isinstance(canal, Canal):
            raise ErroValidacao("O canal deve ser um valor do enum Canal.")
        return [m for m in self._mensagens if m.canal() is canal]

    # ------------------------------------------------------------------
    # Serializavel
    # ------------------------------------------------------------------
    def para_dict(self) -> dict[str, Any]:
        return {"mensagens": [m.para_dict() for m in self._mensagens]}

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> CaixaDeEntrada:
        """Reconstrói a caixa; cada mensagem volta com a subclasse correta."""
        try:
            lista = dados["mensagens"]
        except (KeyError, TypeError) as erro:
            raise ErroValidacao(
                "Campo obrigatório ausente: 'mensagens'."
            ) from erro
        if not isinstance(lista, list):
            raise ErroValidacao("O campo 'mensagens' deve ser uma lista.")
        return cls(Mensagem.reconstruir(item) for item in lista)

    # ------------------------------------------------------------------
    # Métodos especiais
    # ------------------------------------------------------------------
    def __len__(self) -> int:
        return len(self._mensagens)

    def __iter__(self) -> Iterator[Mensagem]:
        return iter(self._mensagens)

    def __eq__(self, outra: object) -> bool:
        """Caixas são iguais se têm as mesmas mensagens, na mesma ordem."""
        if not isinstance(outra, CaixaDeEntrada):
            return NotImplemented
        return self._mensagens == outra._mensagens

    __hash__ = None  # type: ignore[assignment]  # caixa é mutável

    def __str__(self) -> str:
        return f"Caixa de entrada com {len(self)} mensagem(ns)"

    def __repr__(self) -> str:
        return f"CaixaDeEntrada(mensagens={self._mensagens!r})"
