"""Mensagens do SpamScan: ``Canal``, ``Mensagem`` (ABC) e subclasses.

Hierarquia::

    Serializavel (interface)
        └── Mensagem (ABC)
              ├── Email
              ├── SMS
              └── Comentario
"""

from __future__ import annotations

import re
import threading
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Any, Iterable

from src.dominio.serializavel import Serializavel
from src.excecoes import ErroValidacao

_PADRAO_REMETENTE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+$")
_PADRAO_NUMERO = re.compile(r"^\+?[\d\s\-()]+$")


class Canal(Enum):
    """Canal pelo qual a mensagem chegou."""

    EMAIL = "email"
    SMS = "sms"
    COMENTARIO = "comentario"

    def __str__(self) -> str:
        return self.value


class Mensagem(Serializavel, ABC):
    """Classe abstrata base de qualquer mensagem analisável.

    Os atributos são privados e acessados por ``@property``. ``id`` e
    ``recebida_em`` são somente leitura; ``remetente`` e ``conteudo`` possuem
    setter com validação.

    Subclasses devem implementar :meth:`canal`, :meth:`texto_analisavel` e
    ``de_dict`` (herdado de :class:`Serializavel`).
    """

    _total_criadas: int = 0
    _trava_contador = threading.Lock()

    def __init__(
        self,
        remetente: str,
        conteudo: str,
        *,
        recebida_em: datetime | None = None,
        id_mensagem: int | None = None,
    ) -> None:
        """Cria a mensagem validando os dados.

        Args:
            remetente: quem enviou (não pode ser vazio).
            conteudo: texto da mensagem (não pode ser vazio).
            recebida_em: instante de recebimento (padrão: agora).
            id_mensagem: id já existente (usado ao carregar do JSON). Se
                omitido, é gerado automaticamente.

        Raises:
            ErroValidacao: se algum dado for inválido.
        """
        self.remetente = remetente
        self.conteudo = conteudo
        self._recebida_em = self._validar_data(recebida_em)
        self._id = self._gerar_id(id_mensagem)

    # ------------------------------------------------------------------
    # Propriedades (encapsulamento)
    # ------------------------------------------------------------------
    @property
    def id(self) -> int:
        """Identificador único da mensagem (somente leitura)."""
        return self._id

    @property
    def remetente(self) -> str:
        """Remetente da mensagem."""
        return self._remetente

    @remetente.setter
    def remetente(self, valor: str) -> None:
        self._remetente = self._validar_remetente(valor)

    @property
    def conteudo(self) -> str:
        """Texto principal da mensagem."""
        return self._conteudo

    @conteudo.setter
    def conteudo(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ErroValidacao("O conteúdo da mensagem não pode ser vazio.")
        self._conteudo = valor.strip()

    @property
    def recebida_em(self) -> datetime:
        """Data e hora de recebimento (somente leitura)."""
        return self._recebida_em

    # ------------------------------------------------------------------
    # Validações e contador de classe
    # ------------------------------------------------------------------
    def _validar_remetente(self, valor: str) -> str:
        """Valida o remetente; subclasses podem endurecer a regra."""
        if not isinstance(valor, str) or not valor.strip():
            raise ErroValidacao("O remetente da mensagem é inválido.")
        return valor.strip()

    @staticmethod
    def _validar_data(valor: datetime | None) -> datetime:
        if valor is None:
            return datetime.now()
        if not isinstance(valor, datetime):
            raise ErroValidacao("recebida_em deve ser um datetime.")
        return valor

    @staticmethod
    def _gerar_id(id_mensagem: int | None) -> int:
        """Gera um id novo ou registra um id vindo do arquivo.

        Quando um id existente é informado, o contador avança até ele para
        que mensagens novas nunca repitam um id carregado.
        """
        if id_mensagem is not None and (
            isinstance(id_mensagem, bool)
            or not isinstance(id_mensagem, int)
            or id_mensagem < 1
        ):
            raise ErroValidacao("O id da mensagem deve ser um inteiro >= 1.")
        with Mensagem._trava_contador:
            if id_mensagem is None:
                Mensagem._total_criadas += 1
                return Mensagem._total_criadas
            Mensagem._total_criadas = max(Mensagem._total_criadas,
                                          id_mensagem)
            return id_mensagem

    @classmethod
    def total_criadas(cls) -> int:
        """Quantidade de ids já emitidos (mensagens criadas ou carregadas)."""
        return Mensagem._total_criadas

    # ------------------------------------------------------------------
    # Métodos abstratos e concretos
    # ------------------------------------------------------------------
    @abstractmethod
    def canal(self) -> Canal:
        """Canal de origem da mensagem."""

    @abstractmethod
    def texto_analisavel(self) -> str:
        """Texto completo que os filtros devem examinar."""

    def total_palavras(self) -> int:
        """Número de palavras do conteúdo."""
        return len(self._conteudo.split())

    # ------------------------------------------------------------------
    # Serializavel
    # ------------------------------------------------------------------
    def para_dict(self) -> dict[str, Any]:
        """Dados comuns a toda mensagem; subclasses acrescentam os seus."""
        return {
            "id": self._id,
            "canal": self.canal().value,
            "remetente": self._remetente,
            "conteudo": self._conteudo,
            "recebida_em": self._recebida_em.isoformat(),
        }

    @staticmethod
    def _campos_base(dados: dict[str, Any]) -> dict[str, Any]:
        """Extrai e converte os campos comuns de um dicionário.

        Devolve os argumentos nomeados do construtor de ``Mensagem``.

        Raises:
            ErroValidacao: se ``dados`` não for um dicionário, faltar campo
                ou a data estiver em formato inválido.
        """
        try:
            remetente = dados["remetente"]
            conteudo = dados["conteudo"]
            texto_data = dados["recebida_em"]
            id_mensagem = dados["id"]
        except KeyError as erro:
            raise ErroValidacao(
                f"Campo obrigatório ausente: {erro.args[0]!r}."
            ) from erro
        except TypeError as erro:
            raise ErroValidacao("A mensagem deve ser um dicionário.") from erro
        try:
            recebida_em = datetime.fromisoformat(texto_data)
        except (TypeError, ValueError) as erro:
            raise ErroValidacao(
                f"Data de recebimento inválida: {texto_data!r}."
            ) from erro
        return {
            "remetente": remetente,
            "conteudo": conteudo,
            "recebida_em": recebida_em,
            "id_mensagem": id_mensagem,
        }

    @staticmethod
    def reconstruir(dados: dict[str, Any]) -> Mensagem:
        """Cria a subclasse correta de ``Mensagem`` a partir do campo canal.

        É o ponto de entrada usado pela persistência: não é preciso saber de
        antemão se o dicionário descreve um e-mail, SMS ou comentário.

        Raises:
            ErroValidacao: se o canal estiver ausente ou for desconhecido.
        """
        try:
            canal = Canal(dados["canal"])
        except (KeyError, TypeError) as erro:
            raise ErroValidacao(
                "Campo obrigatório ausente: 'canal'."
            ) from erro
        except ValueError as erro:
            raise ErroValidacao(
                f"Canal desconhecido: {dados['canal']!r}."
            ) from erro
        return _TIPOS_POR_CANAL[canal].de_dict(dados)

    # ------------------------------------------------------------------
    # Métodos especiais
    # ------------------------------------------------------------------
    def __str__(self) -> str:
        previa = self._conteudo
        if len(previa) > 40:
            previa = previa[:37] + "..."
        return (
            f"[{self.canal().name} #{self._id}] {self._remetente} "
            f"({self.total_palavras()} palavras): {previa}"
        )

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(id={self._id}, "
            f"remetente={self._remetente!r}, conteudo={self._conteudo!r})"
        )

    def __eq__(self, outro: object) -> bool:
        """Duas mensagens são iguais se têm o mesmo tipo e os mesmos dados."""
        if not isinstance(outro, Mensagem):
            return NotImplemented
        return (type(self) is type(outro)
                and self.para_dict() == outro.para_dict())

    def __hash__(self) -> int:
        return hash((type(self).__name__, self._id))

    def __len__(self) -> int:
        """Número de caracteres do conteúdo."""
        return len(self._conteudo)


class Email(Mensagem):
    """Mensagem recebida por e-mail (com assunto e anexos)."""

    def __init__(
        self,
        remetente: str,
        conteudo: str,
        assunto: str = "",
        anexos: Iterable[str] | None = None,
        *,
        recebida_em: datetime | None = None,
        id_mensagem: int | None = None,
    ) -> None:
        """Cria um e-mail.

        Args:
            remetente: endereço do remetente (precisa conter ``@``).
            conteudo: corpo do e-mail.
            assunto: assunto (pode ser vazio).
            anexos: nomes dos arquivos anexados.
        """
        if not isinstance(assunto, str):
            raise ErroValidacao("O assunto deve ser um texto.")
        lista_anexos = tuple(anexos) if anexos is not None else ()
        if not all(isinstance(a, str) and a.strip() for a in lista_anexos):
            raise ErroValidacao("Os anexos devem ser nomes de arquivo.")
        super().__init__(
            remetente, conteudo,
            recebida_em=recebida_em, id_mensagem=id_mensagem,
        )
        self._assunto = assunto.strip()
        self._anexos = lista_anexos

    @property
    def assunto(self) -> str:
        """Assunto do e-mail."""
        return self._assunto

    @property
    def anexos(self) -> tuple[str, ...]:
        """Nomes dos anexos (tupla imutável)."""
        return self._anexos

    def _validar_remetente(self, valor: str) -> str:
        valor = super()._validar_remetente(valor)
        if not _PADRAO_REMETENTE_EMAIL.match(valor):
            raise ErroValidacao(f"Endereço de e-mail inválido: {valor!r}.")
        return valor

    def canal(self) -> Canal:
        return Canal.EMAIL

    def texto_analisavel(self) -> str:
        """Assunto e corpo juntos, pois o spam também aparece no assunto."""
        if self._assunto:
            return f"{self._assunto}\n{self._conteudo}"
        return self._conteudo

    def para_dict(self) -> dict[str, Any]:
        dados = super().para_dict()
        dados["assunto"] = self._assunto
        dados["anexos"] = list(self._anexos)
        return dados

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> Email:
        return cls(
            assunto=dados.get("assunto", ""),
            anexos=dados.get("anexos"),
            **Mensagem._campos_base(dados),
        )


class SMS(Mensagem):
    """Mensagem de texto recebida no celular."""

    def __init__(
        self,
        remetente: str,
        conteudo: str,
        numero: str,
        *,
        recebida_em: datetime | None = None,
        id_mensagem: int | None = None,
    ) -> None:
        """Cria um SMS.

        Args:
            remetente: nome ou identificação exibida (ex.: ``"BANCO-XYZ"``).
            conteudo: texto do SMS.
            numero: número de origem, com 3 a 15 dígitos (aceita ``+``,
                espaços, hífens e parênteses).
        """
        super().__init__(
            remetente, conteudo,
            recebida_em=recebida_em, id_mensagem=id_mensagem,
        )
        self._numero = self._validar_numero(numero)

    @staticmethod
    def _validar_numero(numero: str) -> str:
        if not isinstance(numero, str) or not _PADRAO_NUMERO.match(
            numero.strip()
        ):
            raise ErroValidacao(f"Número de telefone inválido: {numero!r}.")
        digitos = [c for c in numero if c.isdigit()]
        if not 3 <= len(digitos) <= 15:
            raise ErroValidacao(f"Número de telefone inválido: {numero!r}.")
        return numero.strip()

    @property
    def numero(self) -> str:
        """Número de origem do SMS."""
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
    def de_dict(cls, dados: dict[str, Any]) -> SMS:
        campos = Mensagem._campos_base(dados)
        try:
            numero = dados["numero"]
        except KeyError as erro:
            raise ErroValidacao(
                "Campo obrigatório ausente: 'numero'."
            ) from erro
        return cls(numero=numero, **campos)


class Comentario(Mensagem):
    """Comentário publicado em uma rede social ou site."""

    def __init__(
        self,
        remetente: str,
        conteudo: str,
        plataforma: str,
        autor: str | None = None,
        *,
        recebida_em: datetime | None = None,
        id_mensagem: int | None = None,
    ) -> None:
        """Cria um comentário.

        Args:
            remetente: identificador do perfil que comentou.
            conteudo: texto do comentário.
            plataforma: onde foi publicado (ex.: ``"Instagram"``).
            autor: nome exibido do autor (padrão: o próprio remetente).
        """
        if not isinstance(plataforma, str) or not plataforma.strip():
            raise ErroValidacao("A plataforma do comentário é inválida.")
        if autor is not None and (not isinstance(autor, str)
                                  or not autor.strip()):
            raise ErroValidacao("O autor do comentário é inválido.")
        super().__init__(
            remetente, conteudo,
            recebida_em=recebida_em, id_mensagem=id_mensagem,
        )
        self._plataforma = plataforma.strip()
        self._autor = autor.strip() if autor is not None else self._remetente

    @property
    def plataforma(self) -> str:
        """Plataforma onde o comentário foi publicado."""
        return self._plataforma

    @property
    def autor(self) -> str:
        """Nome exibido do autor."""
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
    def de_dict(cls, dados: dict[str, Any]) -> Comentario:
        campos = Mensagem._campos_base(dados)
        try:
            plataforma = dados["plataforma"]
        except KeyError as erro:
            raise ErroValidacao(
                "Campo obrigatório ausente: 'plataforma'."
            ) from erro
        return cls(plataforma=plataforma, autor=dados.get("autor"), **campos)


_TIPOS_POR_CANAL: dict[Canal, type[Mensagem]] = {
    Canal.EMAIL: Email,
    Canal.SMS: SMS,
    Canal.COMENTARIO: Comentario,
}
