"""Testes de ``CaixaDeEntrada`` (parte do Lorenzo)."""

import pytest

from src.dominio.caixa import CaixaDeEntrada
from src.dominio.mensagem import SMS, Canal, Comentario, Email
from src.excecoes import ErroValidacao


@pytest.fixture
def mensagens():
    return (
        Email("promo@loja.com", "Ganhe um prêmio", "URGENTE!"),
        SMS("BANCO", "Cartão bloqueado", "12345"),
        Comentario("user", "Siga meu perfil", "Instagram"),
        SMS("OPERADORA", "Sua fatura chegou", "54321"),
    )


@pytest.fixture
def caixa(mensagens):
    return CaixaDeEntrada(mensagens)


def test_adiciona_remove_e_busca(caixa, mensagens):
    email = mensagens[0]
    assert caixa.buscar(email.id) is email
    removida = caixa.remover(email.id)
    assert removida is email
    assert caixa.buscar(email.id) is None
    assert len(caixa) == 3


def test_filtra_por_canal(caixa, mensagens):
    smss = caixa.por_canal(Canal.SMS)
    assert smss == [mensagens[1], mensagens[3]]
    assert caixa.por_canal(Canal.EMAIL) == [mensagens[0]]
    assert caixa.por_canal(Canal.COMENTARIO) == [mensagens[2]]


def test_len_iter_e_eq(caixa, mensagens):
    assert len(caixa) == 4
    assert list(caixa) == list(mensagens)
    assert caixa == CaixaDeEntrada(mensagens)
    assert caixa != CaixaDeEntrada(mensagens[:2])
    assert caixa != "texto"


def test_caixa_vazia_tem_tamanho_zero():
    assert len(CaixaDeEntrada()) == 0
    assert list(CaixaDeEntrada()) == []


def test_remover_inexistente_lanca_erro_validacao(caixa):
    with pytest.raises(ErroValidacao):
        caixa.remover(987654321)


def test_adicionar_item_invalido_ou_duplicado(caixa, mensagens):
    with pytest.raises(ErroValidacao):
        caixa.adicionar("não sou mensagem")
    with pytest.raises(ErroValidacao):
        caixa.adicionar(mensagens[0])
    assert len(caixa) == 4


def test_por_canal_com_valor_invalido(caixa):
    with pytest.raises(ErroValidacao):
        caixa.por_canal("sms")


def test_ida_e_volta_por_dicionario(caixa):
    copia = CaixaDeEntrada.de_dict(caixa.para_dict())
    assert copia == caixa
    assert [type(m) for m in copia] == [type(m) for m in caixa]


@pytest.mark.parametrize("dados", [{}, {"mensagens": "x"}, None])
def test_de_dict_invalido_lanca_erro_validacao(dados):
    with pytest.raises(ErroValidacao):
        CaixaDeEntrada.de_dict(dados)


def test_str_e_repr(caixa):
    assert "4" in str(caixa)
    assert repr(caixa).startswith("CaixaDeEntrada(")
