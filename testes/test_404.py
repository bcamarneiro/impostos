"""A página de 404 do site: o dist/404.html que o GitHub Pages serve nos endereços
que não existem. Tem de ser em português de Portugal, com um só h1 («Esta página
não existe») e um caminho de volta: uma ligação ao início (a base) e uma ao
simulador. Lê o dist construído (de fresco se faltar), como o test_navegacao.py."""
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
DIST = RAIZ / "site" / "dist"


class Ligacoes(HTMLParser):
    """Recolhe o lang do <html>, os h1 e os href das ligações."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.h1 = 0
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "html":
            self.lang = d.get("lang")
        elif tag == "h1":
            self.h1 += 1
        elif tag == "a" and d.get("href"):
            self.hrefs.append(d["href"])


@pytest.fixture(scope="module")
def pagina():
    if not (DIST / "404.html").is_file():
        proc = subprocess.run(
            ["npm", "run", "build"],
            cwd=RAIZ / "site",
            capture_output=True,
            text=True,
            timeout=280,
        )
        assert proc.returncode == 0, "npm run build saiu %d:\n%s" % (
            proc.returncode,
            proc.stderr[-2000:],
        )
    assert (DIST / "404.html").is_file(), "falta dist/404.html"
    parser = Ligacoes()
    parser.feed((DIST / "404.html").read_text(encoding="utf-8"))
    return parser


def test_404_existe_em_portugues(pagina):
    assert pagina.lang == "pt-PT"


def test_404_tem_um_so_h1(pagina):
    assert pagina.h1 == 1


def test_404_tem_caminho_de_volta_ao_inicio_e_ao_simulador(pagina):
    # base por omissão do site: a raiz
    assert "/" in pagina.hrefs, f"sem ligação ao início (/): {pagina.hrefs}"
    assert any(h.endswith("simulador/") for h in pagina.hrefs), (
        f"sem ligação ao simulador: {pagina.hrefs}"
    )
