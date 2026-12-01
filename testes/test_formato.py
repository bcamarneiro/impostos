"""O mostraValor nunca arredonda (01/12): o 0,189 € dos combustíveis saía
«0,19 €» na página, com o número certo só na citação ao lado."""
import json
import subprocess
from pathlib import Path

FORMATO = Path(__file__).resolve().parent.parent / "site" / "src" / "lib" / "formato.ts"

CASOS = {
    "0.189": "0,189",
    "0.214": "0,214",
    "23": "23",
    "31.7": "31,70",
    "31.77": "31,77",
    "1434": "1 434",
    "459.95": "459,95",
}


def test_mostra_valor_nao_arredonda(tmp_path):
    copia = tmp_path / "formato.ts"
    copia.write_text(FORMATO.read_text(encoding="utf-8"), encoding="utf-8")
    programa = (
        f"import {{ mostraValor }} from {json.dumps(str(copia))};"
        f"console.log(JSON.stringify([{', '.join(CASOS)}].map(mostraValor)));"
    )
    saida = subprocess.run(
        ["node", "--input-type=module", "-e", programa],
        capture_output=True, text=True, check=True,
    ).stdout
    assert json.loads(saida) == list(CASOS.values())
