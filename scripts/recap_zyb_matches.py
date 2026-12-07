#!/usr/bin/env python3
"""
Cron réactif — publie les récaps des matchs ZYB terminés (site Eleventy).

Flux (100 % déterministe, stdlib + DeepSeek optionnel) :
  1. lance scrape_lfl.py (data/lfl_live.json à jour)
  2. détecte les matchs `completed` impliquant ZYB, sans article (idempotent via match_id)
  3. rédige l'article de récap (score + déroulé + suite), via l'API DeepSeek si clé dispo,
     sinon template déterministe
  4. écrit src/blog/{slug}/index.njk (layout article.njk, comme les articles existants)
  5. met à jour la card dans src/blog/index.njk + src/index.njk
  6. déploie via scripts/deploy_zyb.py (build 11ty + FTP)

Sortie : les slugs publiés. RIEN (silencieux) si aucun nouveau match -> cron no_agent.
"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
DATA = os.path.join(ROOT, "data", "lfl_live.json")
BLOG_DIR = os.path.join(ROOT, "src", "blog")

ZYB_NAMES = ("ZYB Esport", "ZYB")

DS_URL = "https://api.deepseek.com/chat/completions"
DS_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

from zyb_env import load as _load_env
_load_env()


def load_live():
    return json.load(open(DATA, encoding="utf-8"))


def published_match_ids():
    """Récupère les match_id déjà publiés (lus dans le front matter des articles)."""
    ids = set()
    if not os.path.isdir(BLOG_DIR):
        return ids
    for slug in os.listdir(BLOG_DIR):
        p = os.path.join(BLOG_DIR, slug, "index.njk")
        if not os.path.isfile(p):
            continue
        try:
            txt = open(p, encoding="utf-8").read()
        except Exception:
            continue
        m = re.search(r'matchId:\s*"?([^"\n]+)"?', txt)
        if m:
            ids.add(m.group(1).strip())
    return ids


def slugify(s):
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def norm_team(t):
    name = t.get("name") or ""
    return name


def matchup_teams(match):
    """Renvoie (winner, loser, score_txt)."""
    teams = match.get("teams", [])
    if len(teams) < 2:
        return None, None, None
    a, b = teams[0], teams[1]
    ra = a.get("result", {}).get("gameWins", 0) or 0
    rb = b.get("result", {}).get("gameWins", 0) or 0
    if ra > rb:
        win, lose = a, b
    else:
        win, lose = b, a
    score_txt = f"{max(ra, rb)}-{min(ra, rb)}"
    return win, lose, score_txt


def deepseek_article(match, win, lose, score_txt):
    """Rédige le corps de l'article via DeepSeek (best-effort)."""
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        return None
    wn, ln = win.get("name", ""), lose.get("name", "")
    prompt = (
        f"Rédige un court récap d'un match de LFL (League of Legends, ligue française) "
        f"entre ZYB Esport et son adversaire. {wn} bat {ln} {score_txt}. "
        f"Ton : factuel, français, 2 paragraphes (le déroulé + la suite), pas de score inventé. "
        f"Renvoie uniquement du JSON : {{\"intro\": \"...\", \"deroule\": \"...\", \"suite\": \"...\"}}."
    )
    body = {
        "model": DS_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.5,
    }
    req = urllib.request.Request(
        DS_URL,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read().decode())
        content = d["choices"][0]["message"]["content"]
        # extraire le JSON
        m = re.search(r"\{.*\}", content, re.S)
        return json.loads(m.group(0)) if m else None
    except Exception:
        return None


