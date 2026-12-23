# Base de conhecimento

Coloque esta pasta inteira na pasta compartilhada. Os PDFs ficam em subpastas
ao lado do `index.html`.

    Base de conhecimento/
    ├── index.html      <- o que as pessoas abrem
    ├── kb.py           <- atualizador (só quem mantém a base usa)
    ├── FL3400/
    │   └── arquivo.pdf
    └── FL3500/
        └── arquivo.pdf

## Uso (Python 3.8+, sem instalar nada)

    python kb.py sync      # depois de adicionar, trocar, renomear ou mover PDFs/pastas
    python kb.py mv "FL3400" "Linha 3000/FL3400"   # mover/renomear e atualizar de uma vez
    python kb.py check     # confere links quebrados (sai com código 1 se houver)

Opções: `--root PASTA` (PDFs em outro lugar), `--index ARQUIVO`,
`--base PREFIXO` (links absolutos, ex.: `file://///SERVIDOR/Docs/Base/`
ou `http://intranet/base/`).

Pastas iniciadas por `_` ou `.` são ignoradas. Um `index.html.bak` é gravado
a cada atualização.

## Teste rápido

1. `python kb.py sync` e abra o `index.html`: aparecem FL3400 e FL3500.
2. Renomeie a pasta `FL3500` no Explorer, rode `python kb.py check` (acusa o
   link quebrado) e depois `python kb.py sync` (mostra `[movido]`).
3. Recarregue a página e abra o PDF pelo novo caminho.

Para servir pela rede em vez de abrir o arquivo direto:
`python -m http.server 8000` nesta pasta e acesse `http://NOME-DO-PC:8000/`.
