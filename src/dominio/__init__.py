"""Camada de domínio do SpamScan: mensagens, filtros, pontuação e veredito."""
from src.dominio.caixa import CaixaDeEntrada
from src.dominio.filtro import (
    Filtro,
    FiltroExcessoMaiusculas,
    FiltroLinksSuspeitos,
    FiltroPalavrasChave,
    FiltroPorPadrao,
    FiltroRemetenteBloqueado,
)
from src.dominio.mensagem import SMS, Canal, Comentario, Email, Mensagem
from src.dominio.observador import Observador
from src.dominio.pontuacao import Pontuacao
from src.dominio.serializavel import Serializavel
from src.dominio.veredito import Classificacao, Veredito

__all__ = [
    "CaixaDeEntrada", "Canal", "Classificacao", "Comentario", "Email", "Filtro",
    "FiltroExcessoMaiusculas", "FiltroLinksSuspeitos", "FiltroPalavrasChave",
    "FiltroPorPadrao", "FiltroRemetenteBloqueado", "Mensagem", "Observador",
    "Pontuacao", "SMS", "Serializavel", "Veredito",
]
