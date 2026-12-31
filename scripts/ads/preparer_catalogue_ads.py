"""Prépare data/ads/catalogue_ads.json : une ligne par référence du fichier « Prix Promo OP »,
avec, pour Leroy Merlin, Amazon et Cdiscount :
  - le prix OP validé par l'équipe (mois DEC 26, JAN 27, FEV 27 ...), le prix barré, la remise,
    et l'exclusivité (cellule surlignée en jaune, légende « EXCLU » en S3 de chaque onglet mensuel) ;
  - les ventes Shopify (shopify_extension.json, par mois) ;
  - la pub par produit quand la régie la fournit (Leroy Merlin : rapports Sponsored Products).

Usage : python3 -I scripts/ads/preparer_catalogue_ads.py <Prix Promo OP _.xlsx>
"""
import json, re, sys, os, datetime
from collections import defaultdict
import openpyxl
from openpyxl.utils import column_index_from_string as ci

RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SORTIE = os.path.join(RACINE, "data", "ads", "catalogue_ads.json")

CANAUX = {"Leroy Merlin": "Y", "Amazon FR": "V", "Cdiscount": "AH"}  # colonne « Prix promo » ; +1 barré, +2 remise
ONGLETS = {"JAN 27": "2027-01", "FEV 27": "2027-02", "MAR 27": "2027-03", "AVR 27": "2027-04",
           "MAI 27": "2027-05", "JUIN 27": "2027-06", "JUIL 27": "2027-07", "AOUT 27": "2027-08", "SEPT 27": "2027-09",
           "OCT 27": "2027-10", "NOV 27": "2027-11", "DEC 27": "2027-12"}
JAUNE = "FFFFFF00"


def num(v):
    return round(float(v), 2) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


NOMS_CANAL = {"Leroy Merlin": ["Leroy Merlin"], "Amazon FR": ["Amazon"], "Cdiscount": ["Cdiscount"]}


def colonnes(v):
    """Positions des colonnes, détectées dans chaque onglet (la mise en page varie d'un mois à l'autre)."""
    entete = {str(c.value).strip(): c.column for c in v[5] if c.value}
    col = {k: entete.get(k) for k in ("SKU", "Gamme", "Stock", "Régulier", "Plancher")}
    canaux_l6 = sorted((c.column, str(c.value).strip()) for c in v[6] if c.value and c.column > (col["Plancher"] or 0))
    for canal, noms in NOMS_CANAL.items():
        for i, (k, nom) in enumerate(canaux_l6):
            if nom in noms:
                fin = canaux_l6[i + 1][0] if i + 1 < len(canaux_l6) else k + 4
                bloc = {str(v.cell(7, j).value or "").strip(): j for j in range(k, fin)}
                col[canal] = (bloc.get("Prix promo"), bloc.get("Prix barré"), bloc.get("Remise"))
                break
    return col


def lire_prix(chemin):
    wbv = openpyxl.load_workbook(chemin, data_only=True)
    wbf = openpyxl.load_workbook(chemin)
    refs, ordre, mois_ok = {}, [], []
    for onglet, mois in ONGLETS.items():
        if onglet not in wbv.sheetnames or wbv[onglet].sheet_state != "visible":
            continue
        v, f = wbv[onglet], wbf[onglet]
        col = colonnes(v)
        cs, cg = col["SKU"] or 1, col["Gamme"]
        famille, saisis = None, 0
        for r in range(8, v.max_row + 1):
            a = v.cell(r, cs).value
            reg = v.cell(r, col["Régulier"]).value if col["Régulier"] else None
            if reg is None:
                sec = next((x.value for x in v[r][:6] if isinstance(x.value, str) and "·" in x.value and "réf" in x.value), None)
                if sec:
                    famille = sec.split("·")[0].strip().capitalize()
                    continue
            if not isinstance(a, str) or not a.strip() or not isinstance(reg, (int, float)):
                continue
            sku = a.strip()
            ref = refs.get(sku)
            if ref is None:
                g = v.cell(r, cg).value if cg else None
                ref = refs[sku] = {"sku": sku, "nom": g.strip() if isinstance(g, str) else sku, "famille": famille,
                                   "regulier": num(reg), "plancher": num(v.cell(r, col["Plancher"]).value) if col["Plancher"] else None,
                                   "stock": num(v.cell(r, col["Stock"]).value) if col["Stock"] else None, "prix": {}}
                ordre.append(sku)
            for canal in CANAUX:
                cp, cb, cr = col.get(canal) or (None, None, None)
                if not cp:
                    continue
                p = num(v.cell(r, cp).value)
                cell = f.cell(r, cp)
                ex = bool(cell.fill and cell.fill.fill_type and cell.fill.fgColor.rgb == JAUNE)
                if p is None and not ex:
                    continue
                saisis += p is not None
                b = num(v.cell(r, cb).value) if cb else None
                rem = num(v.cell(r, cr).value) if cr else None
                ref["prix"].setdefault(mois, {})[canal] = {k2: v2 for k2, v2 in
                                                           {"p": p, "b": b, "r": rem, "ex": ex or None}.items() if v2 is not None}
        if saisis:
            mois_ok.append(mois)
    return [refs[s] for s in ordre], mois_ok


