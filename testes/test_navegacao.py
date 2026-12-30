"""A navegação que o Base.astro põe em todas as páginas: logótipo ligado a /,
menu com as 8 entradas (aria-current na página certa, dobrado num <details> a
360 px), link «Saltar para o conteúdo» e rodapé. Lê o dist (construído de
fresco se faltar) — é o HTML que o visitante recebe. E o modo escuro: o
script do tema no <head> antes dos estilos (sem piscar), o botão no
cabeçalho, os tokens da noite e zero cores literais fora do Base.astro."""
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
DIST = RAIZ / "site" / "dist"

# As 8 entradas do menu, pela ordem do bilhete; «Impostos» é a âncora das
# fichas no início (o talão do index.astro leva id="fichas"). Base por
# omissão: hrefs sem prefixo — quando o site for servido de
# camarneiro.com/impostos (bilhete do 3d), estes hrefs passam a levar o
# prefixo e as asserções mudam com ele.
MENU = ["/#fichas", "/simulador/", "/soma/", "/escada/", "/despesa/", "/metodo/", "/quem-faz/", "/contribuir/"]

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
        # O nome acessível é o texto visível: sem aria-label, para o «clicar Os teus impostos» funcionar (WCAG 2.5.3)
        assert "aria-label" not in logo[0].attrs, (
            f"{onde}: o logótipo tem aria-label, e o nome tem de ser o texto visível"
        )
        nome = textinho(logo[0])
        assert "Os teus impostos" in nome, f"{onde}: o nome do logótipo é «{nome}»"


def test_menu_tem_as_oito_entradas(paginas):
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
    assert "max-width: 22.5rem" not in css, "a media de 22.5 rem tinha de sair (ERRO 2 da conferência 3)"
    assert ".cab-menu { margin-left: auto; }" in css, "falta o «Menu» à direita em todas as larguras"
    assert "min-width: 80rem" in css, "falta a extensão a 1280 px (80 rem)"
    assert ".cab-menu { margin-left: 0; }" in css, "falta o reset do menu a ≥80rem"
    # o reset tem de viver dentro de uma media de 80rem (REPARO 4 da
    # conferência das correcções 3): fora dela o margin-left: auto nunca
    # ganhava e o «Menu» ficava à direita também a ≥1280.
    corpos = corpos_das_medias(css, "(min-width: 80rem)")
    assert corpos, "falta o bloco @media (min-width: 80rem) no CSS da página"
    reset = ".cab-menu { margin-left: 0; }"
    assert css.count(reset) == 1, "o reset do menu aparece mais do que uma vez"
    assert "".join(corpos).count(reset) == 1, "o reset do menu está fora da media de 80rem"


def test_rodape(paginas):
    for onde, arvore in paginas.items():
        pes = por_tag(arvore, "footer")
        assert pes, f"{onde}: sem <footer>"
        texto = textinho(pes[0])
        assert "Os teus impostos" in texto, f"{onde}: o rodapé não mostra o NOME"
        hrefs = {a.attrs.get("href") for a in por_tag(pes[0], "a")}
        assert {"/metodo/", "/quem-faz/", "/privacidade/"} <= hrefs, f"{onde}: faltam links no rodapé"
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


# Os seis tokens que a noite redefine, nos dois caminhos (a escolha do
# visitante e a do sistema). O --marcador fica de fora: amarelo nos dois
# temas; o texto que pousa nele tem o token próprio, sempre escuro.
NOITE = ("--balcao", "--papel-branco", "--tinta", "--cinza", "--linha", "--caneta")


def bloco_do_seletor(css, seletor):
    """O corpo de uma regra «seletor { … }» (sem chaves dentro)."""
    achado = re.findall(re.escape(seletor) + r"\s*\{(.*?)\}", css, re.S)
    return achado[0] if achado else None


def corpos_das_medias(css, condicao):
    """Os corpos de todos os blocos @media (<condição>) { … }, chavras contadas."""
    corpos = []
    inicio = 0
    while True:
        i = css.find("@media", inicio)
        if i < 0:
            return corpos
        j = css.find("{", i)
        if j < 0 or condicao not in css[i:j]:
            inicio = i + len("@media")
            continue
        nivel, fim = 1, j + 1
        while nivel:
            if css[fim] == "{":
                nivel += 1
            elif css[fim] == "}":
                nivel -= 1
            fim += 1
        corpos.append(css[j + 1 : fim - 1])
        inicio = fim


