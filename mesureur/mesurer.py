#!/usr/bin/env python3
"""Mesureur indépendant du jardinier des dossiers (indicateur principal, Anthony, 02/12/2026) :
« combien de fois je veux charger un dossier et que le mauvais est chargé ». Objectif : 0 par semaine.

Ce programme N'EST PAS lancé par le jardinier : il tourne à part (sa propre ligne de cron, après le passage du lundi),
et ne lit que les conversations d'Anthony, jamais ce que le jardinier dit de lui-même.

Ce qu'il compte, semaine par semaine (lundi → dimanche, heure de Paris), dans les transcriptions des sessions
interactives d'Anthony sur le VPS (comptes manager-bot, yahoo-rc… ; jamais les comptes d'agents ni les sous-agents) :
  1. un dossier est chargé : Claude lit topics/<slug>.md (Read, cat/sed/head…) ou lance le skill open-dossier ;
  2. le message suivant d'Anthony le corrige (« non, pas ce dossier », « c'est pas le bon », « mauvais dossier »…).
Chaque cas a sa preuve : date, demande d'Anthony, dossier chargé, dossier voulu (le dossier chargé juste après la
correction, s'il y en a un), correction mot pour mot, fichier de la session.

Le repérage est fait par programme (mots de correction). Avec --juger, chaque cas repéré est relu par un appel
Claude séparé du jardinier (un seul appel pour la semaine, sans outils ; CLAUDE_CMD peut le lancer sur un poste de
calcul) qui garde seulement les vraies erreurs de chargement.

  mesurer.py semaines [--depuis AAAA-MM-JJ] [--juger] [--sortie F.json]   → [{semaine, n, cas: [...]}]
"""
import argparse, datetime, glob, json, os, re, subprocess, sys
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
COMPTES = ["/home/claude/.claude-manager-bot", "/home/claude/.claude-yahoo-rc", "/home/claude/.claude-manager-bot-minesalbi",
           "/home/claude/.claude", "/home/claude/.claude-yahoo"]   # sessions d'Anthony ; pas les comptes « -agents », « -iomega »…
CORRECTION = re.compile(r"(pas (le |ce |du )?bon dossier|mauvais dossier|pas ce dossier|pas le bon|c'?est pas (le|ça|ca|celui)|"
                        r"ce n'est pas (le bon|celui)|autre dossier|je parl(e|ais) (de|du|pas)|pas celui|l'autre dossier|wrong (dossier|file|one))", re.I)
DOSSIER = re.compile(r"topics/([A-Za-z0-9_\-\.]+?)\.md")
PREFILTRE = "pas le bon|bon dossier|mauvais dossier|pas ce dossier|autre dossier|pas celui|je parlais|je parle d|je parle pas|wrong dossier|wrong file|wrong one"


