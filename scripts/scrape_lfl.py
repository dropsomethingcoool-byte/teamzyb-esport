#!/usr/bin/env python3
"""
Scraper de données LFL — ZYB Esport (League of Legends).

Source officielle : API lolesports (getStandings = classement + résultats,
getSchedule = matchs + heures + scores). Même source que le système esport-lol.

Produit : data/lfl_live.json  (déployé sur le serveur, rechargé par le front)
  - standings[] : classement par phase (rang, équipe, logo, V/D)
  - matches[]   : liste des matchs (état, équipes, score, heure)
  - upcoming[]  : matchs à venir (triés par heure)
  - results[]   : matchs terminés (résultats)
  - next_match  : prochain match ZYB (si programmé)
  - tournament  : infos du tournoi actif (slug, dates)

Aucune donnée inventée : si une info manque, le champ reste null.

Usage :
  python3 scripts/scrape_lfl.py              # écrit data/lfl_live.json
  python3 scripts/scrape_lfl.py --stdout     # affiche le JSON (debug)
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

API = "https://esports-api.lolesports.com/persisted/gw"
KEY = "0TvQnueqKa5mxJntVWt0w4LpLfEkrV1Ta8rQBb9Z"
LFL_LEAGUE_ID = "105266103462388553"          # La Ligue Française (LFL)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "lfl_live.json")

# On ne traite que les matchs de la LFL, pas les autres ligues.
LFL_NAME_MARKERS = ("lfl", "ligue française", "française")

# Équipes que l'on suit (site ZYB) — pour détecter le prochain match ZYB.
ZYB_TEAM_NAMES = ("ZYB Esport", "ZYB")


def get(path):
    req = urllib.request.Request(
        API + path,
        headers={"x-api-key": KEY, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_tournaments():
    """Retourne la liste des tournois LFL (le plus récent en premier)."""
    d = get(f"/getTournamentsForLeague?hl=fr-FR&leagueId={LFL_LEAGUE_ID}")
    leagues = d.get("data", {}).get("leagues", [])
    tours = []
    if leagues:
        tours = leagues[0].get("tournaments", [])
    else:
        tours = d.get("data", {}).get("tournaments", [])
    # tri par date de début décroissante
    tours.sort(key=lambda t: t.get("startDate", ""), reverse=True)
    return tours


def active_tournament(tours):
    """Choisit le tournoi actif : celui en cours ou le prochain à venir.
    Si aucun ne correspond (intersaison), renvoie le plus récent (pour test)."""
    now = datetime.now(timezone.utc)
    for t in tours:
        start = t.get("startDate") or ""
        end = t.get("endDate") or ""
        try:
            s = datetime.fromisoformat(start.replace("Z", "+00:00"))
            if s.tzinfo is None:
                s = s.replace(tzinfo=timezone.utc)
            e = None
            if end:
                e = datetime.fromisoformat(end.replace("Z", "+00:00"))
                if e.tzinfo is None:
                    e = e.replace(tzinfo=timezone.utc)
        except Exception:
            continue
        # en cours, ou pas encore commencé (prochain)
        if (e is not None and s <= now <= e) or (e is None and s > now):
            return t
    return tours[0] if tours else None


def fetch_standings(tid):
    d = get(f"/getStandings?hl=fr-FR&tournamentId={tid}")
    return d.get("data", {}).get("standings", [])


def fetch_schedule(tid):
    # getSchedule par leagueId renvoie les matchs LFL (le tournamentId seul mélange
    # worlds/lec/lcp). On filtre ensuite par league.slug == lfl.
    d = get(f"/getSchedule?hl=fr-FR&leagueId={LFL_LEAGUE_ID}")
    return d.get("data", {}).get("schedule", {})


def norm_team(t):
    """Extrait les infos utiles d'une équipe."""
    return {
        "name": t.get("name"),
        "code": t.get("code"),
        "image": t.get("image"),
        "record": t.get("record") or {},
        "result": t.get("result") or {},
    }


def parse_standings(standings):
    out = []
    for st in standings:
        phase_slug = st.get("slug")
        phase_name = st.get("name")
        for sg in st.get("stages", []):
            for sec in sg.get("sections", []):
                rows = sec.get("rankings", [])
                section = {
                    "phase_slug": phase_slug,
                    "phase_name": phase_name,
                    "section": sec.get("name"),
                    "teams": [],
                }
                for r in rows:
                    teams = r.get("teams", [])
                    if not teams:
                        continue
                    t = teams[0]
                    section["teams"].append({
                        "rank": r.get("ordinal"),
                        "name": t.get("name"),
                        "code": t.get("code"),
                        "image": t.get("image"),
                        "wins": (t.get("record") or {}).get("wins"),
                        "losses": (t.get("record") or {}).get("losses"),
                    })
                out.append(section)
    return out


def parse_schedule(schedule):
    matches = []
    for ev in schedule.get("events", []):
        if ev.get("type") != "match":
            continue
        # ne garder que les matchs LFL (getSchedule par leagueId peut paginer,
        # et inclut potentiellement d'autres ligues selon la clé de tri)
        if ev.get("league", {}).get("slug") != "lfl":
            continue
        m = ev.get("match", {})
        teams = [norm_team(t) for t in m.get("teams", [])]
        matches.append({
            "id": m.get("id"),
            "startTime": ev.get("startTime"),
            "state": ev.get("state"),           # completed / inProgress / unstarted
            "blockName": ev.get("blockName"),
            "strategy": m.get("strategy") or {},
            "teams": teams,
        })
    return matches


def is_zyb_match(match):
    for t in match.get("teams", []):
        if t.get("name") in ZYB_TEAM_NAMES:
            return True
    return False


def build_output(tournament, standings, schedule):
    matches = parse_schedule(schedule)
    completed = [m for m in matches if m.get("state") == "completed"]
    upcoming = [m for m in matches if m.get("state") in ("unstarted", "inProgress")]
    upcoming.sort(key=lambda m: m.get("startTime") or "")

    # prochain match ZYB
    next_match = None
    for m in upcoming:
        if is_zyb_match(m):
            next_match = m
            break

    return {
        "tournament": {
            "id": tournament.get("id") if tournament else None,
            "slug": tournament.get("slug") if tournament else None,
            "startDate": tournament.get("startDate") if tournament else None,
            "endDate": tournament.get("endDate") if tournament else None,
        },
        "standings": parse_standings(standings),
        "matches": matches,
        "results": completed,
        "upcoming": upcoming,
        "next_match": next_match,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def main():
    tours = fetch_tournaments()
    if not tours:
        print(json.dumps({"error": "aucun tournoi LFL trouvé"}, ensure_ascii=False))
        sys.exit(1)
    tour = active_tournament(tours)
    if not tour:
        print(json.dumps({"error": "aucun tournoi actif"}, ensure_ascii=False))
        sys.exit(1)
    tid = tour.get("id")
    standings = fetch_standings(tid)
    schedule = fetch_schedule(tid)
    out = build_output(tour, standings, schedule)

    if "--stdout" in sys.argv:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    # silencieux en mode cron (no_agent) : on ne logge que si demandé
    if "--verbose" in sys.argv:
        print(f"OK -> {OUT}  (tournoi {tour.get('slug')}, "
              f"{len(out['results'])} résultats, {len(out['upcoming'])} à venir, "
              f"{len(out['standings'])} sections de classement)")


if __name__ == "__main__":
    main()