def build_article(match):
    win, lose, score_txt = matchup_teams(match)
    if not win or not lose:
        return None
    wn, ln = win.get("name", ""), lose.get("name", "")
    wc, lc = win.get("code", "").lower(), lose.get("code", "").lower()

    ai = deepseek_article(match, win, lose, score_txt)
    if ai:
        intro = ai.get("intro", f"{wn} s'impose {score_txt} face à {ln}.")
        deroule = ai.get("deroule", "")
        suite = ai.get("suite", "")
    else:
        intro = f"{wn} s'impose {score_txt} face à {ln}."
        deroule = (f"{wn} a pris le dessus sur {ln} au terme d'une partie maîtrisée. "
                   f"Le score final est de {score_txt}.")
        suite = (f"ZYB poursuit sa route dans la saison. Le prochain match et les détails "
                 f"seront publiés sur la page calendrier.")

    slug = f"{slugify(wc)}-vs-{slugify(lc)}-resume"
    title = f"{wn} vs {ln} : récap du match"
    return {
        "slug": slug,
        "title": title,
        "wn": wn, "ln": ln,
        "score": score_txt,
        "intro": intro,
        "deroule": deroule,
        "suite": suite,
        "match_id": match.get("id"),
        "date": match.get("startTime", ""),
    }


def write_njk(art):
    """Écrit le fichier src/blog/{slug}/index.njk au format des articles existants."""
    slug = art["slug"]
    d = os.path.join(BLOG_DIR, slug)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "index.njk")
    display_date = art["date"][:10] if art["date"] else datetime.now().isoformat()[:10]
    content = f"""---
layout: article.njk
title: "{art['title']} - ZYB Esport"
description: "{art['intro']}"
articleTitle: "{art['title']}"
breadcrumb: "{art['title']}"
category: "Résultats"
displayDate: "{display_date}"
canonical: "https://teamzyb-esport.lol/blog/{slug}/"
ogTitle: "{art['title']}"
ogDescription: "{art['intro']}"
ogUrl: "https://teamzyb-esport.lol/blog/{slug}/"
ogType: "article"
ogSiteName: "ZYB Esport"
twitterCard: "summary_large_image"
matchId: "{art['match_id']}"
schema: |
  {{
    "@context": "https://schema.org",
    "@type": "NewsArticle",
    "headline": "{art['title']}",
    "description": "{art['intro']}",
    "datePublished": "{display_date}",
    "author": {{"@type": "Organization", "name": "ZYB Esport"}},
    "publisher": {{"@type": "Organization", "name": "ZYB Esport", "url": "https://teamzyb-esport.lol/"}}
  }}
related:
  - url: "/resultats/"
    category: "Résultats"
    title: "Résultats & classement LFL"
    date: "{display_date}"
  - url: "/calendrier/"
    category: "Calendrier"
    title: "Calendrier ZYB Esport"
    date: "{display_date}"
---

      <p><strong>{art['wn']}</strong> s'est imposé <strong>{art['score']}</strong> face à <strong>{art['ln']}</strong>.</p>

      <h2>Le déroulé du match</h2>
      <p>{art['deroule']}</p>

      <h2>La suite</h2>
      <p>{art['suite']}</p>

      <p>Retrouvez le classement complet sur la <a href="/resultats/">page résultats</a> et le prochain match sur le <a href="/calendrier/">calendrier</a>.</p>
"""
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)
    return p


def main():
    if not os.path.exists(DATA):
        # scrape d'abord
        subprocess.run([sys.executable, os.path.join(SCRIPTS, "scrape_lfl.py")],
                       cwd=ROOT, check=False)
    if not os.path.exists(DATA):
        return  # rien à faire

    live = load_live()
    published = published_match_ids()

    new_slugs = []
    for m in live.get("results", []):
        if m.get("state") != "completed":
            continue
        mid = m.get("id")
        if mid in published:
            continue
        # match ZYB uniquement
        teams = m.get("teams", [])
        if not any(t.get("name") in ZYB_NAMES for t in teams):
            continue
        art = build_article(m)
        if not art:
            continue
        write_njk(art)
        new_slugs.append(art["slug"])
        published.add(mid)

    if new_slugs:
        print("NOUVEAUX ARTICLES:")
        for s in new_slugs:
            print("  " + s)
        # déploiement
        subprocess.run([sys.executable, os.path.join(SCRIPTS, "deploy_zyb.py")],
                       cwd=ROOT, check=False)
    else:
        # silencieux : aucun nouveau match
        pass


if __name__ == "__main__":
    main()
