#!/usr/bin/env python3
"""Complète data/ads/leroy_merlin_fr.json avec des rapports plus récents, sans tout recalculer.

À utiliser quand les anciens rapports ne sont plus téléchargeables (liens expirés ou protégés) :
le fichier existant est gardé jusqu'à sa date « donnees_au », et seuls les jours suivants sont ajoutés.

Règles :
  - campagne déjà présente dans le fichier : on n'ajoute que les jours postérieurs à donnees_au
    (statistiques quotidiennes des rapports). Les jours sans détail quotidien sont repris du total
    hebdomadaire de l'historique (« past_statistics ») : ils comptent dans le mensuel, pas dans le
    détail par jour ni par produit (montant signalé dans « non_detaille ») ;
  - campagne nouvelle : tous ses jours et produits sont ajoutés (rapport mensuel pour les mois
    couverts, rapports hebdomadaires pour le mois en cours) ;
  - produits et mots-clés : rapports dont toute la période est postérieure à donnees_au, et tous les
    rapports des campagnes nouvelles. Les mots-clés hors du top 40 de l'ancien fichier repartent de 0 ;
  - contrôle : dépense 2026 par 3P / 1P = somme des cumuls officiels de chaque campagne 2026
    (onglet overall_statistics du rapport le plus récent), à 5 € près. Sinon rien n'est écrit.

Usage :
  python3 scripts/ads/completer_sp_leroy_merlin.py <dossier_rapports> [--ecrire]
"""
import argparse, datetime as dt, json, os, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(__file__))
from preparer_sp_leroy_merlin import NUM, SORTIE, categorie, d, gamme, lire_rapports, marque, num, r2  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dossier")
    ap.add_argument("--base", default=SORTIE)
    ap.add_argument("--ecrire", action="store_true")
    a = ap.parse_args()

    B = json.load(open(a.base, encoding="utf-8"))
    au = dt.date.fromisoformat(B["donnees_au"])
    connues = {c for c, _ in B["campagnes"]}
    R = lire_rapports(a.dossier)
    if not R:
        sys.exit("Aucun rapport Sponsored Products Leroy Merlin France dans ce dossier.")
    nouvelles = {r["campagne"] for r in R} - connues
    print("Campagnes nouvelles :", ", ".join(sorted(nouvelles)) or "aucune")

    # ---- jours ajoutés (par campagne, sans doublon)
    jours = {}  # (campagne, date) -> (pf, valeurs)
    for r in R:
        for j in r["jours"]:
            jour = d(j["Date"])
            if r["campagne"] in nouvelles or jour > au:
                jours[(r["campagne"], jour)] = (r["pf"], num(j))

    # ---- jours sans détail : semaines entières de l'historique hebdomadaire, après donnees_au, non couvertes
    non_detaille = defaultdict(lambda: dict.fromkeys(NUM, 0.0))  # (mois, pf)
    for camp in connues & {r["campagne"] for r in R}:
        hs = [r for r in R if r["campagne"] == camp and r["semaine"]]
        if not hs:
            continue
        dernier = max(hs, key=lambda r: r["fin"])
        for p in dernier["passe"]:
            debut = d(p["Semaine"])
            sem = [debut + dt.timedelta(days=i) for i in range(7)]
            if sem[0] <= au or any((camp, x) in jours for x in sem):
                continue
            v = num(p)
            if v["spend"] == 0 and v["sales"] == 0:
                continue
            for k in NUM:
                non_detaille[(debut.strftime("%Y-%m"), dernier["pf"])][k] += v[k]

    # ---- mensuel
    mens = {(m["mois"], m["pf"]): {k: m[k] or 0.0 for k in NUM} for m in B["mensuel"]}
    for (camp, jour), (pf, v) in jours.items():
        e = mens.setdefault((jour.strftime("%Y-%m"), pf), dict.fromkeys(NUM, 0.0))
        for k in NUM:
            e[k] += v[k]
    for cle, v in non_detaille.items():
        e = mens.setdefault(cle, dict.fromkeys(NUM, 0.0))
        for k in NUM:
            e[k] += v[k]
    mensuel = [{"mois": m, "pf": pf, **{k: r2(v[k]) for k in NUM}} for (m, pf), v in sorted(mens.items())]

    # ---- contrôle : cumuls officiels des campagnes 2026
    ok = True
    for pf in ("3P", "1P"):
        attendu = 0.0
        for camp in {r["campagne"] for r in R if r["pf"] == pf and "2026" in r["campagne"]}:
            dernier = max((r for r in R if r["campagne"] == camp), key=lambda r: r["fin"])
            attendu += float(dernier["global"]["Budget dépensé (€)"])
        calc = sum(x["spend"] for x in mensuel if x["pf"] == pf and x["mois"] >= "2026")
        print(f"{pf} : dépense 2026 recalculée {calc:,.2f} € · cumuls officiels {attendu:,.2f} € · écart {calc - attendu:+.2f} €")
        if attendu and abs(calc - attendu) > max(5.0, attendu * 1e-4):
            ok = False
    if not ok:
        sys.exit("ÉCART : rien n'est écrit.")

    # ---- rapports retenus pour produits / mots-clés / catégories
    mens_nouv = {(r["campagne"], r["debut"].strftime("%Y-%m")) for r in R if not r["semaine"] and r["campagne"] in nouvelles}
    retenus = []
    for r in R:
        if r["campagne"] in nouvelles:
            if r["semaine"] and (r["campagne"], r["debut"].strftime("%Y-%m")) in mens_nouv:
                continue  # semaine déjà comptée par le rapport mensuel de la campagne
            retenus.append(r)
        elif r["debut"] > au:
            retenus.append(r)
    mois_partiel = max(r["fin"] for r in R).strftime("%Y-%m")

    # ---- produits
    meme_mois = B.get("mois_partiel") == mois_partiel  # « mois en cours » : on garde les semaines déjà comptées du même mois
    prod = {p["id"]: dict(p, nov_spend=p.get("nov_spend", 0.0) if meme_mois else 0.0, nov_sales=p.get("nov_sales", 0.0) if meme_mois else 0.0) for p in B["produits"]}
    pm = {(x["id"], x["mois"]): {"spend": x["spend"], "sales": x["sales"]} for x in B["produits_mois"]}
    cat = {(c["mois"], c["categorie"]): {k: c.get(k) or 0.0 for k in ("spend", "sales", "clicks", "conv")} for c in B["categories"]}
    kw = {k["mot_cle"]: {c: k.get(c) or 0.0 for c in ("spend", "sales", "clicks", "conv")} for k in B["mots_cles"]}
    kw_res = dict(B["mots_cles_resume"])
    for r in retenus:
        m = r["debut"].strftime("%Y-%m")
        for p in r["produits"]:
            pid = str(p["Identifiant"]); v = num(p)
            e = prod.setdefault(pid, {"id": pid, "produit": p["Nom du produit"], "pf": r["pf"], **dict.fromkeys(NUM, 0.0), "nov_spend": 0.0, "nov_sales": 0.0})
            e["produit"] = p["Nom du produit"]
            for k in NUM:
                e[k] = (e.get(k) or 0.0) + v[k]
            if m == mois_partiel:
                e["nov_spend"] += v["spend"]; e["nov_sales"] += v["sales"]
            x = pm.setdefault((pid, m), {"spend": 0.0, "sales": 0.0}); x["spend"] += v["spend"]; x["sales"] += v["sales"]
            c = cat.setdefault((m, categorie(p["Nom du produit"])), dict.fromkeys(("spend", "sales", "clicks", "conv"), 0.0))
            for k in c:
                c[k] += v[k]
        for p in r["mots_cles"]:
            v = num(p); e = kw.setdefault(str(p["Mot clé"]), dict.fromkeys(("spend", "sales", "clicks", "conv"), 0.0))
            for k in e:
                e[k] += v[k]
            kw_res["spend"] = (kw_res.get("spend") or 0) + v["spend"]
            if v["conv"] == 0:
                kw_res["spend_sans_conv"] = (kw_res.get("spend_sans_conv") or 0) + v["spend"]
    for e in prod.values():
        e["categorie"] = categorie(e["produit"]); e["marque"] = marque(e["produit"]); e["gamme"] = gamme(e["produit"])
    produits = sorted(prod.values(), key=lambda e: -(e["spend"] or 0))
    top = {e["id"] for e in produits[:15]}
    produits = [{k: (r2(v) if isinstance(v, float) else v) for k, v in e.items()} for e in produits]
    produits_mois = [{"id": pid, "mois": m, "spend": r2(v["spend"]), "sales": r2(v["sales"])} for (pid, m), v in sorted(pm.items()) if pid in top]
    categories = [{"mois": m, "categorie": c, **{k: r2(v[k]) for k in v}} for (m, c), v in sorted(cat.items())]
    kw_tri = sorted(kw.items(), key=lambda x: -x[1]["spend"])
    mots_cles = [{"mot_cle": k, **{c: r2(v[c]) for c in v}} for k, v in kw_tri[:40]]
    kw_res = {"spend": r2(kw_res["spend"]), "spend_sans_conv": r2(kw_res["spend_sans_conv"]), "n": max(kw_res.get("n", 0), len(kw)), "n_sans_conv": kw_res.get("n_sans_conv")}

    # ---- quotidien
    q = {row[0]: {"spend": row[1] or 0.0, "sales": row[2] or 0.0, "clicks": row[3] or 0, "conv": row[4] or 0} for row in B["quotidien"]}
    for (camp, jour), (pf, v) in jours.items():
        e = q.setdefault(jour.isoformat(), {"spend": 0.0, "sales": 0.0, "clicks": 0, "conv": 0})
        for k in e:
            e[k] += v[k]
    quotidien = [[j, r2(v["spend"]), r2(v["sales"]), int(v["clicks"]), int(v["conv"])] for j, v in sorted(q.items())]

    # ---- budgets : campagnes 2026, la plus récente de chaque plateforme en premier
    budgets = []
    for camp in {r["campagne"] for r in R if "2026" in r["campagne"]}:
        dernier = max((r for r in R if r["campagne"] == camp), key=lambda r: r["fin"])
        budgets.append({"pf": dernier["pf"], "campagne": camp, "budget": dernier["budget"], "depense": r2(float(dernier["global"]["Budget dépensé (€)"])),
                        "au": dernier["fin"].isoformat(), "debut": dernier["debut_campagne"], "statut": dernier["statut"]})
    actives = lambda b: (b["budget"] or 0) - (b["depense"] or 0) > 1
    budgets.sort(key=lambda b: (b["pf"] != "3P", not actives(b), b["campagne"]))

    nd = [{"mois": m, "pf": pf, **{k: r2(v[k]) for k in NUM}} for (m, pf), v in sorted(non_detaille.items())]
    fin = max(r["fin"] for r in R).isoformat()
    sortie = dict(B)
    sortie.update({
        "donnees_au": fin, "prepare_le": dt.date.today().isoformat(), "mois_partiel": mois_partiel if fin[8:10] != "31" else None,
        "campagnes": sorted({tuple(c) for c in B["campagnes"]} | {(r["campagne"], r["pf"]) for r in R}),
        "budgets": budgets, "rallonge": None if any(b["campagne"] in nouvelles for b in budgets) else B.get("rallonge"),
        "mensuel": mensuel, "categories": categories, "produits": produits, "produits_mois": produits_mois,
        "quotidien": quotidien, "mots_cles": mots_cles, "mots_cles_resume": kw_res, "non_detaille": nd,
    })
    for b in budgets:
        print(f"  {b['pf']} {b['campagne']} : {b['depense']:,.2f} / {b['budget']:,.0f} € au {b['au']} ({b['statut']})")
    for x in nd:
        print(f"  sans détail quotidien ni produit : {x['mois']} {x['pf']} {x['spend']:,.2f} € dépensés, {x['sales']:,.2f} € de CA")
    print(f"{len(mensuel)} lignes mensuelles · {len(produits)} produits · {len(quotidien)} jours · données au {fin}")
    if a.ecrire:
        with open(a.base, "w", encoding="utf-8") as fh:
            json.dump(sortie, fh, ensure_ascii=False, separators=(",", ":"))
        print("écrit :", os.path.normpath(a.base))


if __name__ == "__main__":
    main()