def test_o_tema_tem_as_duas_vias_e_os_tokens_da_noite():
    css = (RAIZ / "site" / "src" / "layouts" / "Base.astro").read_text(encoding="utf-8")
    escolhido = bloco_do_seletor(css, ':root[data-tema="escuro"]')
    assert escolhido is not None, "falta o bloco :root[data-tema=\"escuro\"]"
    sistema = bloco_do_seletor(css, ':root:not([data-tema="claro"])')
    assert sistema is not None, "falta o bloco :root:not([data-tema=\"claro\"]) dentro da media query"
    assert "@media (prefers-color-scheme: dark)" in css, "falta a media query do sistema"
    for via in (escolhido, sistema):
        faltam = [token for token in NOITE if token not in via]
        assert not faltam, f"a via da noite não redefine: {faltam}"
        assert "color-scheme: dark" in via, "os controlos do formulário não acompanham a noite"
    # o marcador fica amarelo e o seu texto é sempre tinta escura: o token
    # define-se uma vez e a noite não o toca
    assert "--tinta-no-marcador" in css, "falta o --tinta-no-marcador"
    for via in (escolhido, sistema):
        assert "--tinta-no-marcador:" not in via, "a noite não pode clarear a tinta do marcador"
    assert "color-scheme: light dark" in css, "falta o color-scheme no :root"
    claro = bloco_do_seletor(css, ':root[data-tema="claro"]')
    assert claro is not None and "color-scheme: light" in claro, (
        "escolher claro num sistema escuro não devolve os controlos claros"
    )
    assert re.search(r"mark\s*\{[^}]*--tinta-no-marcador", css, re.S), (
        "o texto dos mark não usa o token do marcador"
    )


def test_o_script_do_tema_vem_antes_dos_estilos(paginas):
    """Sem piscar: o script lê o localStorage e põe data-tema no <html>
    antes do primeiro estilo chegar ao ecrã — em todas as páginas."""
    for caminho in sorted(DIST.rglob("*.html")):
        cabeca = caminho.read_text(encoding="utf-8").split("</head>")[0]
        pelo_titulo = cabeca.find("<title>")
        tema = re.search(r"<script[^>]*>(.*?)</script>", cabeca[pelo_titulo:], re.S)
        assert tema is not None, f"{caminho}: sem o script do tema no <head>"
        corpo = tema.group(1)
        assert "localStorage" in corpo, f"{caminho}: o script do tema não lê o localStorage"
        assert "data-tema" in corpo, f"{caminho}: o script do tema não põe data-tema no <html>"
        assert "tema-js" in corpo, f"{caminho}: o script não liga o botão (.tema-js)"
        primeiro_estilo = min(
            (pos for pos in (cabeca.find("<style"), cabeca.find('rel="stylesheet"')) if pos != -1),
            default=-1,
        )
        assert primeiro_estilo != -1, f"{caminho}: sem estilos no <head>"
        assert pelo_titulo < pelo_titulo + tema.start() < primeiro_estilo, (
            f"{caminho}: o script do tema não vem antes dos estilos"
        )


def test_o_cabecalho_tem_o_botao_de_tema(paginas):
    for onde, arvore in paginas.items():
        cabecalho = por_tag(arvore, "header")[0]
        botoes = [b for b in por_tag(cabecalho, "button") if "tema-botao" in (b.attrs.get("class") or "")]
        assert botoes, f"{onde}: o cabeçalho não tem o botão do tema"
        rotulo = botoes[0].attrs.get("aria-label") or ""
        assert "tema" in rotulo.lower(), f"{onde}: o botão do tema não diz o que faz"
    # sem JavaScript o botão esconde-se (o <html> só leva .tema-js quando
    # há scripts) e o site segue o sistema
    css = (RAIZ / "site" / "src" / "components" / "Cabecalho.astro").read_text(encoding="utf-8")
    assert ".tema-js .tema-botao" in css, "o botão devia só aparecer com JavaScript"
    bloco = bloco_do_seletor(css, ".tema-botao")
    assert bloco is not None and "display: none" in bloco, "o botão devia estar escondido por omissão"
    # e o alternar está no Base: guarda a escolha e põe data-tema no <html>
    base = (RAIZ / "site" / "src" / "layouts" / "Base.astro").read_text(encoding="utf-8")
    assert 'localStorage.setItem("tema"' in base, "a escolha não fica no localStorage"
    assert 'setAttribute("data-tema", seguinte)' in base, "o botão não põe data-tema no <html>"


