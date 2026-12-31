// Campagnes Ads › Catalogue × prix × pub : une ligne par référence du fichier « Prix Promo OP »,
// vue par marketplace (Leroy Merlin, Amazon FR, Cdiscount).
// Données : data/ads/catalogue_ads.json, préparé par scripts/ads/preparer_catalogue_ads.py depuis
//   - le fichier « Prix Promo OP _ » (SharePoint, ON LINE SALES/2027) : prix promo, prix barré, remise, et
//     sélection proposée en exclu (cellule jaune) ;
//   - les ventes Shopify (shopify_extension.json) ;
//   - la pub par produit quand la régie la fournit (aujourd'hui Leroy Merlin ; Amazon dès l'accès API).
import React, { useMemo, useState } from "react";
import { AlertTriangle, Search, Sparkles, Star } from "lucide-react";
import CAT from "./data/ads/catalogue_ads.json";

const INK = "#F5F1EA", MUTED = "#948C7E", FAINT = "#5E5850", LINE = "rgba(255,255,255,0.08)";
const VIOLET = "#A78BFA", ORANGE = "#FF5A1F", AMBER = "#FFB020", GREEN = "#34D399", RED = "#F87171", YELLOW = "#FACC15";
const SEUIL_ROAS = 5, MIN_DEP = 50;

const TX = {
  fr: {
    titre: "Catalogue par marketplace", sous: "Prix validés avec l'équipe, sélections en exclu, ventes et pub, référence par référence.",
    tous: "Toutes", exclu: "Exclu", signaux: "À traiter", promo: "En promo", rech: "Rechercher une référence", famille: "Toutes les familles",
    k_promo: "Réf. en promo", k_exclu: "Sélections en exclu", k_ventes: "Ventes 30 jours", k_pub: "Pub du mois, à date",
    prix_op: "Prix OP", barre: "barré", regulier: "Prix régulier", pas_prix: "Pas de prix OP saisi", ventes: "Ventes 30 j", mois_prec: "mois précédent",
    pub: "Pub", depense: "dépense", roas: "ROAS", cumul: "cumul 2026", pub_aucune: "Aucune dépense", en_attente: "En attente",
    s_exclu_sans_pub: "Exclu sans pub", s_rupture: "Pub sur stock 0", s_promo_rupture: "Promo sur stock 0", s_roas: `ROAS < ${SEUIL_ROAS} en promo`, s_hors_op: "Pub hors OP", s_plancher: "Sous le plancher", s_hors_fichier: "Pub hors fichier prix", b_1p: "1P revendeur", b_hors: "Hors fichier prix", f_1p: "1P", pas_prix_1p: "Prix fixé par Leroy Merlin (1P)",
    vide: "Aucune référence ne correspond.", stock: "stock", unites: "u.",
    sources: (s) => `Prix : ${s.prix.fichier}. Pub 1P (Lucca, Lara, Odyssée, Vic) en lignes séparées, jamais additionnée au 3P. Ventes : Shopify au ${fr(s.ventes.au)}. Pub Leroy Merlin : rapports Sponsored Products au ${fr(s.pub["Leroy Merlin"].au)}${s.pub["Leroy Merlin"].campagne ? ` (montant principal : mois en cours ; « cumul 2026 » : année)` : ""}.`,
    attente: { "Amazon FR": "Pub par ASIN : en attente de l'accès API Amazon Ads.", Cdiscount: "Pub par produit : il faut un export produit des campagnes Octopia." },
    regle: `Signaux : exclu sans pub (exclu sur ce canal, moins de 20 € de pub ce mois-ci) · pub sur stock 0 (stock du fichier Prix Promo OP) · ROAS < ${SEUIL_ROAS} en promo (au moins ${MIN_DEP} € dépensés) · pub hors OP (pub sans prix OP ce mois-ci) · sous le plancher.`,
  },
  en: {
    titre: "Catalogue by marketplace", sous: "Team-approved prices, exclusive selections, sales and ads, reference by reference.",
    tous: "All", exclu: "Exclusive", signaux: "To review", promo: "On promo", rech: "Search a reference", famille: "All families",
    k_promo: "Refs on promo", k_exclu: "Exclusive selections", k_ventes: "Sales, last 30 days", k_pub: "Ads, month to date",
    prix_op: "Promo price", barre: "was", regulier: "Regular price", pas_prix: "No promo price entered", ventes: "Sales 30 d", mois_prec: "previous month",
    pub: "Ads", depense: "spend", roas: "ROAS", cumul: "2026 to date", pub_aucune: "No spend", en_attente: "Pending",
    s_exclu_sans_pub: "Exclusive, no ads", s_rupture: "Ads on stock-out", s_promo_rupture: "Promo on stock-out", s_roas: `ROAS < ${SEUIL_ROAS} on promo`, s_hors_op: "Ads outside promo", s_plancher: "Below floor", s_hors_fichier: "Ads, not in price file", b_1p: "1P retailer", b_hors: "Not in price file", f_1p: "1P", pas_prix_1p: "Price set by Leroy Merlin (1P)",
    vide: "No reference matches.", stock: "stock", unites: "u.",
    sources: (s) => `Prices: ${s.prix.fichier}. Sales: Shopify as of ${s.ventes.au}. Leroy Merlin ads: Sponsored Products reports as of ${s.pub["Leroy Merlin"].au}.`,
    attente: { "Amazon FR": "Ads by ASIN: waiting for Amazon Ads API access.", Cdiscount: "Ads by product: a product export of the Octopia campaigns is needed." },
    regle: `Flags: exclusive with no ads (under €20 current spend) · ads on stock-out · ROAS < ${SEUIL_ROAS} on promo (at least €${MIN_DEP} spent) · ads with no promo price this month · below floor price.`,
  },
};
const fr = (d) => (d ? new Date(d + "T12:00:00").toLocaleDateString("fr-FR", { day: "numeric", month: "long" }) : "–");
const eur = (v, d = 0) => (v == null ? "–" : v.toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d }) + " €");
const eurk = (v) => (v == null ? "–" : Math.abs(v) >= 10000 ? (v / 1000).toLocaleString("fr-FR", { maximumFractionDigits: 0 }) + " k€" : eur(v));
const nomMois = (m, lang) => new Date(m + "-15T12:00:00").toLocaleDateString(lang === "en" ? "en-GB" : lang === "es" ? "es-ES" : lang === "zh" ? "zh-CN" : "fr-FR", { month: "short", year: "2-digit" });

