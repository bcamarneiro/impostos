"""Confere que a frase citada está na página da fonte.

Uso: python3 ferramentas/confere_fontes.py <ficheiro.json>...
Sai 0 e imprime `OK <n> fonte(s)`, ou sai 1 com uma linha por problema:
`caminho: campo: problema`. Só biblioteca padrão (e o `pypdf`, só para PDF).
"""
import html.parser
import io
import json
import pathlib
import re
import sys
import urllib.request

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36"
)
TEMPO_LIMITE = 30
ESPACOS = re.compile(r"[ \n\r\t\f\v\u00a0\u200b\u200c\u200d\ufeff\u00ad]+")


def normaliza(texto):
    """Tira espaços e invisíveis: a extracção de um PDF parte e junta palavras."""
    return ESPACOS.sub("", texto)


# ---------- abrir a página ----------

class TextoVisivel(html.parser.HTMLParser):
    """Junta o texto fora de <script> e <style>, sem separador."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pedacos = []
        self.escondido = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.escondido += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.escondido:
            self.escondido -= 1

    def handle_data(self, data):
        if not self.escondido:
            self.pedacos.append(data)


def texto_html(corpo, charset):
    try:
        texto = corpo.decode(charset or "utf-8", errors="replace")
    except LookupError:
        texto = corpo.decode("utf-8", errors="replace")
    p = TextoVisivel()
    p.feed(texto)
    p.close()
    return "".join(p.pedacos)


def texto_pdf(corpo):
    from pypdf import PdfReader

    leitor = PdfReader(io.BytesIO(corpo))
    return "\n".join((pagina.extract_text() or "") for pagina in leitor.pages)


def abre(url):
    """Devolve o texto da página. Levanta Exception se não abre."""
    pedido = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
        corpo = resposta.read()
        tipo = resposta.headers.get_content_type()
        charset = resposta.headers.get_content_charset()
    e_pdf = tipo == "application/pdf" or url.split("?")[0].split("#")[0].lower().endswith(".pdf")
    if e_pdf:
        return texto_pdf(corpo)
    return texto_html(corpo, charset)


# ---------- o que se confere ----------

def fontes_do_ficheiro(dados):
    """Lista de (campo, objecto) a conferir: números oficiais, exemplos e destino."""
    saida = []
    numeros = dados.get("numeros")
    if isinstance(numeros, list):
        for n in numeros:
            if not isinstance(n, dict) or n.get("tipo") != "oficial":
                continue
            campo = f"numeros[{n.get('id')}]"
            saida.append((campo, n))
            if isinstance(n.get("exemplo"), dict):
                saida.append((f"{campo}.exemplo", n["exemplo"]))
    if isinstance(dados.get("destino"), dict):
        saida.append(("destino", dados["destino"]))
    if isinstance(dados.get("apoio"), list):
        for i, a in enumerate(dados["apoio"]):
            if isinstance(a, dict):
                saida.append((f"apoio[{i}]", a))
    return saida


def textos_da_citacao(citacao):
    """A citação como lista de textos; None se não é texto nem lista de textos."""
    if isinstance(citacao, str):
        textos = [citacao]
    elif isinstance(citacao, list) and citacao:
        textos = citacao
    else:
        return None
    if all(isinstance(t, str) and t.strip() for t in textos):
        return textos
    return None


def le(caminho):
    """Devolve (dados, problema)."""
    try:
        dados = json.loads(pathlib.Path(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return None, f"{caminho}: ficheiro: não se lê como JSON ({e})"
    if not isinstance(dados, dict):
        return None, f"{caminho}: ficheiro: tem de ser um objecto JSON"
    return dados, None


def confere(caminho):
    """Devolve a lista de problemas (`caminho: campo: problema`); vazia se tudo conferido."""
    caminho = pathlib.Path(caminho)
    dados, problema = le(caminho)
    if problema:
        return [problema]
    erros = []
    paginas = {}
    for campo, obj in fontes_do_ficheiro(dados):
        url, citacao = obj.get("url"), obj.get("citacao")
        if not isinstance(url, str) or not url.strip():
            erros.append(f"{caminho}: {campo}.url: falta")
            continue
        textos = textos_da_citacao(citacao)
        if textos is None:
            erros.append(f"{caminho}: {campo}.citacao: falta")
            continue
        url = url.strip()
        if url not in paginas:
            try:
                paginas[url] = normaliza(abre(url))
            except Exception as e:  # noqa: BLE001 — qualquer falha é «não abre»
                paginas[url] = e
        pagina = paginas[url]
        if isinstance(pagina, Exception):
            erros.append(f"{caminho}: {campo}.url: não abre ({pagina})")
        elif not pagina.strip():
            erros.append(f"{caminho}: {campo}.url: sem texto visível")
        elif any(normaliza(t) not in pagina for t in textos):
            erros.append(f"{caminho}: {campo}.citacao: não está na página {url}")
    return erros


def main(argv):
    if not argv:
        print("uso: confere_fontes.py <ficheiro.json>...", file=sys.stderr)
        return 2
    todos, n = [], 0
    for a in argv:
        todos += confere(pathlib.Path(a))
        dados, _ = le(a)
        if dados is not None:
            n += len(fontes_do_ficheiro(dados))
    if todos:
        print("\n".join(todos))
        return 1
    print(f"OK {n} fonte(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
