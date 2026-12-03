"""Testes de Estatisticas e RegistroDeAnalise no papel de observadores (padrão Observer)."""

from src.dominio.observador import Observador
from src.servicos.estatisticas import Estatisticas
from src.servicos.registro import RegistroDeAnalise
from tests.falsos import Canal, MensagemFalsa, veredito_legitimo, veredito_spam


def test_os_dois_observadores_recebem_o_mesmo_aviso_de_forma_polimorfica(tmp_path) -> None:
    """Simula o Analisador: percorre uma lista de Observador e chama atualizar()."""
    caminho = tmp_path / "analises.log"
    estatisticas = Estatisticas()

    with RegistroDeAnalise(caminho) as registro:
        observadores: list[Observador] = [estatisticas, registro]
        assert all(isinstance(o, Observador) for o in observadores)

        avisos = [
            (veredito_spam(), MensagemFalsa("m1", "a@b.com", Canal.EMAIL)),
            (veredito_legitimo(), MensagemFalsa("m2", "+55 62 9999-0000", Canal.SMS)),
        ]
        for veredito, mensagem in avisos:
            for observador in observadores:
                observador.atualizar(veredito, mensagem)

    assert estatisticas.total() == 2
    assert estatisticas.por_canal() == {"EMAIL": 1, "SMS": 1}
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    assert [linha.split(" | ")[2] for linha in linhas] == ["m1", "m2"]
