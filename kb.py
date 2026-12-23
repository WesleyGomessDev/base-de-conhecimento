#!/usr/bin/env python3
"""
kb.py - atualizador da base de conhecimento.

Varre a pasta de PDFs e grava a lista de arquivos diretamente dentro do
index.html (no bloco <script id="kb-data">). Usa apenas a biblioteca padrao.

Uso:
    python kb.py sync                      # atualiza o index.html
    python kb.py mv "FL3400" "Linha/FL3400"  # move/renomeia e atualiza
    python kb.py check                     # confere se ha links quebrados

Opcoes (antes ou depois do comando):
    --index CAMINHO   index.html a atualizar (padrao: ao lado deste script)
    --root  PASTA     pasta onde estao os PDFs (padrao: pasta do index.html)
    --base  PREFIXO   prefixo dos links, ex.: file://///SERVIDOR/Docs/Base/
                      ou http://intranet/base/  (padrao: links relativos)
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

BLOCO = re.compile(
    r'(<script id="kb-data" type="application/json">)(.*?)(</script>)', re.S
)


# ---------- leitura e gravacao do index.html ----------

def ler_dados(index: Path) -> dict:
    if not index.exists():
        sys.exit(f"Nao encontrei {index}. Copie o index.html modelo para essa pasta.")
    m = BLOCO.search(index.read_text(encoding="utf-8"))
    if not m:
        sys.exit('O index.html nao tem o bloco <script id="kb-data" type="application/json">.')
    texto = m.group(2).strip()
    return json.loads(texto) if texto else {}


def gravar_dados(index: Path, dados: dict) -> None:
    html = index.read_text(encoding="utf-8")
    # "</" dentro do JSON fecharia a tag <script>; por isso e escapado.
    novo = json.dumps(dados, ensure_ascii=False, indent=1).replace("</", "<\\/")
    html = BLOCO.sub(lambda m: m.group(1) + "\n" + novo + "\n" + m.group(3), html, count=1)
    shutil.copyfile(index, index.with_suffix(".html.bak"))   # copia de seguranca
    tmp = index.with_suffix(".html.tmp")
    tmp.write_text(html, encoding="utf-8")
    os.replace(tmp, index)   # troca atomica: ninguem abre um arquivo pela metade


# ---------- varredura ----------

def sha256(arquivo: Path) -> str:
    h = hashlib.sha256()
    with arquivo.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def listar_pdfs(root: Path):
    for pasta, subpastas, arquivos in os.walk(root):
        # ignora pastas ocultas ou iniciadas por "_" (rascunhos, ferramentas...)
        subpastas[:] = sorted(d for d in subpastas if not d.startswith((".", "_")))
        for nome in sorted(arquivos):
            if nome.lower().endswith(".pdf") and not nome.startswith((".", "~$")):
                yield Path(pasta) / nome


def sincronizar(index: Path, root: Path, base_arg):
    antigos = ler_dados(index)
    itens_antigos = antigos.get("items", [])
    por_caminho = {i["path"]: i for i in itens_antigos}

    if base_arg is not None:
        base = base_arg
    elif "base" in antigos and root == index.parent:
        base = antigos["base"]
    else:
        rel = Path(os.path.relpath(root, index.parent)).as_posix()
        base = "" if rel == "." else rel + "/"
    if base and not base.endswith("/"):
        base += "/"

    encontrados = {p.relative_to(root).as_posix(): p for p in listar_pdfs(root)}

    # itens cujo caminho antigo sumiu: candidatos a "foi movido/renomeado"
    sumidos = {}
    for i in itens_antigos:
        if i["path"] not in encontrados:
            sumidos.setdefault(i["hash"], []).append(i)

    itens, rel = [], {"novos": [], "movidos": [], "substituidos": [], "removidos": []}
    for caminho, arquivo in encontrados.items():
        st = arquivo.stat()
        mtime = int(st.st_mtime)
        antigo = por_caminho.get(caminho)
        if antigo:                                   # mesmo caminho de antes
            ident = antigo["id"]
            if antigo["size"] == st.st_size and antigo["mtime"] == mtime:
                h = antigo["hash"]                   # nao mudou: nao relê o arquivo
            else:
                h = sha256(arquivo)
                if h != antigo["hash"]:
                    rel["substituidos"].append(caminho)
        else:                                        # caminho novo
            h = sha256(arquivo)
            if sumidos.get(h):                       # mesmo conteudo em outro lugar
                origem = sumidos[h].pop(0)
                ident = origem["id"]
                rel["movidos"].append(f'{origem["path"]}  ->  {caminho}')
            else:
                ident = uuid.uuid4().hex[:8]
                rel["novos"].append(caminho)
        itens.append({
            "id": ident,
            "path": caminho,
            "href": base + quote(caminho, safe="/"),
            "name": arquivo.stem,
            "size": st.st_size,
            "mtime": mtime,
            "hash": h,
        })

    rel["removidos"] = [i["path"] for lista in sumidos.values() for i in lista]
    itens.sort(key=lambda i: i["path"].lower())
    gravar_dados(index, {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "base": base,
        "items": itens,
    })
    return itens, rel


def imprimir_relatorio(itens, rel):
    for titulo in ("novos", "movidos", "substituidos", "removidos"):
        for linha in rel[titulo]:
            print(f"  [{titulo[:-1]}] {linha}")
    print(f"index.html atualizado: {len(itens)} PDF(s).")


# ---------- comandos ----------

def cmd_sync(a):
    imprimir_relatorio(*sincronizar(a.index, a.root, a.base))


def cmd_mv(a):
    origem, destino = a.root / a.origem, a.root / a.destino
    if not origem.exists():
        sys.exit(f"Nao existe: {origem}")
    if destino.exists():
        sys.exit(f"Ja existe: {destino}")
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(origem), str(destino))
    imprimir_relatorio(*sincronizar(a.index, a.root, a.base))


def cmd_check(a):
    itens = ler_dados(a.index).get("items", [])
    quebrados = [i["path"] for i in itens if not (a.root / i["path"]).is_file()]
    registrados = {i["path"] for i in itens}
    fora = [p.relative_to(a.root).as_posix() for p in listar_pdfs(a.root)
            if p.relative_to(a.root).as_posix() not in registrados]
    for c in quebrados:
        print(f"  [quebrado] {c}")
    for c in fora:
        print(f"  [nao registrado] {c}")
    if quebrados or fora:
        print('Ha diferencas. Rode "python kb.py sync".')
        sys.exit(1)
    print(f"Tudo certo: {len(itens)} link(s) conferido(s).")


def main():
    comum = argparse.ArgumentParser(add_help=False)
    comum.add_argument("--index", type=Path, default=argparse.SUPPRESS)
    comum.add_argument("--root", type=Path, default=argparse.SUPPRESS)
    comum.add_argument("--base", default=argparse.SUPPRESS)

    p = argparse.ArgumentParser(description="Atualizador da base de conhecimento", parents=[comum])
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sync", parents=[comum], help="varre os PDFs e atualiza o index.html").set_defaults(f=cmd_sync)
    m = sub.add_parser("mv", parents=[comum], help="move ou renomeia um PDF ou pasta e atualiza")
    m.add_argument("origem")
    m.add_argument("destino")
    m.set_defaults(f=cmd_mv)
    sub.add_parser("check", parents=[comum], help="confere links quebrados").set_defaults(f=cmd_check)

    a = p.parse_args()
    a.index = Path(getattr(a, "index", Path(__file__).resolve().parent / "index.html")).resolve()
    a.root = Path(getattr(a, "root", a.index.parent)).resolve()
    a.base = getattr(a, "base", None)
    a.f(a)


if __name__ == "__main__":
    main()
