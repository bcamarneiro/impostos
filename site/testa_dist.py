"""Confere as regras do site construído. Só usa a biblioteca padrão."""
import json
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

SITE = Path(__file__).resolve().parent
DIST = Path(sys.argv[1]) if len(sys.argv) > 1 else SITE / "dist"
IMPOSTOS = SITE.parent / "conteudo" / "impostos"
ESCADA = SITE.parent / "conteudo" / "escada.json"
DESPESA = SITE.parent / "conteudo" / "despesa.json"
SOMA = SITE.parent / "conteudo" / "soma.json"
# As fontes que a /simulador lê (src/pages/simulador.astro).
SIMULADOR = [
    "sim-rendimento-quintil", "sim-despesa-ine", "sim-iva-categorias",
    "sim-referencias", "sim-combustiveis-preco", "sim-irs-2026",
]
POSTHOG = {"eu.i.posthog.com", "eu-assets.i.posthog.com"}
# O repositório público: o «Corrigir erro» e os formulários de issue. É só
# um link (a), nunca carrega nada da página; outro caminho do GitHub reprova.
REPO = "https://github.com/bcamarneiro/impostos"
PARLAMENTO = "https://debaixodolho.pt/temas/impostos"
AUTOR = "https://camarneiro.com"

# Etiquetas que partem o texto em linha: o que fica de um lado e do
# outro não conta na mesma posição de quebra.
BLOCOS = frozenset("""
    address article aside blockquote br caption dd div dl dt fieldset
    figcaption figure footer form h1 h2 h3 h4 h5 h6 header hr li main nav
    ol p pre section table tbody td tfoot th thead tr ul
""".split())


class Pagina(HTMLParser):
    """Texto visível e referências de uma página HTML."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.texto = []
        self.referencias = []
        self.escondido = 0
        self.valores = []
        self.em_valor = 0
        self.em_citacao = 0
        self.ligados = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.escondido += 1
        if tag == "blockquote":
            self.em_citacao += 1
        if tag in BLOCOS:
            self.ligados.append("\u0000")
        if tag == "p" and "valor" in (dict(attrs).get("class") or "").split():
            self.em_valor += 1
            self.valores.append([])
        for nome, valor in attrs:
            if nome in ("href", "src") and valor:
                self.referencias.append((tag, nome, valor))

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.escondido:
            self.escondido -= 1
        if tag == "blockquote" and self.em_citacao:
            self.em_citacao -= 1
        if tag in BLOCOS:
            self.ligados.append("\u0000")
        if tag == "p" and self.em_valor:
            self.em_valor -= 1

    def handle_data(self, data):
        if not self.escondido:
            self.texto.append(data)
            if self.em_valor:
                self.valores[-1].append(data)
            if not self.em_citacao:
                self.ligados.append(data)


def analisa(caminho):
    pagina = Pagina()
    pagina.feed(caminho.read_text(encoding="utf-8"))
    pagina.close()
    return pagina


def formas_do_valor(valor):
    """Aceita o número em JSON e a pontuação portuguesa equivalente."""
    bruto = str(valor)
    formas = {bruto}
    if isinstance(valor, float):
        formas.add(bruto.replace(".", ","))
    if isinstance(valor, int) and not isinstance(valor, bool):
        formas.add(f"{valor:,}".replace(",", " "))
        formas.add(f"{valor:,}".replace(",", "."))
    _, norma = formas_do_valor_norma(valor)
    if norma is not None:
        formas.add(norma)
    return formas


def formas_do_valor_norma(valor):
    """(hoje, norma) do número: o que o mostraValor deita na página hoje
    (decimais brutos com vírgula, sem milhar nem completar) e o que a
    norma portuguesa exige (milhar com espaço, casas do JSON com o
    mínimo de duas)."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return str(valor), None
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)  # o JSON.parse do browser lê 310.0 como 310
    if isinstance(valor, int):
        hoje = f"{valor:,}".replace(",", " ")
        return hoje, hoje
    hoje = str(valor).replace(".", ",")
    parte, decimais = str(valor).split(".")
    parte = f"{int(parte):,}".replace(",", " ")
    return hoje, f"{parte},{decimais.ljust(2, '0')}"