def humain(o):
    """Texte d'un message tapé par Anthony (pas un résultat d'outil, pas un rappel système, pas une commande)."""
    if o.get("type") != "user" or o.get("isMeta") or o.get("isSidechain"):
        return None
    c = (o.get("message") or {}).get("content")
    if isinstance(c, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            return None
        c = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
    if not isinstance(c, str) or not c.strip():
        return None
    c = re.sub(r"<system-reminder>.*?</system-reminder>", "", c, flags=re.S).strip()
    if not c or c.startswith(("<", "#", "Caveat:", "[Request interrupted", "This session is being continued", "The ", "Tu fais le point")):   # pas tapé par lui
        return None
    return c


def charges(o):
    """Dossiers que Claude charge dans ce message (lecture de topics/<slug>.md ou skill open-dossier)."""
    if o.get("type") != "assistant":
        return []
    out = []
    for b in (o.get("message") or {}).get("content") or []:
        if not isinstance(b, dict) or b.get("type") != "tool_use":
            continue
        i = b.get("input") or {}
        if b.get("name") == "Read":
            out += DOSSIER.findall(str(i.get("file_path", "")))
        elif b.get("name") == "Bash" and re.search(r"\b(cat|sed|head|less|tail|bat)\b", str(i.get("command", ""))):
            out += DOSSIER.findall(str(i.get("command", "")))
        elif b.get("name") == "Skill" and "open-dossier" in str(i.get("skill", "")):
            out.append("(open-dossier) " + str(i.get("args", ""))[:80])
    return [x for x in out if not x.endswith("-journal")]


def cas_de(fichier):
    """Les cas d'un fichier de session : chargement puis correction au message humain suivant."""
    cas, demande, dernier, attente = [], "", [], None
    try:
        lignes = open(fichier, encoding="utf-8", errors="ignore")
    except OSError:
        return []
    for l in lignes:
        try:
            o = json.loads(l)
        except ValueError:
            continue
        h = humain(o)
        if h is not None:
            if attente is not None:   # premier message après une correction : on clôt le cas sans dossier voulu
                cas.append(attente); attente = None
            if dernier and CORRECTION.search(h):
                attente = {"date": o.get("timestamp", ""), "demande": demande[:300], "charge": dernier[-1], "voulu": None,
                           "correction": h[:300], "session": fichier}
            demande, dernier = h, []
            continue
        c = charges(o)
        if c:
            if attente is not None and not attente["voulu"]:
                attente["voulu"] = c[0]
                cas.append(attente); attente = None
            dernier += c
    if attente is not None:
        cas.append(attente)
    return cas


def candidats(depuis):
    """Fichiers de session modifiés depuis la date qui contiennent un mot de correction (préfiltre grep, rapide)."""
    fs = []
    for c in COMPTES:
        fs += [f for f in glob.glob(c + "/projects/*/*.jsonl") if os.path.getmtime(f) >= depuis.timestamp()]
    if not fs:
        return []
    r = subprocess.run(["xargs", "-0", "grep", "-l", "-i", "-E", PREFILTRE], input="\0".join(fs), capture_output=True, text=True,
                       env=dict(os.environ, LC_ALL="C"))
    return [x for x in r.stdout.splitlines() if x]


def semaine(ts):
    d = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(PARIS).date()
    return (d - datetime.timedelta(days=d.weekday())).isoformat()


JUGE = """Voici des extraits de conversations où Claude a chargé un dossier (une fiche Markdown d'une base de dossiers),
puis où l'utilisateur a répondu par un message qui ressemble à une correction. Pour chaque cas, dis si l'utilisateur
signale que Claude a chargé le MAUVAIS dossier (true), ou si sa correction porte sur autre chose (false).
Réponds UN SEUL objet JSON sans rien autour : {"1": true, "2": false, ...}

{CAS}"""


def juger(cas, claude, modele):
    if not cas:
        return cas
    t = "\n\n".join("%d. Demande : %s\n   Dossier chargé : %s\n   Réponse de l'utilisateur : %s" % (i, c["demande"][:250], c["charge"], c["correction"][:250])
                    for i, c in enumerate(cas, 1))
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "CLAUDECODE")}
    r = subprocess.run([claude, "-p", "--model", modele, "--tools", "", "--output-format", "text"], input=JUGE.replace("{CAS}", t),
                       capture_output=True, text=True, timeout=900, env=env)
    try:
        v = json.loads(re.search(r"\{.*\}", r.stdout, re.S).group(0))
    except Exception:
        return [dict(c, juge=None) for c in cas]
    return [dict(c, juge=v.get(str(i))) for i, c in enumerate(cas, 1)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd")
    p.add_argument("--depuis", default=(datetime.date.today() - datetime.timedelta(days=35)).isoformat())
    p.add_argument("--juger", action="store_true")
    p.add_argument("--claude", default=os.environ.get("CLAUDE_CMD", "claude"))
    p.add_argument("--modele", default="claude-sonnet-5-5")
    p.add_argument("--sortie", default="")
    o = p.parse_args()
    d0 = datetime.datetime.fromisoformat(o.depuis).replace(tzinfo=PARIS)
    lundi = d0.date() - datetime.timedelta(days=d0.weekday())
    tous = []
    for f in candidats(d0):
        tous += [c for c in cas_de(f) if c["date"] and c["date"] >= d0.astimezone(datetime.timezone.utc).isoformat()[:19]]
    if o.juger:
        tous = juger(tous, o.claude, o.modele)
    tous = [c for c in tous if c.get("juge", True) is not False]
    S, j = [], lundi
    while j <= datetime.date.today():
        L = sorted((c for c in tous if semaine(c["date"]) == j.isoformat()), key=lambda c: c["date"])
        S.append({"semaine": j.isoformat(), "n": len(L), "juge": o.juger, "cas": L})
        j += datetime.timedelta(days=7)
    t = json.dumps(S, ensure_ascii=False, indent=1)
    if o.sortie:
        open(o.sortie, "w", encoding="utf-8").write(t)
    print(t)


if __name__ == "__main__":
    main()