def table_app():
    src = open(os.path.join(RACINE, "App.jsx"), encoding="utf8").read()
    abc = json.loads(re.search(r"^const ABC_BY_SKU = (.*);[ \t]*$", src, re.M).group(1))
    codes = {str(c).upper(): n for c, n, *_ in abc}
    meta = json.load(open(os.path.join(RACINE, "data", "produits_meta.json"), encoding="utf8"))
    for c, n in (meta.get("skus") or {}).items():
        codes[c.upper()] = n
    return codes


def produit_de(sku, nom, codes):
    """Nom de produit de l'application (celui des ventes Shopify) pour un SKU du fichier prix."""
    s = sku.upper()
    for cand in (s, re.sub(r"-FLM$", "", s), re.sub(r"-B$", "", s)):
        if cand in codes:
            n = codes[cand]
            if cand != s and s.endswith("-B") and "NOIR" not in n:
                n += " NOIR"
            return n
    # repli : nom de la gamme du fichier (« ARIA WHITE 1500W » -> « ARIA 1500W »)
    n = re.sub(r"\b(WHITE|BLANC)\b", "", nom.upper()).replace("BLACK", "NOIR")
    return re.sub(r"\s+", " ", n).strip()


def cle(nom, sku=""):
    """Clé de rapprochement : modèle + puissance(s) + noir, insensible à l'ordre et au blanc."""
    n = nom.upper().replace("BLACK", "NOIR").replace("WHITE", "")
    if re.search(r"(BLACK|NOIR)", sku.upper()) and "NOIR" not in n:
        n += " NOIR"
    n = re.sub(r"(\d{3,4})\s*W", r"\1W", n)
    mots = re.findall(r"[A-Z]+|\d{3,4}W", n)
    modele = next((m for m in mots if len(m) > 2 and m not in {"NOIR", "BLANC", "CONNECT", "CO", "PDC", "DESHUM", "RADIATEUR", "THOMSON"}), "")
    w = sorted(set(re.findall(r"\d{3,4}W", n)))
    var = [x for x in ("VERTICAL", "PLINTHE") if x in n]
    return (modele, tuple(w), "NOIR" in n, tuple(var))


def cle_lm(titre, gamme, modeles=()):
    t = titre.upper().replace("NOIRE", "NOIR").replace("É", "E").replace("ORPHEE", "ORPHE")
    trouve = next((m for m in modeles if re.search(r"\b" + m + r"\b", t)), None)
    w = sorted(set(re.findall(r"(\d{3,4})\s*W\b", t)))
    plus = re.search(r"(\d{3})\s*\+\s*(\d{3,4})\s*W", t)
    if plus:
        w = sorted({plus.group(1), plus.group(2)})
    var = [x for x in ("VERTICAL", "PLINTHE") if x in t]
    modele = trouve or ((gamme or "").upper().split()[0] if gamme else "")
    return (modele, tuple(x + "W" for x in w), " NOIR" in t, tuple(var))


