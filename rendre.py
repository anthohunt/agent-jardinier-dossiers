#!/usr/bin/env python3
"""Rapport du passage et mail du lundi du jardinier (standard des agents permanents, 02/12/2026 ; même style que le
chercheur du management : format Notion, fond blanc, ~200 mots).

  rendre.py rapport DEPOT J RESULTAT.json AVANT.json MESURE.json PROPS.json HISTO.json SORTIE.json [--manque "…"]…
      (AVANT : mesure.py indicateurs sur la copie neuve ; MESURE : mesure.py noter sur l'état final)
      Le rapport JSON du passage (lu aussi par le tableau des agents : resume, a_trancher, corrige, signale, controle).
  rendre.py mail RAPPORT.json SORTIE.html [--apercu]
      Le mail : phrase à coller (numéros des propositions), une carte par proposition à trancher, une ligne pour ce qui
      a été fait seul, les indicateurs face à leurs objectifs. Sans --apercu : fragment déposé pour son propre
      mail du matin ; avec : page complète, fond gris, ligne De / À / Objet (rien n'est envoyé). Imprime la ligne de résumé.
Variables : CARTE_URL (mind map, défaut http://100.112.75.26:7953/), DEST (aperçu), JARDINIER_MASQUER (mots cachés)."""
import datetime, html, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jardinier as J  # noqa: E402
import mesure as M  # noqa: E402

E = html.escape
SANS = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,Menlo,Consolas,monospace"
GRIS, PALE, TEXTE, LIEN = "#787774", "#9b9a97", "#37352f", "#2383e2"
JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
PASTILLE = {"vert": "background:#dbeddb;color:#1c3829", "jaune": "background:#fdecc8;color:#402c1b", "gris": "background:#f1f1ef;color:#5a5a57"}
CSS_ETROIT = "<style>@media (max-width:520px){.cm-m{padding:20px 16px!important}.cm-c{padding:12px 13px!important}}</style>"
LIGNE = "font-size:14px;line-height:1.5;color:%s" % TEXTE
CARTE = os.environ.get("CARTE_URL", "http://100.112.75.26:7953/")
# indicateur principal (Anthony, 02/12) : mauvais dossier chargé, compté par le mesureur unique des agents permanents
# (relevé des frustrations : mod releve-frustrations, lu par agents-permanents-dash/frustrations.py) ; MESUREUR_FICHIER : un JSON
# au même format, pour les essais
MESUREUR = os.environ.get("MESUREUR_FICHIER", "")
TABLEAU = os.environ.get("TABLEAU_AGENTS", "/home/claude/agents-permanents-dash")


def mesures_mauvais_dossier():
    if MESUREUR:
        return json.load(open(MESUREUR, encoding="utf-8"))
    sys.path.insert(0, TABLEAU)
    import frustrations  # noqa: E402
    return frustrations.mauvais_dossier_semaines()


def motifs():
    f = os.environ.get("JARDINIER_MASQUER", "")
    return [l.strip() for l in open(f, encoding="utf-8") if l.strip() and not l.startswith("#")] if f and os.path.exists(f) else []


def pl(n, mot, pluriel=None):
    return "%d %s" % (n, mot if n == 1 else (pluriel or re.sub(r"(\w+)", r"\1s", mot, count=1)))


