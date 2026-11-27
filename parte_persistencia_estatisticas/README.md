# SpamScan

Projeto acadêmico de Programação Orientada a Objetos em Python (UFCAT, Bacharelado em Inteligência Artificial) para analisar mensagens de e-mail, SMS e comentários. Filtros pontuados e um classificador Naive Bayes indicam se uma mensagem parece legítima, suspeita ou spam, mostrando os motivos da análise.

## Equipe

- Natan Rodrigues Cotinguiba Araújo
- Gustavo Alves de Oliveira
- Lorenzo Castro Sales
- Miguel Cruzeiro Pinheiro

## Como executar

Requer Python 3.10 ou superior. O programa usa apenas a biblioteca padrão; o `pytest` é necessário somente para os testes.

```bash
pip install -r requirements.txt   # só para rodar os testes
python -m pytest tests/           # roda a suíte de testes
```

Os comandos devem ser executados na raiz do repositório. A interface de linha de comando (menu e `main.py`) será entregue em uma etapa posterior.

`data/mensagens_exemplo.json` traz 31 mensagens de e-mail, SMS e comentário, entre spam, legítimas e casos limítrofes. Quando o `RegistroDeAnalise` é usado, cada análise é gravada, uma linha por veredito, em `data/analises.log` (arquivo gerado, ignorado pelo Git).

## Estrutura

```text
src/excecoes.py    hierarquia de exceções do projeto
src/dominio/       mensagens, caixa de entrada, filtros, pontuações, vereditos e a interface Observador
src/servicos/      analisador, Naive Bayes, estatísticas, registro e cronômetro
src/persistencia/  persistência em JSON
data/              dados de treino e mensagens de exemplo
tests/             testes automatizados
```

## Como o sistema funciona

`Analisador` recebe uma mensagem, pede a cada `Filtro` uma `Pontuacao`, soma os pontos em um `Veredito` e classifica a mensagem pelos limiares. A cada veredito gerado, o `Analisador` avisa seus observadores (`Observador`): `Estatisticas` atualiza as contagens e `RegistroDeAnalise` grava a linha do log.

### Filtros e Naive Bayes

`Filtro.avaliar(mensagem)` é o método comum que chama `calcular()` e `motivo()` da classe concreta e monta uma `Pontuacao`. As regras são filtros explícitos escritos em Python. O Naive Bayes aprende frequências de palavras de `data/treino.csv` e estima a probabilidade de spam; não usa LLM nem serviço externo.

O classificador transforma a probabilidade em pontos considerando 50% como neutro: probabilidade de 50% gera zero pontos; 75% gera metade do peso; 100% gera o peso máximo. Essa escolha evita adicionar risco quando o modelo está indeciso.

### Persistência e estatísticas

- `RepositorioJSON` (`src/persistencia/repositorio.py`) salva e carrega a caixa de entrada e os vereditos. A gravação é atômica (arquivo temporário seguido de renomeação). Qualquer falha de leitura ou escrita (arquivo inexistente, sem permissão, JSON corrompido, mensagem inválida) vira `ErroPersistencia`, preservando a causa com `raise ... from`.
- `RegistroDeAnalise` (`src/servicos/registro.py`) é um gerenciador de contexto: abre o log em `__enter__` e sempre o fecha em `__exit__`, mesmo com erro dentro do `with`. A gravação usa `Lock`.
- `Estatisticas` (`src/servicos/estatisticas.py`) acumula total, percentual de spam, contagem por canal e por classificação, média de pontuação e filtros mais acionados. Todas as alterações passam por um `Lock`, pois `analisar_lote` notifica de várias threads.
### Formato dos dados de exemplo

`data/mensagens_exemplo.json` guarda `{"versao": 1, "mensagens": [...]}`. O campo `canal` (`email`, `sms` ou `comentario`) define a subclasse de `Mensagem` reconstruída ao carregar; os demais campos são `id`, `remetente`, `conteudo`, `recebida_em` e, conforme o canal, `assunto` e `anexos` (e-mail), `numero` (SMS), `plataforma` e `autor` (comentário).

## Mapa dos conteúdos da disciplina

| Conteúdo | Onde aparece |
|---|---|
| Herança, `super()`, polimorfismo | `Mensagem` e subclasses; `Filtro` → `FiltroPorPadrao` → filtros |
| Classe abstrata e interface | `Mensagem`, `Filtro`, `Serializavel`, `Observador` |
| Padrões de projeto | Strategy (`Analisador` e `Filtro`); Observer (`Analisador`, `Observador`, `Estatisticas`, `RegistroDeAnalise`) |
| Exceções (`else`, `finally`, `raise ... from`) | `src/excecoes.py`, `RepositorioJSON`, `Filtro.avaliar` |
| `with` e `__enter__`/`__exit__` | `RegistroDeAnalise`, `Cronometro`, `with open(...)` no repositório |
| Threads e sincronização | `Analisador.analisar_lote`; `Lock` em `Estatisticas` e `RegistroDeAnalise` |
| Persistência JSON/CSV | `RepositorioJSON`, `data/treino.csv` |
| IA simples | filtros por regra e `FiltroNaiveBayes` |
| Testes | `tests/` |

## Testes

Os testes cobrem, entre outros pontos: salvar e recarregar a caixa; erros de arquivo inexistente e JSON inválido; gravação que falha sem corromper o arquivo anterior; `Estatisticas.registrar` chamada de várias threads sem perder contagens (teste de concorrência determinístico); e fechamento do log mesmo com exceção dentro do `with`.

## Uso de ferramentas de IA

O uso de assistentes de IA generativa na elaboração do código deve ser declarado no relatório final (para quê e em quais partes), conforme a especificação do trabalho.
