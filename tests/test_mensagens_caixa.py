"""Testes da parte de mensagens, exceções e caixa de entrada."""

import json
from datetime import datetime

import pytest

from src.dominio.caixa import CaixaDeEntrada
from src.dominio.mensagem import SMS, Canal, Comentario, Email, Mensagem
from src.dominio.serializavel import Serializavel
from src.excecoes import (
    ErroFiltro,
    ErroPersistencia,
    ErroSpamScan,
    ErroValidacao,
)


def _exemplos():
    return [
        Email("loja@promo.com", "Clique no link", assunto="GANHE um prêmio",
              anexos=["oferta.pdf"]),
        SMS("+5562999990000", "Seu pacote está retido"),
        Comentario("@fulano", "Ganhe seguidores agora", plataforma="Instagram"),
    ]


# ---------- validação ----------
@pytest.mark.parametrize("conteudo", ["", "   ", None, 123])
def test_conteudo_invalido_lanca_erro_validacao(conteudo):
    with pytest.raises(ErroValidacao):
        Email("a@b.com", conteudo)
    with pytest.raises(ErroValidacao):
        SMS("1199999999", conteudo)
    with pytest.raises(ErroValidacao):
        Comentario("@x", conteudo, plataforma="YouTube")


@pytest.mark.parametrize("remetente", ["", "  ", None, 42])
def test_remetente_invalido_lanca_erro_validacao(remetente):
    with pytest.raises(ErroValidacao):
        Email(remetente, "texto")


def test_campos_especificos_invalidos():
    with pytest.raises(ErroValidacao):
        Email("a@b.com", "oi", anexos=["ok.pdf", ""])
    with pytest.raises(ErroValidacao):
        SMS("BANCO", "oi", numero="abc")
    with pytest.raises(ErroValidacao):
        Comentario("@x", "oi", plataforma=" ")


def test_atributos_sao_somente_leitura():
    msg = SMS("1199999999", "oi")
    with pytest.raises(AttributeError):
        msg.conteudo = "outro"


# ---------- abstração e polimorfismo ----------
def test_mensagem_e_serializavel_sao_abstratas():
    with pytest.raises(TypeError):
        Mensagem("a", "b")
    with pytest.raises(TypeError):
        Serializavel()


def test_polimorfismo_canal_e_texto_analisavel():
    email, sms, comentario = _exemplos()
    assert [m.canal() for m in (email, sms, comentario)] == [
        Canal.EMAIL, Canal.SMS, Canal.COMENTARIO]
    assert email.texto_analisavel() == "GANHE um prêmio\nClique no link"
    assert sms.texto_analisavel() == "Seu pacote está retido"
    assert comentario.texto_analisavel() == "Ganhe seguidores agora"


def test_total_palavras_usa_texto_analisavel():
    email = Email("a@b.com", "Clique no link", assunto="GANHE um prêmio")
    assert email.total_palavras() == 6
    assert SMS("1199999999", "um dois três").total_palavras() == 3


def test_contador_de_mensagens_criadas():
    antes = Mensagem.total_criadas()
    SMS("1199999999", "oi")
    Email("a@b.com", "oi")
    assert Mensagem.total_criadas() == antes + 2
    with pytest.raises(ErroValidacao):
        Email("a@b.com", "")
    assert Mensagem.total_criadas() == antes + 2  # criação inválida não conta


# ---------- métodos especiais ----------
def test_igualdade_hash_len_str_repr():
    momento = datetime(2026, 11, 19, 10, 0, 0)
    a = SMS("1199999999", "oi pessoal", recebida_em=momento, id_="x1")
    b = SMS("1199999999", "oi pessoal", recebida_em=momento, id_="x1")
    c = SMS("1199999999", "oi pessoal", recebida_em=momento, id_="x2")
    assert a == b and hash(a) == hash(b)
    assert a != c
    assert a != "texto"
    assert len(a) == len("oi pessoal")
    assert str(a).startswith("[sms] 1199999999")
    assert "SMS(" in repr(a)


def test_str_resume_conteudo_longo():
    msg = Comentario("@x", "palavra " * 30, plataforma="YouTube")
    assert str(msg).endswith("...")


# ---------- serialização ----------
def test_ida_e_volta_de_cada_tipo_pelo_json():
    for original in _exemplos():
        texto = json.dumps(original.para_dict())
        copia = Mensagem.de_dict(json.loads(texto))
        assert type(copia) is type(original)
        assert copia == original


def test_de_dict_das_subclasses_diretamente():
    email = Email("a@b.com", "oi", assunto="assunto", anexos=["x.zip"])
    assert Email.de_dict(email.para_dict()) == email


def test_de_dict_invalido_lanca_erro_validacao():
    base = SMS("1199999999", "oi").para_dict()
    with pytest.raises(ErroValidacao):
        Mensagem.de_dict({**base, "canal": "fax"})
    with pytest.raises(ErroValidacao):
        Mensagem.de_dict({k: v for k, v in base.items() if k != "canal"})
    with pytest.raises(ErroValidacao):
        Mensagem.de_dict({k: v for k, v in base.items() if k != "conteudo"})
    with pytest.raises(ErroValidacao):
        Mensagem.de_dict({**base, "recebida_em": "ontem"})
    with pytest.raises(ErroValidacao):
        Mensagem.de_dict("não é dict")
    with pytest.raises(ErroValidacao):
        Comentario.de_dict({**base, "canal": "comentario"})  # sem plataforma


# ---------- exceções ----------
def test_hierarquia_de_excecoes():
    for classe in (ErroValidacao, ErroFiltro, ErroPersistencia):
        assert issubclass(classe, ErroSpamScan)
    with pytest.raises(ErroPersistencia) as info:
        try:
            raise OSError("disco cheio")
        except OSError as erro:
            raise ErroPersistencia("falha ao gravar") from erro
    assert isinstance(info.value.__cause__, OSError)


# ---------- caixa de entrada ----------
def test_caixa_adiciona_remove_e_filtra_por_canal():
    email, sms, comentario = _exemplos()
    caixa = CaixaDeEntrada()
    for m in (email, sms, comentario):
        caixa.adicionar(m)
    assert len(caixa) == 3
    assert caixa.por_canal(Canal.SMS) == [sms]
    assert caixa.obter(email.id) is email
    assert caixa[2] is comentario
    assert caixa.remover(sms.id) is sms
    assert len(caixa) == 2
    assert caixa.por_canal(Canal.SMS) == []
    assert list(caixa) == [email, comentario]


def test_caixa_recusa_duplicata_tipo_errado_e_id_inexistente():
    msg = SMS("1199999999", "oi")
    caixa = CaixaDeEntrada([msg])
    with pytest.raises(ErroValidacao):
        caixa.adicionar(msg)
    with pytest.raises(ErroValidacao):
        caixa.adicionar("não é mensagem")
    with pytest.raises(ErroValidacao):
        caixa.remover("inexistente")
    with pytest.raises(ErroValidacao):
        caixa.por_canal("sms")


def test_caixa_buscar_e_iteracao_segura():
    email, sms, comentario = _exemplos()
    caixa = CaixaDeEntrada([email, sms, comentario])
    assert caixa.buscar("prêmio") == [email]      # assunto entra na busca
    assert caixa.buscar("@FULANO") == [comentario]  # sem diferenciar caixa
    assert caixa.buscar("zzz") == []
    with pytest.raises(ErroValidacao):
        caixa.buscar("  ")
    for m in caixa:  # remover durante o laço não quebra
        caixa.remover(m.id)
    assert len(caixa) == 0
