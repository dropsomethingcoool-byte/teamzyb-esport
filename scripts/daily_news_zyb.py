#!/usr/bin/env python3
"""
Cron quotidien — publie une « revue d'actu » LoL / esport (site Eleventy).

Flux (100 % stdlib, pas de curl ni python -c) :
  1. récupère les titres d'actu esport/LoL du jour via Google News RSS (urllib)
  2. dédoublonne, trie par date, garde les ~6 plus récents
  3. rédige l'article en français via l'API DeepSeek (si clé dispo), sinon
     fallback déterministe (titres + sources, aucune invention)
  4. écrit src/blog/{slug}/index.njk (layout article.njk)
  5. insère la card en tête de src/blog/index.njk
  6. ajoute l'URL dans src/sitemap.xml
  7. déploie via scripts/deploy_zyb.py (build 11ty + FTP)

Idempotence : un article par jour (slug `actu-esport-YYYY-MM-DD`). Si déjà publié
aujourd'hui -> RIEN (silencieux). Adapté au cron no_agent.

Usage :
  python3 scripts/daily_news_zyb.py            # publie (cron)
  python3 scripts/daily_news_zyb.py --dry-run  # affiche sans écrire ni déployer
"""
import html
import json
import os
import re
import subprocess
import sys
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

try:
    from zoneinfo import ZoneInfo
    PARIS = ZoneInfo("Europe/Paris")
except Exception:
    PARIS = timezone.utc  # fallback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
BLOG_DIR = os.path.join(ROOT, "src", "blog")
BLOG_INDEX = os.path.join(BLOG_DIR, "index.njk")
SITEMAP = os.path.join(ROOT, "src", "sitemap.xml")
SITE_URL = "https://teamzyb-esport.lol"

DS_URL = "https://api.deepseek.com/chat/completions"
DS_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

from zyb_env import load as _load_env
_load_env()

# Requêtes Google News (FR). Chaque item RSS porte titre + source + date.
RSS_QUERIES = [
    "League of Legends esport",
    "LFL League of Legends",
    "LEC League of Legends",
    "esport League of Legends",
]

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin",
        "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def now_paris():
    return datetime.now(timezone.utc).astimezone(PARIS)


def french_date(dt):
    return f"{dt.day} {MOIS[dt.month - 1]} {dt.year}"


def slugify(s):
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def yaml_str(s):
    """Échappe pour une chaîne YAML entre guillemets (front matter)."""
    s = s.replace("\\", "\\\\").replace('"', '\\"')
    return s


def h(s):
    """Échappe pour du HTML (le corps de l'article est rendu avec `| safe`)."""
    return html.escape(str(s), quote=False)


def fetch_rss(query):
    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(query) +
           "&hl=fr&gl=FR&ceid=FR:fr")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as r:
        return r.read()


def parse_items(xml_bytes):
    """Renvoie une liste de dicts {title, source, source_url, date(dt)}."""
    items = []
    root = ET.fromstring(xml_bytes)
    for it in root.iter("item"):
        title = ""
        link = ""
        pub = None
        src_name = ""
        src_url = ""
        for child in it:
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "title":
                title = (child.text or "").strip()
            elif tag == "link":
                link = (child.text or "").strip()
            elif tag == "pubDate":
                if child.text:
                    try:
                        pub = parsedate_to_datetime(child.text)
                        if pub.tzinfo is None:
                            pub = pub.replace(tzinfo=timezone.utc)
                    except Exception:
                        pub = None
            elif tag == "source":
                src_name = (child.text or "").strip()
                src_url = (child.get("url") or "").strip()
        # Google News : "Headline - Source" -> on sépare toujours la source du titre
        if " - " in title:
            head, _, tail = title.rpartition(" - ")
            title = head.strip()
            if not src_name:
                src_name = tail.strip()
        if not title:
            continue
        items.append({
            "title": title,
            "source": src_name,
            "source_url": src_url,
            "link": link,
            "date": pub or now_paris(),
        })
    return items


