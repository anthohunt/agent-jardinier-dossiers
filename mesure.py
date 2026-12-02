#!/usr/bin/env python3
"""Les indicateurs du jardinier (validés par l'utilisateur le 02/12/2026), mesurés par programme sur le dépôt, jamais
déclarés par l'agent :

  1. Défauts du graphe = liens cassés + dossiers isolés + liens non réciproques. Objectif 0.
     - lien cassé : [[cible]] (en-tête, texte ou relation) introuvable dans le dépôt (ni dossier, ni autre fichier) ;
       un lien écrit dans du `code` (exemple de format) ne compte pas ;
     - isolé : dossier ouvert (pas une redirection) relié à aucun autre, ni en sortie ni en entrée ;
     - non réciproque : A cite B sans que B cite A (liens), ou A porte une relation vers B sans relation de B vers A.
  2. Relations vagues = part des relations « lié à » et « avec » parmi toutes les relations typées. Objectif ≤ 10 %.
  3. Erreurs de l'ontologie = sur 20 relations ou alias tirés au hasard (graine = date du passage), ceux que le
     vérificateur indépendant juge faux. Objectif 0. Ce programme fait le tirage ; le vérificateur rend le compte.
  En plus, pour le contrôle : les miroirs (même verbe à sens unique des deux côtés, « nettoie » ↔ « nettoie »).

Commandes :
  mesure.py indicateurs DEPOT                      → JSON {defauts, vagues, miroirs}
  mesure.py tirage DEPOT SORTIE.json [--graine J] [--n 20]
  mesure.py historique DEPOT_GIT NUITS_DIR         → JSON [{date, defauts, vagues}] : état du dépôt après chaque passage
  mesure.py erreurs VERIFICATION.json              → nombre d'erreurs relevées dans le tirage (ou rien si pas de verdict)
  mesure.py noter DEPOT HISTO.json J RAPPORTS_DIR   → ajoute le passage J à l'historique (1 et 2), et l'indicateur 3
                                                     des passages dont le vérificateur a rendu son verdict depuis
"""
import glob, json, os, random, re, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jardinier as J  # noqa: E402

RE_REL = re.compile(r"^\s*(.*?)\s*\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]\s*$")
VAGUES = ("lié à", "avec")
OBJECTIFS = {"defauts": 0, "vagues": 0.10, "erreurs": 0}
PREFIXES_ENTITES = ("personne_", "org_", "lieu_", "machine_", "outil_")


def relations_de(d):
    """[(verbe, cible)] de l'en-tête « relations » d'un dossier chargé par jardinier.charger."""
    out = []
    for r in J.en_liste(d["fm"].get("relations")):
        m = RE_REL.match(str(r))
        if m:
            out.append((re.sub(r"\s+", " ", m.group(1).strip().lower()) or "lié à", m.group(2).strip()))
    return out


def vocabulaire(depot):
    p = os.path.join(depot, "scripts", "ontologie", "relations.json")
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return {"synonymes": {}, "inverses": {}, "symetriques": list(VAGUES)}


def indicateurs(depot):
    D, autres, redir, _ = J.charger(depot)
    R = J.Resolveur(D, autres, redir)
    rel = {s: relations_de(d) for s, d in D.items()}
    casses, sortants = [], {s: set() for s in D}
    for s, d in D.items():
        for c in set(d["liens_entete"]) | set(d["liens_corps"]) | {c for _, c in rel[s]}:
            c = c.strip()
            if not c:
                continue
            if not R.valide(c):
                casses.append([s, c])
            elif c in D and c != s:
                sortants[s].add(c)
    entrants = {s: set() for s in D}
    for s, cs in sortants.items():
        for c in cs:
            entrants[c].add(s)
    isoles = sorted(s for s, d in D.items() if d["status"] != "redirect" and not sortants[s] and not entrants[s])
    non_rec = sorted([c, s] for s, cs in sortants.items() for c in cs if s not in sortants[c])
    rel_vers = {s: {c for _, c in L} for s, L in rel.items()}
    non_rec += sorted([c, s] for s, L in rel.items() for _, c in L if c in D and c != s and s not in rel_vers[c])
    non_rec = [list(x) for x in sorted({tuple(x) for x in non_rec})]   # une paire compte une fois (lien et relation)
    # relations vagues
    toutes = [(s, v, c) for s, L in rel.items() for v, c in L]
    nv = sum(1 for _, v, _ in toutes if v in VAGUES)
    # miroirs : même verbe à sens unique des deux côtés
    voc = vocabulaire(depot)
    connus = set(voc.get("inverses", {})) | set(voc.get("inverses", {}).values()) | set(voc.get("symetriques", VAGUES))
    miroirs = sorted([s, v, c] for s, L in rel.items() for v, c in L
                     if s < c and c in rel and v not in connus and not v.startswith("← ") and (v, s) in rel[c])
    return {"dossiers": len(D),
            "defauts": {"total": len(casses) + len(isoles) + len(non_rec), "casses": sorted(casses), "isoles": isoles,
                        "non_reciproques": non_rec},
            "vagues": {"n": nv, "total": len(toutes), "part": round(nv / len(toutes), 4) if toutes else None},
            "miroirs": miroirs}


