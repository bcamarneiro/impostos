"""A navegação que o Base.astro põe em todas as páginas: logótipo ligado a /,
menu com as 7 entradas (aria-current na página certa, dobrado num <details> a
360 px), link «Saltar para o conteúdo» e rodapé. Lê o dist (construído de
fresco se faltar) — é o HTML que o visitante recebe."""
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
DIST = RAIZ / "site" / "dist"

# As 7 entradas do menu, pela ordem do bilhete; «Impostos» é a âncora das
# fichas no início (o talão do index.astro leva id="fichas"). Base por
# omissão: hrefs sem prefixo — quando o site for servido de
# camarneiro.com/impostos (bilhete do 3d), estes hrefs passam a levar o
# prefixo e as asserções mudam com ele.
MENU = ["/#fichas", "/simulador/", "/soma/", "/escada/", "/despesa/", "/metodo/", "/quem-faz/"]

FICHEIROS_DA_NAVEGACAO = (
    "site/src/layouts/Base.astro",
    "site/src/components/Cabecalho.astro",
    "site/src/components/Rodape.astro",
)

VAZIOS = frozenset(
    "area base br col embed hr img input link meta source track wbr".split()
)


class No:
    def __init__(self, tag, attrs, pai=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.pai = pai
        self.filhos = []
        self.texto = ""


class Arvore(HTMLParser):
    """Uma árvore leve: chega para perguntar «quem lá está e dentro de quê»."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.raiz = No("[raiz]", {})
        self.actual = self.raiz

    def handle_starttag(self, tag, attrs):
        no = No(tag, attrs, self.actual)
        self.actual.filhos.append(no)
        if tag not in VAZIOS:
            self.actual = no

    def handle_startendtag(self, tag, attrs):
        self.actual.filhos.append(No(tag, attrs, self.actual))

    def handle_endtag(self, tag):
        no = self.actual
        while no is not self.raiz and no.tag != tag:
            no = no.pai
        if no is not self.raiz:
            self.actual = no.pai

    def handle_data(self, data):
        self.actual.texto += data


def encontra(no, predicado):
    """O nó e todos os descendentes que satisfazem o predicado, em pré-ordem."""
    if predicado(no):
        yield no
    for filho in no.filhos:
        yield from encontra(filho, predicado)


def por_tag(no, *tags):
    return list(encontra(no, lambda n: n.tag in tags))


def por_atributo(no, nome, valor):
    return list(encontra(no, lambda n: n.attrs.get(nome) == valor))


def textinho(no):
    """O texto do elemento, com o dos descendentes, branco achatado."""
    return " ".join(
        (no.texto + " " + " ".join(textinho(f) for f in no.filhos)).split()
    )


def dentro_de(no, tag):
    return any(ancestral.tag == tag for ancestral in ancestrais(no))


def ancestrais(no):
    while no.pai is not None:
        yield no.pai
        no = no.pai


def nav_do_menu(arvore):
    """O nav do menu: nas páginas que têm outro nav (o «a seguir» do início),
    é o que contém a entrada do simulador."""
    return next(
        (
            n
            for n in por_tag(arvore, "nav")
            if any(a.attrs.get("href") == "/simulador/" for a in por_tag(n, "a"))
        ),
        None,
    )


def dist_em_dia():
    if not (DIST / "index.html").is_file():
        return False
    fontes = [
        p.stat().st_mtime
        for pasta in ("site/src", "site/public")
        for p in (RAIZ / pasta).rglob("*")
        if p.is_file()
    ]
    return max(fontes, default=0.0) <= (DIST / "index.html").stat().st_mtime


@pytest.fixture(scope="module")
def paginas():
    """Todas as páginas do dist, arvoradas, pela pasta relativa («» é o início)."""
    if not dist_em_dia():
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
    arvores = {}
    for caminho in sorted(DIST.rglob("*.html")):
        arvore = Arvore()
        arvore.feed(caminho.read_text(encoding="utf-8"))
        relativo = str(caminho.parent.relative_to(DIST))
        arvores["" if relativo == "." else relativo] = arvore.raiz
    return arvores


def test_o_nome_vem_de_uma_constante_so():
    caminho = RAIZ / "site" / "src" / "nome.ts"
    assert caminho.is_file(), "falta o site/src/nome.ts"
    nomes = re.findall(r'export const NOME = "([^"]*)"', caminho.read_text(encoding="utf-8"))
    assert nomes == ["Os teus impostos"]
    # o nome não pode estar escrito à mão na navegação: vem só da constante
    for relativo in FICHEIROS_DA_NAVEGACAO:
        ficheiro = RAIZ / relativo
        if ficheiro.is_file():
            assert "Os teus impostos" not in ficheiro.read_text(encoding="utf-8"), (
                f"{relativo}: o NOME está escrito à mão"
            )


def test_logotipo_liga_ao_inicio(paginas):
    for onde, arvore in paginas.items():
        cabecalhos = por_tag(arvore, "header")
        assert cabecalhos, f"{onde}: sem <header>"
        logo = [a for a in por_tag(cabecalhos[0], "a") if a.attrs.get("href") == "/"]
        assert logo, f"{onde}: o cabeçalho não tem o a[href=\"/\"] do logótipo"
        assert "início" in (logo[0].attrs.get("aria-label") or "").lower(), (
            f"{onde}: o logótipo não tem aria-label Início"
        )


def test_menu_tem_as_sete_entradas(paginas):
    for onde, arvore in paginas.items():
        nav = nav_do_menu(arvore)
        assert nav is not None, f"{onde}: sem o nav do menu"
        hrefs = [a.attrs.get("href") for a in por_tag(nav, "a")]
        assert hrefs == MENU, f"{onde}: o menu tem {hrefs}"


def test_aria_current_na_pagina_certa(paginas):
    for onde, arvore in paginas.items():
        correntes = por_atributo(arvore, "aria-current", "page")
        assert len(correntes) == 1, f"{onde}: {len(correntes)} aria-current=page"
        assert dentro_de(correntes[0], "nav"), f"{onde}: o aria-current saiu do nav"
        if onde == "" or onde.startswith("imposto/"):
            esperado = MENU[0]  # o início e as fichas acendem a entrada «Impostos»
        else:
            esperado = f"/{onde}/"
        assert correntes[0].attrs.get("href") == esperado, (
            f"{onde}: aria-current em {correntes[0].attrs.get('href')}, era {esperado}"
        )


def test_salta_para_o_conteudo(paginas):
    for onde, arvore in paginas.items():
        corpo = por_tag(arvore, "body")[0]
        salta = next((f for f in corpo.filhos if f.tag == "a"), None)
        assert salta is not None, f"{onde}: o body não começa pelo link de saltar"
        assert salta.attrs.get("href") == "#conteudo"
        principal = por_tag(arvore, "main")
        assert principal and principal[0].attrs.get("id") == "conteudo", (
            f"{onde}: o main não tem id=conteudo"
        )


def test_menu_dobra_sem_javascript(paginas):
    arvore = paginas[""]  # o cabeçalho é o mesmo em todas; basta uma
    cabecalho = por_tag(arvore, "header")[0]
    dobras = por_tag(cabecalho, "details")
    assert dobras, "o cabeçalho não tem o <details> do menu"
    resumos = por_tag(dobras[0], "summary")
    assert resumos and textinho(resumos[0]) == "Menu"
    assert not por_tag(cabecalho, "script"), "o cabeçalho não precisa de JavaScript"


def test_menu_dobra_a_360_e_estende_a_1280(paginas):
    css = "\n".join(style.texto for style in por_tag(paginas[""], "style"))
    assert "max-width: 22.5rem" in css, "falta a dobra a 360 px (22,5 rem)"
    assert "min-width: 80rem" in css, "falta a extensão a 1280 px (80 rem)"


def test_rodape(paginas):
    for onde, arvore in paginas.items():
        pes = por_tag(arvore, "footer")
        assert pes, f"{onde}: sem <footer>"
        texto = textinho(pes[0])
        assert "Os teus impostos" in texto, f"{onde}: o rodapé não mostra o NOME"
        hrefs = {a.attrs.get("href") for a in por_tag(pes[0], "a")}
        assert {"/metodo/", "/quem-faz/"} <= hrefs, f"{onde}: faltam links no rodapé"
        assert "não sai" in texto, f"{onde}: falta a nota de privacidade no rodapé"


def test_sem_cores_literais_fora_dos_tokens():
    for relativo in FICHEIROS_DA_NAVEGACAO:
        ficheiro = RAIZ / relativo
        if not ficheiro.is_file():
            continue
        css = "\n".join(
            re.findall(
                r"<style[^>]*>(.*?)</style>",
                ficheiro.read_text(encoding="utf-8"),
                re.S,
            )
        )
        sem_tokens = re.sub(r"--[\w-]+\s*:[^;]*;", "", css)
        sobras = re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", sem_tokens)
        assert not sobras, f"{relativo}: cores literais fora dos tokens: {sobras}"