def gather_items():
    """Récupère + dédoublonne + trie les actus, renvoie les N plus récentes."""
    seen = set()
    out = []
    for q in RSS_QUERIES:
        try:
            xml = fetch_rss(q)
            for it in parse_items(xml):
                key = re.sub(r"\s+", " ", it["title"].lower()).strip()
                if key and key not in seen:
                    seen.add(key)
                    out.append(it)
        except Exception:
            continue
    out.sort(key=lambda x: x["date"], reverse=True)
    return out[:6]


def deepseek_article(items):
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        return None
    lines = []
    for it in items:
        d = it["date"].astimezone(PARIS)
        lines.append(f"- {it['title']} (source : {it['source']}, {d.strftime('%d/%m/%Y')})")
    feed = "\n".join(lines)
    prompt = (
        "Voici les titres d'actualité esport / League of Legends du jour, en France et en Europe.\n\n"
        f"{feed}\n\n"
        "Rédige une courte revue d'actu en français, factuelle et neutre. "
        "Pour chaque actu : un titre lisible (proche du titre original) et 1 à 2 phrases "
        "de résumé. RÈGLE STRICTE : n'invente AUCUN fait, chiffre, score, nom de joueur "
        "ou transfert qui ne figure pas dans les titres fournis. Si un titre est vague, "
        "reste factuel et ne développe pas. Renvoie uniquement du JSON : "
        '{"intro": "...", "items": [{"title": "...", "summary": "..."}]}.'
    )
    body = {
        "model": DS_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.6,
    }
    req = urllib.request.Request(
        DS_URL,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            d = json.loads(r.read().decode())
        content = d["choices"][0]["message"]["content"]
        m = re.search(r"\{.*\}", content, re.S)
        data = json.loads(m.group(0)) if m else None
        if data and data.get("items"):
            return data
    except Exception:
        return None
    return None


def build_article(items):
    """Construit le dict article (intro + items rédigés), avec fallback."""
    ai = deepseek_article(items)
    if ai:
        intro = ai.get("intro") or f"Le point sur l'actu esport du jour."
        rendered = []
        for i, it in enumerate(items):
            match = ai.get("items", [])
            summ = match[i].get("summary", "") if i < len(match) else ""
            summ = summ or f"Information relayée par {it['source']}."
            rendered.append({
                "title": (match[i].get("title") if i < len(match) and match[i].get("title")
                          else it["title"]),
                "summary": summ,
                "source": it["source"],
                "source_url": it["source_url"],
            })
        return {"intro": intro, "items": rendered}
    # fallback déterministe : aucun embellissement
    return {
        "intro": "Voici les principales informations esport et League of Legends du jour, "
                 "relayées par la presse spécialisée.",
        "items": [{"title": it["title"], "summary": f"Information relayée par {it['source']}.",
                   "source": it["source"], "source_url": it["source_url"]}
                  for it in items],
    }


def write_njk(art, slug, article_title, display_date):
    d = os.path.join(BLOG_DIR, slug)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "index.njk")

    items_html = []
    for it in art["items"]:
        src_html = ""
        if it.get("source"):
            if it.get("source_url"):
                src_html = (f'<p style="font-size:0.9em;color:var(--text-muted, #9aa4b2);">'
                            f'— Source : <a href="{h(it["source_url"])}" target="_blank" '
                            f'rel="noopener">{h(it["source"])}</a></p>')
            else:
                src_html = (f'<p style="font-size:0.9em;color:var(--text-muted, #9aa4b2);">'
                            f'— Source : {h(it["source"])}</p>')
        items_html.append(
            f'      <h2>{h(it["title"])}</h2>\n'
            f'      <p>{h(it["summary"])}</p>\n{src_html}'
        )
    items_block = "\n\n".join(items_html)

    title_meta = f"{article_title} - ZYB Esport"
    canonical = f"{SITE_URL}/blog/{slug}/"
    description = yaml_str(art["intro"])
    og_desc = yaml_str(art["intro"])
    schema_json = json.dumps({
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": article_title,
        "description": art["intro"],
        "datePublished": now_paris().strftime("%Y-%m-%d"),
        "author": {"@type": "Organization", "name": "ZYB Esport"},
        "publisher": {"@type": "Organization", "name": "ZYB Esport", "url": SITE_URL + "/"},
    }, ensure_ascii=False)
    content = f"""---
layout: article.njk
title: "{yaml_str(title_meta)}"
description: "{description}"
articleTitle: "{yaml_str(article_title)}"
breadcrumb: "{yaml_str(article_title)}"
category: "Actu esport"
displayDate: "{display_date}"
canonical: "{canonical}"
ogTitle: "{yaml_str(article_title)}"
ogDescription: "{og_desc}"
ogUrl: "{canonical}"
ogType: "article"
ogSiteName: "ZYB Esport"
twitterCard: "summary"
schema: |
  {schema_json}
related:
  - url: "/blog/"
    category: "Actus"
    title: "Toutes les actualités ZYB Esport"
    date: "{display_date}"
  - url: "/calendrier/"
    category: "Calendrier"
    title: "Calendrier ZYB Esport"
    date: "{display_date}"
---

      <div class="update-banner" style="border-color: var(--cyan); background: rgba(10, 200, 185, 0.10); margin: 20px 0;">
        📰 <strong>L'actu esport du jour.</strong> {h(art['intro'])}
      </div>

{items_block}

      <p>Retrouvez toutes les actualités de l'équipe sur la <a href="/blog/">page Actus</a>, et le calendrier des matchs sur la <a href="/calendrier/">page Calendrier</a>.</p>
"""
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)
    return p