def ventes(produits_app):
    ext = json.load(open(os.path.join(RACINE, "shopify_extension.json"), encoding="utf8"))
    prods = [p[0] for p in ext["produits"]]
    mps = ext["mp"]
    au = ext["boutiques"]["marketplaces"]["au"]
    v = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0.0])))
    fin = datetime.date.fromisoformat(au)
    d30 = (fin - datetime.timedelta(days=29)).isoformat()
    for d, im, ip, ic, n, c, *_ in ext["lignes"]:
        mp = mps[im]
        if mp not in CANAUX:
            continue
        p = prods[ip]
        if p not in produits_app:
            continue
        for k in (d[:7], "30j" if d >= d30 else None):
            if k:
                x = v[p][mp][k]
                x[0] += n
                x[1] += c
    return v, au, d30


def main():
    chemin = sys.argv[1]
    refs, mois_ok = lire_prix(chemin)
    codes = table_app()
    for r in refs:
        r["produit"] = produit_de(r["sku"], r["nom"], codes)
    produits_app = {r["produit"] for r in refs}
    v, au_ventes, d30 = ventes(produits_app)

    lm = json.load(open(os.path.join(RACINE, "data", "ads", "leroy_merlin_fr.json"), encoding="utf8"))
    par_cle, par_modele = defaultdict(list), defaultdict(list)
    for r in refs:
        k = cle(r["produit"], r["sku"])
        par_cle[k].append(r)
        par_modele[(k[0], k[2])].append((k, r))
    modeles = sorted({k[0] for k in par_cle if k[0]}, key=len, reverse=True)
    rattaches, non_rattaches = 0, []
    pub = defaultdict(lambda: {"spend": 0.0, "sales": 0.0, "clicks": 0, "conv": 0, "cur_spend": 0.0, "cur_sales": 0.0})
    refs_1p, hors_prix = [], []
    for p in lm["produits"]:
        if p["pf"] == "1P":  # gammes revendeur (Lucca, Lara, Odyssée, Vic) : lignes à part, jamais mêlées au 3P
            t = p["produit"].upper().replace("É", "E")
            w = re.search(r"(\d{3,4})\s*W", t)
            var = next((x for x in ("VERTICAL", "PLINTHE", "HORIZONTAL") if x in t), "")
            nom = " ".join(x for x in ((p.get("gamme") or "").upper(), w and w.group(1) + "W", var.lower()) if x)
            refs_1p.append({"sku": f"LM-{p['id']}", "nom": nom, "famille": "Leroy Merlin 1P", "pf": "1P", "regulier": None,
                            "plancher": None, "stock": None, "produit": nom, "titre": p["produit"], "ventes": {},
                            "pub": {"Leroy Merlin": {"spend": round(p["spend"], 2), "sales": round(p["sales"], 2), "clicks": p["clicks"], "conv": p["conv"],
                                                     "cur_spend": round(p.get("nov_spend", 0.0), 2), "cur_sales": round(p.get("nov_sales", 0.0), 2)}}})
            continue
        k = cle_lm(p["produit"], p.get("gamme"), modeles)
        cibles = par_cle.get(k) or []
        if not cibles:  # puissance absente d'un côté (CALISTA, FIFTY, déshumidificateurs) : modèle + couleur, si unique
            cand = [r for kk, r in par_modele.get((k[0], k[2]), []) if not kk[1] or not k[1]]
            prods = {r["produit"] for r in cand}
            if len(prods) == 1:
                cibles = cand
        if not cibles:
            non_rattaches.append(p["produit"][:80])
            hors_prix.append(p)
            continue
        rattaches += 1
        prod = cibles[0]["produit"]
        x = pub[prod]
        x["spend"] += p["spend"]; x["sales"] += p["sales"]; x["clicks"] += p["clicks"]; x["conv"] += p["conv"]
        x["cur_spend"] += p.get("nov_spend", 0.0); x["cur_sales"] += p.get("nov_sales", 0.0)

    vus, premier = set(), {}
    for r in refs:
        if r["produit"] in premier:  # même produit Shopify que une autre référence : ventes comptées une fois
            r["ventes"], r["meme_que"] = {}, premier[r["produit"]]
            continue
        premier[r["produit"]] = r["sku"]
        vv = v.get(r["produit"], {})
        r["ventes"] = {mp: {k: [q, round(c, 2)] for k, (q, c) in d.items()} for mp, d in vv.items()}
        if r["produit"] in pub and r["produit"] not in vus:  # pub comptée une seule fois par produit
            x = pub[r["produit"]]
            r["pub"] = {"Leroy Merlin": {k: round(val, 2) for k, val in x.items()}}
            vus.add(r["produit"])
        if not r["prix"]:
            del r["prix"]

    # produits 3P en pub chez Leroy Merlin mais absents du fichier prix : lignes « hors fichier prix »
    refs_hors = []
    for p in hors_prix:
        g = (p.get("gamme") or "").upper()
        t = p["produit"].upper()
        if g in ("AIR", "") or len(g) > 15:
            m = re.search(r"-\s*([A-Z]{3,})", t) or re.search(r"\b(?:BESTHERM|THOMSON|HOM'Y)\s+([A-Z]{3,})", t)
            g = m.group(1) if m else ""
        w = sorted(set(re.findall(r"(\d{3,4})\s*(?:\+|W)", t)), key=int)
        nom = " ".join(x for x in (g, "+".join(w) + "W" if w else "", "noir" if " NOIR" in t else "") if x) if g else p["produit"][:48]
        refs_hors.append({"sku": f"LM-{p['id']}", "nom": nom, "famille": "Hors fichier prix", "pf": "3P", "hors_prix": True, "regulier": None,
                          "plancher": None, "stock": None, "produit": nom, "titre": p["produit"], "ventes": {},
                          "pub": {"Leroy Merlin": {"spend": round(p["spend"], 2), "sales": round(p["sales"], 2), "clicks": p["clicks"], "conv": p["conv"],
                                                   "cur_spend": round(p.get("nov_spend", 0.0), 2), "cur_sales": round(p.get("nov_sales", 0.0), 2)}}})
    campagne = next((b for b in lm.get("budgets", []) if b.get("statut") == "En cours"), None)
    sortie = {
        "schema": 1,
        "prepare_le": datetime.date.today().isoformat(),
        "canaux": list(CANAUX),
        "mois": mois_ok,
        "sources": {
            "prix": {"fichier": os.path.basename(chemin), "note": "Fichier « Prix Promo OP » (SharePoint ON LINE SALES/2027) : prix promo par canal ; cellule jaune = sélection proposée en exclu"},
            "ventes": {"au": au_ventes, "depuis_30j": d30, "note": "Shopify (flux Shopping Feed), CA HT"},
            "pub": {
                "Leroy Merlin": {"au": lm["donnees_au"], "campagne": campagne and campagne["campagne"], "debut": campagne and campagne["debut"],
                                  "note": "Rapports Sponsored Products Leroy Merlin : 3P rattaché aux références du fichier prix, 1P (revendeur) en lignes séparées"},
                "Amazon FR": {"au": None, "note": "En attente de l'accès API Amazon Ads"},
                "Cdiscount": {"au": None, "note": "Pas de donnée pub par produit : export Octopia nécessaire"},
            },
        },
        "refs": refs + sorted(refs_hors, key=lambda r: -r["pub"]["Leroy Merlin"]["spend"]) + sorted(refs_1p, key=lambda r: -r["pub"]["Leroy Merlin"]["spend"]),
        "controle": {"produits_pub_lm": len(lm["produits"]), "rattaches": rattaches, "non_rattaches": non_rattaches},
    }
    with open(SORTIE, "w", encoding="utf8") as fh:
        json.dump(sortie, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(refs)} références + {len(refs_1p)} lignes 1P, mois {mois_ok}, pub LM rattachée {rattaches}/{len(lm['produits'])}")
    print("Non rattachés :", *non_rattaches[:40], sep="\n  ")
    sans = [r["sku"] + " " + r["produit"] for r in refs if not r["ventes"]]
    print(f"Références sans vente Shopify ({len(sans)}) :", ", ".join(sans[:60]))


if __name__ == "__main__":
    main()
