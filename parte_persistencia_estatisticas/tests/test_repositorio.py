"""Testes de RepositorioJSON."""

import json
from pathlib import Path

import pytest

from src.excecoes import ErroPersistencia
from src.persistencia.repositorio import RepositorioJSON
from tests.falsos import veredito_legitimo, veredito_spam

ARQUIVO_EXEMPLO = Path(__file__).resolve().parent.parent / "data" / "mensagens_exemplo.json"


def test_dados_de_exemplo_carregam_com_pelo_menos_30_mensagens() -> None:
    caixa = RepositorioJSON().carregar_caixa(ARQUIVO_EXEMPLO)
    assert len(caixa) >= 30
    canais = {str(mensagem.canal()) for mensagem in caixa}
    assert len(canais) == 3  # e-mail, SMS e comentário


def test_salvar_e_carregar_devolve_mensagens_iguais(tmp_path) -> None:
    repositorio = RepositorioJSON(tmp_path)
    original = repositorio.carregar_caixa(ARQUIVO_EXEMPLO)

    repositorio.salvar_caixa(original, "copia/caixa.json")
    recarregada = repositorio.carregar_caixa("copia/caixa.json")

    assert len(recarregada) == len(original)
    assert list(recarregada) == list(original)  # usa Mensagem.__eq__
    assert [type(m) for m in recarregada] == [type(m) for m in original]


def test_carregar_arquivo_inexistente_lanca_erro_persistencia(tmp_path) -> None:
    with pytest.raises(ErroPersistencia) as info:
        RepositorioJSON().carregar_caixa(tmp_path / "nao_existe.json")
    assert isinstance(info.value.__cause__, FileNotFoundError)


def test_carregar_json_invalido_lanca_erro_persistencia(tmp_path) -> None:
    arquivo = tmp_path / "quebrado.json"
    arquivo.write_text('{"mensagens": [', encoding="utf-8")
    with pytest.raises(ErroPersistencia) as info:
        RepositorioJSON().carregar_caixa(arquivo)
    assert isinstance(info.value.__cause__, json.JSONDecodeError)


@pytest.mark.parametrize(
    "conteudo",
    [
        '{"outra_chave": []}',  # sem lista de mensagens
        '{"mensagens": ["texto solto"]}',  # item que não é objeto
        '{"mensagens": [{"id": "x", "remetente": "a@b.com", "conteudo": "oi"}]}',  # sem canal
        '{"mensagens": [{"canal": "pombo-correio", "id": "x"}]}',  # canal desconhecido
    ],
)
def test_estrutura_inesperada_lanca_erro_persistencia(tmp_path, conteudo) -> None:
    arquivo = tmp_path / "estranho.json"
    arquivo.write_text(conteudo, encoding="utf-8")
    with pytest.raises(ErroPersistencia):
        RepositorioJSON().carregar_caixa(arquivo)


def test_salvar_vereditos_grava_json_legivel(tmp_path) -> None:
    repositorio = RepositorioJSON(tmp_path)
    repositorio.salvar_vereditos([veredito_spam(), veredito_legitimo()], "vereditos.json")

    dados = json.loads((tmp_path / "vereditos.json").read_text(encoding="utf-8"))
    assert [v["classificacao"] for v in dados["vereditos"]] == ["SPAM", "LEGITIMA"]


def test_falha_na_gravacao_preserva_arquivo_anterior_e_nao_deixa_temporario(
    tmp_path,
) -> None:
    repositorio = RepositorioJSON(tmp_path)
    repositorio.salvar_vereditos([veredito_spam()], "vereditos.json")
    antes = (tmp_path / "vereditos.json").read_text(encoding="utf-8")

    class VereditoQuebrado:
        def para_dict(self) -> dict:
            return {"valor": {1, 2, 3}}  # set não é serializável em JSON

    with pytest.raises(ErroPersistencia):
        repositorio.salvar_vereditos([VereditoQuebrado()], "vereditos.json")

    assert (tmp_path / "vereditos.json").read_text(encoding="utf-8") == antes
    assert list(tmp_path.glob("*.tmp")) == []
