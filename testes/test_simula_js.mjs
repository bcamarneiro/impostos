// A conta em JS (`site/src/lib/simula.ts`) tem de dar o mesmo que o Python
// (`ferramentas/simula.py` do main). A grelha crava os valores do Python; os campos
// completos saem numa linha «RESULTADO: {json}» para o pytest (test_simula_js.py)
// os conferir contra o Python a sério. No fim: «JS = Python OK» e exit 0.
import { readFileSync } from "node:fs";
import { calcula } from "../site/src/lib/simula.ts";

// Grelha do bilhete (salário mensal → irs | ss_trabalhador | ss_patrao | liquido | quintil | iva | poupanca).
const GRELHA = [
  [920, "0.00", "1416.80", "3059.00", "11463.20", 2, "993.17", "0.0000"],
  [1000, "491.90", "1540.00", "3325.00", "11968.10", 2, "1036.91", "0.0000"],
  [1434, "2013.69", "2208.36", "4768.05", "15853.95", 3, "1421.11", "0.0000"],
  [2500, "6020.88", "3850.00", "8312.50", "25129.12", 5, "2166.47", "0.0000"],
  [5000, "18922.49", "7700.00", "16625.00", "43377.51", 5, "3016.84", "0.1933"],
];

// Com os interruptores (qualquer salário): iuc 111.46, imi 193.84. A taxa do ISP muda por
// portaria: lê-se da fonte. 1 782 € ÷ 1,823 € por litro × (taxa + adicionamento de CO2) ÷ 1 000.
const { numeros } = JSON.parse(readFileSync(new URL("../conteudo/fontes/combustiveis.json", import.meta.url), "utf-8"));
const taxa = (id) => numeros.find((n) => n.id === id).valor;
const isp = ((1782 / 1.823) * (taxa("isp-gasolina-sem-chumbo") + taxa("co2-gasolina")) / 1000).toFixed(2);
const INTERRUPTORES = { isp, iuc: "111.46", imi: "193.84" };

let falhou = false;

for (const [sal, irs, ssT, ssP, liquido, quintil, iva, poupanca] of GRELHA) {
  const r = calcula(sal);
  const esperado = { irs, ss_trabalhador: ssT, ss_patrao: ssP, liquido, quintil, iva, poupanca };
  for (const [campo, valor] of Object.entries(esperado)) {
    if (r[campo] !== valor) {
      console.error(`${sal}: ${campo} é ${r[campo]}, o Python diz ${valor}`);
      falhou = true;
    }
  }
  // Os interruptores ligados, para o mesmo salário.
  const c = calcula(sal, true, true);
  for (const [campo, valor] of Object.entries(INTERRUPTORES)) {
    if (c[campo] !== valor) {
      console.error(`${sal} (com carro e casa): ${campo} é ${c[campo]}, o Python diz ${valor}`);
      falhou = true;
    }
  }
}

// A grelha completa (com e sem interruptores) sai para o pytest comparar com o Python.
const resultado = GRELHA.map(([sal]) => ({
  salario: sal,
  sem: calcula(sal),
  com: calcula(sal, true, true),
}));
console.log("RESULTADO: " + JSON.stringify(resultado));

if (falhou) process.exit(1);
console.log("JS = Python OK");
