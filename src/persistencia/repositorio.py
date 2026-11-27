"""Leitura e gravação do estado do SpamScan em arquivos JSON."""

import json
import os
from pathlib import Path
from typing import Any, Iterable, TYPE_CHECKING
import unicodedata

from src.dominio.caixa import CaixaDeEntrada
from src.dominio.mensagem import Comentario, Email, Mensagem, SMS
from src.excecoes import ErroPersistencia, ErroSpamScan

if TYPE_CHECKING:
    from src.dominio.veredito import Veredito

_VERSAO_FORMATO = 1

# O campo "canal" de cada mensagem salva decide qual subclasse reconstruir.
_CLASSES_POR_CANAL: dict[str, type[Mensagem]] = {
    "email": Email,
    "sms": SMS,
    "comentario": Comentario,
}


class RepositorioJSON:
    """Salva e carrega a caixa de entrada e os vereditos em arquivos JSON.

    Toda falha de entrada e saída (arquivo inexistente, sem permissão, JSON
    corrompido, estrutura inesperada) é relançada como ErroPersistencia,
    preservando a causa original com ``raise ... from``.
    """

    def __init__(self, pasta_base: str | Path = ".") -> None:
        """Define a pasta usada para resolver caminhos relativos."""
        self._pasta_base = Path(pasta_base)

    def _resolver(self, caminho: str | Path) -> Path:
        """Resolve caminhos relativos a partir da pasta base."""
        return self._pasta_base / Path(caminho)

    # ------------------------------------------------------------------
    # Caixa de entrada
    # ------------------------------------------------------------------
    def salvar_caixa(self, caixa: CaixaDeEntrada, caminho: str | Path) -> None:
        """Grava todas as mensagens da caixa no arquivo indicado."""
        try:
            mensagens = [mensagem.para_dict() for mensagem in caixa]
        except ErroSpamScan as erro:
            raise ErroPersistencia(
                "Não foi possível converter as mensagens para salvar."
            ) from erro
        self._gravar_json(
            {"versao": _VERSAO_FORMATO, "mensagens": mensagens},
            self._resolver(caminho),
        )

    def carregar_caixa(self, caminho: str | Path) -> CaixaDeEntrada:
        """Lê um arquivo JSON e devolve uma CaixaDeEntrada com as mensagens."""
        destino = self._resolver(caminho)
        dados = self._ler_json(destino)

        registros = dados.get("mensagens") if isinstance(dados, dict) else dados
        if not isinstance(registros, list):
            raise ErroPersistencia(
                f"O arquivo {destino} precisa conter uma lista de mensagens."
            )

        caixa = CaixaDeEntrada()
        for numero, registro in enumerate(registros, start=1):
            try:
                caixa.adicionar(self._montar_mensagem(registro))
            except (ErroSpamScan, KeyError, TypeError, ValueError) as erro:
                raise ErroPersistencia(
                    f"Mensagem {numero} inválida em {destino}: {erro}"
                ) from erro
        return caixa

    # ------------------------------------------------------------------
    # Vereditos
    # ------------------------------------------------------------------
    def salvar_vereditos(
        self, vereditos: Iterable["Veredito"], caminho: str | Path
    ) -> None:
        """Grava a lista de vereditos no arquivo indicado."""
        try:
            registros = [veredito.para_dict() for veredito in vereditos]
        except ErroSpamScan as erro:
            raise ErroPersistencia(
                "Não foi possível converter os vereditos para salvar."
            ) from erro
        self._gravar_json(
            {"versao": _VERSAO_FORMATO, "vereditos": registros},
            self._resolver(caminho),
        )

    # ------------------------------------------------------------------
    # Auxiliares
    # ------------------------------------------------------------------
    @staticmethod
    def _montar_mensagem(registro: Any) -> Mensagem:
        """Escolhe a subclasse certa pelo campo 'canal' e reconstrói a mensagem."""
        if not isinstance(registro, dict):
            raise TypeError("cada mensagem precisa ser um objeto JSON")

        bruto = registro.get("canal")
        if not isinstance(bruto, str):
            raise KeyError("campo 'canal' ausente")

        # Aceita "Comentário", "EMAIL", "sms"... comparando sem acento nem caixa.
        sem_acento = unicodedata.normalize("NFKD", bruto).encode("ascii", "ignore")
        chave = sem_acento.decode("ascii").strip().casefold()
        classe = _CLASSES_POR_CANAL.get(chave)
        if classe is None:
            raise ValueError(f"canal desconhecido: {bruto!r}")
        return classe.de_dict(registro)

    @staticmethod
    def _ler_json(caminho: Path) -> Any:
        """Lê e interpreta um arquivo JSON, traduzindo falhas para ErroPersistencia."""
        try:
            with caminho.open("r", encoding="utf-8") as arquivo:
                dados = json.load(arquivo)
        except FileNotFoundError as erro:
            raise ErroPersistencia(f"Arquivo não encontrado: {caminho}.") from erro
        except PermissionError as erro:
            raise ErroPersistencia(f"Sem permissão para ler {caminho}.") from erro
        except json.JSONDecodeError as erro:
            raise ErroPersistencia(
                f"JSON inválido em {caminho} (linha {erro.lineno}): {erro.msg}."
            ) from erro
        except (OSError, UnicodeDecodeError) as erro:
            raise ErroPersistencia(f"Não foi possível ler {caminho}.") from erro
        else:
            return dados

    @staticmethod
    def _gravar_json(dados: Any, caminho: Path) -> None:
        """Grava JSON de forma atômica: escreve num temporário e depois renomeia.

        Assim, uma falha no meio da gravação não corrompe o arquivo anterior.
        """
        temporario = caminho.with_name(caminho.name + ".tmp")
        try:
            caminho.parent.mkdir(parents=True, exist_ok=True)
            with temporario.open("w", encoding="utf-8") as arquivo:
                json.dump(dados, arquivo, ensure_ascii=False, indent=2)
            os.replace(temporario, caminho)
        except PermissionError as erro:
            raise ErroPersistencia(f"Sem permissão para gravar {caminho}.") from erro
        except (OSError, TypeError, ValueError) as erro:
            raise ErroPersistencia(f"Não foi possível gravar {caminho}.") from erro
        finally:
            # Se algo falhou antes do os.replace, não deixa o temporário para trás.
            temporario.unlink(missing_ok=True)