def test_nenhuma_cor_literal_fora_do_base():
    """O grep do bilhete, em Python: nenhum .astro fora do Base.astro pode
    ter cor escrita à mão — tudo por tokens."""
    padrao = re.compile(r"#[0-9a-fA-F]{3,6}|rgba?\(")
    for ficheiro in sorted((RAIZ / "site" / "src").rglob("*.astro")):
        if ficheiro.name == "Base.astro":
            continue
        sobras = padrao.findall(ficheiro.read_text(encoding="utf-8"))
        assert not sobras, (
            f"{ficheiro.relative_to(RAIZ)}: cores literais fora dos tokens: {sobras}"
        )


# — SEO (bilhete t_87fc1709): cada página com a sua description, os títulos
# com o NOME, o favicon no head e, sem URL_SITE, o site privado.

def test_cada_pagina_tem_a_sua_description(paginas):
    vistas = {}
    for onde, arvore in paginas.items():
        metas = [m for m in por_tag(arvore, "meta") if m.attrs.get("name") == "description"]
        assert len(metas) == 1, f"{onde}: {len(metas)} meta description"
        conteudo = metas[0].attrs.get("content") or ""
        assert conteudo.strip(), f"{onde}: meta description vazia"
        assert conteudo not in vistas, (
            f"{onde}: description repetida, igual à de {vistas[conteudo]}"
        )
        vistas[conteudo] = onde


def test_o_titulo_leva_o_nome(paginas):
    for onde, arvore in paginas.items():
        titulos = por_tag(arvore, "title")
        assert len(titulos) == 1, f"{onde}: {len(titulos)} <title>"
        texto = textinho(titulos[0])
        if onde == "":
            # no início, só o NOME e a frase — sem «página · NOME»
            assert texto == "Os teus impostos — quanto pagas e para onde vai o dinheiro", (
                f"o título do início é {texto!r}"
            )
        else:
            assert texto.endswith(" · Os teus impostos"), f"{onde}: o título é {texto!r}"


def test_o_head_tem_o_favicon(paginas):
    for onde, arvore in paginas.items():
        icones = [l for l in por_tag(arvore, "link") if l.attrs.get("rel") == "icon"]
        assert len(icones) == 1, f"{onde}: {len(icones)} link rel=icon"
        assert icones[0].attrs.get("type") == "image/svg+xml", f"{onde}: o favicon não é SVG"
        assert icones[0].attrs.get("href", "").endswith("favicon.svg"), f"{onde}: favicon errado"
        tocaveis = [l for l in por_tag(arvore, "link") if l.attrs.get("rel") == "apple-touch-icon"]
        assert len(tocaveis) == 1, f"{onde}: {len(tocaveis)} apple-touch-icon"
    assert (DIST / "favicon.svg").is_file(), "o dist não tem o favicon.svg"
    assert (DIST / "apple-touch-icon.png").is_file(), "o dist não tem o apple-touch-icon.png"


def test_sem_url_site_o_site_fica_privado(paginas):
    fonte = (RAIZ / "site" / "src" / "nome.ts").read_text(encoding="utf-8")
    assert re.search(r'export const URL_SITE = import\.meta\.env\.URL_SITE \?\? ""', fonte), (
        "o URL_SITE devia ler-se de variável de ambiente (o 3d liga-o depois)"
    )
    robots = DIST / "robots.txt"
    assert robots.is_file(), "o dist não tem robots.txt"
    assert "Disallow: /" in robots.read_text(encoding="utf-8"), (
        "sem URL_SITE, o robots.txt devia proibir tudo"
    )
    assert not (DIST / "sitemap.xml").exists(), "sem URL_SITE não devia haver sitemap.xml"
    for caminho in sorted(DIST.rglob("*.html")):
        assert 'rel="canonical"' not in caminho.read_text(encoding="utf-8"), (
            f"{caminho}: canonical sem URL_SITE"
        )


# — SEO 2 (bilhete t_9e4d2201): a carta de partilha — os og:, o twitter:card
# e a og:image 1200×630 de cada página, gerada na build e presente no dist.

