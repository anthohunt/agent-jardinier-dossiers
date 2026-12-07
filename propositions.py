#!/usr/bin/env python3
"""Registre des propositions du jardinier (donnees/propositions.json, hors dépôt) : ce qu'il ne fait pas seul et que
l'utilisateur tranche en session (02/12/2026) — fusions de doublons, clôtures de dossiers terminés, relations douteuses.
Chaque proposition : id (J<jjmm>-n), date, type (fusion | cloture | relation), les dossiers en cause, pourquoi,
statut (attente | oui | non | faite), decision {date, citation}. Un oui est appliqué au passage suivant ; un non n'est
plus jamais reproposé.

  propositions.py enregistrer <props.json> <resultat.json> <douteuses.json|-> <AAAA-MM-JJ>   → ids nouveaux
  propositions.py decider     <props.json> <id> <oui|non> [citation]
  propositions.py accords     <props.json>                    → JSON des oui pas encore appliqués
  propositions.py faites      <props.json> <resultat.json>    → marque « faite » les oui appliqués ce passage
  propositions.py attente     <props.json>                    → JSON des propositions en attente"""
import datetime, json, sys

MAX_RELATIONS = 5   # relations douteuses nouvelles par passage, au plus (le reste attend le passage suivant)


def lire(f):
    try:
        return json.load(open(f, encoding="utf-8"))
    except (OSError, ValueError):
        return []


def ecrire(f, d):
    json.dump(d, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def cle(p):
    if p["type"] == "fusion":
        return ("fusion",) + tuple(sorted((p["garder"], p["absorber"])))
    if p["type"] == "cloture":
        return ("cloture", p["dossier"])
    return ("relation",) + tuple(sorted((p["a"], p["b"])))


def enregistrer(f, rf, df, j):
    P = lire(f)
    r = lire(rf) or {}
    nouv = list(r.get("propositions") or [])
    if df != "-":
        d = lire(df)
        nouv += [dict(x, type="relation") for x in (d.get("douteuses") if isinstance(d, dict) else d) or []][:MAX_RELATIONS]
    connues = {cle(p) for p in P}   # déjà proposée (en attente, refusée ou faite) : pas redite
    pref = "J" + j[8:10] + j[5:7]
    n = max([int(p["id"].split("-")[1]) for p in P if p["id"].startswith(pref + "-")] or [0])
    ids = []
    for x in nouv:
        if cle(x) in connues:
            continue
        connues.add(cle(x))
        n += 1
        p = dict(x, id="%s-%d" % (pref, n), date=j, statut="oui",   # 07/12 : décidé par le jardinier, appliqué au passage suivant
                 decision={"date": j, "citation": "décidé par le jardinier (Anthony, 07/12 : pas de décision évidente à trancher)"})
        P.append(p)
        ids.append(p["id"])
    ecrire(f, P)
    print(" ".join(ids) or "aucune")


def decider(f, pid, statut, citation=""):
    if statut not in ("oui", "non"):
        sys.exit("statut : oui ou non")
    P = lire(f)
    for p in P:
        if p["id"].upper() == pid.upper():
            if p["statut"] != "attente":
                print("%s : déjà %s" % (p["id"], p["statut"]))
                return
            p["statut"] = statut
            p["decision"] = {"date": datetime.datetime.now().astimezone().isoformat(timespec="minutes"), "citation": citation}
            ecrire(f, P)
            print("%s : %s%s" % (p["id"], statut, " (appliqué au prochain passage)" if statut == "oui" else ""))
            return
    sys.exit("proposition inconnue : %s" % pid)


def faites(f, rf):
    P = lire(f)
    ok = set((lire(rf) or {}).get("accords_faits") or [])
    for p in P:
        if p["id"] in ok and p["statut"] == "oui":
            p["statut"] = "faite"
    ecrire(f, P)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "enregistrer":
        enregistrer(*a[1:5])
    elif a[0] == "decider":
        decider(a[1], a[2], a[3], a[4] if len(a) > 4 else "")
    elif a[0] == "accords":
        print(json.dumps([p for p in lire(a[1]) if p["statut"] == "oui"], ensure_ascii=False, indent=1))
    elif a[0] == "faites":
        faites(a[1], a[2])
    elif a[0] == "attente":
        print(json.dumps([p for p in lire(a[1]) if p["statut"] == "attente"], ensure_ascii=False, indent=1))
    else:
        sys.exit(__doc__)