function Chip({ actif, onClick, children, couleur = ORANGE, ...rest }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={actif} {...rest}
      className="px-2.5 py-1 rounded-full text-[11.5px] font-medium whitespace-nowrap transition-colors"
      style={{ background: actif ? `${couleur}26` : "rgba(255,255,255,0.04)", color: actif ? couleur : MUTED, border: `1px solid ${actif ? `${couleur}66` : LINE}` }}>
      {children}
    </button>
  );
}

function Badge({ couleur, children, icone: Icone }) {
  return (
    <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-semibold whitespace-nowrap" style={{ background: `${couleur}22`, color: couleur }}>
      {Icone && <Icone size={10} aria-hidden="true" />}{children}
    </span>
  );
}

// Signaux d'une référence sur un canal et un mois
export function signaux(ref, canal, mois) {
  const s = [];
  const px = ref.prix?.[mois]?.[canal];
  const pub = ref.pub?.[canal];
  const enPromo = px?.p != null && ref.regulier != null && px.p < ref.regulier - 0.001;
  const dep = pub?.cur_spend ?? 0, roas = dep > 0 ? (pub.cur_sales || 0) / dep : null;
  const aPubData = canal === "Leroy Merlin";
  if (ref.pf === "1P") return s;
  if (ref.hors_prix) return dep >= MIN_DEP ? ["s_hors_fichier"] : s;
  if (px?.ex && aPubData && dep < 20) s.push("s_exclu_sans_pub");
  if (ref.stock != null && ref.stock <= 0 && dep > 0) s.push("s_rupture");
  else if (ref.stock != null && ref.stock <= 0 && enPromo) s.push("s_promo_rupture");
  if (enPromo && dep >= MIN_DEP && roas != null && roas < SEUIL_ROAS) s.push("s_roas");
  if (aPubData && dep >= MIN_DEP && px?.p == null) s.push("s_hors_op");
  if (px?.p != null && ref.plancher && px.p < ref.plancher - 0.001) s.push("s_plancher");
  return s;
}