def _metas(arvore):
    """{property ou name: content} das <meta> da página."""
    return {
        m.attrs.get("property") or m.attrs.get("name"): m.attrs.get("content")
        for m in por_tag(arvore, "meta")
        if m.attrs.get("property") or m.attrs.get("name")
    }


def test_cada_pagina_tem_a_carta_de_partilha(paginas):
    imagens = {}
    for onde, arvore in paginas.items():
        metas = _metas(arvore)
        titulo = textinho(por_tag(arvore, "title")[0])
        assert metas.get("og:title") == titulo, f"{onde}: og:title ≠ <title>"
        assert metas.get("og:description") == metas.get("description"), (
            f"{onde}: og:description ≠ description"
        )
        assert metas.get("og:type") == "website", f"{onde}: og:type"
        assert metas.get("og:locale") == "pt_PT", f"{onde}: og:locale"
        assert metas.get("twitter:card") == "summary_large_image", f"{onde}: twitter:card"
        imagem = metas.get("og:image") or ""
        # sem URL_SITE: caminho relativo à raiz, sem domínio nenhum
        assert re.fullmatch(r"/imagens/og/[a-z0-9-]+\.png", imagem), (
            f"{onde}: og:image {imagem!r}"
        )
        assert "og:url" not in metas, f"{onde}: og:url sem URL_SITE"
        assert imagem not in imagens, f"{onde}: og:image igual à de {imagens[imagem]}"
        imagens[imagem] = onde


def test_a_og_image_existe_no_dist_e_tem_1200x630(paginas):
    for onde, arvore in paginas.items():
        imagem = _metas(arvore)["og:image"]
        ficheiro = DIST / imagem.lstrip("/")
        assert ficheiro.is_file(), f"{onde}: {imagem} não está no dist"
        cabeca = ficheiro.read_bytes()[:24]
        assert cabeca[:8] == b"\x89PNG\r\n\x1a\n", f"{imagem}: não é PNG"
        largura = int.from_bytes(cabeca[16:20], "big")
        altura = int.from_bytes(cabeca[20:24], "big")
        assert (largura, altura) == (1200, 630), f"{imagem}: {largura}×{altura}"
        assert (RAIZ / "site" / "public" / imagem.lstrip("/")).is_file(), (
            f"{imagem}: não está em site/public"
        )


def test_a_pagina_contribuir_existe_no_dist():
    assert (DIST / "contribuir" / "index.html").is_file(), "falta /contribuir/index.html"


def test_o_erro_da_ficha_aponta_para_a_ficha(paginas):
    """Cada ficha tem um único callout «Está errado?» (um mailto e um GitHub,
    data-evento="erro") a nomear a ficha, com o assunto «Erro: <imposto>»;
    na ficha do IRS, os erros por número do EscaloesIrs mantêm o data-numero."""
    for onde, arvore in paginas.items():
        if not onde.startswith("imposto/"):
            continue
        erros = [a for a in por_tag(arvore, "a") if a.attrs.get("data-evento") == "erro"]
        imposto = onde.split("/", 1)[1]
        mailtos = [a for a in erros if a.attrs.get("href", "").startswith("mailto:")]
        githubs = [a for a in erros if a.attrs.get("href", "").startswith("https://github.com/")]
        assert mailtos and githubs, f"{onde}: falta o mailto ou o GitHub do callout"
        for a in erros:
            href = a.attrs.get("href", "")
            assert a.attrs.get("data-imposto") == imposto, f"{onde}: data-imposto errado"
            if href.startswith("mailto:"):
                assert href.startswith("mailto:bruno@camarneiro.com?subject=Erro%3A%20"), f"{onde}: {href}"
            else:
                assert href.startswith(
                    "https://github.com/bcamarneiro/impostos/issues/new?template=erro.yml&title=Erro%3A%20"
                ), f"{onde}: {href}"
        sem_numero = [a for a in erros if not a.attrs.get("data-numero")]
        com_numero = [a for a in erros if a.attrs.get("data-numero")]
        for a in com_numero:
            assert a.attrs.get("data-numero"), f"{onde}: data-numero vazio"
        if imposto == "irs":
            assert len(sem_numero) == 2, (
                f"{onde}: esperados 2 links de erro sem data-numero, há {len(sem_numero)}"
            )
        else:
            assert len(erros) == 2, f"{onde}: esperados 2 links de erro, há {len(erros)}"
            assert not com_numero, f"{onde}: data-numero fora do IRS"
