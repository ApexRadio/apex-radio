// Setups binaires d'AC EVO (.carsetup) : envoyés en base64, gardés tels quels, rendus à l'octet près.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { getPlatformProxy } from "wrangler";
import worker, { contenuBinaire, empreinte } from "../src/index.js";

const SITE = "https://apex.example";
const MOI = "111111111111111111";
const JETON = "jetonessai1234567890abcdefghijkl";
const VRAI = readFileSync(new URL("../../tests/data/acevo_bmw_m4_gt3.carsetup", import.meta.url)); // setup de Laurent (BMW M4 GT3)
let proxy;
let env;

function appel(chemin, { methode = "GET", corps, entetes = {} } = {}) {
  const init = { method: methode, headers: { ...entetes }, redirect: "manual" };
  if (corps !== undefined) {
    init.body = JSON.stringify(corps);
    init.headers["content-type"] = "application/json";
  }
  return worker.fetch(new Request(SITE + chemin, init), env);
}

before(async () => {
  proxy = await getPlatformProxy({ configPath: "wrangler.jsonc", persist: false });
  env = { DB: proxy.env.DB, ASSETS: { fetch: async () => new Response("") }, DISCORD_CLIENT_ID: "1", DISCORD_CLIENT_SECRET: "x" };
  await appel("/api/moi");
  const t = Date.now();
  await env.DB.prepare("INSERT INTO joueurs (id, pseudo, cree_le, vu_le) VALUES (?, ?, ?, ?)").bind(MOI, "lolotuner", t, t).run();
  await env.DB.prepare("INSERT INTO jetons (hash, joueur, cree_le) VALUES (?, ?, ?)").bind(await empreinte(JETON), MOI, t).run();
});

after(async () => {
  await proxy?.dispose();
});

test("un setup AC EVO est reconnu, un programme déguisé non", () => {
  const b64 = VRAI.toString("base64");
  assert.equal(contenuBinaire(b64).taille, VRAI.length);
  assert.equal(contenuBinaire(Buffer.from("MZ" + "x".repeat(40)).toString("base64")), null);
  assert.equal(contenuBinaire(Buffer.from("PK\u0003\u0004" + "x".repeat(40)).toString("base64")), null);
  assert.equal(contenuBinaire("pas du base64 !"), null);
  assert.equal(contenuBinaire(Buffer.alloc(70 * 1024, 10).toString("base64")), null); // plus de 64 Ko
});

test("partager puis télécharger un .carsetup : le même fichier, octet pour octet", async () => {
  const corps = { jeu: "acevo", circuit: "Brands Hatch Indy", voiture: "BMW M4 GT3 Evo", titre: "Course stable", nom_fichier: "test pour apex radio.carsetup" };
  const auth = { authorization: "Bearer " + JETON };
  assert.equal((await appel("/api/setups", { methode: "POST", corps: { ...corps, contenu: VRAI.toString("latin1") }, entetes: auth })).status, 400);
  // un .svm ne peut pas se faire passer pour du binaire (il serait rendu décodé au téléchargement)
  const exe = "b64:" + Buffer.from("MZ" + "x".repeat(40)).toString("base64");
  assert.equal((await appel("/api/setups", { methode: "POST", corps: { ...corps, nom_fichier: "x.svm", contenu: exe }, entetes: auth })).status, 400);
  const r = await appel("/api/setups", { methode: "POST", corps: { ...corps, contenu_b64: VRAI.toString("base64") }, entetes: auth });
  assert.equal(r.status, 200);
  const { id } = await r.json();
  const liste = await (await appel("/api/setups?jeu=acevo&circuit=Brands%20Hatch%20Indy")).json();
  assert.equal(liste.setups[0].taille, VRAI.length);
  const dl = await appel(`/setups/${id}/telecharger`);
  assert.equal(dl.status, 200);
  assert.deepEqual(Buffer.from(await dl.arrayBuffer()), VRAI);
});
