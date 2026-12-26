// Tracés des meilleurs tours (26/12) : Apex envoie le tracé du tour au classement, les autres le chargent dans COMPARER.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { getPlatformProxy } from "wrangler";
import worker, { empreinte, lireCourbes } from "../src/index.js";

const SITE = "https://apex.example";
let proxy;
let env;
const MOI = "111111111111111111";
const AUTRE = "333333333333333333";
const JETON = "jetonessai1234567890abcdefghijkl";
const JETON_AUTRE = "jetonautre1234567890abcdefghijkl";
const SESSION = "sessionessai1234567890abcdefghij";

function appel(chemin, { methode = "GET", corps, entetes = {} } = {}) {
  const init = { method: methode, headers: { ...entetes } };
  if (corps !== undefined) {
    init.body = JSON.stringify(corps);
    init.headers["content-type"] = "application/json";
  }
  return worker.fetch(new Request(SITE + chemin, init), env);
}
const jeton = (j = JETON) => ({ authorization: "Bearer " + j });
const json = async (r) => r.json();

before(async () => {
  proxy = await getPlatformProxy({ configPath: "wrangler.jsonc", persist: false });
  env = { DB: proxy.env.DB, ASSETS: { fetch: async () => new Response("404") } };
  await appel("/api/moi");
  const t = Date.now();
  for (const [id, pseudo] of [
    [MOI, "lolotuner"],
    [AUTRE, "Max"],
  ])
    await env.DB.prepare("INSERT INTO joueurs (id, pseudo, cree_le, vu_le) VALUES (?, ?, ?, ?)").bind(id, pseudo, t, t).run();
  for (const [k, j] of [
    [JETON, MOI],
    [JETON_AUTRE, AUTRE],
  ])
    await env.DB.prepare("INSERT INTO jetons (hash, joueur, cree_le) VALUES (?, ?, ?)").bind(await empreinte(k), j, t).run();
  await env.DB.prepare("INSERT INTO sessions (hash, joueur, expire) VALUES (?, ?, ?)").bind(await empreinte(SESSION), MOI, t + 3600000).run();
});
after(async () => {
  await proxy?.dispose();
});

const N = 500;
const courbes = (v = 200) => ({
  L: 5400,
  v: Array.from({ length: N }, (_, i) => v + (i % 50)),
  b: Array.from({ length: N }, (_, i) => (i % 100 < 10 ? 1 : 0)),
  t: Array.from({ length: N }, (_, i) => (i % 100 < 10 ? 0 : 1)),
  s: Array.from({ length: N }, () => 0.05),
});
const TOUR = { jeu: "lmu", circuit: "Fuji Speedway", voiture: "Peugeot 9X8", classe: "Hypercar", temps_ms: 92500 };
const TRACE = { jeu: "lmu", circuit: "Fuji Speedway", groupe: "Hypercar", temps_ms: 92500, courbes: courbes() };

test("courbes : on refuse ce qui ne ressemble pas à un tour", () => {
  assert.ok(lireCourbes(courbes()));
  assert.equal(lireCourbes({ ...courbes(), v: [1, 2, 3] }), null); // trop court
  assert.equal(lireCourbes({ ...courbes(), b: courbes().b.map(() => 7) }), null); // frein hors 0..1
  assert.equal(lireCourbes({ ...courbes(), t: undefined }), null); // gaz obligatoire
  assert.equal(lireCourbes({ ...courbes(), s: courbes().s.map(() => "x") }), null);
});

test("tracé : seulement celui du tour au classement, puis lisible par tous au format .apexlap", async () => {
  assert.equal((await appel("/api/apex/trace", { methode: "POST", corps: TRACE })).status, 401); // sans Apex relié
  assert.equal((await appel("/api/apex/trace", { methode: "POST", corps: TRACE, entetes: jeton() })).status, 409); // pas encore de tour
  await appel("/api/tours", { methode: "POST", corps: TOUR, entetes: jeton() });
  assert.equal((await appel("/api/apex/trace", { methode: "POST", corps: { ...TRACE, temps_ms: 93000 }, entetes: jeton() })).status, 409);
  assert.deepEqual(await json(await appel("/api/apex/trace", { methode: "POST", corps: TRACE, entetes: jeton() })), { ok: true });
  const c = await json(await appel("/api/classement?jeu=lmu&circuit=Fuji%20Speedway&groupe=Hypercar"));
  const id = c.lignes[0].trace;
  assert.match(id, /^[A-Za-z0-9_-]{8,24}$/);
  const t = await json(await appel("/api/traces/" + id));
  assert.equal(t.apexlap, 1);
  assert.equal(t.driver, "lolotuner");
  assert.equal(t.car, "Peugeot 9X8");
  assert.equal(t.lap, 92.5);
  assert.equal(t.v.length, N);
  assert.equal(t.x, undefined); // pas de trajectoire envoyée
  assert.equal((await appel("/api/traces/inconnu12345")).status, 404);
  // case décochée dans Apex : le tracé part, le chrono reste
  assert.deepEqual(await json(await appel("/api/apex/traces/effacer", { methode: "POST", corps: {}, entetes: jeton() })), { ok: true, efface: 1 });
  assert.equal((await json(await appel("/api/classement?jeu=lmu&circuit=Fuji%20Speedway&groupe=Hypercar"))).lignes[0].trace, null);
  await appel("/api/apex/trace", { methode: "POST", corps: TRACE, entetes: jeton() });
});

test("tracé : un meilleur tour rend l'ancien tracé caduc, effacer son compte efface les tracés", async () => {
  await appel("/api/tours", { methode: "POST", corps: { ...TOUR, temps_ms: 92000 }, entetes: jeton() });
  const c = await json(await appel("/api/classement?jeu=lmu&circuit=Fuji%20Speedway&groupe=Hypercar"));
  assert.equal(c.lignes[0].trace, null); // le nouveau tour n'a pas encore son tracé
  assert.equal((await env.DB.prepare("SELECT COUNT(*) AS n FROM traces").first("n")), 0);
  await appel("/api/apex/trace", { methode: "POST", corps: { ...TRACE, temps_ms: 92000 }, entetes: jeton() });
  const d = await json(await appel("/api/moi/donnees", { entetes: { cookie: "session=" + SESSION } }));
  assert.equal(d.traces.length, 1);
  await appel("/api/moi/effacer", { methode: "POST", entetes: { cookie: "session=" + SESSION, origin: SITE } });
  assert.equal((await env.DB.prepare("SELECT COUNT(*) AS n FROM traces").first("n")), 0);
});
