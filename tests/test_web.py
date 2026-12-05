"""Testes da interface web (Flask test client): busca, canal, remoções e limiares."""

import re

import web_app  # cria o estado da aplicação; o log vai para data/analises.log


def _cliente():
    """Cliente novo, com caixa de exemplo recarregada e analisador restaurado."""
    web_app.app.config["TESTING"] = True
    cliente = web_app.app.test_client()
    cliente.post("/restaurar-filtros")
    cliente.post("/carregar-exemplos")
    return cliente


def _get(cliente, url: str = "/") -> str:
    resposta = cliente.get(url)
    assert resposta.status_code == 200
    return resposta.get_data(as_text=True)


def _post(cliente, url: str, **dados) -> str:
    """POST seguindo o redirect; devolve o HTML da página final (com as mensagens flash)."""
    resposta = cliente.post(url, data=dados, follow_redirects=True)
    assert resposta.status_code == 200
    return resposta.get_data(as_text=True)


def test_pagina_inicial_mostra_painel_do_analisador_e_busca() -> None:
    html = _get(_cliente())
    assert "Filtros e limiares" in html
    assert "Naive Bayes" in html and "Links suspeitos" in html
    assert 'name="q"' in html and 'name="canal"' in html
    assert re.search(r"\d+ palavras", html)  # total_palavras em cada mensagem


def test_busca_por_termo_e_filtro_por_canal() -> None:
    cliente = _cliente()
    html = _get(cliente, "/?q=pix")
    assert "1 de 31 mensagens" in html and "msg-007" in html and "msg-001" not in html
    html = _get(cliente, "/?canal=comentario")
    assert "8 de 31 mensagens" in html
    html = _get(cliente, "/?q=pix&canal=email")  # termo de SMS + canal e-mail = nada
    assert "Nenhuma mensagem encontrada" in html


def test_canal_invalido_nao_derruba_a_post() -> None:
    html = _get(_cliente(), "/?canal=fax")
    assert "Canal inválido" in html and "31 mensagens" in html


def test_remover_mensagem_e_id_inexistente() -> None:
    cliente = _cliente()
    html = _post(cliente, "/remover-mensagem/msg-001", x="1")
    assert "Mensagem msg-001 removida da caixa." in html and "30 mensagens" in html
    html = _post(cliente, "/remover-mensagem/nao-existe", x="1")
    assert "Não foi possível remover a mensagem" in html


def test_remover_filtro_e_restaurar() -> None:
    cliente = _cliente()
    html = _post(cliente, "/remover-filtro", nome="Links suspeitos")
    assert "removido do analisador" in html
    assert "peso 3" in html and "Remover filtro Links suspeitos" not in html
    html = _post(cliente, "/remover-filtro", nome="inexistente")
    assert "Não foi possível remover o filtro" in html
    html = _post(cliente, "/restaurar-filtros", x="1")
    assert "Remover filtro Links suspeitos" in html


def test_ajustar_limiares_valida_entrada() -> None:
    cliente = _cliente()
    html = _post(cliente, "/limiares", suspeita="3,5", spam="8")
    assert "Limiares atualizados: suspeita a partir de 3.5, spam a partir de 8." in html
    assert web_app.estado.analisador.limiar_suspeita == 3.5
    assert "números válidos" in _post(cliente, "/limiares", suspeita="abc", spam="8")
    assert "Limiares inválidos" in _post(cliente, "/limiares", suspeita="20", spam="10")
    assert web_app.estado.analisador.limiar_spam == 8.0  # nada mudou nos dois erros


def test_analisar_caixa_mostra_tempo_e_contagem_de_avaliacoes() -> None:
    cliente = _cliente()
    html = _post(cliente, "/analisar-todas", x="1")
    assert "31 mensagens analisadas em" in html and "ms." in html
    assert "155 avaliações de filtro realizadas" in html  # 31 mensagens x 5 filtros
