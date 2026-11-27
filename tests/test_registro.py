"""Testes de RegistroDeAnalise (gerenciador de contexto)."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from src.excecoes import ErroPersistencia
from src.servicos.registro import RegistroDeAnalise
from tests.falsos import Canal, MensagemFalsa, veredito_legitimo, veredito_spam


def test_grava_uma_linha_por_veredito(tmp_path) -> None:
    caminho = tmp_path / "log" / "analises.log"
    mensagem = MensagemFalsa("m1", "x@y.com", Canal.EMAIL)

    with RegistroDeAnalise(caminho) as registro:
        assert registro.aberto
        registro.gravar(veredito_spam(), mensagem)
        registro.atualizar(veredito_legitimo(), mensagem)

    linhas = caminho.read_text(encoding="utf-8").splitlines()
    assert len(linhas) == 2
    assert "EMAIL | m1 | SPAM | 5.00" in linhas[0]
    assert "Palavras-chave" in linhas[0]
    assert "LEGITIMA | 0.00" in linhas[1]


def test_fecha_o_arquivo_mesmo_com_excecao_dentro_do_with(tmp_path) -> None:
    caminho = tmp_path / "analises.log"
    registro = RegistroDeAnalise(caminho)

    with pytest.raises(RuntimeError, match="falha de teste"):
        with registro:
            registro.gravar(veredito_spam())
            raise RuntimeError("falha de teste")

    assert not registro.aberto  # __exit__ fechou o arquivo
    assert "SPAM" in caminho.read_text(encoding="utf-8")  # e o que foi gravado ficou


def test_gravar_fora_do_with_lanca_erro_persistencia(tmp_path) -> None:
    registro = RegistroDeAnalise(tmp_path / "analises.log")
    with pytest.raises(ErroPersistencia):
        registro.gravar(veredito_spam())


def test_nao_permite_abrir_duas_vezes(tmp_path) -> None:
    with RegistroDeAnalise(tmp_path / "analises.log") as registro:
        with pytest.raises(ErroPersistencia):
            registro.__enter__()


def test_caminho_impossivel_lanca_erro_persistencia(tmp_path) -> None:
    arquivo = tmp_path / "arquivo.txt"
    arquivo.write_text("x", encoding="utf-8")
    # A "pasta" do log é um arquivo comum: não dá para criar o diretório.
    with pytest.raises(ErroPersistencia) as info:
        with RegistroDeAnalise(arquivo / "analises.log"):
            pass
    assert isinstance(info.value.__cause__, OSError)  # raise ... from preservou a causa


def test_gravacao_de_varias_threads_nao_mistura_linhas(tmp_path) -> None:
    caminho = tmp_path / "analises.log"
    n_threads, por_thread = 6, 100

    with RegistroDeAnalise(caminho) as registro:

        def trabalho(i: int) -> None:
            mensagem = MensagemFalsa(f"t{i}", "x@y.com", Canal.SMS)
            for _ in range(por_thread):
                registro.gravar(veredito_spam(), mensagem)

        with ThreadPoolExecutor(max_workers=n_threads) as pool:
            list(pool.map(trabalho, range(n_threads)))

    linhas = caminho.read_text(encoding="utf-8").splitlines()
    assert len(linhas) == n_threads * por_thread
    assert all(linha.count(" | ") == 5 for linha in linhas)