def dominio(referencia):
    """Devolve o domínio de uma referência absoluta, ou None."""
    try:
        return urlsplit(referencia).hostname
    except ValueError:
        return None


def data_do_numero(numero):
    """«desde X» ou «consultado a X», como as páginas escrevem a data."""
    if numero.get("desde"):
        return f"desde {numero['desde']}"
    if numero.get("consultado"):
        return f"consultado a {numero['consultado']}"
    return None


def para_comparar(texto):
    """O texto do dist pronto a comparar: o NBSP vira espaço, para as
    comparações não dependerem de o valor estar ligado (hoje é no-op:
    o dist ainda não tem NBSP)."""
    return texto.replace("\u00a0", " ")


def main():
    fichas = [
        json.loads(caminho.read_text(encoding="utf-8"))
        for caminho in sorted(IMPOSTOS.glob("*.json"))
    ]
    escada = json.loads(ESCADA.read_text(encoding="utf-8"))
    degraus = [degrau for caso in escada["casos"] for degrau in caso["degraus"]]
    despesa = json.loads(DESPESA.read_text(encoding="utf-8"))
    soma = json.loads(SOMA.read_text(encoding="utf-8"))

    # 1. Todas as fichas têm uma página estática, e a escada, a despesa,
    # a soma, o método e o quem-faz também.
    falta = [ficha["id"] for ficha in fichas
             if not (DIST / "imposto" / ficha["id"] / "index.html").is_file()]
    if falta:
        print(f"Faltam {len(falta)} páginas de ficha:")
        print("\n".join(f"- dist/imposto/{ident}/index.html" for ident in falta))
        return 1
    if not (DIST / "escada" / "index.html").is_file():
        print("Falta a página /escada")
        return 1
    if not (DIST / "despesa" / "index.html").is_file():
        print("Falta a página /despesa")
        return 1
    if not (DIST / "soma" / "index.html").is_file():
        print("Falta a página /soma")
        return 1
    if not (DIST / "metodo" / "index.html").is_file():
        print("Falta a página /metodo")
        return 1
    if not (DIST / "quem-faz" / "index.html").is_file():
        print("Falta a página /quem-faz")
        return 1
    if not (DIST / "privacidade" / "index.html").is_file():
        print("Falta a página /privacidade")
        return 1

    # 2. Cada página mostra os números e liga às respectivas fontes.
    #    E cada valor mostra-se no formato da norma (não no de hoje).
    problemas = []
    fora_da_norma = []
    paginas = {}
    alvos = [
        (DIST / "imposto" / ficha["id"] / "index.html", "numeros", ficha["numeros"])
        for ficha in fichas
    ]
    alvos.append((DIST / "escada" / "index.html", "escada", escada["numeros"] + degraus))
    alvos.append((DIST / "despesa" / "index.html", "despesa", despesa["numeros"]))
    alvos.append((DIST / "soma" / "index.html", "soma", soma["numeros"]))
    for caminho, onde, numeros in alvos:
        pagina = analisa(caminho)
        paginas[caminho] = pagina
        texto = para_comparar(" ".join(" ".join(pagina.texto).split()))
        valores = [para_comparar(" ".join(" ".join(v).split())) for v in pagina.valores]
        hrefs = {valor for _, nome, valor in pagina.referencias if nome == "href"}
        for numero in numeros:
            if not any(forma in texto for forma in formas_do_valor(numero["valor"])):
                problemas.append(
                    f"{caminho}: {onde}[{numero['id']}].valor: "
                    f"não aparece {numero['valor']}"
                )
            url = numero.get("url")
            if url and url not in hrefs:
                problemas.append(
                    f"{caminho}: {onde}[{numero['id']}].url: "
                    f"falta href {url}"
                )
            hoje, norma = formas_do_valor_norma(numero["valor"])
            if norma is None or norma == hoje:
                continue
            unidade = numero.get("unidade")
            exigida = f"{norma} {unidade}" if unidade else norma
            # A forma de hoje é o que o mostraValor deita nos <p class=valor>;
            # nas citações e nas contas o texto fica como a fonte o escreveu.
            if unidade and any(f"{hoje} {unidade}" in v for v in valores):
                fora_da_norma.append(
                    f"{caminho}: {onde}[{numero['id']}].valor: "
                    f"mostra «{hoje} {unidade}», devia mostrar «{exigida}»"
                )
            elif exigida not in texto:
                fora_da_norma.append(
                    f"{caminho}: {onde}[{numero['id']}].valor: "
                    f"falta «{exigida}»"
                )
    if problemas:
        print("\n".join(problemas))
        return 1
    if fora_da_norma:
        print(f"Faltam {len(fora_da_norma)} números no formato da norma:")
        print("\n".join(fora_da_norma))
        return 1

    # 2b. Cada número oficial com citação mostra-a na página — a promessa
    # do metodo e do quem-faz («ao lado do número está a frase exacta»).
    salarios_dos_casos = [
        next(numero for numero in escada["numeros"]
             if numero["id"] == caso["salario"])
        for caso in escada["casos"]
    ]
    problemas = []
    dia = json.loads((SITE.parent / "conteudo" / "dia.json").read_text(encoding="utf-8"))
    exemplos_do_dia = []
    for momento in dia["momentos"]:
        exemplo = momento.get("exemplo")
        if not exemplo:
            continue
        ficha_do_dia = next(f for f in fichas if f["id"] == exemplo["ficha"])
        exemplos_do_dia.append(
            next(n for n in ficha_do_dia["numeros"] if n["id"] == exemplo["numero"])
        )
    alvos_2b = [
        (DIST / "escada" / "index.html", "escada",
         escada["numeros"] + salarios_dos_casos),
        (DIST / "despesa" / "index.html", "despesa", despesa["numeros"]),
        (DIST / "index.html", "inicio", exemplos_do_dia),
    ] + [
        (DIST / "imposto" / ficha["id"] / "index.html", ficha["id"], ficha["numeros"])
        for ficha in fichas
    ]
    for caminho, onde, numeros in alvos_2b:
        pagina = paginas.get(caminho) or analisa(caminho)
        paginas[caminho] = pagina
        texto = para_comparar(" ".join(" ".join(pagina.texto).split()))
        for numero in numeros:
            citacoes = numero.get("citacao")
            if isinstance(citacoes, str):
                citacoes = [citacoes]
            for citacao in citacoes or []:
                if " ".join(citacao.split()) not in texto:
                    problemas.append(
                        f"{caminho}: {onde}[{numero['id']}].citacao: "
                        f"não aparece «{citacao[:50]}…»"
                    )
    if problemas:
        print(f"Faltam {len(problemas)} citações:")
        print("\n".join(problemas))
        return 1

    # 2c. Cada número calculado mostra a conta e, no mesmo item da lista,
    # liga às parcelas com a data à vista — a promessa do metodo
    # («a multiplicação da taxa pelo fator») e o pedido do dono.
    problemas = []
    for ficha in fichas:
        caminho = DIST / "imposto" / ficha["id"] / "index.html"
        pagina = paginas.get(caminho) or analisa(caminho)
        texto = para_comparar(" ".join(" ".join(pagina.texto).split()))
        html = para_comparar(caminho.read_text(encoding="utf-8"))
        por_id = {numero["id"]: numero for numero in ficha["numeros"]}
        for numero in ficha["numeros"]:
            if numero.get("tipo") != "calculado":
                continue
            conta = numero.get("conta")
            if conta and " ".join(conta.split()) not in texto:
                problemas.append(
                    f"{caminho}: numeros[{numero['id']}].conta: não aparece"
                )
                continue
            parcelas = numero.get("parcelas") or []
            if not parcelas or not conta:
                continue
            item = next(
                (s.split("</li>")[0] for s in html.split("<li") if conta in s),
                None,
            )
            if item is None:
                problemas.append(
                    f"{caminho}: calculado[{numero['id']}]: sem item com a conta"
                )
                continue
            for pid in parcelas:
                parcela = por_id.get(pid)
                if parcela is None:
                    problemas.append(
                        f"{caminho}: calculado[{numero['id']}]: "
                        f"parcela {pid} não existe"
                    )
                    continue
                if parcela.get("url") and f'href="{parcela["url"]}"' not in item:
                    problemas.append(
                        f"{caminho}: calculado[{numero['id']}]: "
                        f"sem ligação à parcela {pid}"
                    )
                data = data_do_numero(parcela)
                if data and data not in item:
                    problemas.append(
                        f"{caminho}: calculado[{numero['id']}]: "
                        f"sem a data da parcela {pid}"
                    )
    if problemas:
        print(f"Faltam {len(problemas)} rastreios de calculados:")
        print("\n".join(problemas))
        return 1

    # 2d. Nas fichas, o conteúdo que a página deita fora: o apoio, os
    # exemplos dos números e os momentos do dia — a conferência final
    # mostra que nem os 87 €/111 € da consignação do ISP nem os descontos
    # afixados nos postos tinham fonte em página nenhuma.
    problemas = []
    faltam_apoio = faltam_exemplo = faltam_momento = 0
    for ficha in fichas:
        caminho = DIST / "imposto" / ficha["id"] / "index.html"
        pagina = paginas.get(caminho) or analisa(caminho)
        paginas[caminho] = pagina
        texto = para_comparar(" ".join(" ".join(pagina.texto).split()))
        hrefs = {valor for _, nome, valor in pagina.referencias if nome == "href"}
        for i, entrada in enumerate(ficha.get("apoio") or []):
            faltas = []
            sobre = " ".join(str(entrada.get("sobre", "")).split())
            if sobre and sobre not in texto:
                faltas.append(f"não aparece «{sobre[:50]}…»")
            citacoes = entrada.get("citacao")
            if isinstance(citacoes, str):
                citacoes = [citacoes]
            for citacao in citacoes or []:
                if " ".join(citacao.split()) not in texto:
                    faltas.append(f"não aparece a citação «{citacao[:50]}…»")
            url = entrada.get("url")
            if url and url not in hrefs:
                faltas.append(f"falta href {url}")
            if faltas:
                faltam_apoio += 1
                problemas.append(
                    f"{caminho}: apoio[{i}]: {', '.join(faltas)}"
                )
        for numero in ficha["numeros"]:
            exemplo = numero.get("exemplo") or {}
            frase = " ".join(str(exemplo.get("texto", "")).split())
            faltas = []
            if frase and frase not in texto:
                faltas.append(f"não aparece «{frase[:50]}…»")
            url = exemplo.get("url")
            if url and url not in hrefs:
                faltas.append(f"falta href {url}")
            if faltas:
                faltam_exemplo += 1
                problemas.append(
                    f"{caminho}: numeros[{numero['id']}].exemplo: {', '.join(faltas)}"
                )
        for id_momento in ficha.get("momentos") or []:
            if f"/#{id_momento}" not in hrefs:
                faltam_momento += 1
                problemas.append(
                    f"{caminho}: momentos: falta href /#{id_momento}"
                )
    if problemas:
        print(
            f"Faltam {faltam_apoio} apoios, {faltam_exemplo} exemplos, "
            f"{faltam_momento} momentos nas fichas:"
        )
        print("\n".join(problemas))
        return 1

    # 2e. Os valores ficam ligados: nas posições em que o valor pode
    #     partir-se entre linhas — o milhar e antes do € ou do % — o
    #     espaço tem de ser o não quebrável (NBSP). As citações ficam
    #     de fora: o texto é o literal da fonte («por 1000 litros»).
    problemas = []
    ligado = re.compile(r"\d[ \t\n\r\f\v]+(?=\d{3}(?!\d)|[€%])")
    for caminho in sorted(DIST.rglob("*.html")):
        pagina = paginas.get(caminho) or analisa(caminho)
        paginas[caminho] = pagina
        for bocado in "".join(pagina.ligados).split("\u0000"):
            for encontro in ligado.finditer(bocado):
                inicio = encontro.start()
                depois = bocado[encontro.end()]
                nome = f"antes do {depois}" if depois in "€%" else "milhar"
                janela = " ".join(bocado[max(0, inicio - 8): inicio + 16].split())
                problemas.append(
                    f"{caminho}: {nome} em «{janela}»: "
                    f"espaço quebrável, devia ser NBSP"
                )
    if problemas:
        print(f"Faltam {len(problemas)} valores ligados:")
        print("\n".join(problemas))
        return 1

    # 3. Fora as fontes exigidas acima, só o PostHog pode ser externo.
    fontes = {
        numero["url"]
        for ficha in fichas
        for numero in ficha["numeros"]
        if numero.get("url")
    }
    fontes |= {
        ficha["destino"]["url"]
        for ficha in fichas
        if ficha.get("destino", {}).get("url")
    }
    fontes |= {
        numero["url"]
        for numero in escada["numeros"] + degraus
        if numero.get("url")
    }
    fontes |= {
        numero["url"]
        for numero in despesa["numeros"]
        if numero.get("url")
    }
    fontes |= {
        entrada["url"]
        for entrada in despesa["apoio"]
        if entrada.get("url")
    }
    fontes |= {
        entrada["url"]
        for ficha in fichas
        for entrada in ficha.get("apoio") or []
        if entrada.get("url")
    }
    fontes |= {
        numero["exemplo"]["url"]
        for ficha in fichas
        for numero in ficha["numeros"]
        if numero.get("exemplo", {}).get("url")
    }
    for nome in SIMULADOR:
        simulador = json.loads(
            (SITE.parent / "conteudo" / "fontes" / f"{nome}.json").read_text(encoding="utf-8")
        )
        fontes |= {n["url"] for n in simulador["numeros"] if n.get("url")}
        fontes |= {e["url"] for e in simulador.get("apoio") or [] if e.get("url")}
    problemas = []
    dominios = set()
    for caminho in sorted(DIST.rglob("*.html")):
        pagina = paginas.get(caminho) or analisa(caminho)
        for tag, atributo, referencia in pagina.referencias:
            host = dominio(referencia)
            if not host:
                continue
            dominios.add(host)
            # As fontes oficiais são ligações, e o Portal Mais Transparência
            # (a fonte da despesa) também se aceita por domínio.
            permitido = (
                host in POSTHOG
                or (tag == "a" and referencia in fontes)
                or host == "transparencia.gov.pt"
                or (tag == "a" and referencia in (PARLAMENTO, AUTOR))
                or (tag == "a" and (referencia == REPO or referencia.startswith(REPO + "/")
                                    or referencia.startswith(REPO + "?")))
            )
            if not permitido:
                problemas.append(
                    f"{caminho}: {atributo} externo não permitido: {referencia}"
                )
    if problemas:
        print("\n".join(problemas))
        return 1

    # 3b. Cada página tem a sua versão em Markdown (markdown.mjs), com o
    # <link> a apontar para ela e os mesmos números, fontes e citações.
    problemas = []
    for caminho in sorted(DIST.rglob("index.html")):
        md = caminho.with_name("index.html.md")
        if not md.is_file():
            problemas.append(f"falta {md}")
            continue
        curto = DIST / "index.md" if caminho.parent == DIST else caminho.parent.with_suffix(".md")
        if not curto.is_file() or curto.read_bytes() != md.read_bytes():
            problemas.append(f"{curto}: falta, ou difere de {md}")
        texto = para_comparar(md.read_text(encoding="utf-8"))
        rota = f"/{caminho.relative_to(DIST).as_posix()}.md"
        if not re.search(
            r'<link rel="alternate" type="text/markdown" href="[^"]*' + re.escape(rota) + '"',
            caminho.read_text(encoding="utf-8"),
        ):
            problemas.append(f"{caminho}: sem <link> para {rota}")
        if not texto.lstrip().startswith(("# ", "[", "Página: ")) or "\n# " not in f"\n{texto}":
            problemas.append(f"{md}: sem título")
        # No simulador as contas são do script: a zero, não podem passar ao texto.
        if caminho.parent.name == "simulador" and re.search(r"(?<![\d,])0(,00)? €", texto):
            problemas.append(f"{md}: tem resultados a zero")
    # As marcas do Markdown (escapes, «> », recuos) não contam na comparação.
    def corrido(texto):
        return " ".join(re.sub(r"\\(?=[\\*_`\[\]<])|^[ ]*> ?", "", texto, flags=re.M).split())
    for caminho, onde, numeros in alvos + alvos_2b:
        md = caminho.with_name("index.html.md")
        if not md.is_file():
            continue
        bruto = para_comparar(md.read_text(encoding="utf-8"))
        texto = corrido(bruto)
        for numero in numeros:
            citacoes = numero.get("citacao") or []
            if caminho.parent.name == "soma":
                citacoes = []  # a /soma não as mostra: liga à página do salário
            if isinstance(citacoes, str):
                citacoes = [citacoes]
            ident = numero.get("id")
            if not any(forma in texto for forma in formas_do_valor(numero["valor"])):
                problemas.append(f"{md}: {onde}[{ident}].valor: não aparece {numero['valor']}")
            if numero.get("url") and numero["url"] not in bruto:
                problemas.append(f"{md}: {onde}[{ident}].url: falta {numero['url']}")
            for citacao in citacoes:
                if " ".join(citacao.split()) not in texto:
                    problemas.append(f"{md}: {onde}[{ident}].citacao: não aparece «{citacao[:50]}…»")
    if problemas:
        print(f"Markdown: {len(problemas)} problemas:")
        print("\n".join(problemas))
        return 1

    # 4. Sem chave pública, o PostHog não pode aparecer em ficheiro nenhum.
    # A página da privacidade diz-lhe o nome, uma vez, no texto: só essa frase passa.
    if not os.environ.get("PUBLIC_POSTHOG_KEY"):
        def sem_o_permitido(caminho):
            conteudo = caminho.read_bytes().replace(b"window.posthog?.", b"")
            if caminho.parent == DIST / "privacidade" or caminho == DIST / "privacidade.md":
                conteudo = conteudo.replace("fica no PostHog, na União Europeia".encode(), b"", 1)
            return conteudo.lower()

        problemas = [
            f"{caminho}: referência a posthog sem PUBLIC_POSTHOG_KEY"
            for caminho in sorted(p for p in DIST.rglob("*") if p.is_file())
            # vercel.json é config do servidor (rewrites /ingest), não corre no browser.
            if caminho.name != "vercel.json"
            and b"posthog" in sem_o_permitido(caminho)
        ]
        if problemas:
            print("\n".join(problemas))
            return 1
        dominios.clear()

    total_numeros = (
        sum(len(ficha["numeros"]) for ficha in fichas)
        + len(escada["numeros"]) + len(degraus)
        + len(despesa["numeros"])
        + len(soma["numeros"])
    )
    total_paginas = sum(1 for _ in DIST.rglob("*.html"))
    if total_paginas < 14:
        # 13 hoje: as 7 fichas + inicio + escada, despesa, soma, metodo,
        # quem-faz. A 14.ª é a /simulador, que funde depois deste bilhete.
        print(f"14 páginas, encontrei {total_paginas}")
        return 1
    print(
        f"OK {total_paginas} páginas ({len(fichas)} fichas), "
        f"{total_numeros} números conferidos, domínios externos: {len(dominios)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
