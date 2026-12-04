# SpamScan

Projeto de Programação Orientada a Objetos em Python para analisar mensagens de e-mail, SMS e comentários. Cada filtro procura um sinal de risco e atribui uma pontuação com uma justificativa. O analisador reúne as pontuações e produz um veredito: legítima, suspeita ou spam. O projeto também prevê análise de várias mensagens, estatísticas e persistência dos dados.

## Equipe e divisão de tarefas

| Integrante | Responsabilidade | Principais entregas |
|---|---|---|
| Natan Rodrigues Cotinguiba Araújo | Filtros e IA | `src/dominio/filtro.py`, `src/servicos/filtro_bayes.py`, `data/treino.csv` e testes dos filtros/IA |
| Gustavo Alves de Oliveira | Coordenação, análise e threads | `Pontuacao`, `Veredito`, `Classificacao`, `Analisador` e `Cronometro`; integração e coordenação |
| Lorenzo Castro Sales | Mensagens, exceções e UML | `src/excecoes.py`, `Serializavel`, `Mensagem` e subclasses, `CaixaDeEntrada` e diagramas UML |
| Miguel Cruzeiro Pinheiro | Persistência, estatísticas e interface | `RepositorioJSON`, `Estatisticas`, `RegistroDeAnalise`, `Menu`, `main.py`, exemplos e atualização deste README |

Todos os integrantes devem contribuir com código, commits e testes, e conseguir explicar a própria parte na arguição individual.

## Estado atual

O projeto tem um menu de terminal em `main.py` e uma interface web local em `web_app.py`. A interface web usa os mesmos filtros, analisador, estatísticas e persistência do programa.

## Requisitos

- Python 3.10 ou superior.
- Flask para iniciar a interface web local. Não são usados frameworks de Machine Learning.
- `pytest` é usado para executar os testes automatizados.

## Instalação e execução

É necessário ter Python 3.10 ou superior instalado. Abra o terminal na pasta do
projeto e instale as dependências listadas em `requirements.txt` (Flask para a
interface web e pytest para os testes). No Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Se o PowerShell bloquear a ativação do ambiente virtual, também é possível
instalar usando `py -m pip install -r requirements.txt` sem ativá-lo.

### Interface web local

Com o ambiente ativado, inicie o servidor:

```powershell
python web_app.py
```

Abra `http://127.0.0.1:5000` no navegador. A interface permite carregar as
mensagens de exemplo, analisar uma mensagem ou a caixa toda, consultar as
estatísticas e salvar a caixa e os resultados. O servidor fica disponível
enquanto o terminal estiver aberto; pressione `Ctrl+C` para encerrá-lo. Cada
computador que usar o sistema deve instalar as dependências e iniciar seu
próprio servidor local.

### Menu de terminal

Para usar o programa sem a interface web:

```powershell
python main.py
```

### Testes automatizados

Para executar a suíte de testes:

```powershell
python -m pytest tests/ -v
```

Os testes cobrem filtros, treinamento, persistência, exceções, concorrência e estatísticas.

## Exemplo previsto de uso

O menu final deverá permitir listar mensagens, analisar uma mensagem ou uma caixa inteira, consultar estatísticas, salvar dados e sair. Uma análise apresentará o resultado e os motivos, por exemplo:

```text
Classificação: SPAM
Pontuação total: 7.2
Motivos:
- Palavras-chave: termos encontrados: ganhe, prêmio
- Naive Bayes: probabilidade estimada de spam: 91%
```

O exemplo é ilustrativo; o menu ainda não foi integrado.

## Estrutura do repositório

```text
src/dominio/       entidades, filtros, pontuações e vereditos
src/servicos/      análise, Naive Bayes, estatísticas e registro
src/persistencia/  leitura e gravação de dados JSON
templates/         página HTML da interface web
static/            estilos da interface web
data/              treino do Naive Bayes e mensagens de exemplo
tests/             testes automatizados
main.py            menu de terminal
web_app.py         servidor web local
```

## Mapa dos conceitos da disciplina

| Conteúdo | Aplicação no projeto | Situação |
|---|---|---|
| Classes e objetos | `Filtro`, `FiltroPorPadrao`, filtros concretos e `FiltroNaiveBayes` | Pronto |
| Encapsulamento e `@property` | `_nome` e `_peso` em `Filtro`, acessados por propriedades | Implementado |
| Herança e `super()` | `Filtro → FiltroPorPadrao → FiltroPalavrasChave/FiltroLinksSuspeitos`; filtros diretos de `Filtro` | Implementado |
| Abstração | `Filtro` usa `ABC` e exige `calcular()` e `motivo()` abstratos | Implementado |
| Polimorfismo e sobrescrita | Cada filtro implementa seu próprio cálculo e motivo; `avaliar()` mantém o contrato comum | Implementado |
| Exceções próprias | `ErroSpamScan`, `ErroValidacao`, `ErroFiltro` e `ErroPersistencia` | Pendente de integração |
| Métodos especiais | `__str__`, `__repr__`, `__eq__`, `__lt__`, `__len__` | Pendente nas classes de domínio |
| Interface `Serializavel` | Mensagens, pontuações e vereditos | Pendente |
| Gerenciadores de contexto | `RegistroDeAnalise`, `Cronometro` e `with open(...)` na persistência | Pendente |
| Threads e sincronização | `Analisador.analisar_lote()` e `Lock` em estatísticas/registro | Pendente |
| Persistência | `RepositorioJSON` para mensagens e vereditos | Pendente |
| Testes | `tests/test_natan_filtros.py` e testes das demais áreas | 5 casos disponíveis; suíte completa da equipe em integração |
| Componente de IA | Naive Bayes multinomial com suavização de Laplace, treinado por `data/treino.csv` | Pronto; integração ao fluxo principal pendente |

O arquivo `data/treino.csv` contém 40 exemplos em português, com 20 exemplos de cada classe. Como o conjunto é pequeno e didático, o classificador é uma demonstração acadêmica e não deve ser tratado como um filtro antispam de produção.
