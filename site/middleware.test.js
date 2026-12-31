import assert from 'node:assert/strict';
import { test } from 'node:test';
import middleware, { config, pageType } from './middleware.js';

const PROD = { PUBLIC_POSTHOG_KEY: 'phc_teste', VERCEL_ENV: 'production' };

async function visita(caminho, ua, env = PROD) {
  const enviados = [];
  const tarefas = [];
  const resposta = middleware(
    new Request(`https://quantopago.pt${caminho}`, { headers: { 'user-agent': ua } }),
    { waitUntil: (p) => tarefas.push(p) },
    async (url, init) => {
      enviados.push([url, JSON.parse(init.body)]);
      throw new Error('PostHog em baixo');
    },
    env,
  );
  await Promise.all(tarefas);
  assert.equal(resposta, undefined); // a página sai sem mudança
  return enviados;
}

test('uma visita de agente só envia os campos previstos', async () => {
  assert.deepEqual(await visita('/imposto/iuc/?q=privado', 'x (compatible; GPTBot/1.2)'), [
    [
      'https://eu.i.posthog.com/capture/',
      {
        api_key: 'phc_teste',
        event: 'agent_visit',
        properties: {
          distinct_id: 'agent:GPTBot',
          agent: 'GPTBot',
          kind: 'training',
          page_type: '/imposto/iuc',
          $host: 'quantopago.pt',
          $process_person_profile: false,
          $geoip_disable: true,
        },
      },
    ],
  ]);
});

test('pessoas, pré-visualizações e falta de chave não enviam nada', async () => {
  assert.deepEqual(await visita('/', 'Mozilla/5.0 (Windows NT 10.0) Chrome/143.0 Safari/537.36'), []);
  assert.deepEqual(await visita('/', 'GPTBot/1.2', { ...PROD, VERCEL_ENV: 'preview' }), []);
  assert.deepEqual(await visita('/', 'GPTBot/1.2', { VERCEL_ENV: 'production' }), []);
});

test('tipos de página', () => {
  for (const [caminho, tipo] of [
    ['/', '/'], ['/index.md', '/'], ['/imposto/iuc/', '/imposto/iuc'], ['/imposto/iuc.md', '/imposto/iuc'],
    ['/imposto/iuc/index.html.md', '/imposto/iuc'], ['/simulador/', '/simulador'], ['/llms.txt', '/llms.txt'],
    ['/robots.txt', '/robots.txt'], ['/sitemap.xml', '/sitemap.xml'], ['/eu@exemplo.pt', 'other'],
  ]) assert.equal(pageType(caminho), tipo, caminho);
});

test('só corre para agentes, e nunca em ficheiros estáticos', () => {
  const [{ source, has }] = config.matcher;
  const rota = new RegExp(`^${source}$`);
  for (const c of ['/', '/imposto/iuc/', '/llms.txt']) assert.ok(rota.test(c), c);
  for (const c of ['/_astro/x.js', '/favicon.svg', '/ingest/e/']) assert.ok(!rota.test(c), c);
  const ua = new RegExp(`^${has[0].value}$`);
  for (const nome of ['GPTBot', 'ClaudeBot', 'OAI-SearchBot', 'Claude-SearchBot', 'PerplexityBot', 'Googlebot', 'Bingbot',
    'bingbot', 'ChatGPT-User', 'Claude-User', 'Perplexity-User']) assert.ok(ua.test(`x (compatible; ${nome}/1.0)`), nome);
  assert.ok(!ua.test('Mozilla/5.0 (Windows NT 10.0) Chrome/143.0 Safari/537.36'));
});
