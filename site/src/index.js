// Site Apex Radio : classement des chronos, partage de setups, connexion avec Discord.
// Un Worker Cloudflare + une base D1 (env.DB) + les pages fixes du dossier public/ (env.ASSETS).
// Réglages à mettre dans Cloudflare (jamais dans le code) : DISCORD_CLIENT_ID, DISCORD_CLIENT_SECRET (secret),
// ADMIN_IDS (identifiants Discord des modérateurs, séparés par des virgules).
import { SCHEMA } from "./schema.js";

export const JEUX = {
  lmu: "Le Mans Ultimate",
  acevo: "Assetto Corsa EVO",
  ac: "Assetto Corsa",
  iracing: "iRacing",
  acc: "Assetto Corsa Competizione",
  ams2: "Automobilista 2",
  r3e: "RaceRoom",
  rf2: "rFactor 2",
};
const JOUR = 86400 * 1000;
const SESSION_JOURS = 30;
const LIAISON_MIN = 10;
const MAX_SETUP = 64 * 1024; // un setup LMU fait environ 6 Ko
const MAX_SETUPS_JOUEUR = 300;
const MAX_TOURS_JOUEUR = 2000;
const EXT_SETUP = [".svm", ".json", ".ini"];

// ------------------------------------------------------------------ outils
const enc = new TextEncoder();

