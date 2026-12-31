// Conta as visitas de assistentes de IA e motores de busca que se identificam (o PostHog não as vê: não
// correm o script da página). O nome é o que o pedido diz; não se confirma. A Vercel só corre isto
// quando o pedido traz um destes nomes: as pessoas não passam aqui.
const AGENTS = {
  GPTBot: 'training',
  ClaudeBot: 'training',
  'OAI-SearchBot': 'search',
  'Claude-SearchBot': 'search',
  PerplexityBot: 'search',
  Googlebot: 'search',
  Bingbot: 'search',
  'ChatGPT-User': 'user_request',
  'Claude-User': 'user_request',
  'Perplexity-User': 'user_request',
};

export const identifyAgent = (ua) =>
  Object.keys(AGENTS).find((name) => new RegExp(`(?:^|[\\s;])${name}(?:/|[\\s;]|$)`, 'i').test(ua ?? ''));

const PAGINAS = /^\/(?:|contribuir|despesa|escada|metodo|privacidade|quem-faz|simulador|soma|imposto\/[a-z-]+)$/;

/** Só páginas do site: o que vier depois do «?» e os endereços desconhecidos não saem do pedido. */
export function pageType(pathname) {
  if (/^\/(?:robots\.txt|sitemap\.xml|llms\.txt)$/.test(pathname)) return pathname;
  // /imposto/iuc/, /imposto/iuc.md e /imposto/iuc/index.html.md são a mesma página.
  const limpo = pathname.replace(/\/?index\.(?:html|md|html\.md)$/, '/').replace(/\.md$/, '').replace(/(.)\/$/, '$1');
  return PAGINAS.test(limpo) ? limpo : 'other';
}

export default function middleware(request, context, send = fetch, env = process.env) {
  const agent = identifyAgent(request.headers.get('user-agent'));
  if (!agent || !env.PUBLIC_POSTHOG_KEY || env.VERCEL_ENV !== 'production') return;
  const url = new URL(request.url);
  context.waitUntil(
    send('https://eu.i.posthog.com/capture/', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({
        api_key: env.PUBLIC_POSTHOG_KEY,
        event: 'agent_visit',
        properties: {
          distinct_id: `agent:${agent}`,
          agent,
          kind: AGENTS[agent],
          page_type: pageType(url.pathname),
          $host: url.host,
          $process_person_profile: false,
          $geoip_disable: true,
        },
      }),
      signal: AbortSignal.timeout(1000),
    }).catch(() => undefined)
  );
}

export const config = {
  matcher: [
    {
      source: '/((?!_astro/|ingest/|.*\\.(?:avif|gif|jpe?g|png|svg|webp|ico|woff2?|css|js)$).*)',
      has: [
        {
          type: 'header',
          key: 'user-agent',
          value:
            '.*(?:[Gg][Pp][Tt][Bb]ot|[Cc]laude|OAI-SearchBot|[Pp]erplexity|[Gg]ooglebot|[Bb]ingbot|ChatGPT-User).*',
        },
      ],
    },
  ],
};
