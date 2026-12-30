// A resposta curta no topo de cada ficha: quanto é, em que ano e de que
// fonte. Os números saem do JSON da ficha (nenhum se escreve aqui) e, se um
// faltar, a build pára. A mesma frase é a description da página.
import { ligaTexto, mostraValor } from "./formato";

interface Numero { id: string; rotulo: string; valor: number; unidade: string; ano: number; fonte?: string; url?: string; }
interface Apoio { sobre?: string; fonte?: string; url?: string; }
interface Ficha { id: string; de_onde_vem: string[]; numeros: Numero[]; apoio?: Apoio[]; }
export interface Resposta { titulo: string; texto: string; fontes: { fonte: string; url: string }[]; }

export function respostaDe(ficha: Ficha): Resposta {
  const n = (id: string): Numero => {
    const achado = ficha.numeros.find((cada) => cada.id === id);
    if (!achado?.fonte || !achado.url) throw new Error(`${ficha.id}: falta «${id}» com fonte.`);
    return achado;
  };
  const v = (id: string): string => mostraValor(n(id).valor);
  const casa = (texto: string, padrao: RegExp): string[] => {
    const m = texto.match(padrao);
    if (!m) throw new Error(`${ficha.id}: a resposta não encontra ${padrao} no texto.`);
    return m.slice(1);
  };
  const monta = (titulo: string, texto: string, ...fontes: { fonte?: string; url?: string }[]): Resposta => ({
    titulo,
    texto: ligaTexto(texto),
    fontes: fontes.map(({ fonte, url }) => ({ fonte: fonte!, url: url! })),
  });

  switch (ficha.id) {
    case "iva": {
      const [normal, media, baixa] = ["normal", "intermedia", "reduzida"].map((t) => v(`iva-taxa-${t}`));
      const { ano } = n("iva-taxa-normal");
      return monta(
        `IVA em ${ano}: as três taxas`,
        `Em ${ano}, no continente, a taxa normal do IVA é de ${normal} %. Há bens e serviços com ${media} % e outros com ${baixa} %.`,
        n("iva-taxa-normal"),
      );
    }
    case "irs": {
      const taxas = ficha.numeros.filter((cada) => /^irs-escalao-\d+-taxa$/.test(cada.id));
      const { ano } = n("irs-escalao-1-taxa");
      return monta(
        `IRS em ${ano}: escalões e taxas`,
        `Em ${ano}, no continente, o IRS tem ${taxas.length} escalões, com taxas de ${v("irs-escalao-1-taxa")} % a ${v(`irs-escalao-${taxas.length}-taxa`)} %. Cada taxa só conta para a sua fatia do rendimento coletável.`,
        n("irs-escalao-1-taxa"),
      );
    }
    case "imi": {
      const { ano } = n("imi-urbanos-min");
      return monta(
        `IMI em ${ano}: taxas e quando se paga`,
        `Em ${ano}, a câmara escolhe a taxa de IMI das casas entre ${v("imi-urbanos-min")} % e ${v("imi-urbanos-max")} %. A taxa aplica-se ao valor patrimonial tributário da casa.`,
        n("imi-urbanos-min"),
      );
    }
    case "iuc": {
      // O exemplo é o que a ficha já conta em «De onde vem», com a sua conta.
      const prosa = ficha.de_onde_vem.join(" ");
      const [matricula, motor, co2] = casa(prosa, /carro matriculado em (\d{4}), com motor de ([\d ]+ cm³) e (\d+ g\/km de CO2)/);
      const [total] = casa(prosa, /= ([\d,]+ €)\.$/);
      const coeficiente = ficha.apoio?.find((cada) => cada.sobre?.includes("o coeficiente é"));
      if (!coeficiente) throw new Error("iuc: falta a fonte do coeficiente.");
      const { ano } = n("iuc-b-cilindrada-1");
      return monta(
        `IUC em ${ano}: como se calcula`,
        `Depende do motor, do CO2 e do ano do carro. Um exemplo de ${ano}: um carro de ${matricula}, com ${motor} e ${co2}, paga ${total} por ano.`,
        n("iuc-b-cilindrada-1"),
        coeficiente,
      );
    }
    case "combustiveis": {
      const gasolina = n("isp-gasolina-sem-chumbo");
      const [desde] = casa(gasolina.rotulo, /, desde (.+)$/);
      return monta(
        `ISP em ${gasolina.ano}: o imposto dos combustíveis`,
        `Na semana que começou a ${desde}, o ISP era de ${v(gasolina.id)} € por 1 000 litros de gasolina. No gasóleo, era de ${v("isp-gasoleo-rodoviario")} €. A taxa muda por portaria.`,
        gasolina,
      );
    }
    case "seguranca-social-trabalhador": {
      const taxa = n("ss-taxa-trabalhador");
      return monta(
        `Segurança Social em ${taxa.ano}: o desconto do trabalhador`,
        `Em ${taxa.ano}, quem trabalha por conta de outrem desconta ${v(taxa.id)} % do salário para a Segurança Social.`,
        taxa,
      );
    }
    case "seguranca-social-patrao": {
      const taxa = n("ss-taxa-patrao");
      return monta(
        `Segurança Social em ${taxa.ano}: a parte da empresa`,
        `Em ${taxa.ano}, na maioria dos casos, a empresa paga ${v(taxa.id)} % por cima do teu salário. Somada à tua parte, a taxa é de ${v("ss-taxa-global")} %.`,
        taxa,
      );
    }
    default:
      throw new Error(`Falta a resposta curta da ficha «${ficha.id}» (src/lib/resposta.ts).`);
  }
}