def _extrait(corps, mots, n=200):
    """La phrase du texte qui cite un des mots (pour que le vérificateur juge sans tout relire)."""
    plat = re.sub(r"\s+", " ", corps)
    for m in mots:
        if not m:
            continue
        i = plat.lower().find(m.lower())
        if i >= 0:
            return plat[max(0, i - n // 2): i + n // 2].strip()
    return ""


def tirage(depot, graine, n=20, part_alias=0.25):
    """n éléments de l'ontologie tirés au hasard (graine = date du passage) : relations (fiche, verbe, cible) et alias
    des fiches d'entités, avec l'extrait du texte qui les fonde."""
    D, *_ = J.charger(depot)
    rels = [(s, v, c) for s, d in sorted(D.items()) for v, c in relations_de(d) if c in D]
    alias = [(s, a) for s, d in sorted(D.items()) if s.startswith(PREFIXES_ENTITES) for a in d["aliases"]]
    g = random.Random(str(graine))
    na = min(len(alias), round(n * part_alias))
    out = []
    for s, v, c in g.sample(rels, min(len(rels), n - na)):
        titre_c = str(D[c]["fm"].get("titre") or c)
        out.append({"type": "relation", "fiche": s, "verbe": v, "cible": c,
                    "lecture": "%s « %s » %s" % (D[s]["fm"].get("titre") or s, v, titre_c),
                    "extrait": _extrait(D[s]["corps"], [c, titre_c] + D[c]["aliases"][:3]) or _extrait(D[c]["corps"], [s, str(D[s]["fm"].get("titre") or "")])})
    for s, a in g.sample(alias, na):
        src = ""
        for p in glob.glob(os.path.join(depot, "topics", "*.md")):
            if os.path.basename(p) != s + ".md":
                e = _extrait(open(p, encoding="utf-8").read().split("\n---", 1)[-1], [a])
                if e:
                    src = "%s : %s" % (os.path.basename(p)[:-3], e)
                    break
        out.append({"type": "alias", "fiche": s, "alias": a, "lecture": "%s, aussi appelé « %s »" % (D[s]["fm"].get("titre") or s, a),
                    "extrait": src})
    for i, x in enumerate(out, 1):
        x["n"] = i
    return out


def erreurs(verif):
    """Erreurs du tirage relevées par le vérificateur indépendant (points dont la tâche cite le tirage)."""
    try:
        v = json.load(open(verif, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if v.get("illisible"):
        return None
    return sum(1 for p in v.get("points") or [] if re.search(r"tirage|ontologie", str(p.get("tache", "")), re.I))


def etat_apres(depot_git, jour, heure="05:00"):
    """Commit du dépôt à la fin du passage du jour J (heure de Paris)."""
    return subprocess.run(["git", "-C", depot_git, "rev-list", "-1", "--before=%sT%s+01:00" % (jour, heure), "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()


def historique(depot_git, nuits):
    """Les indicateurs 1 et 2 sur l'état du dépôt après chaque passage passé (reconstitués depuis git)."""
    out = []
    jours = sorted(os.path.basename(p) for p in glob.glob(os.path.join(nuits, "20*")) if os.path.exists(os.path.join(p, "resultat.json")))
    for j in jours:
        c = etat_apres(depot_git, j)
        if not c:
            continue
        with tempfile.TemporaryDirectory() as t:
            a = subprocess.run(["git", "-C", depot_git, "archive", c], capture_output=True, check=True).stdout
            subprocess.run(["tar", "-x", "-C", t], input=a, check=True)
            m = indicateurs(t)
        out.append({"date": j, "commit": c[:8], "defauts": m["defauts"]["total"],
                    "detail": {k: len(m["defauts"][k]) for k in ("casses", "isoles", "non_reciproques")},
                    "vagues": m["vagues"]["part"], "relations": m["vagues"]["total"], "miroirs": len(m["miroirs"])})
    return out


def noter(depot, histo, jour, rapports):
    try:
        H = json.load(open(histo, encoding="utf-8"))
    except (OSError, ValueError):
        H = []
    m = indicateurs(depot)
    x = {"date": jour, "defauts": m["defauts"]["total"], "detail": {k: len(m["defauts"][k]) for k in ("casses", "isoles", "non_reciproques")},
         "vagues": m["vagues"]["part"], "relations": m["vagues"]["total"], "miroirs": len(m["miroirs"])}
    H = [h for h in H if h["date"] != jour] + [x]
    for h in H:
        if h.get("erreurs") is None:
            e = erreurs(os.path.join(rapports, h["date"] + ".verification-independante.json"))
            if e is not None:
                h["erreurs"] = e
    H.sort(key=lambda h: h["date"])
    json.dump(H, open(histo, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return dict(x, casses=m["defauts"]["casses"], isoles=m["defauts"]["isoles"], non_reciproques=m["defauts"]["non_reciproques"])


def main(a):
    if not a:
        sys.exit(__doc__)
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    if a[0] == "indicateurs":
        print(json.dumps(indicateurs(a[1]), ensure_ascii=False, indent=1))
    elif a[0] == "tirage":
        json.dump(tirage(a[1], opt("--graine", "0"), int(opt("--n", 20))), open(a[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    elif a[0] == "historique":
        print(json.dumps(historique(a[1], a[2]), ensure_ascii=False, indent=1))
    elif a[0] == "noter":
        print(json.dumps(noter(a[1], a[2], a[3], a[4]), ensure_ascii=False, indent=1))
    elif a[0] == "erreurs":
        e = erreurs(a[1])
        print("" if e is None else e)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