def card_html(slug, article_title, excerpt, display_date):
    return f"""        <!-- Article: {h(article_title)} (auto) -->
        <div class="card blog-card fade-in" data-category="annonce" style="border: 2px solid var(--cyan);">
          <div class="card-image">
            <span class="placeholder-icon">📰</span>
            <span class="category-tag" style="background: var(--cyan); color: #06121e;">Actu esport</span>
          </div>
          <div class="card-body">
            <div class="card-date">{h(display_date)}</div>
            <h3 class="card-title"><a href="/blog/{slug}/">{h(article_title)}</a></h3>
            <p class="card-excerpt">{h(excerpt)}</p>
          </div>
          <div class="card-footer">
            <span class="tag tag-gold">Esport</span>
            <a href="/blog/{slug}/" class="read-more text-cyan">Lire la revue →</a>
          </div>
        </div>

"""


def add_card(slug, article_title, excerpt, display_date):
    with open(BLOG_INDEX, "r", encoding="utf-8") as f:
        txt = f.read()
    marker = '<div class="blog-grid" id="blog-list">'
    if marker not in txt:
        raise RuntimeError("marqueur blog-grid introuvable dans blog/index.njk")
    card = card_html(slug, article_title, excerpt, display_date)
    txt = txt.replace(marker, marker + "\n\n" + card, 1)
    with open(BLOG_INDEX, "w", encoding="utf-8") as f:
        f.write(txt)


def add_sitemap(slug, today):
    with open(SITEMAP, "r", encoding="utf-8") as f:
        txt = f.read()
    if f"/blog/{slug}/" in txt:
        return
    entry = (f"  <url>\n"
             f"    <loc>{SITE_URL}/blog/{slug}/</loc>\n"
             f"    <lastmod>{today}</lastmod>\n"
             f"    <changefreq>daily</changefreq>\n"
             f"    <priority>0.7</priority>\n"
             f"  </url>\n")
    txt = txt.replace("</urlset>", entry + "</urlset>", 1)
    with open(SITEMAP, "w", encoding="utf-8") as f:
        f.write(txt)


GIT_REPO = "dropsomethingcoool-byte/teamzyb-esport.git"
GIT_NAME = "Charles Ploteau"
GIT_EMAIL = "charlesploteau@users.noreply.github.com"


def _git_env():
    """Env pour git sans invite interactive (évite un pend en cas de creds manquantes)."""
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes -o ConnectTimeout=10"
    return env