export function CatalogueAds({ lang = "fr", canalInitial }) {
  const t = TX[lang] || TX.en;
  const canaux = CAT.canaux;
  const [canal, setCanal] = useState(canaux.includes(canalInitial) ? canalInitial : canaux[0]);
  const [mois, setMois] = useState(CAT.mois[0]);
  const [filtre, setFiltre] = useState("tous");
  const [famille, setFamille] = useState("");
  const [q, setQ] = useState("");
  const [nb, setNb] = useState(20);
  const familles = useMemo(() => [...new Set(CAT.refs.map((r) => r.famille).filter(Boolean))], []);
  const moisPrec = useMemo(() => {
    const d = new Date(CAT.sources.ventes.au + "T12:00:00"); d.setDate(1); d.setMonth(d.getMonth() - 1);
    return d.toISOString().slice(0, 7);
  }, []);

  const lignes = useMemo(() => {
    const n = q.trim().toUpperCase();
    return CAT.refs
      .filter((r) => canal === "Leroy Merlin" || (!r.pf || r.pf === "3P") && !r.hors_prix)
      .map((r) => ({ r, px: r.prix?.[mois]?.[canal], v30: r.ventes?.[canal]?.["30j"] || [0, 0], vp: r.ventes?.[canal]?.[moisPrec] || [0, 0], pub: r.pub?.[canal], sig: signaux(r, canal, mois) }))
      .filter(({ r, px, sig }) =>
        (!famille || r.famille === famille) &&
        (!n || r.sku.toUpperCase().includes(n) || r.nom.toUpperCase().includes(n) || r.produit.toUpperCase().includes(n)) &&
        (filtre === "tous" || (filtre === "1p" && r.pf === "1P") || (filtre === "exclu" && px?.ex) || (filtre === "signaux" && sig.length) || (filtre === "promo" && px?.p != null && px.p < (r.regulier ?? Infinity) - 0.001)))
      .sort((a, b) => b.sig.length - a.sig.length || (b.px?.ex ? 1 : 0) - (a.px?.ex ? 1 : 0) || b.v30[1] - a.v30[1]);
  }, [canal, mois, filtre, famille, q, moisPrec]);

  const k = useMemo(() => {
    let promo = 0, exclu = 0, ca = 0, sig = 0, dep = 0, cad = 0;
    for (const r of CAT.refs) {
      if (canal !== "Leroy Merlin" && (r.pf === "1P" || r.hors_prix)) continue;
      const px = r.prix?.[mois]?.[canal];
      if (px?.p != null && px.p < (r.regulier ?? Infinity) - 0.001) promo++;
      if (px?.ex) exclu++;
      ca += r.ventes?.[canal]?.["30j"]?.[1] || 0;
      if (signaux(r, canal, mois).length) sig++;
      dep += r.pub?.[canal]?.cur_spend || 0; cad += r.pub?.[canal]?.cur_sales || 0;
    }
    return { promo, exclu, ca, sig, dep, roas: dep > 0 ? cad / dep : null };
  }, [canal, mois]);

  const aPub = canal === "Leroy Merlin";
  return (
    <section aria-label={t.titre} data-ads="catalogue">
      <div className="text-[12px] mb-3" style={{ color: MUTED }}>{t.sous}</div>

      <div className="flex flex-wrap gap-1.5 mb-2" role="group" aria-label="Marketplace">
        {canaux.map((c) => <Chip key={c} actif={c === canal} onClick={() => { setCanal(c); if (filtre === "1p") setFiltre("tous"); }} data-canal={c}>{c}</Chip>)}
      </div>
      <div className="flex flex-wrap items-center gap-1.5 mb-3" role="group" aria-label={lang === "en" ? "Month" : "Mois"}>
        {CAT.mois.map((m) => <Chip key={m} actif={m === mois} onClick={() => setMois(m)} couleur={INK}>{nomMois(m, lang)}</Chip>)}
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-3">
        {[
          [t.k_promo, k.promo, null],
          [t.k_exclu, k.exclu, YELLOW],
          [t.k_ventes, eurk(k.ca), null],
          [t.k_pub, aPub ? `${eurk(k.dep)} · ${k.roas != null ? k.roas.toFixed(1) + "x" : "–"}` : t.en_attente, aPub ? null : AMBER],
        ].map(([l, v, c]) => (
          <div key={l} className="rounded-xl px-3 py-2.5" style={{ background: "rgba(255,255,255,0.035)", border: `1px solid ${LINE}` }}>
            <div className="text-[10.5px] uppercase tracking-wider" style={{ color: MUTED }}>{l}</div>
            <div className="text-[17px] font-bold tabular-nums mt-0.5" style={{ color: c || INK }}>{v}</div>
          </div>
        ))}
      </div>

      {!aPub && <div className="flex items-start gap-1.5 mb-3 text-[11.5px]" style={{ color: AMBER }}><AlertTriangle size={12} className="mt-0.5 shrink-0" aria-hidden="true" />{t.attente[canal]}</div>}

      <div className="flex flex-wrap items-center gap-1.5 mb-2">
        <Chip actif={filtre === "tous"} onClick={() => setFiltre("tous")}>{t.tous}</Chip>
        <Chip actif={filtre === "signaux"} onClick={() => setFiltre("signaux")} couleur={RED}>{t.signaux} · {k.sig}</Chip>
        <Chip actif={filtre === "exclu"} onClick={() => setFiltre("exclu")} couleur={YELLOW}>{t.exclu} · {k.exclu}</Chip>
        <Chip actif={filtre === "promo"} onClick={() => setFiltre("promo")} couleur={GREEN}>{t.promo} · {k.promo}</Chip>
        {aPub && <Chip actif={filtre === "1p"} onClick={() => setFiltre("1p")} couleur={VIOLET}>{t.f_1p} · {CAT.refs.filter((r) => r.pf === "1P").length}</Chip>}
      </div>
      <div className="flex flex-wrap gap-2 mb-3">
        <label className="flex items-center gap-1.5 flex-1 min-w-[180px] rounded-lg px-2.5 py-1.5" style={{ background: "rgba(255,255,255,0.04)", border: `1px solid ${LINE}` }}>
          <Search size={13} style={{ color: MUTED }} aria-hidden="true" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t.rech} aria-label={t.rech}
            className="bg-transparent outline-none text-[12.5px] w-full" style={{ color: INK }} />
        </label>
        <select value={famille} onChange={(e) => setFamille(e.target.value)} aria-label={t.famille}
          className="rounded-lg px-2 py-1.5 text-[12px]" style={{ background: "#16140F", color: INK, border: `1px solid ${LINE}` }}>
          <option value="">{t.famille}</option>
          {familles.map((f) => <option key={f} value={f}>{f}</option>)}
        </select>
      </div>

      <div className="rounded-xl overflow-hidden" style={{ border: `1px solid ${LINE}` }}>
        <div className="hidden md:grid text-[10.5px] uppercase tracking-wider px-3 py-2" style={{ gridTemplateColumns: "minmax(0,2.2fr) 1.2fr 1.1fr 1.4fr minmax(0,1.3fr)", color: MUTED, background: "rgba(255,255,255,0.03)" }}>
          <span>{lang === "en" ? "Reference" : "Référence"}</span><span>{t.prix_op} · {nomMois(mois, lang)}</span><span>{t.ventes}</span><span>{t.pub} {canal}</span><span>{t.signaux}</span>
        </div>
        {lignes.length === 0 && <div className="px-3 py-6 text-center text-[12px]" style={{ color: FAINT }}>{t.vide}</div>}
        {lignes.slice(0, nb).map(({ r, px, v30, vp, pub, sig }) => {
          const roasCur = pub?.cur_spend > 0 ? pub.cur_sales / pub.cur_spend : null;
          const roasCum = pub?.spend > 0 ? pub.sales / pub.spend : null;
          return (
            <div key={r.sku} className="grid gap-x-3 gap-y-1.5 px-3 py-2.5 grid-cols-2 md:items-center" data-sku={r.sku}
              style={{ gridTemplateColumns: undefined, borderTop: `1px solid ${LINE}`, background: px?.ex ? "rgba(250,204,21,0.05)" : undefined }}>
              <div className="col-span-2 md:col-span-1 min-w-0 md:[grid-column:1]">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span className="text-[12.5px] font-semibold truncate">{r.nom}</span>
                  {px?.ex && <Badge couleur={YELLOW} icone={Star}>{t.exclu}</Badge>}
                  {r.pf === "1P" && <Badge couleur={VIOLET}>{t.b_1p}</Badge>}
                  {r.hors_prix && <Badge couleur={MUTED}>{t.b_hors}</Badge>}
                </div>
                <div className="text-[10.5px] truncate" style={{ color: FAINT }} title={r.titre || undefined}>{r.titre ? r.titre : r.sku}{r.famille ? ` · ${r.famille}` : ""}{r.stock != null ? ` · ${t.stock} ${r.stock.toLocaleString("fr-FR")}` : ""}</div>
              </div>
              <div className="text-[12px]">
                {px?.p != null ? (
                  <>
                    <span className="font-semibold tabular-nums" style={{ color: px.p < (r.regulier ?? Infinity) - 0.001 ? GREEN : INK }}>{eur(px.p, 2)}</span>
                    {px.b != null && px.b !== px.p && <span className="ml-1.5 line-through tabular-nums text-[11px]" style={{ color: FAINT }}>{eur(px.b, 2)}</span>}
                    {px.r != null && px.r < 0 && <span className="ml-1.5 text-[11px] tabular-nums whitespace-nowrap" style={{ color: GREEN }}>{Math.round(px.r * 100)} %</span>}
                  </>
                ) : r.pf === "1P" ? <span className="text-[11px]" style={{ color: FAINT }}>{t.pas_prix_1p}</span>
                  : r.hors_prix ? <span className="text-[11px]" style={{ color: FAINT }}>–</span>
                  : <span className="text-[11px]" style={{ color: FAINT }}>{px?.ex ? t.exclu : t.pas_prix} · {eur(r.regulier, 2)}</span>}
              </div>
              <div className="text-[12px] tabular-nums">
                {r.pf === "1P" || r.hors_prix ? <span style={{ color: FAINT }}>–</span> : <><span className="font-semibold">{v30[0]} {t.unites}</span> <span style={{ color: MUTED }}>· {eurk(v30[1])}</span></>}
                <div className="text-[10.5px]" style={{ color: FAINT }}>{r.meme_que ? `= ${r.meme_que}` : r.pf === "1P" ? (lang === "en" ? "sold by Leroy Merlin" : "vendu par Leroy Merlin") : `${nomMois(moisPrec, lang)} : ${vp[0]} ${t.unites}`}</div>
              </div>
              <div className="text-[12px] tabular-nums">
                {!aPub ? <span className="text-[11px]" style={{ color: AMBER }}>{t.en_attente}</span>
                  : !pub || !(pub.cur_spend > 0) ? <span className="text-[11px]" style={{ color: FAINT }}>{t.pub_aucune}{roasCum != null ? ` · ${t.cumul} ${eurk(pub.spend)}` : ""}</span>
                  : <>
                      <span className="font-semibold">{eurk(pub.cur_spend)}</span>
                      <span className="ml-1.5" style={{ color: roasCur >= 8 ? GREEN : roasCur >= SEUIL_ROAS ? AMBER : RED }}>{roasCur.toFixed(1)}x</span>
                      <div className="text-[10.5px]" style={{ color: FAINT }}>{t.cumul} {eurk(pub.spend)} · {roasCum != null ? roasCum.toFixed(1) + "x" : "–"}</div>
                    </>}
              </div>
              <div className="flex flex-wrap gap-1 col-span-2 md:col-span-1">
                {sig.map((s) => <Badge key={s} couleur={s === "s_exclu_sans_pub" ? YELLOW : s === "s_plancher" ? AMBER : RED} icone={s === "s_exclu_sans_pub" ? Sparkles : AlertTriangle}>{t[s]}</Badge>)}
              </div>
            </div>
          );
        })}
      </div>
      {lignes.length > nb && (
        <button type="button" onClick={() => setNb(nb + 30)} className="w-full mt-2 py-2 rounded-lg text-[12px] font-medium" style={{ background: "rgba(255,255,255,0.04)", color: INK, border: `1px solid ${LINE}` }} data-ads="catalogue-plus">
          {lang === "en" ? `Show more (${lignes.length - nb} left)` : `Afficher plus (${lignes.length - nb} restantes)`}
        </button>
      )}
      <style>{`@media (min-width: 768px) { [data-ads="catalogue"] [data-sku] { grid-template-columns: minmax(0,2.2fr) 1.2fr 1.1fr 1.4fr minmax(0,1.3fr) !important; } }`}</style>
      <div className="text-[10.5px] mt-2 leading-snug" style={{ color: FAINT }}>{t.regle}</div>
      <div className="text-[10.5px] mt-1 leading-snug" style={{ color: FAINT }} data-ads="catalogue-sources">{t.sources(CAT.sources)}</div>
    </section>
  );
}
