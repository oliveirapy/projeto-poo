"""Hierarquia de mensagens: ``Mensagem`` (abstrata) -> ``Email``, ``SMS``, ``Comentario``."""
from __future__ import annotations

import re
import threading
from abc import abstractmethod
from datetime import datetime
from enum import Enum
from typing import Any, Iterable

from src.dominio.serializavel import Serializavel
from src.excecoes import ErroValidacao
from src.utilitarios import exigir_bool, exigir_inteiro, exigir_texto

_RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_RE_TELEFONE = re.compile(r"^\+?\d[\d\s\-()]{3,19}$")


class Canal(Enum):
    """Canal por onde a mensagem chegou."""

    EMAIL = "e-mail"
    SMS = "SMS"
    COMENTARIO = "comentário"

    def __str__(self) -> str:
        return self.value


class Mensagem(Serializavel):
    """Mensagem recebida em algum canal. Classe abstrata (módulo ``abc``).

    Métodos abstratos (cada canal decide): ``canal`` e ``texto_analisavel``.
    Método concreto herdado por todos: ``total_palavras``.

    Encapsulamento: atributos protegidos; conteúdo, remetente e data de recebimento
    são somente leitura (uma mensagem recebida não é reescrita) e apenas o estado
    ``lida`` possui setter, com validação.
    """

    # Atributos de classe -----------------------------------------------------
    _ultimo_id: int = 0                      # maior id já usado
    _total_criadas: int = 0                  # quantas mensagens já foram criadas
    _trava_id = threading.Lock()             # protege os contadores contra threads
    _subclasses: dict[str, type["Mensagem"]] = {}   # registro usado por de_dict
    _CAMPOS_BASE = frozenset({"tipo", "id", "remetente", "conteudo", "recebida_em", "lida"})

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Registra cada subclasse pelo nome, para reconstruí-la em ``de_dict``."""
        super().__init_subclass__(**kwargs)
        Mensagem._subclasses[cls.__name__] = cls

    def __init__(
        self,
        remetente: str,
        conteudo: str,
        *,
        recebida_em: datetime | None = None,
        id_: int | None = None,
    ) -> None:
        # Valida tudo antes de reservar o id, para não "gastar" ids em objetos inválidos.
        self._remetente = self._validar_remetente(remetente)
        self._conteudo = exigir_texto(conteudo, "conteúdo")
        if recebida_em is None:
            recebida_em = datetime.now()
        if not isinstance(recebida_em, datetime):
            raise ErroValidacao("recebida_em deve ser datetime")
        self._recebida_em = recebida_em
        self._lida = False
        self._id = Mensagem._reservar_id(id_)

    # Identificadores e contadores ------------------------------------------------
    @classmethod
    def _reservar_id(cls, id_: int | None) -> int:
        """Gera um id novo ou aceita um id existente (ex.: ao carregar de arquivo)."""
        with Mensagem._trava_id:
            if id_ is None:
                novo = Mensagem._ultimo_id + 1
            else:
                novo = exigir_inteiro(id_, "id", minimo=1)
            Mensagem._ultimo_id = max(Mensagem._ultimo_id, novo)
            Mensagem._total_criadas += 1
            return novo

    @classmethod
    def total_criadas(cls) -> int:
        """Quantas mensagens foram criadas desde o início do programa."""
        return Mensagem._total_criadas

    @classmethod
    def _validar_remetente(cls, valor: str) -> str:
        """Validação do remetente; as subclasses a sobrescrevem conforme o canal."""
        return exigir_texto(valor, "remetente")

    # Métodos abstratos (polimorfismo) ------------------------------------------
    @abstractmethod
    def canal(self) -> Canal:
        """Canal por onde a mensagem chegou."""

    @abstractmethod
    def texto_analisavel(self) -> str:
        """Texto completo que os filtros devem examinar."""

    # Método concreto -------------------------------------------------------------
    def total_palavras(self) -> int:
        """Quantidade de palavras do texto analisável (igual para todos os canais)."""
        return len(self.texto_analisavel().split())

    # Propriedades (encapsulamento) -----------------------------------------------
    @property
    def id(self) -> int:
        """Identificador único e imutável."""
        return self._id

    @property
    def remetente(self) -> str:
        """Quem enviou (endereço, telefone ou nome de usuário)."""
        return self._remetente

    @property
    def conteudo(self) -> str:
        """Corpo da mensagem (somente leitura)."""
        return self._conteudo

    @property
    def recebida_em(self) -> datetime:
        """Momento em que a mensagem foi recebida."""
        return self._recebida_em

    @property
    def lida(self) -> bool:
        """Se a mensagem já foi lida."""
        return self._lida

    @lida.setter
    def lida(self, valor: bool) -> None:
        self._lida = exigir_bool(valor, "lida")

    # Métodos especiais -----------------------------------------------------------
    def _resumo(self, limite: int = 40) -> str:
        texto = " ".join(self._conteudo.split())
        return texto if len(texto) <= limite else texto[: limite - 3] + "..."

    def __str__(self) -> str:
        return f"[{self.canal()}] #{self._id} de {self._remetente}: {self._resumo()}"

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(id={self._id}, remetente={self._remetente!r}, "
            f"conteudo={self._resumo(30)!r})"
        )

    def __eq__(self, outro: object) -> bool:
        if not isinstance(outro, Mensagem):
            return NotImplemented
        return self._id == outro._id

    def __hash__(self) -> int:
        return hash(self._id)

    def __len__(self) -> int:
        """Tamanho do conteúdo, em caracteres."""
        return len(self._conteudo)

    def __lt__(self, outro: "Mensagem") -> bool:
        """Ordenação cronológica (desempata pelo id)."""
        if not isinstance(outro, Mensagem):
            return NotImplemented
        return (self._recebida_em, self._id) < (outro._recebida_em, outro._id)

    # Interface Serializavel --------------------------------------------------------
    def para_dict(self) -> dict[str, Any]:
        return {
            "tipo": type(self).__name__,
            "id": self._id,
            "remetente": self._remetente,
            "conteudo": self._conteudo,
            "recebida_em": self._recebida_em.isoformat(),
            "lida": self._lida,
        }

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> "Mensagem":
        """Fábrica polimórfica: o campo ``tipo`` decide qual subclasse construir."""
        if not isinstance(dados, dict):
            raise ErroValidacao("dados da mensagem devem ser um dicionário")
        tipo = dados.get("tipo")
        alvo = Mensagem._subclasses.get(tipo) if isinstance(tipo, str) else None
        if alvo is None or not issubclass(alvo, cls):
            raise ErroValidacao(f"tipo de mensagem inválido para {cls.__name__}: {tipo!r}")
        try:
            extras = {k: v for k, v in dados.items() if k not in Mensagem._CAMPOS_BASE}
            mensagem = alvo(
                dados["remetente"],
                dados["conteudo"],
                recebida_em=datetime.fromisoformat(dados["recebida_em"]),
                id_=dados["id"],
                **extras,
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ErroValidacao(f"dados incompletos ou mal formados para {tipo}: {exc!r}") from exc
        mensagem.lida = bool(dados.get("lida", False))
        return mensagem


class Email(Mensagem):
    """E-mail: possui assunto e anexos e exige endereço de remetente válido."""

    def __init__(
        self,
        remetente: str,
        conteudo: str,
        *,
        assunto: str = "",
        anexos: Iterable[str] = (),
        recebida_em: datetime | None = None,
        id_: int | None = None,
    ) -> None:
        self._assunto = exigir_texto(assunto, "assunto", permitir_vazio=True)
        self._anexos = tuple(exigir_texto(a, "nome de anexo") for a in anexos)
        super().__init__(remetente, conteudo, recebida_em=recebida_em, id_=id_)

    @classmethod
    def _validar_remetente(cls, valor: str) -> str:
        endereco = super()._validar_remetente(valor)
        if not _RE_EMAIL.match(endereco):
            raise ErroValidacao(f"endereço de e-mail inválido: {endereco!r}")
        return endereco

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
        return f"{self._assunto} {self._conteudo}".strip()

    def __str__(self) -> str:
        return f"[e-mail] #{self._id} de {self._remetente} | Assunto: {self._assunto or '(sem assunto)'}"

    def para_dict(self) -> dict[str, Any]:
        dados = super().para_dict()
        dados["assunto"] = self._assunto
        dados["anexos"] = list(self._anexos)
        return dados


class SMS(Mensagem):
    """SMS: o remetente é um número de telefone."""

    LIMITE_CARACTERES = 1600

    def __init__(
        self,
        remetente: str,
        conteudo: str,
        *,
        recebida_em: datetime | None = None,
        id_: int | None = None,
    ) -> None:
        if isinstance(conteudo, str) and len(conteudo) > self.LIMITE_CARACTERES:
            raise ErroValidacao(f"SMS excede {self.LIMITE_CARACTERES} caracteres")
        super().__init__(remetente, conteudo, recebida_em=recebida_em, id_=id_)

    @classmethod
    def _validar_remetente(cls, valor: str) -> str:
        numero = super()._validar_remetente(valor)
        if not _RE_TELEFONE.match(numero):
            raise ErroValidacao(f"número de telefone inválido: {numero!r}")
        return numero

    @property
    def numero(self) -> str:
        """Número de telefone do remetente."""
        return self._remetente

    def canal(self) -> Canal:
        return Canal.SMS

    def texto_analisavel(self) -> str:
        return self._conteudo

    def __str__(self) -> str:
        return f"[SMS] #{self._id} de {self._remetente}: {self._resumo(50)}"


class Comentario(Mensagem):
    """Comentário em rede social ou plataforma de vídeo; o remetente é o autor."""

    def __init__(
        self,
        remetente: str,
        conteudo: str,
        *,
        plataforma: str = "desconhecida",
        recebida_em: datetime | None = None,
        id_: int | None = None,
    ) -> None:
        self._plataforma = exigir_texto(plataforma, "plataforma")
        super().__init__(remetente, conteudo, recebida_em=recebida_em, id_=id_)

    @property
    def plataforma(self) -> str:
        """Onde o comentário foi publicado."""
        return self._plataforma

    @property
    def autor(self) -> str:
        """Nome de usuário de quem comentou."""
        return self._remetente

    def canal(self) -> Canal:
        return Canal.COMENTARIO

    def texto_analisavel(self) -> str:
        return self._conteudo

    def __str__(self) -> str:
        return f"[comentário/{self._plataforma}] #{self._id} de @{self._remetente}: {self._resumo(50)}"

    def para_dict(self) -> dict[str, Any]:
        dados = super().para_dict()
        dados["plataforma"] = self._plataforma
        return dados