def _github_token():
    """Lit le token GitHub (compte dropsomethingcoool-byte) depuis le profil esport-lol."""
    for p in [
        "/Users/charlesploteau/.hermes/profiles/esport-lol/home/.config/gh/hosts.yml",
    ]:
        if os.path.exists(p):
            try:
                for line in open(p, encoding="utf-8"):
                    m = re.match(r"\s*oauth_token:\s*(\S+)", line)
                    if m:
                        return m.group(1)
            except Exception:
                pass
    return None


def git_sync(slug):
    """Commit + push les fichiers générés. Best-effort : ne fait jamais échouer le flux.
    Toutes les commandes git ont un timeout court pour ne pas faire dépasser le cron (120s)."""
    files = [f"src/blog/{slug}/", "src/blog/index.njk", "src/sitemap.xml"]
    try:
        subprocess.run(["git", "add"] + files, cwd=ROOT, capture_output=True,
                       text=True, env=_git_env(), timeout=20)
        chk = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT,
                             env=_git_env(), timeout=20)
        if chk.returncode != 0:  # il y a du changement à committer
            r = subprocess.run(
                ["git", "-c", f"user.name={GIT_NAME}", "-c", f"user.email={GIT_EMAIL}",
                 "commit", "-m", f"Actu du jour : {slug}"],
                cwd=ROOT, capture_output=True, text=True, env=_git_env(), timeout=30)
            if r.returncode not in (0, 1):
                print("[git] commit échoué : " + (r.stderr or "")[-300:])
                return
    except subprocess.TimeoutExpired:
        print("[git] commit ignoré (timeout)")
        return
    except Exception as e:
        print("[git] commit échoué : %s" % e)
        return

    token = _github_token()
    if not token:
        print("[git] push ignoré (token GitHub introuvable)")
        return
    url = f"https://x-access-token:{token}@github.com/{GIT_REPO}"
    try:
        r = subprocess.run(["git", "push", url, "main"], cwd=ROOT,
                           capture_output=True, text=True, env=_git_env(), timeout=25)
        if r.returncode == 0:
            print("[git] commité + poussé sur GitHub")
        else:
            print("[git] push échoué : " + (r.stderr or "")[-300:].replace(token, "<REDACTED>"))
    except subprocess.TimeoutExpired:
        print("[git] push ignoré (timeout — repo GitHub à resynchroniser plus tard)")
    except Exception as e:
        print("[git] push échoué : %s" % e)


def main():
    dry = "--dry-run" in sys.argv
    now = now_paris()
    slug = f"actu-esport-{now.strftime('%Y-%m-%d')}"
    article_title = f"L'actu LoL et esport du {french_date(now)}"
    display_date = french_date(now)

    # idempotence : un article par jour
    if os.path.isdir(os.path.join(BLOG_DIR, slug)):
        return

    items = gather_items()
    if not items:
        # rien à publier -> silencieux (évite le bruit quotidien)
        return

    art = build_article(items)
    excerpt = art["intro"][:160].strip()

    if dry:
        print("=== DRY RUN (rien écrit) ===")
        print("slug:", slug)
        print("titre:", article_title)
        print("date:", display_date)
        print("intro:", art["intro"])
        print("items:")
        for it in art["items"]:
            print(f"  - {it['title']}  [source: {it.get('source')}]")
        return

    write_njk(art, slug, article_title, display_date)
    add_card(slug, article_title, excerpt, display_date)
    add_sitemap(slug, now.strftime("%Y-%m-%d"))

    print(f"NOUVEL ARTICLE: {slug}")
    print(f"  titre: {article_title}")
    print(f"  actus: {len(art['items'])}")

    try:
        subprocess.run([sys.executable, os.path.join(SCRIPTS, "deploy_zyb.py")],
                       cwd=ROOT, check=False, timeout=75)
    except subprocess.TimeoutExpired:
        print("[deploy] timeout 75s — déploiement FTP interrompu")

    git_sync(slug)


if __name__ == "__main__":
    main()
