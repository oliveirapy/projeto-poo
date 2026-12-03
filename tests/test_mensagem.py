"""Testes de ``Mensagem`` e subclasses (parte do Lorenzo)."""

from datetime import datetime

import pytest

from src.dominio.mensagem import SMS, Canal, Comentario, Email, Mensagem
from src.dominio.serializavel import Serializavel
from src.excecoes import (
    ErroFiltro,
    ErroPersistencia,
    ErroSpamScan,
    ErroValidacao,
)


def _exemplos() -> list[Mensagem]:
    return [
        Email("promo@loja.com", "Ganhe um prêmio agora", "URGENTE!",
              ["oferta.pdf"]),
        SMS("BANCO-XYZ", "Seu cartão foi bloqueado", "+55 62 4004-0000"),
        Comentario("user123", "Siga meu perfil", "Instagram", "João"),
    ]


# --- validação / encapsulamento ---------------------------------------
@pytest.mark.parametrize("conteudo", ["", "   ", None, 42])
def test_conteudo_vazio_ou_invalido_lanca_erro_validacao(conteudo):
    with pytest.raises(ErroValidacao):
        Email("a@b.com", conteudo)
    with pytest.raises(ErroValidacao):
        SMS("BANCO", conteudo, "12345")
    with pytest.raises(ErroValidacao):
        Comentario("user", conteudo, "X")


@pytest.mark.parametrize("remetente", ["", "  ", None])
def test_remetente_invalido_lanca_erro_validacao(remetente):
    with pytest.raises(ErroValidacao):
        SMS(remetente, "oi", "12345")


def test_email_exige_endereco_com_arroba():
    with pytest.raises(ErroValidacao):
        Email("sem-arroba", "oi")


def test_sms_com_numero_invalido_lanca_erro_validacao():
    with pytest.raises(ErroValidacao):
        SMS("X", "oi", "abc")
    with pytest.raises(ErroValidacao):
        SMS("X", "oi", "12")


def test_setter_valida_e_id_e_somente_leitura():
    msg = SMS("BANCO", "oi", "12345")
    msg.conteudo = "  novo texto  "
    assert msg.conteudo == "novo texto"
    with pytest.raises(ErroValidacao):
        msg.conteudo = ""
    with pytest.raises(AttributeError):
        msg.id = 99


def test_mensagem_abstrata_nao_pode_ser_instanciada():
    with pytest.raises(TypeError):
        Mensagem("a", "b")
    assert issubclass(Mensagem, Serializavel)


def test_anexos_do_email_sao_imutaveis():
    email = Email("a@b.com", "oi", anexos=["a.pdf"])
    assert email.anexos == ("a.pdf",)
    with pytest.raises(ErroValidacao):
        Email("a@b.com", "oi", anexos=[""])


# --- polimorfismo -----------------------------------------------------
def test_polimorfismo_canal_e_texto_analisavel():
    email, sms, comentario = _exemplos()
    assert [m.canal() for m in (email, sms, comentario)] == [
        Canal.EMAIL, Canal.SMS, Canal.COMENTARIO]
    assert email.texto_analisavel() == "URGENTE!\nGanhe um prêmio agora"
    assert sms.texto_analisavel() == "Seu cartão foi bloqueado"
    assert comentario.texto_analisavel() == "Siga meu perfil"


def test_email_sem_assunto_usa_so_o_corpo():
    assert Email("a@b.com", "corpo").texto_analisavel() == "corpo"


def test_comentario_usa_remetente_como_autor_padrao():
    assert Comentario("user", "oi", "X").autor == "user"


# --- ids, métodos concretos e especiais -------------------------------
def test_ids_sao_unicos_e_crescentes():
    a, b = SMS("A", "oi", "12345"), SMS("B", "oi", "12345")
    assert b.id == a.id + 1
    assert Mensagem.total_criadas() >= b.id


def test_total_palavras():
    assert SMS("A", "uma duas  três", "12345").total_palavras() == 3


def test_str_repr_len():
    msg = SMS("BANCO", "Seu cartão foi bloqueado", "12345")
    assert len(msg) == len("Seu cartão foi bloqueado")
    assert "SMS" in str(msg) and "BANCO" in str(msg)
    assert "4 palavras" in str(msg)
    assert repr(msg).startswith("SMS(id=")


def test_str_trunca_conteudo_longo():
    msg = SMS("A", "x" * 100, "12345")
    assert str(msg).endswith("...")


def test_eq_e_hash():
    data = datetime(2026, 1, 1, 10, 0)
    a = SMS("A", "oi", "12345", recebida_em=data, id_mensagem=900)
    b = SMS("A", "oi", "12345", recebida_em=data, id_mensagem=900)
    c = SMS("A", "oi", "12345", recebida_em=data)
    assert a == b and hash(a) == hash(b)
    assert a != c
    assert a != "texto"


# --- serialização -----------------------------------------------------
@pytest.mark.parametrize("original", _exemplos())
def test_para_dict_de_dict_devolve_mensagem_igual(original):
    copia = Mensagem.reconstruir(original.para_dict())
    assert type(copia) is type(original)
    assert copia == original


def test_carregar_id_antigo_nao_gera_colisao_depois():
    Mensagem.reconstruir(SMS("A", "oi", "12345", id_mensagem=5000).para_dict())
    nova = SMS("B", "oi", "12345")
    assert nova.id > 5000


def test_de_dict_com_campo_ausente_lanca_erro_validacao():
    dados = SMS("A", "oi", "12345").para_dict()
    del dados["numero"]
    with pytest.raises(ErroValidacao):
        SMS.de_dict(dados)
    with pytest.raises(ErroValidacao):
        SMS.de_dict({"canal": "sms"})


def test_de_dict_com_data_invalida_preserva_causa():
    dados = SMS("A", "oi", "12345").para_dict()
    dados["recebida_em"] = "ontem"
    with pytest.raises(ErroValidacao) as info:
        SMS.de_dict(dados)
    assert isinstance(info.value.__cause__, ValueError)


def test_reconstruir_canal_desconhecido_ou_ausente():
    with pytest.raises(ErroValidacao):
        Mensagem.reconstruir({"canal": "fax"})
    with pytest.raises(ErroValidacao):
        Mensagem.reconstruir({})


# --- exceções ---------------------------------------------------------
@pytest.mark.parametrize(
    "erro", [ErroValidacao, ErroFiltro, ErroPersistencia])
def test_hierarquia_de_excecoes(erro):
    assert issubclass(erro, ErroSpamScan)
    assert issubclass(ErroSpamScan, Exception)
    with pytest.raises(ErroSpamScan):
        raise erro("falha")