export function b64url(bytes) {
  let s = "";
  for (const x of bytes) s += String.fromCharCode(x);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function aleatoire(n = 32) {
  const b = new Uint8Array(n);
  crypto.getRandomValues(b);
  return b64url(b);
}

export async function empreinte(texte) {
  const h = await crypto.subtle.digest("SHA-256", enc.encode(texte));
  return b64url(new Uint8Array(h));
}

/** Texte d'une seule ligne, sans caractères de contrôle, entre min et max caractères (sinon null). */
export function texte(v, max, min = 1) {
  if (typeof v !== "string") return null;
  const t = v
    .replace(/[\u0000-\u001f\u007f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  return t.length >= min && t.length <= max ? t : null;
}

/** Chemin du site seulement (« /compte », « /relier-apex?etat=… ») : jamais une autre adresse. */
export function cheminSur(r) {
  return typeof r === "string" && r.length <= 300 && /^\/(?![/\\])[^\s\\]*$/.test(r) ? r : null;
}

export function echapper(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

/** Nom de fichier sans chemin ni caractère gênant, avec une extension de setup connue (sinon null). */
export function nomFichier(v) {
  const t = texte(v, 80);
  if (!t) return null;
  const n = t.split(/[\\/]/).pop().replace(/[^\p{L}\p{N} ._()#+-]/gu, "_").replace(/^\.+/, "");
  const ext = n.slice(n.lastIndexOf(".")).toLowerCase();
  return n.length > ext.length && EXT_SETUP.includes(ext) ? n : null;
}

/** Contenu d'un setup : du texte (pas de fichier binaire), sans le nom du compte Windows dans les chemins. */
export function contenuSetup(v) {
  if (typeof v !== "string" || !v.length || v.includes("\u0000")) return null;
  if (enc.encode(v).length > MAX_SETUP) return null;
  return v.replace(/([A-Za-z]:[\\/]+Users[\\/]+)[^\\/\r\n]+/gi, "$1…");
}

function json(data, status = 200, headers) {
  const h = new Headers(headers);
  h.set("content-type", "application/json; charset=utf-8");
  h.set("cache-control", "no-store");
  return new Response(JSON.stringify(data), { status, headers: h });
}

function erreur(status, code, message) {
  return json({ ok: false, erreur: code, message }, status);
}

function cookies(req) {
  const out = {};
  for (const part of (req.headers.get("cookie") || "").split(";")) {
    const i = part.indexOf("=");
    if (i > 0) {
      try {
        out[part.slice(0, i).trim()] = decodeURIComponent(part.slice(i + 1).trim());
      } catch {
        /* cookie illisible : ignoré */
      }
    }
  }
  return out;
}

function cookie(nom, valeur, maxAge) {
  return `${nom}=${encodeURIComponent(valeur)}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${maxAge}`;
}

/** Les envois faits depuis les pages du site doivent venir du site lui-même (contre les formulaires piégés ailleurs). */
function memeOrigine(req) {
  const o = req.headers.get("origin");
  return !!o && o === new URL(req.url).origin;
}

async function lireJson(req, max) {
  const n = Number(req.headers.get("content-length") || 0);
  if (n > max) return null;
  const t = await req.text();
  if (t.length > max) return null;
  try {
    const d = JSON.parse(t);
    return d && typeof d === "object" && !Array.isArray(d) ? d : null;
  } catch {
    return null;
  }
}

function redirection(lieu, status = 302, headers) {
  const h = new Headers(headers);
  h.set("location", lieu);
  return new Response(null, { status, headers: h });
}

function estAdmin(env, j) {
  return !!j && (env.ADMIN_IDS || "").split(",").map((s) => s.trim()).filter(Boolean).includes(j.id);
}

async function joueurSession(req, env) {
  const s = cookies(req).session;
  if (!s || s.length > 100) return null;
  return (
    (await env.DB.prepare("SELECT j.* FROM sessions s JOIN joueurs j ON j.id = s.joueur WHERE s.hash = ? AND s.expire > ?")
      .bind(await empreinte(s), Date.now())
      .first()) || null
  );
}

async function joueurJeton(req, env) {
  const m = (req.headers.get("authorization") || "").match(/^Bearer ([A-Za-z0-9_-]{20,100})$/);
  if (!m) return null;
  return (await env.DB.prepare("SELECT j.* FROM jetons t JOIN joueurs j ON j.id = t.joueur WHERE t.hash = ?").bind(await empreinte(m[1])).first()) || null;
}

// ------------------------------------------------------------------ pages faites par le Worker (connexion, liaison)
const STYLE_PAGE =
  "body{margin:0;background:#06070B;color:#E8EDF5;font:16px/1.5 'Segoe UI',system-ui,sans-serif;display:grid;place-items:center;min-height:100vh}" +
  "main{max-width:460px;padding:32px;background:#0B0F16;border:1px solid #1A2330;border-radius:16px;text-align:center}" +
  "h1{font-size:20px;letter-spacing:.08em;color:#00E5FF}p{color:#9AA6B8}button,a.b{display:inline-block;margin-top:12px;padding:12px 22px;border:0;" +
  "border-radius:999px;background:#00E5FF;color:#06070B;font-weight:700;font-size:15px;cursor:pointer;text-decoration:none}img{width:56px;height:56px}";

function page(titre, corps, status = 200) {
  const html =
    `<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">` +
    `<title>${echapper(titre)} · Apex Radio</title><link rel="icon" href="/favicon.svg"><style>${STYLE_PAGE}</style></head>` +
    `<body><main><img src="/logo.svg" alt=""><h1>${echapper(titre)}</h1>${corps}</main></body></html>`;
  return new Response(html, { status, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
}

function pageMessage(fr, en, status) {
  return page("Apex Radio", `<p>${echapper(fr)}</p><p lang="en">${echapper(en)}</p><a class="b" href="/">Accueil · Home</a>`, status);
}

// ------------------------------------------------------------------ connexion avec Discord
async function connexion(req, env, url) {
  if (!env.DISCORD_CLIENT_ID || !env.DISCORD_CLIENT_SECRET) {
    return pageMessage("La connexion avec Discord n'est pas encore réglée sur ce site.", "Discord login isn't set up on this site yet.", 503);
  }
  const etat = aleatoire(18);
  const retour = cheminSur(url.searchParams.get("retour")) || "/compte";
  const auth = new URL("https://discord.com/oauth2/authorize");
  auth.search = new URLSearchParams({
    response_type: "code",
    client_id: env.DISCORD_CLIENT_ID,
    scope: "identify",
    state: etat,
    redirect_uri: url.origin + "/connexion/retour",
    prompt: "none",
  }).toString();
  return redirection(auth.toString(), 302, { "set-cookie": cookie("etat", etat + "|" + retour, 600) });
}

async function connexionRetour(req, env, url) {
  const [etat, retour] = (cookies(req).etat || "").split("|");
  if (!etat || url.searchParams.get("state") !== etat) {
    return pageMessage("La connexion a expiré : recommence.", "The login expired: please try again.", 400);
  }
  const code = url.searchParams.get("code");
  if (!code) return redirection(cheminSur(retour) || "/", 302, { "set-cookie": cookie("etat", "", 0) }); // refusé sur Discord
  const rep = await fetch("https://discord.com/api/oauth2/token", {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "authorization_code",
      code,
      redirect_uri: url.origin + "/connexion/retour",
      client_id: env.DISCORD_CLIENT_ID,
      client_secret: env.DISCORD_CLIENT_SECRET,
    }),
  });
  if (!rep.ok) return pageMessage("Discord a refusé la connexion : recommence.", "Discord refused the login: please try again.", 502);
  const { access_token } = await rep.json();
  const moi = await fetch("https://discord.com/api/users/@me", { headers: { authorization: "Bearer " + access_token } });
  if (!moi.ok) return pageMessage("Discord n'a pas donné ton compte : recommence.", "Discord didn't share your account: please try again.", 502);
  const u = await moi.json();
  if (!/^\d{5,25}$/.test(String(u.id || ""))) return pageMessage("Compte Discord illisible.", "Unreadable Discord account.", 502);
  // on ne garde rien d'autre de Discord : le jeton d'accès est oublié ici
  const maintenant = Date.now();
  const pseudo = texte(u.global_name || u.username || "", 32) || "Pilote";
  await env.DB.prepare("INSERT INTO joueurs (id, pseudo, cree_le, vu_le) VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET vu_le = excluded.vu_le")
    .bind(u.id, pseudo, maintenant, maintenant)
    .run();
  const s = aleatoire(32);
  await env.DB.batch([
    env.DB.prepare("INSERT INTO sessions (hash, joueur, expire) VALUES (?, ?, ?)").bind(await empreinte(s), u.id, maintenant + SESSION_JOURS * JOUR),
    env.DB.prepare("DELETE FROM sessions WHERE expire < ?").bind(maintenant),
  ]);
  const h = new Headers();
  h.append("set-cookie", cookie("session", s, SESSION_JOURS * 86400));
  h.append("set-cookie", cookie("etat", "", 0));
  return redirection(cheminSur(retour) || "/compte", 302, h);
}

async function deconnexion(req, env) {
  if (!memeOrigine(req)) return erreur(403, "origine", "Envoi refusé");
  const s = cookies(req).session;
  if (s) await env.DB.prepare("DELETE FROM sessions WHERE hash = ?").bind(await empreinte(s)).run();
  return json({ ok: true }, 200, { "set-cookie": cookie("session", "", 0) });
}

// ------------------------------------------------------------------ mon compte
async function moi(req, env) {
  const j = await joueurSession(req, env);
  if (!j) return json({ ok: true, connecte: false, discord: !!(env.DISCORD_CLIENT_ID && env.DISCORD_CLIENT_SECRET) });
  return json({ ok: true, connecte: true, pseudo: j.pseudo, admin: estAdmin(env, j), depuis: j.cree_le });
}

async function mesDonnees(req, env) {
  const j = await joueurSession(req, env);
  if (!j) return erreur(401, "session", "Connecte-toi d'abord");
  const [tours, setups, apex] = await env.DB.batch([
    env.DB.prepare("SELECT jeu, circuit, groupe, voiture, temps_ms, quand FROM tours WHERE joueur = ? ORDER BY quand DESC").bind(j.id),
    env.DB.prepare("SELECT id, jeu, circuit, voiture, titre, nom_fichier, taille, quand, telechargements FROM setups WHERE joueur = ? ORDER BY quand DESC").bind(j.id),
    env.DB.prepare("SELECT COUNT(*) AS n FROM jetons WHERE joueur = ?").bind(j.id),
  ]);
  return json({ ok: true, pseudo: j.pseudo, depuis: j.cree_le, tours: tours.results, setups: setups.results, apex: apex.results[0].n });
}

async function changerPseudo(req, env) {
  if (!memeOrigine(req)) return erreur(403, "origine", "Envoi refusé");
  const j = await joueurSession(req, env);
  if (!j) return erreur(401, "session", "Connecte-toi d'abord");
  const d = await lireJson(req, 1024);
  const pseudo = d && texte(d.pseudo, 32, 2);
  if (!pseudo) return erreur(400, "pseudo", "Pseudo de 2 à 32 caractères");
  await env.DB.prepare("UPDATE joueurs SET pseudo = ? WHERE id = ?").bind(pseudo, j.id).run();
  return json({ ok: true, pseudo });
}

async function delierApex(req, env) {
  if (!memeOrigine(req)) return erreur(403, "origine", "Envoi refusé");
  const j = await joueurSession(req, env);
  if (!j) return erreur(401, "session", "Connecte-toi d'abord");
  await env.DB.prepare("DELETE FROM jetons WHERE joueur = ?").bind(j.id).run();
  return json({ ok: true });
}

/** Tout effacer : le compte, ses tours, ses setups, ses liaisons avec Apex. */
async function effacerTout(req, env) {
  if (!memeOrigine(req)) return erreur(403, "origine", "Envoi refusé");
  const j = await joueurSession(req, env);
  if (!j) return erreur(401, "session", "Connecte-toi d'abord");
  await env.DB.batch(
    ["tours", "setups", "jetons", "liaisons", "sessions"]
      .map((t) => env.DB.prepare(`DELETE FROM ${t} WHERE joueur = ?`).bind(j.id))
      .concat([env.DB.prepare("DELETE FROM joueurs WHERE id = ?").bind(j.id)]),
  );
  return json({ ok: true }, 200, { "set-cookie": cookie("session", "", 0) });
}

// ------------------------------------------------------------------ relier Apex à son compte
// Apex ouvre /relier-apex?etat=<secret tiré au sort par Apex>, le joueur dit oui sur le site,
// puis Apex vient chercher son jeton avec le même « etat » (POST /api/apex/attente). Rien ne passe par le PC du joueur.
function etatValide(e) {
  return typeof e === "string" && /^[A-Za-z0-9_-]{24,100}$/.test(e);
}

async function relierPage(req, env, url) {
  const etat = url.searchParams.get("etat");
  if (!etatValide(etat)) return pageMessage("Lien incomplet : relance la liaison depuis Apex.", "Incomplete link: start again from Apex.", 400);
  const j = await joueurSession(req, env);
  if (!j) return redirection("/connexion?retour=" + encodeURIComponent(url.pathname + url.search));
  return page(
    "Relier Apex Radio",
    `<p>Relier l'Apex Radio de ce PC à ton compte <b>${echapper(j.pseudo)}</b> ?</p>` +
      `<p lang="en">Link this PC's Apex Radio to your account?</p>` +
      `<form method="post" action="/relier-apex"><input type="hidden" name="etat" value="${echapper(etat)}">` +
      `<button type="submit">Relier · Link</button></form>`,
  );
}

async function relierOk(req, env) {
  if (!memeOrigine(req)) return pageMessage("Envoi refusé.", "Request refused.", 403);
  const j = await joueurSession(req, env);
  if (!j) return pageMessage("Connecte-toi d'abord.", "Please log in first.", 401);
  const form = await req.formData();
  const etat = form.get("etat");
  if (!etatValide(etat)) return pageMessage("Lien incomplet : relance la liaison depuis Apex.", "Incomplete link: start again from Apex.", 400);
  const maintenant = Date.now();
  await env.DB.batch([
    env.DB.prepare("DELETE FROM liaisons WHERE expire < ?").bind(maintenant),
    env.DB.prepare("INSERT OR REPLACE INTO liaisons (hash, joueur, expire) VALUES (?, ?, ?)").bind(await empreinte(etat), j.id, maintenant + LIAISON_MIN * 60000),
  ]);
  return page("C'est relié !", `<p>Tu peux revenir dans Apex : il affiche ton pseudo dans quelques secondes.</p><p lang="en">You can go back to Apex.</p>`);
}

/** Apex demande toutes les 2 à 3 secondes si le joueur a dit oui ; si oui, il reçoit son jeton (une seule fois). */
async function apexAttente(req, env) {
  const d = await lireJson(req, 1024);
  if (!d || !etatValide(d.etat)) return erreur(400, "etat", "Demande incomplète");
  const h = await empreinte(d.etat);
  const l = await env.DB.prepare("SELECT l.joueur, j.pseudo FROM liaisons l JOIN joueurs j ON j.id = l.joueur WHERE l.hash = ? AND l.expire > ?")
    .bind(h, Date.now())
    .first();
  if (!l) return json({ ok: true, pret: false });
  const jeton = aleatoire(32);
  await env.DB.batch([
    env.DB.prepare("DELETE FROM liaisons WHERE hash = ?").bind(h),
    env.DB.prepare("INSERT INTO jetons (hash, joueur, cree_le) VALUES (?, ?, ?)").bind(await empreinte(jeton), l.joueur, Date.now()),
  ]);
  return json({ ok: true, pret: true, jeton, pseudo: l.pseudo });
}

async function apexMoi(req, env) {
  const j = await joueurJeton(req, env);
  if (!j) return erreur(401, "jeton", "Apex n'est plus relié à un compte");
  return json({ ok: true, pseudo: j.pseudo });
}

async function apexDelier(req, env) {
  const m = (req.headers.get("authorization") || "").match(/^Bearer ([A-Za-z0-9_-]{20,100})$/);
  if (m) await env.DB.prepare("DELETE FROM jetons WHERE hash = ?").bind(await empreinte(m[1])).run();
  return json({ ok: true });
}

// ------------------------------------------------------------------ chronos
async function envoyerTour(req, env) {
  const j = await joueurJeton(req, env);
  if (!j) return erreur(401, "jeton", "Apex n'est pas relié à un compte");
  const d = await lireJson(req, 4096);
  if (!d) return erreur(400, "donnees", "Tour illisible");
  const jeu = Object.hasOwn(JEUX, d.jeu) ? d.jeu : null;
  const circuit = texte(d.circuit, 80);
  const voiture = texte(d.voiture, 80);
  const classe = d.classe == null || d.classe === "" ? "" : texte(d.classe, 40);
  const t = Number.isInteger(d.temps_ms) && d.temps_ms >= 20000 && d.temps_ms <= 3600000 ? d.temps_ms : null;
  if (!jeu || !circuit || !voiture || classe === null || !t) return erreur(400, "donnees", "Tour incomplet");
  const secteurs =
    Array.isArray(d.secteurs) && d.secteurs.length && d.secteurs.length <= 3 && d.secteurs.every((x) => Number.isInteger(x) && x > 0 && x < t)
      ? JSON.stringify(d.secteurs)
      : null;
  const maintenant = Date.now();
  const quand = Number.isInteger(d.quand) && d.quand > Date.UTC(2020, 0, 1) && d.quand < maintenant + JOUR ? d.quand : maintenant;
  const version = d.version == null ? null : texte(d.version, 20);
  const groupe = classe || voiture;
  const existe = await env.DB.prepare("SELECT temps_ms FROM tours WHERE joueur = ? AND jeu = ? AND circuit = ? AND groupe = ?").bind(j.id, jeu, circuit, groupe).first();
  if (!existe) {
    const n = await env.DB.prepare("SELECT COUNT(*) AS n FROM tours WHERE joueur = ?").bind(j.id).first("n");
    if (n >= MAX_TOURS_JOUEUR) return erreur(429, "limite", "Trop de chronos pour un seul joueur");
  } else if (existe.temps_ms <= t) {
    return json({ ok: true, ameliore: false, record: existe.temps_ms });
  }
  await env.DB.prepare(
    `INSERT INTO tours (joueur, jeu, circuit, groupe, voiture, classe, temps_ms, secteurs, quand, version) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
     ON CONFLICT(joueur, jeu, circuit, groupe) DO UPDATE SET voiture = excluded.voiture, classe = excluded.classe, temps_ms = excluded.temps_ms,
     secteurs = excluded.secteurs, quand = excluded.quand, version = excluded.version WHERE excluded.temps_ms < tours.temps_ms`,
  )
    .bind(j.id, jeu, circuit, groupe, voiture, classe || null, t, secteurs, quand, version)
    .run();
  return json({ ok: true, ameliore: true, record: t });
}

async function jeux(env) {
  const r = await env.DB.prepare("SELECT jeu, COUNT(*) AS n FROM tours GROUP BY jeu ORDER BY n DESC").all();
  return json({ ok: true, jeux: r.results.filter((x) => Object.hasOwn(JEUX, x.jeu)).map((x) => ({ ...x, nom: JEUX[x.jeu] })) });
}

async function circuits(env, url) {
  const jeu = url.searchParams.get("jeu");
  if (!Object.hasOwn(JEUX, jeu)) return erreur(400, "jeu", "Jeu inconnu");
  const r = await env.DB.prepare("SELECT circuit, COUNT(*) AS n FROM tours WHERE jeu = ? GROUP BY circuit ORDER BY n DESC, circuit LIMIT 300").bind(jeu).all();
  return json({ ok: true, circuits: r.results });
}

async function classement(req, env, url) {
  const jeu = url.searchParams.get("jeu");
  const circuit = texte(url.searchParams.get("circuit") || "", 80);
  if (!Object.hasOwn(JEUX, jeu) || !circuit) return erreur(400, "donnees", "Jeu et circuit demandés");
  const groupes = (
    await env.DB.prepare("SELECT groupe, COUNT(*) AS n, MIN(temps_ms) AS meilleur FROM tours WHERE jeu = ? AND circuit = ? GROUP BY groupe ORDER BY n DESC, groupe")
      .bind(jeu, circuit)
      .all()
  ).results;
  const voulu = url.searchParams.get("groupe");
  const groupe = groupes.some((g) => g.groupe === voulu) ? voulu : groupes[0]?.groupe;
  const j = await joueurSession(req, env);
  const admin = estAdmin(env, j);
  let lignes = [];
  if (groupe) {
    const r = await env.DB.prepare(
      `SELECT t.joueur, t.voiture, t.classe, t.temps_ms, t.secteurs, t.quand, j.pseudo FROM tours t JOIN joueurs j ON j.id = t.joueur
       WHERE t.jeu = ? AND t.circuit = ? AND t.groupe = ? ORDER BY t.temps_ms, t.quand LIMIT 100`,
    )
      .bind(jeu, circuit, groupe)
      .all();
    lignes = r.results.map((x) => ({
      pseudo: x.pseudo,
      voiture: x.voiture,
      temps_ms: x.temps_ms,
      secteurs: x.secteurs ? JSON.parse(x.secteurs) : null,
      quand: x.quand,
      moi: !!j && x.joueur === j.id,
      ...(admin ? { joueur: x.joueur } : {}),
    }));
  }
  return json({ ok: true, jeu, circuit, groupe: groupe || null, groupes, lignes });
}

/** Effacer un chrono : le sien, ou n'importe lequel pour un modérateur. */
async function effacerTour(req, env) {
  if (!memeOrigine(req)) return erreur(403, "origine", "Envoi refusé");
  const j = await joueurSession(req, env);
  if (!j) return erreur(401, "session", "Connecte-toi d'abord");
  const d = await lireJson(req, 1024);
  if (!d) return erreur(400, "donnees", "Demande illisible");
  const qui = estAdmin(env, j) && typeof d.joueur === "string" ? d.joueur : j.id;
  const r = await env.DB.prepare("DELETE FROM tours WHERE joueur = ? AND jeu = ? AND circuit = ? AND groupe = ?")
    .bind(qui, String(d.jeu || ""), String(d.circuit || ""), String(d.groupe || ""))
    .run();
  return json({ ok: true, efface: r.meta.changes });
}

// ------------------------------------------------------------------ setups
async function listeSetups(req, env, url) {
  const jeu = url.searchParams.get("jeu");
  if (!Object.hasOwn(JEUX, jeu)) return erreur(400, "jeu", "Jeu inconnu");
  const circuit = texte(url.searchParams.get("circuit") || "", 80);
  const [liste, lieux] = await env.DB.batch([
    env.DB.prepare(
      `SELECT s.id, s.joueur, s.jeu, s.circuit, s.voiture, s.classe, s.titre, s.note, s.nom_fichier, s.taille, s.temps_ms, s.quand,
       s.telechargements, j.pseudo FROM setups s JOIN joueurs j ON j.id = s.joueur
       WHERE s.jeu = ? AND (? = '' OR s.circuit = ?) ORDER BY s.quand DESC LIMIT 200`,
    ).bind(jeu, circuit || "", circuit || ""),
    env.DB.prepare("SELECT circuit, COUNT(*) AS n FROM setups WHERE jeu = ? GROUP BY circuit ORDER BY circuit").bind(jeu),
  ]);
  const j = await joueurSession(req, env);
  const admin = estAdmin(env, j);
  const setups = liste.results.map(({ joueur, ...x }) => ({ ...x, moi: !!j && joueur === j.id, effacable: admin || (!!j && joueur === j.id) }));
  return json({ ok: true, setups, circuits: lieux.results, connecte: !!j });
}

async function deposerSetup(req, env) {
  // depuis le site (connecté) ou depuis Apex (jeton)
  let j = await joueurJeton(req, env);
  if (!j) {
    if (!memeOrigine(req)) return erreur(403, "origine", "Envoi refusé");
    j = await joueurSession(req, env);
  }
  if (!j) return erreur(401, "session", "Connecte-toi d'abord");
  const d = await lireJson(req, MAX_SETUP * 2 + 4096);
  if (!d) return erreur(400, "donnees", "Setup trop gros ou illisible (64 Ko au plus)");
  const jeu = Object.hasOwn(JEUX, d.jeu) ? d.jeu : null;
  const circuit = texte(d.circuit, 80);
  const voiture = texte(d.voiture, 80);
  const classe = d.classe == null || d.classe === "" ? null : texte(d.classe, 40);
  const titre = texte(d.titre, 60, 2);
  const note = d.note == null || d.note === "" ? null : texte(d.note, 300);
  const fichier = nomFichier(d.nom_fichier);
  const contenu = contenuSetup(d.contenu);
  const t = Number.isInteger(d.temps_ms) && d.temps_ms >= 20000 && d.temps_ms <= 3600000 ? d.temps_ms : null;
  if (!jeu || !circuit || !voiture || !titre || !fichier) return erreur(400, "donnees", "Il manque le jeu, le circuit, la voiture, un titre ou un fichier .svm, .json ou .ini");
  if (!contenu) return erreur(400, "fichier", "Le fichier doit être un setup en texte de 64 Ko au plus");
  const n = await env.DB.prepare("SELECT COUNT(*) AS n FROM setups WHERE joueur = ?").bind(j.id).first("n");
  if (n >= MAX_SETUPS_JOUEUR) return erreur(429, "limite", "Trop de setups pour un seul joueur : efface les anciens");
  const id = aleatoire(9);
  await env.DB.prepare(
    `INSERT INTO setups (id, joueur, jeu, circuit, voiture, classe, titre, note, nom_fichier, contenu, taille, temps_ms, quand)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
  )
    .bind(id, j.id, jeu, circuit, voiture, classe, titre, note, fichier, contenu, enc.encode(contenu).length, t, Date.now())
    .run();
  return json({ ok: true, id });
}

async function telecharger(env, id) {
  const s = await env.DB.prepare("SELECT nom_fichier, contenu FROM setups WHERE id = ?").bind(id).first();
  if (!s) return pageMessage("Ce setup n'existe plus.", "This setup no longer exists.", 404);
  await env.DB.prepare("UPDATE setups SET telechargements = telechargements + 1 WHERE id = ?").bind(id).run();
  const ascii = s.nom_fichier.replace(/[^\x20-\x7e]/g, "_").replace(/["\\]/g, "_");
  return new Response(s.contenu, {
    headers: {
      "content-type": "application/octet-stream",
      "content-disposition": `attachment; filename="${ascii}"; filename*=UTF-8''${encodeURIComponent(s.nom_fichier)}`,
      "cache-control": "no-store",
    },
  });
}

async function effacerSetup(req, env, id) {
  if (!memeOrigine(req)) return erreur(403, "origine", "Envoi refusé");
  const j = await joueurSession(req, env);
  if (!j) return erreur(401, "session", "Connecte-toi d'abord");
  const r = estAdmin(env, j)
    ? await env.DB.prepare("DELETE FROM setups WHERE id = ?").bind(id).run()
    : await env.DB.prepare("DELETE FROM setups WHERE id = ? AND joueur = ?").bind(id, j.id).run();
  return json({ ok: true, efface: r.meta.changes });
}

// ------------------------------------------------------------------ aiguillage
async function aiguiller(req, env, url) {
  const p = url.pathname;
  const m = req.method;
  let x;
  if (p === "/api/moi" && m === "GET") return moi(req, env);
  if (p === "/api/moi/donnees" && m === "GET") return mesDonnees(req, env);
  if (p === "/api/moi/pseudo" && m === "POST") return changerPseudo(req, env);
  if (p === "/api/moi/delier-apex" && m === "POST") return delierApex(req, env);
  if (p === "/api/moi/effacer" && m === "POST") return effacerTout(req, env);
  if (p === "/api/deconnexion" && m === "POST") return deconnexion(req, env);
  if (p === "/connexion" && m === "GET") return connexion(req, env, url);
  if (p === "/connexion/retour" && m === "GET") return connexionRetour(req, env, url);
  if (p === "/relier-apex" && m === "GET") return relierPage(req, env, url);
  if (p === "/relier-apex" && m === "POST") return relierOk(req, env);
  if (p === "/api/apex/attente" && m === "POST") return apexAttente(req, env);
  if (p === "/api/apex/moi" && m === "GET") return apexMoi(req, env);
  if (p === "/api/apex/delier" && m === "POST") return apexDelier(req, env);
  if (p === "/api/jeux" && m === "GET") return jeux(env);
  if (p === "/api/circuits" && m === "GET") return circuits(env, url);
  if (p === "/api/classement" && m === "GET") return classement(req, env, url);
  if (p === "/api/tours" && m === "POST") return envoyerTour(req, env);
  if (p === "/api/tours/effacer" && m === "POST") return effacerTour(req, env);
  if (p === "/api/setups" && m === "GET") return listeSetups(req, env, url);
  if (p === "/api/setups" && m === "POST") return deposerSetup(req, env);
  if ((x = p.match(/^\/api\/setups\/([A-Za-z0-9_-]{6,20})\/effacer$/)) && m === "POST") return effacerSetup(req, env, x[1]);
  if ((x = p.match(/^\/setups\/([A-Za-z0-9_-]{6,20})\/telecharger$/)) && m === "GET") return telecharger(env, x[1]);
  if (p.startsWith("/api/")) return erreur(404, "introuvable", "Adresse inconnue");
  return null;
}

const ENTETES = {
  "x-content-type-options": "nosniff",
  "referrer-policy": "same-origin",
  "x-frame-options": "DENY",
  "content-security-policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
};

function securiser(r) {
  const out = new Response(r.body, r);
  for (const [k, v] of Object.entries(ENTETES)) if (!out.headers.has(k)) out.headers.set(k, v);
  return out;
}

let tablesPretes = false;

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    try {
      if (!tablesPretes) {
        await env.DB.batch(SCHEMA.map((q) => env.DB.prepare(q)));
        tablesPretes = true;
      }
      const r = await aiguiller(req, env, url);
      if (r) return securiser(r);
      const p = await env.ASSETS.fetch(new Request(new URL("/404.html", url)));
      return securiser(new Response(p.body, { status: 404, headers: p.headers }));
    } catch (e) {
      console.error("erreur", e && e.stack ? e.stack : e);
      return securiser(erreur(500, "serveur", "Erreur du serveur, réessaie dans un moment"));
    }
  },
};
