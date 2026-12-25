import { MOI, T, api, chrono, ecart, el } from "/app.js";

const $ = (id) => document.getElementById(id);

function vide(texte) {
  $("vide").textContent = texte;
  $("vide").hidden = false;
  $("bloc").hidden = true;
}

function finDans(ms) {
  const h = Math.max(0, Math.round((ms - Date.now()) / 3600000));
  return h >= 48 ? T(`encore ${Math.round(h / 24)} jours`, `${Math.round(h / 24)} days left`) : T(`encore ${h} h`, `${h} h left`);
}

async function charger() {
  let d;
  try {
    d = await api("/api/defi");
  } catch (e) {
    return vide(e.message);
  }
  if (!d.defi) {
    $("encours").hidden = true;
    vide(T("Pas encore de défi : il faut d'abord des chronos de Le Mans Ultimate au classement.", "No challenge yet: Le Mans Ultimate laps are needed on the leaderboard first."));
  } else {
    $("encours").hidden = false;
    $("titre").textContent = `🏁 ${d.defi.circuit} · ${d.defi.groupe}`;
    const fin = new Date(d.defi.fin).toLocaleString(T("fr-FR", "en-GB"), { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
    $("fin").textContent = T(`Le Mans Ultimate · jusqu'au ${fin} (${finDans(d.defi.fin)})`, `Le Mans Ultimate · until ${fin} (${finDans(d.defi.fin)})`);
    if (!d.lignes.length) vide(T("Personne n'a encore roulé ce défi : à toi de jouer !", "Nobody has driven this challenge yet: your turn!"));
    else {
      const premier = d.lignes[0].temps_ms;
      $("lignes").replaceChildren(
        ...d.lignes.map((l) =>
          el(
            "tr",
            { class: [l.rang <= 3 ? "podium" : "", l.moi ? "moi" : ""].join(" ").trim() || null },
            el("td", { class: "rang", text: String(l.rang) }),
            el("td", { text: l.moi ? `${l.pseudo} (${T("toi", "you")})` : l.pseudo }),
            el("td", { class: "masquer-mobile", text: l.voiture }),
            el("td", { class: "temps", text: chrono(l.temps_ms), title: l.secteurs ? l.secteurs.map(chrono).join(" · ") : null }),
            el("td", { class: "ecart", text: ecart(l.temps_ms - premier) }),
          ),
        ),
      );
      $("vide").hidden = true;
      $("bloc").hidden = false;
    }
  }
  const med = ["🥇", "🥈", "🥉"];
  $("passes-vide").hidden = d.passes.length > 0;
  $("passes").replaceChildren(
    ...d.passes.map((p) =>
      el(
        "div",
        { class: "carte" },
        el("h3", { text: `${p.circuit} · ${p.groupe} — ${T("semaine du", "week of")} ${new Date(p.semaine).toLocaleDateString(T("fr-FR", "en-GB"))}` }),
        p.podium.length
          ? el("p", { text: p.podium.map((x, i) => `${med[i]} ${x.pseudo} ${chrono(x.temps_ms)}`).join("   ") })
          : el("p", { class: "vide", text: T("Personne cette semaine-là.", "Nobody that week.") }),
      ),
    ),
  );
  const moi = await MOI;
  $("admin").hidden = !moi.admin;
}

$("tourner").addEventListener("click", async () => {
  $("admin-msg").textContent = "…";
  try {
    const r = await api("/api/admin/defi/tourner", { method: "POST", body: {} });
    $("admin-msg").textContent = T(`${r.clotures} défi(s) clos · annonce : ${r.annonce} · rôle : ${r.role}`, `${r.clotures} challenge(s) closed · announcement: ${r.annonce} · role: ${r.role}`);
    charger();
  } catch (e) {
    $("admin-msg").textContent = e.message;
  }
});

charger();
