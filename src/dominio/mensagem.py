"""Mensagens analisáveis pelo SpamScan: base abstrata e canais concretos."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
import re
from typing import Any
from uuid import uuid4

from src.dominio.serializavel import Serializavel
from src.excecoes import ErroValidacao


class Canal(Enum):
    """Canais pelos quais uma mensagem pode chegar."""

    EMAIL = "email"
    SMS = "sms"
    COMENTARIO = "comentario"


def _texto_obrigatorio(valor: Any, campo: str, *, limpar: bool = True) -> str:
    """Valida que o valor é uma string não vazia (ignorando espaços)."""
    if not isinstance(valor, str) or not valor.strip():
        raise ErroValidacao(f"O campo '{campo}' precisa ser um texto não vazio.")
    return valor.strip() if limpar else valor


def _obrigatorio(dados: dict[str, Any], chave: str) -> Any:
    """Lê uma chave obrigatória do dicionário, convertendo KeyError em ErroValidacao."""
    try:
        return dados[chave]
    except KeyError as erro:
        raise ErroValidacao(f"Campo obrigatório ausente: '{chave}'.") from erro


class Mensagem(Serializavel, ABC):
    """Classe abstrata base de qualquer mensagem recebida (e-mail, SMS, comentário).

    Os atributos são privados e expostos somente para leitura por @property.
    Subclasses precisam implementar canal() e texto_analisavel().
    """

    _total_criadas = 0  # contador de classe: quantas mensagens foram criadas

    def __init__(
        self,
        remetente: str,
        conteudo: str,
        recebida_em: datetime | None = None,
        id_: str | None = None,
    ) -> None:
        """Valida e guarda os dados comuns a todas as mensagens."""
        remetente = _texto_obrigatorio(remetente, "remetente")
        conteudo = _texto_obrigatorio(conteudo, "conteudo", limpar=False)
        if recebida_em is None:
            recebida_em = datetime.now()
        elif not isinstance(recebida_em, datetime):
            raise ErroValidacao("O campo 'recebida_em' precisa ser um datetime.")
        if id_ is None:
            id_ = f"msg-{uuid4().hex[:8]}"
        else:
            id_ = _texto_obrigatorio(id_, "id")

        self._id = id_
        self._remetente = remetente
        self._conteudo = conteudo
        self._recebida_em = recebida_em
        Mensagem._total_criadas += 1

    # ---- propriedades (somente leitura) ----
    @property
    def id(self) -> str:
        """Identificador único da mensagem."""
        return self._id

    @property
    def remetente(self) -> str:
        """Quem enviou a mensagem (e-mail, número, nome de usuário...)."""
        return self._remetente

    @property
    def conteudo(self) -> str:
        """Texto principal da mensagem."""
        return self._conteudo

    @property
    def recebida_em(self) -> datetime:
        """Momento em que a mensagem foi recebida."""
        return self._recebida_em

    @classmethod
    def total_criadas(cls) -> int:
        """Quantas mensagens já foram criadas desde o início do programa."""
        return Mensagem._total_criadas

    # ---- contrato polimórfico ----
    @abstractmethod
    def canal(self) -> Canal:
        """Canal de origem da mensagem."""

    @abstractmethod
    def texto_analisavel(self) -> str:
        """Texto completo que os filtros devem examinar."""

    def total_palavras(self) -> int:
        """Conta as palavras do texto analisável (método concreto herdado)."""
        return len(self.texto_analisavel().split())

    # ---- métodos especiais ----
    def __str__(self) -> str:
        resumo = " ".join(self._conteudo.split())
        if len(resumo) > 60:
            resumo = resumo[:57] + "..."
        return f"[{self.canal().value}] {self._remetente}: {resumo}"

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(id={self._id!r}, remetente={self._remetente!r}, "
            f"conteudo={self._conteudo[:30]!r})"
        )

    def __eq__(self, outro: object) -> bool:
        """Duas mensagens são iguais se têm o mesmo tipo e todos os mesmos dados."""
        if not isinstance(outro, Mensagem):
            return NotImplemented
        return type(self) is type(outro) and self.para_dict() == outro.para_dict()

    def __hash__(self) -> int:
        return hash((type(self), self._id))

    def __len__(self) -> int:
        """Tamanho do conteúdo em caracteres."""
        return len(self._conteudo)

    # ---- Serializavel ----
    def para_dict(self) -> dict[str, Any]:
        """Dicionário com os campos comuns; as subclasses acrescentam os seus."""
        return {
            "canal": self.canal().value,
            "id": self._id,
            "remetente": self._remetente,
            "conteudo": self._conteudo,
            "recebida_em": self._recebida_em.isoformat(),
        }

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> "Mensagem":
        """Na base abstrata, escolhe a subclasse pelo campo 'canal'.

        As subclasses sobrescrevem este método para construir a si mesmas.
        """
        if not isinstance(dados, dict):
            raise ErroValidacao("Os dados da mensagem precisam ser um dicionário.")
        try:
            canal = Canal(_obrigatorio(dados, "canal"))
        except ValueError as erro:
            raise ErroValidacao(f"Canal desconhecido: {dados['canal']!r}.") from erro
        return _CLASSE_DO_CANAL[canal].de_dict(dados)

    @staticmethod
    def _campos_comuns(dados: dict[str, Any]) -> dict[str, Any]:
        """Extrai e converte os campos comuns de um dicionário."""
        if not isinstance(dados, dict):
            raise ErroValidacao("Os dados da mensagem precisam ser um dicionário.")
        recebida_em = dados.get("recebida_em")
        if recebida_em is not None:
            try:
                recebida_em = datetime.fromisoformat(recebida_em)
            except (TypeError, ValueError) as erro:
                raise ErroValidacao("Data 'recebida_em' inválida.") from erro
        return {
            "remetente": _obrigatorio(dados, "remetente"),
            "conteudo": _obrigatorio(dados, "conteudo"),
            "recebida_em": recebida_em,
            "id_": dados.get("id"),
        }


class Email(Mensagem):
    """Mensagem de e-mail, com assunto e anexos."""

    def __init__(
        self,
        remetente: str,
        conteudo: str,
        assunto: str = "",
        anexos: list[str] | None = None,
        recebida_em: datetime | None = None,
        id_: str | None = None,
    ) -> None:
        if not isinstance(assunto, str):
            raise ErroValidacao("O assunto precisa ser um texto.")
        anexos = list(anexos) if anexos is not None else []
        if any(not isinstance(a, str) or not a.strip() for a in anexos):
            raise ErroValidacao("Cada anexo precisa ser um nome de arquivo não vazio.")
        super().__init__(remetente, conteudo, recebida_em, id_)
        self._assunto = assunto.strip()
        self._anexos = tuple(a.strip() for a in anexos)

    @property
    def assunto(self) -> str:
        """Assunto do e-mail (pode ser vazio)."""
        return self._assunto

    @property
    def anexos(self) -> tuple[str, ...]:
        """Nomes dos arquivos anexados."""
        return self._anexos

    def canal(self) -> Canal:
        return Canal.EMAIL

    def texto_analisavel(self) -> str:
        """Junta o assunto e o corpo, pois spam também aparece no assunto."""
        if self._assunto:
            return f"{self._assunto}\n{self._conteudo}"
        return self._conteudo

    def para_dict(self) -> dict[str, Any]:
        dados = super().para_dict()
        dados["assunto"] = self._assunto
        dados["anexos"] = list(self._anexos)
        return dados

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> "Email":
        campos = Mensagem._campos_comuns(dados)
        return cls(
            assunto=dados.get("assunto", ""),
            anexos=dados.get("anexos"),
            **campos,
        )


class SMS(Mensagem):
    """Mensagem de texto de celular.

    O remetente pode ser um número ou um código curto/nome (ex.: "BANCO").
    Se 'numero' não for informado, usa-se o próprio remetente.
    """

    _PADRAO_NUMERO = re.compile(r"^\+?\d[\d\s().-]{3,19}$")

    def __init__(
        self,
        remetente: str,
        conteudo: str,
        numero: str | None = None,
        recebida_em: datetime | None = None,
        id_: str | None = None,
    ) -> None:
        if numero is not None:
            if not isinstance(numero, str) or not self._PADRAO_NUMERO.match(numero.strip()):
                raise ErroValidacao(f"Número de telefone inválido: {numero!r}.")
            numero = numero.strip()
        super().__init__(remetente, conteudo, recebida_em, id_)
        self._numero = numero if numero is not None else self._remetente

    @property
    def numero(self) -> str:
        """Número (ou código) de origem do SMS."""
        return self._numero

    def canal(self) -> Canal:
        return Canal.SMS

    def texto_analisavel(self) -> str:
        return self._conteudo

    def para_dict(self) -> dict[str, Any]:
        dados = super().para_dict()
        dados["numero"] = self._numero
        return dados

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> "SMS":
        campos = Mensagem._campos_comuns(dados)
        return cls(numero=dados.get("numero"), **campos)


class Comentario(Mensagem):
    """Comentário em rede social ou site, com plataforma e autor."""

    def __init__(
        self,
        remetente: str,
        conteudo: str,
        plataforma: str,
        autor: str | None = None,
        recebida_em: datetime | None = None,
        id_: str | None = None,
    ) -> None:
        plataforma = _texto_obrigatorio(plataforma, "plataforma")
        if autor is not None:
            autor = _texto_obrigatorio(autor, "autor")
        super().__init__(remetente, conteudo, recebida_em, id_)
        self._plataforma = plataforma
        self._autor = autor if autor is not None else self._remetente

    @property
    def plataforma(self) -> str:
        """Onde o comentário foi publicado (ex.: Instagram, YouTube)."""
        return self._plataforma

    @property
    def autor(self) -> str:
        """Nome de exibição do autor (padrão: o próprio remetente)."""
        return self._autor

    def canal(self) -> Canal:
        return Canal.COMENTARIO

    def texto_analisavel(self) -> str:
        return self._conteudo

    def para_dict(self) -> dict[str, Any]:
        dados = super().para_dict()
        dados["plataforma"] = self._plataforma
        dados["autor"] = self._autor
        return dados

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> "Comentario":
        campos = Mensagem._campos_comuns(dados)
        return cls(
            plataforma=_obrigatorio(dados, "plataforma"),
            autor=dados.get("autor"),
            **campos,
        )


_CLASSE_DO_CANAL: dict[Canal, type[Mensagem]] = {
    Canal.EMAIL: Email,
    Canal.SMS: SMS,
    Canal.COMENTARIO: Comentario,
}
