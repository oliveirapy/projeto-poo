"""Caixa de entrada: coleção de mensagens (composição)."""

from __future__ import annotations

from typing import Iterable, Iterator

from src.dominio.mensagem import Canal, Mensagem
from src.excecoes import ErroValidacao


class CaixaDeEntrada:
    """Guarda as mensagens recebidas. As mensagens só existem dentro da caixa (composição)."""

    def __init__(self, mensagens: Iterable[Mensagem] | None = None) -> None:
        """Cria a caixa, opcionalmente já com algumas mensagens."""
        self._mensagens: list[Mensagem] = []
        for mensagem in mensagens or []:
            self.adicionar(mensagem)

    def adicionar(self, mensagem: Mensagem) -> None:
        """Insere uma mensagem; recusa objetos inválidos e ids repetidos."""
        if not isinstance(mensagem, Mensagem):
            raise ErroValidacao("Só é possível adicionar objetos do tipo Mensagem.")
        if any(existente.id == mensagem.id for existente in self._mensagens):
            raise ErroValidacao(f"Já existe uma mensagem com o id {mensagem.id!r}.")
        self._mensagens.append(mensagem)

    def obter(self, id_: str) -> Mensagem:
        """Devolve a mensagem com o id informado."""
        for mensagem in self._mensagens:
            if mensagem.id == id_:
                return mensagem
        raise ErroValidacao(f"Mensagem não encontrada: {id_!r}.")

    def remover(self, id_: str) -> Mensagem:
        """Remove e devolve a mensagem com o id informado."""
        mensagem = self.obter(id_)
        self._mensagens.remove(mensagem)
        return mensagem

    def buscar(self, termo: str) -> list[Mensagem]:
        """Mensagens cujo remetente ou texto contém o termo (sem diferenciar maiúsculas)."""
        if not isinstance(termo, str) or not termo.strip():
            raise ErroValidacao("O termo de busca não pode ser vazio.")
        alvo = termo.strip().casefold()
        return [
            m for m in self._mensagens
            if alvo in m.remetente.casefold() or alvo in m.texto_analisavel().casefold()
        ]

    def por_canal(self, canal: Canal) -> list[Mensagem]:
        """Mensagens de um canal específico."""
        if not isinstance(canal, Canal):
            raise ErroValidacao("O canal precisa ser um valor de Canal.")
        return [m for m in self._mensagens if m.canal() is canal]

    def __len__(self) -> int:
        return len(self._mensagens)

    def __iter__(self) -> Iterator[Mensagem]:
        # Itera sobre uma cópia: remover durante o laço não quebra a iteração.
        return iter(tuple(self._mensagens))

    def __getitem__(self, indice: int) -> Mensagem:
        """Acesso por posição (útil para o menu): caixa[0] é a primeira mensagem."""
        return self._mensagens[indice]

    def __repr__(self) -> str:
        return f"CaixaDeEntrada({len(self)} mensagens)"
