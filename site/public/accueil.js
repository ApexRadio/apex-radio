// Page d'accueil : la bande de chiffres de la bannière (29/12), en direct depuis la base du site.
import { LANG } from "./app.js";

// 1 234 -> « 1 234 » ; 18 600 -> « 18,6K » ; 2 270 000 -> « 2,27M » (le K et le M en couleur)
export function court(n) {
  n = Number(n) || 0;
  const v = (x, d) => {
    let t = x.toFixed(d);
    if (t.includes(".")) t = t.replace(/0+$/, "").replace(/\.$/, ""); // 18.60 -> 18.6, 20.0 -> 20 (mais 200 reste 200)
    return t.replace(".", LANG === "en" ? "." : ",");
  };
  if (n >= 1e6) return `${v(n / 1e6, n >= 1e7 ? 1 : 2)}<i>M</i>`;
  if (n >= 1e4) return `${v(n / 1e3, n >= 1e5 ? 0 : 1)}<i>K</i>`;
  return n.toLocaleString(LANG === "en" ? "en-US" : "fr-FR");
}

async function chiffres() {
  const box = document.getElementById("chiffres");
  if (!box) return;
  try {
    const d = await (await fetch("/api/chiffres")).json();
    if (!d.ok) return;
    for (const k of ["pilotes", "records", "circuits", "setups", "trophees", "jeux"]) {
      const e = document.getElementById("ch-" + k);
      if (e) e.innerHTML = court(d[k]);
    }
    box.hidden = false;
  } catch {
    // site injoignable : pas de bande de chiffres, la bannière reste
  }
}

chiffres();
