#!/usr/bin/env python3
"""Charge les variables du .env du profil Hermes dans os.environ (si absentes).

Le sous-process cron/terminal ne réexporte pas forcément toutes les clés
(notamment DEEPSEEK_API_KEY). Ce module lit directement le .env du profil
pour garantir que les scripts (daily_news, recap, deploy) trouvent leurs
credentials, quel que soit le contexte d'exécution.

Usage :  from zyb_env import load ; load()
"""
import os

# Chemin absolu du .env du profil teamzyb-esport (le vrai home utilisateur,
# indépendant du HOME écrasé par Hermes dans les sous-process).
PROFILE_ENV = "/Users/charlesploteau/.hermes/profiles/teamzyb-esport/.env"


def load():
    if not os.path.exists(PROFILE_ENV):
        return
    try:
        with open(PROFILE_ENV, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and k not in os.environ:
                    os.environ[k] = v
    except Exception:
        pass
