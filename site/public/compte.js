import { JEUX, MOI, T, api, chrono, date, el } from "/app.js";

const $ = (id) => document.getElementById(id);

async function charger() {
  const d = await api("/api/moi/donnees");
  $("pseudo").value = d.pseudo;
  $("apex-etat").textContent = d.apex
    ? T(`Apex est relié sur ${d.apex} PC.`, `Apex is linked on ${d.apex} PC${d.apex > 1 ? "s" : ""}.`)
    : T("Aucun Apex relié pour l'instant.", "No Apex linked yet.");
  $("delier").hidden = !d.apex;

  $("tours").replaceChildren(
    ...d.tours.map((t) =>
      el(
        "tr",
        {},
        el("td", { text: JEUX[t.jeu] || t.jeu }),
        el("td", { text: t.circuit }),
        el("td", { class: "masquer-mobile", text: t.voiture }),
        el("td", { class: "temps", text: chrono(t.temps_ms), title: date(t.quand) }),
        el(
          "td",
          {},
          el("button", {
            type: "button",
            class: "petit danger",
            text: T("Effacer", "Delete"),
            onclick: async () => {
              if (!confirm(T("Effacer ce chrono du classement ?", "Remove this lap from the leaderboard?"))) return;
              await api("/api/tours/effacer", { method: "POST", body: { jeu: t.jeu, circuit: t.circuit, groupe: t.groupe } });
              charger();
            },
          }),
        ),
      ),
    ),
  );
  $("tours-vide").hidden = d.tours.length > 0;
  $("tours-bloc").hidden = !d.tours.length;

  $("setups").replaceChildren(
    ...d.setups.map((s) =>
      el(
        "div",
        { class: "carte setup" },
        el("h3", { text: s.titre }),
        el("p", { class: "meta", text: [JEUX[s.jeu] || s.jeu, s.circuit, s.voiture, date(s.quand), `⬇ ${s.telechargements}`].join(" · ") }),
        el(
          "div",
          { class: "actions" },
          el("a", { class: "bouton petit creux", href: `/setups/${s.id}/telecharger`, text: T("Télécharger", "Download") }),
          el("button", {
            type: "button",
            class: "petit danger",
            text: T("Effacer", "Delete"),
            onclick: async () => {
              if (!confirm(T(`Effacer « ${s.titre} » ?`, `Delete "${s.titre}"?`))) return;
              await api(`/api/setups/${s.id}/effacer`, { method: "POST" });
              charger();
            },
          }),
        ),
      ),
    ),
  );
  $("setups-vide").hidden = d.setups.length > 0;
}

$("form-pseudo").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const msg = $("msg-pseudo");
  msg.className = "message";
  try {
    const r = await api("/api/moi/pseudo", { method: "POST", body: { pseudo: $("pseudo").value } });
    $("pseudo").value = r.pseudo;
    $("nav-compte").textContent = r.pseudo;
    msg.textContent = T("Enregistré.", "Saved.");
    msg.classList.add("ok");
  } catch (e) {
    msg.textContent = e.message;
    msg.classList.add("erreur");
  }
});

$("delier").addEventListener("click", async () => {
  if (!confirm(T("Délier tous tes Apex ? Ils n'enverront plus rien au site.", "Unlink all your Apex? They will stop sending anything to the site."))) return;
  await api("/api/moi/delier-apex", { method: "POST" });
  charger();
});

$("sortir").addEventListener("click", async () => {
  await api("/api/deconnexion", { method: "POST" });
  location.href = "/";
});

$("effacer").addEventListener("click", async () => {
  if (!confirm(T("Tout effacer ? Ton compte, tes chronos et tes setups disparaissent tout de suite.", "Delete everything? Your account, lap times and setups disappear right away."))) return;
  await api("/api/moi/effacer", { method: "POST" });
  location.href = "/";
});

MOI.then((m) => {
  $("connecte").hidden = !m.connecte;
  $("deconnecte").hidden = !!m.connecte;
  $("pas-de-discord").hidden = m.connecte || m.discord !== false;
  if (m.connecte) charger().catch((e) => alert(e.message));
});
