import { defineConfig } from "astro/config";

// BASE_PATH e URL_SITE vêm do ambiente: por omissão o site está na raiz, sem
// endereço; o workflow publica-o em quantopago.pt com URL_SITE.
export default defineConfig({
  site: process.env.URL_SITE || undefined,
  base: process.env.BASE_PATH || "/",
  output: "static",
  trailingSlash: "always",
  build: { inlineStylesheets: "always" },
});