# ------------------------------------------------------------------------------------------------------------ rapport
def rapport(depot, j, rf, af, mf, pf, hf, sortie, manque):
    D, *_ = J.charger(depot)
    cache = motifs()

    def nom(s):
        t = str((D.get(s) or {}).get("fm", {}).get("titre") or s).strip("'\"")
        return "un projet perso" if any(m.lower() in (s + " " + t).lower() for m in cache) else t

    r = json.load(open(rf, encoding="utf-8"))
    av = json.load(open(af, encoding="utf-8")) if os.path.exists(af) else {}
    m = json.load(open(mf, encoding="utf-8"))
    P = [p for p in json.load(open(pf, encoding="utf-8")) if p["statut"] == "attente"]
    H = json.load(open(hf, encoding="utf-8")) if os.path.exists(hf) else []
    # les propositions à trancher, en cartes
    cartes = []
    for p in P:
        if p["type"] == "fusion":
            c = {"titre": "Fusionner « %s » dans « %s »" % (nom(p["absorber"]), nom(p["garder"])), "si_oui": "un seul dossier, rien de perdu ; l'ancien nom reste en alias",
                 "slug": p["garder"]}
        elif p["type"] == "cloture":
            c = {"titre": "Classer clos « %s »" % nom(p["dossier"]), "si_oui": "statut clos, rien n'est effacé", "slug": p["dossier"]}
        else:
            c = {"titre": "Retirer « %s » %s « %s »" % (nom(p["a"]), p.get("verbe") or "lié à", nom(p["b"])), "si_oui": "", "slug": p["a"]}
        cartes.append(dict(c, id=p["id"], type=p["type"], pourquoi=J.masquer(str(p.get("pourquoi") or ""), cache)))
    # ce qui a été fait seul (une ligne), et laissé
    fait = []
    if r.get("reciproques"):
        fait.append(pl(r["reciproques"], "lien réciproque ajouté", "liens réciproques ajoutés"))
    if r.get("liens_repares"):
        fait.append(pl(len(r["liens_repares"]), "lien réparé", "liens réparés"))
    if r.get("isoles"):
        fait.append(pl(len(r["isoles"]), "isolé relié", "isolés reliés"))
    # ontologie : le bilan écrit par le programme qui a modifié les en-têtes (precisions-resultat.json) ; la différence
    # de mesure avant/après mélange les relations des fiches créées (08/12 : 16 annoncées pour 10 précisées)
    pr = os.path.join(os.path.dirname(os.path.abspath(rf)), "ontologie", "precisions-resultat.json")
    pr = json.load(open(pr, encoding="utf-8")) if os.path.exists(pr) else {}
    if pr.get("orientes"):
        fait.append(pl(pr["orientes"], "relation remise dans le bon sens", "relations remises dans le bon sens"))
    sa = {"|".join(sorted((x["a"], x["b"]))) for x in pr.get("sans_appui_retirees") or []}
    if sa:
        fait.append(pl(len(sa), "relation qu'aucun texte ne fonde retirée", "relations qu'aucun texte ne fonde retirées"))
    if pr.get("precisees"):
        fait.append(pl(pr["precisees"], "relation précisée", "relations précisées"))
    nv = (r.get("ontologie") or {}).get("nouvelles") or []
    if nv:
        fait.append(pl(len(nv), "fiche créée", "fiches créées"))
    for k, mot in (("fusions", "fusion faite"), ("clos", "dossier classé clos"), ("relations_retirees", "relation fausse retirée")):
        if r.get(k):
            fait.append(pl(len(r[k]), mot, {"fusion faite": "fusions faites", "dossier classé clos": "dossiers classés clos",
                                            "relation fausse retirée": "relations fausses retirées"}[mot]))   # décidées par le jardinier depuis le 07/12, plus « sur ton oui »
    # relations jugées fausses par la relecture : décidées seul (07/12) si aucun texte ne les fonde, sinon gardées ; dites ici
    tout = json.load(open(pf, encoding="utf-8"))
    dec = [p for p in tout if p["type"] == "relation" and p.get("date") == j and p["statut"] in ("oui", "faite")]
    if dec:
        fait.append(pl(len(dec), "relation sans appui dans le texte jugée fausse", "relations sans appui dans le texte jugées fausses") + " : retrait au prochain passage")
    laisse = []
    reste = len(pr.get("douteuses") or []) - len(dec)
    if reste > 0:
        laisse.append(pl(reste, "relation jugée douteuse gardée (le texte la cite, ou plus de 5 ce passage)",
                         "relations jugées douteuses gardées (le texte les cite, ou plus de 5 ce passage)"))
    laisse += [x[0].upper() + x[1:] for x in r.get("refus") or []]   # garde-fous du programme (14/12) : fusion ou clôture non faite
    if m.get("casses"):
        laisse.append(pl(len(m["casses"]), "lien cassé", "liens cassés"))
    if m.get("isoles"):
        laisse.append(pl(len(m["isoles"]), "isolé sans voisin sûr", "isolés sans voisin sûr"))
    # indicateurs face aux objectifs
    err = next((h for h in reversed(H) if h.get("erreurs") is not None), None)
    det = [x for x in (pl(m["detail"]["casses"], "lien cassé", "liens cassés") if m["detail"]["casses"] else "",
                       pl(m["detail"]["isoles"], "isolé") if m["detail"]["isoles"] else "",
                       pl(m["detail"]["non_reciproques"], "lien à sens unique", "liens à sens unique") if m["detail"]["non_reciproques"] else "") if x]
    try:
        sem = [s for s in mesures_mauvais_dossier() if s["semaine"] < j]   # semaines finies avant ce passage
    except (OSError, ValueError, ImportError):
        sem = []
    s = sem[-1] if sem else None
    principal = {"nom": "Mauvais dossier chargé (semaine)", "court": "Mauvais dossier chargé", "valeur": str(s["n"]) if s else "—", "objectif": "0",
                 "ok": bool(s) and s["n"] == 0, "detail": "semaine du %s, mesuré dans tes conversations" % fr(s["semaine"]) if s else "pas encore mesuré",
                 # « aucun dossier chargé » compte aussi (définition du relevé des frustrations) : dit en clair, pas « — »
                 "cas": [dict({k: c.get(k) for k in ("date", "demande", "voulu", "correction")}, charge=c.get("charge") if c.get("charge") not in (None, "", "—") else "aucun dossier chargé")
                         for c in (s or {}).get("cas", []) if c.get("juge") is not False]}
    I = [{"nom": "Défauts du graphe", "court": "Défauts du graphe", "valeur": str(m["defauts"]), "objectif": "0", "ok": m["defauts"] == 0,
          "detail": ", ".join(det)},
         {"nom": "Relations vagues (« lié à », « avec »)", "court": "Relations vagues", "valeur": "%d %%" % round(100 * m["vagues"]) if m["vagues"] is not None else "—",
          "objectif": "≤ 10 %", "ok": m["vagues"] is not None and m["vagues"] <= .10, "detail": "sur %d relations" % m["relations"]},
         # 14/12 : le tirage de ce passage est jugé après l'envoi du mail ; afficher la valeur d'un ancien passage comme
         # la mesure de la semaine trompait. La valeur reste « à venir », l'ancienne est dite dans le détail.
         {"nom": "Erreurs de l'ontologie (20 tirées au hasard)", "court": "Erreurs sur 20 tirées",
          "valeur": str(err["erreurs"]) if err and err["date"] == j else "à venir", "objectif": "0",
          "ok": bool(err) and err["date"] == j and err["erreurs"] == 0,
          "detail": ("tirage de ce passage jugé après l'envoi" + (" ; %s le %s" % (err["erreurs"], fr(err["date"])) if err else ""))
                    if not err or err["date"] != j else "vérifié le %s" % fr(err["date"])}]
    # 14/12 : « 490 relus » (fiches après le passage, créées comprises) contre « 414 » au journal ; le chiffre vient de l'analyse
    an = os.path.join(os.path.dirname(os.path.abspath(rf)), "analyse.json")
    relus = json.load(open(an, encoding="utf-8")).get("nb_dossiers", len(D)) if os.path.exists(an) else len(D)
    jj = datetime.date.fromisoformat(j)
    quand = "%d %s" % (jj.day, MOIS[jj.month - 1])
    sujet = "Dossiers : %s (%s)" % (pl(len(cartes), "proposition à trancher", "propositions à trancher") if cartes else "rien à décider", quand)
    if r.get("erreur"):
        sujet = "Dossiers : passage non poussé (%s)" % quand
    # résumé sans chiffre (les chiffres sont dans les indicateurs et les lignes du rapport : jamais deux fois)
    g = "Graphe sans défaut" if m["defauts"] == 0 else "Graphe presque propre" if m["defauts"] <= 5 else "Graphe à reprendre"
    v = "relations assez précises" if m["vagues"] is not None and m["vagues"] <= .10 else "relations encore trop vagues"
    resume = r["erreur"] if r.get("erreur") else "%s, %s." % (g, v)
    out = {"date": j, "sujet": sujet, "resume": resume, "erreur": r.get("erreur"), "cartes": cartes, "fait": fait, "laisse": laisse,
           "indicateur": principal, "indicateurs": I, "manque": manque, "dossiers": len(D),
           # pour la page d'une page du tableau (generer.py) : chaque élément une seule fois
           "a_trancher": [{"quoi": "%s : %s" % (c["id"], c["titre"]), "proposition": c["pourquoi"]} for c in cartes],
           "corrige": [{"quoi": ", ".join(fait).capitalize(), "ou": "", "verifie": "aucune ligne de contenu perdue (contrôle ligne à ligne)"}] if fait else [],
           "signale": [{"quoi": x, "pourquoi": ""} for x in laisse + manque],
           "controle": [pl(relus, "dossier relu", "dossiers relus")]}
    json.dump(out, open(sortie, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(sujet)


def fr(d):
    x = datetime.date.fromisoformat(d)
    return "%02d/%02d" % (x.day, x.month)


# ------------------------------------------------------------------------------------------------------------ mail
def a(url, contenu, couleur=LIEN):
    return '<a href="%s" style="color:%s;text-decoration:none">%s</a>' % (E(url), couleur, contenu)


def h2(t):
    return '<h2 style="font-family:%s;font-size:13px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;line-height:1.3;color:%s;margin:24px 0 8px">%s</h2>' % (SANS, GRIS, t)


def pastille(texte, couleur):
    return '<span style="display:inline-block;font-size:12px;line-height:1.5;padding:1px 8px;border-radius:4px;margin:0 4px 4px 0;%s">%s</span>' % (PASTILLE[couleur], E(texte))


def carte(c):
    """Titre (le verbe dit l'action : fusionner, classer clos, retirer), pourquoi, « Si oui » quand le titre ne suffit pas."""
    si = ('<table role="presentation" width="100%%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;width:100%%"><tr>'
          '<td width="52" style="width:52px;color:%s;padding:0 8px 4px 0;vertical-align:top;font-size:13px;line-height:1.55">Si oui</td>'
          '<td style="padding:0 0 4px;vertical-align:top;%s">%s</td></tr></table>' % (GRIS, LIGNE, E(c["si_oui"]))) if c.get("si_oui") else ""
    return ('<div class="cm-c" style="border:1px solid #e9e9e7;border-radius:8px;padding:14px 16px;margin:10px 0">'
            '<div style="font-size:12px;color:%s;margin:0 0 2px;letter-spacing:.02em">%s</div>'
            '<h3 style="font-family:%s;font-size:16px;font-weight:700;line-height:1.35;color:%s;margin:0 0 8px">%s</h3>'
            '<p style="margin:0 0 8px;%s">%s</p>%s'
            '<div style="margin-top:8px;font-size:12.5px;color:%s">%s %s</div></div>'
            % (PALE, E(c["id"]), SANS, TEXTE, E(c["titre"]), LIGNE, E(c["pourquoi"]), si, GRIS,
               pastille("réversible", "vert"), a(CARTE + "#" + c["slug"], "carte&nbsp;↗", GRIS) if c.get("slug") and "projet perso" not in c["titre"] else ""))


def tableau(I):
    td = "border-bottom:1px solid #f1f1ef;padding:7px 0;vertical-align:top;font-size:14px;color:%s" % TEXTE
    h = ['<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="width:100%;border-collapse:collapse">']
    for i in I:
        h.append('<tr><td style="%s">%s</td><td style="%s;text-align:right;white-space:nowrap"%s><b style="color:%s">%s</b>'
                 ' <span style="color:%s;font-size:12.5px">/ %s</span></td></tr>'
                 % (td, E(i["court"]), td, ' title="%s"' % E(i["detail"]) if i.get("detail") else "",
                    "#448361" if i["ok"] else "#d9730d", E(i["valeur"]), PALE, E(i["objectif"])))
    h.append("</table>")
    return "".join(h)


def mail(rf, sortie, apercu):
    r = json.load(open(rf, encoding="utf-8"))
    C = r.get("cartes") or []
    j = datetime.date.fromisoformat(r["date"])
    h = []
    if apercu:
        h.append('<div style="font-size:12.5px;color:%s;border-bottom:1px solid #ededeb;padding-bottom:10px;margin-bottom:18px">'
                 '<b style="color:%s;font-weight:600">De</b> Jardinier des dossiers · <b style="color:%s;font-weight:600">À</b> %s · '
                 '<b style="color:%s;font-weight:600">Objet</b> %s</div>' % (GRIS, TEXTE, TEXTE, E(os.environ.get("DEST") or "toi"), TEXTE, E(r["sujet"])))
    if C:
        ids = [c["id"] for c in C]
        h.append('<div style="background:#f7f6f3;border:1px solid #e9e9e7;border-radius:6px;padding:9px 12px;font-family:%s;font-size:13px;line-height:1.45;color:%s;margin-bottom:18px;word-break:break-word">'
                 '<div style="font-family:%s;font-weight:600;font-size:11px;line-height:1.4;color:%s;text-transform:uppercase;letter-spacing:.05em;margin-bottom:3px">À coller dans une session</div>'
                 'Traitons les propositions %s du jardinier des dossiers</div>'
                 % (MONO, TEXTE, SANS, GRIS, E(", ".join(ids[:-1]) + " et " + ids[-1] if len(ids) > 1 else ids[0])))
    h.append('<h1 style="font-family:%s;font-size:24px;font-weight:700;line-height:1.25;color:%s;margin:0 0 2px">Dossiers</h1>' % (SANS, TEXTE))
    h.append('<p style="color:%s;font-size:13.5px;margin:0 0 6px">%s %d %s</p>' % (GRIS, JOURS[j.weekday()], j.day, MOIS[j.month - 1]))
    if r.get("erreur"):
        h.append('<p style="margin:12px 0;%s"><b>Passage non poussé :</b> %s</p>' % (LIGNE, E(r["erreur"])))
    elif C:
        h += [carte(c) for c in C[:5]]
        if len(C) > 5:
            h.append('<p style="margin:6px 0 0;font-size:13.5px;color:%s">+ %d autres en session</p>' % (GRIS, len(C) - 5))
    else:
        h.append('<p style="margin:12px 0;%s">Rien à décider cette semaine.</p>' % LIGNE)
    lignes = [("🌱", "Fait seul", r.get("fait")), ("⏳", "Laissé", r.get("laisse")), ("⚠", "Manque", r.get("manque"))]
    for ic, t, L in lignes:
        if L:
            h.append('<p style="margin:10px 0 0;font-size:13.5px;line-height:1.5;color:%s">%s <b style="color:%s">%s</b> · %s</p>'
                     % (GRIS, ic, TEXTE, t, E(", ".join(L))))
    if r.get("indicateur"):
        h.append(h2("Indicateur"))
        h.append(tableau([r["indicateur"]]))
    h.append(h2("Contrôles du passage"))
    h.append(tableau(r["indicateurs"]))
    h.append('<div style="margin-top:20px;font-size:12.5px;border-top:1px solid #ededeb;padding-top:10px">%s</div>' % a(CARTE, "Carte des dossiers ↗", PALE))
    corps = ('%s<div class="cm-m" style="max-width:640px;margin:0 auto;background:#ffffff;border-radius:8px;padding:26px 26px 20px;'
             'box-shadow:0 1px 3px rgba(0,0,0,.08);font-family:%s;font-size:15px;line-height:1.55;color:%s;text-align:left">%s</div>'
             % (CSS_ETROIT, SANS, TEXTE, "\n".join(h)))
    if apercu:
        corps = ('<!doctype html>\n<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                 '<title>%s</title></head><body style="margin:0;background:#f4f4f2;padding:24px 12px">%s</body></html>' % (E(r["sujet"]), corps))
    open(sortie, "w", encoding="utf-8").write(corps)
    print(("**%s : %s**" % (r["sujet"], " ; ".join("%s %s" % (c["id"], c["titre"]) for c in C)))[:400] if C else "**%s**" % r["sujet"])


if __name__ == "__main__":
    x = sys.argv[1:]
    if not x:
        sys.exit(__doc__)
    if x[0] == "rapport":
        manque = [x[i + 1] for i, v in enumerate(x) if v == "--manque"]
        pos = [v for i, v in enumerate(x[1:], 1) if v != "--manque" and x[i - 1] != "--manque"]
        rapport(*pos[:8], manque)
    elif x[0] == "mail":
        mail(x[1], x[2], "--apercu" in x)
    else:
        sys.exit(__doc__)
