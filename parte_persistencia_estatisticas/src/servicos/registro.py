"""Registro (log) em arquivo das análises feitas pelo SpamScan."""

from datetime import datetime
from pathlib import Path
import threading
from types import TracebackType
from typing import Any, TextIO, TYPE_CHECKING

from src.dominio.observador import Observador
from src.excecoes import ErroPersistencia

if TYPE_CHECKING:
    from src.dominio.mensagem import Mensagem
    from src.dominio.veredito import Veredito


class RegistroDeAnalise(Observador):
    """Gerenciador de contexto que grava um veredito por linha em um arquivo.

    Uso::

        with RegistroDeAnalise("data/analises.log") as registro:
            registro.gravar(veredito, mensagem)

    O arquivo é aberto em __enter__ e sempre fechado em __exit__, mesmo quando
    ocorre uma exceção dentro do bloco with. A gravação usa um Lock porque o
    Analisador pode notificar o registro de várias threads.
    """

    def __init__(self, caminho: str | Path) -> None:
        """Guarda o caminho do log; o arquivo só é aberto ao entrar no with."""
        self._caminho = Path(caminho)
        self._arquivo: TextIO | None = None
        self._lock = threading.Lock()

    @property
    def caminho(self) -> Path:
        """Caminho do arquivo de log."""
        return self._caminho

    @property
    def aberto(self) -> bool:
        """Indica se o arquivo está aberto para gravação."""
        return self._arquivo is not None

    def __enter__(self) -> "RegistroDeAnalise":
        """Abre o arquivo em modo de acréscimo, criando a pasta se preciso."""
        if self._arquivo is not None:
            raise ErroPersistencia("O registro de análises já está aberto.")
        try:
            self._caminho.parent.mkdir(parents=True, exist_ok=True)
            self._arquivo = self._caminho.open("a", encoding="utf-8")
        except OSError as erro:
            raise ErroPersistencia(
                f"Não foi possível abrir o registro em {self._caminho}."
            ) from erro
        return self

    def __exit__(
        self,
        tipo_excecao: type[BaseException] | None,
        excecao: BaseException | None,
        rastreio: TracebackType | None,
    ) -> bool:
        """Fecha o arquivo sempre; não suprime a exceção do bloco with."""
        with self._lock:
            arquivo, self._arquivo = self._arquivo, None
            if arquivo is not None:
                try:
                    arquivo.close()
                except OSError as erro:
                    raise ErroPersistencia(
                        f"Falha ao fechar o registro {self._caminho}."
                    ) from erro
        return False

    def gravar(self, veredito: "Veredito", mensagem: "Mensagem | None" = None) -> None:
        """Grava uma linha com data, canal, id, classificação, total e motivos."""
        canal = id_mensagem = "-"
        if mensagem is not None:
            canal = _texto(mensagem.canal())
            id_mensagem = str(mensagem.id)

        motivos = veredito.motivos()
        if isinstance(motivos, str):
            motivos = [motivos]
        motivos_texto = "; ".join(" ".join(str(m).split()) for m in motivos)

        linha = " | ".join(
            [
                datetime.now().isoformat(timespec="seconds"),
                canal,
                id_mensagem,
                _texto(veredito.classificacao),
                f"{float(veredito.total):.2f}",
                motivos_texto,
            ]
        )

        with self._lock:
            if self._arquivo is None:
                raise ErroPersistencia(
                    "O registro precisa estar aberto (use 'with') para gravar."
                )
            try:
                self._arquivo.write(linha + "\n")
                self._arquivo.flush()
            except OSError as erro:
                raise ErroPersistencia(
                    f"Falha ao gravar no registro {self._caminho}."
                ) from erro

    def atualizar(self, veredito: "Veredito", mensagem: "Mensagem") -> None:
        """Implementa Observador: grava cada veredito recebido."""
        self.gravar(veredito, mensagem)


def _texto(valor: Any) -> str:
    """Usa o nome de enums e o str() dos demais valores."""
    return getattr(valor, "name", str(valor))
