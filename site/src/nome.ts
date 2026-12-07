/* O nome do site numa constante só: o logótipo, o rodapé e os títulos
   tiram-no daqui, para se trocar numa linha. */
export const NOME = "Os teus impostos";

/* O endereço onde o site vive, lido de variável de ambiente na build
   (o bilhete do camarneiro.com/impostos liga-o depois): enquanto vazio,
   a build escreve o robots.txt com Disallow: / e não escreve canonical
   nem sitemap — o site fica privado. */
export const URL_SITE = import.meta.env.URL_SITE ?? "";
