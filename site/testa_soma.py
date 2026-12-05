#!/usr/bin/env python3
# Confere os X de «E depois do salário» na /soma (dist/soma/index.html) contra a conta
# do simula.py (IVA por salário; IMI e ISP+IUC fixos). Corre depois do `npm run build`.
import re
import sys
from pathlib import Path

PAGINA = Path(__file__).parent / "dist" / "soma" / "index.html"

# Valores da conta (simula.py, tenho_carro=True, tenho_casa=True) por salário.
ESPERADO = {
    "920": {"iva": "993.17", "imi": "193.84", "carro": "716.60"},
    "1434": {"iva": "1421.11", "imi": "193.84", "carro": "716.60"},
    "2868": {"iva": "2408.10", "imi": "193.84", "carro": "716.60"},
}


def numero(texto: str) -> str:
    # 1 234,56 € (com NBSP) -> 1234.56
    limpo = texto.replace("\u00a0", "").replace(" ", "").replace("€", "").replace(",", ".")
    return f"{float(limpo):.2f}"


def main() -> int:
    if not PAGINA.exists():
        print(f"Falta {PAGINA}: corre `npm run build` antes.")
        return 1
    html = PAGINA.read_text(encoding="utf-8")
    achados = re.findall(
        r'<span class="x" data-x="(\w+)" data-salario="(\d+)"[^>]*>([^<]*)</span>', html
    )
    if len(achados) != 9:
        print(f"Esperava 9 X (3 salários × 3 interruptores), encontrei {len(achados)}.")
        return 1
    erros = []
    for imposto, salario, texto in achados:
        esperado = ESPERADO.get(salario, {}).get(imposto)
        if esperado is None:
            erros.append(f"{imposto} para {salario}: salário fora da lista")
            continue
        obtido = numero(texto)
        if obtido != esperado:
            erros.append(f"{imposto} para {salario}: {obtido} em vez de {esperado}")
    if erros:
        print("\n".join(erros))
        return 1
    print(f"OK {len(achados)} X conferidos contra o simula.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
