# Warehouse Dispatch Automation

**Python · Selenium · SQLite · Web automation**

A demonstração reproduz um problema genérico de operações: consultar recebimentos, validar seu estado e executar o despacho de forma repetível. O ambiente web é local e utiliza exclusivamente exemplos fictícios.

## Funcionalidades

- Simulador de recebimentos com uma interface web e banco SQLite.
- Leitura de referências por CSV e deduplicação do lote.
- Automação Selenium com esperas explícitas e verificação do resultado.
- Tratamento de referências inexistentes, bloqueadas e já despachadas.
- Atualizações condicionais no banco para prevenir ações duplicadas.
- Relatório CSV com status, detalhe e duração de cada execução.

## Arquitetura

```mermaid
flowchart LR
    A[CSV fictício] --> B[Python: validação e orquestração]
    B --> C[Selenium]
    C --> D[Simulador web local]
    D --> E[(SQLite)]
    B --> F[Relatório CSV]
```

## Como executar

Requisitos: Python 3.10+, Google Chrome ou Chromium compatível e dependências abaixo. O Selenium Manager poderá obter o driver quando necessário.

```bash
python -m pip install -r requirements.txt
python dispatch_app.py
```

Abra `http://127.0.0.1:8765` para visualizar o ambiente. Em um segundo terminal, execute:

```bash
python automate.py --visible
```

O arquivo `examples/inbounds.csv` demonstra casos prontos, bloqueados, concluídos e inexistentes. O resultado é salvo em `runtime/report.csv`. Executar novamente preserva a idempotência: referências concluídas não são despachadas outra vez. Para reiniciar os exemplos, use um novo banco com `python dispatch_app.py --database runtime/demo2.db` (com o servidor anterior encerrado).

## Testes

```bash
python -m unittest discover -s tests -v
```

Os testes de banco, HTTP e validação de entradas usam apenas a biblioteca padrão. Para ativar o teste Selenium de ponta a ponta, defina `RUN_BROWSER_TESTS=1` no ambiente antes de executar a suite.

## Escopo e privacidade

Projeto demonstrativo independente, preparado para fins de portfólio e aprendizado. Não contém código corporativo, URLs de produção, credenciais, sistemas de clientes nem indicadores internos. Não representa um sistema comercial real. A automação está restrita ao simulador local.

**Autor do portfólio:** Diogo Ferreira Rezende. A versão demonstrativa foi elaborada com assistência de IA e deve ser revisada e compreendida como projeto de estudo.
