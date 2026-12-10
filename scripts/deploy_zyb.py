#!/usr/bin/env python3
"""
Déploie le site ZYB (Eleventy) : build 11ty + upload FTP o2switch.

Identifiants FTP lus depuis les variables d'environnement :
  FTP_HOST, FTP_USER, FTP_PASSWORD, FTP_PATH (docroot, défaut: teamzyb-esport.lol)

Usage :
  python3 scripts/deploy_zyb.py
"""
import os
import subprocess
import sys
import ftplib
import socket

# Force IPv4 : évite les pends getaddrinfo quand le VPN est actif.
_orig_getaddrinfo = socket.getaddrinfo
def _getaddrinfo_v4(host, port, family=0, type=0, proto=0, flags=0):
    return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
socket.getaddrinfo = _getaddrinfo_v4

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "_site")

from zyb_env import load as _load_env
_load_env()


def load_env():
    env = dict(os.environ)
    # fallback : lire .ftp.env à la racine si présent
    p = os.path.join(ROOT, ".ftp.env")
    if os.path.exists(p):
        with open(p, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env.setdefault(k.strip(), v.strip())
    return env


def build():
    print("==> build 11ty")
    r = subprocess.run(["npx", "@11ty/eleventy"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-1500:])
        sys.exit(1)
    print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "build OK")


def upload(ftp, local_dir, remote_dir):
    for name in sorted(os.listdir(local_dir)):
        lp = os.path.join(local_dir, name)
        rp = f"{remote_dir}/{name}".lstrip("/")
        if os.path.isdir(lp):
            try:
                ftp.mkd(rp)
            except Exception:
                pass
            upload(ftp, lp, rp)
        else:
            with open(lp, "rb") as fh:
                ftp.storbinary(f"STOR {rp}", fh)


def main():
    env = load_env()
    host = env.get("FTP_HOST")
    user = env.get("FTP_USER")
    pw = env.get("FTP_PASSWORD")
    path = (env.get("FTP_PATH") or "teamzyb-esport.lol").strip("/")
    if not (host and user and pw):
        print("missing FTP env (FTP_HOST/FTP_USER/FTP_PASSWORD/FTP_PATH)")
        sys.exit(1)

    build()

    print(f"==> deploy -> {host}/{path}")
    ftp = ftplib.FTP()
    ftp.connect(host, 21, timeout=30)
    ftp.login(user, pw)
    ftp.set_pasv(True)
    # Timeout par opération (upload) : évite un pend si la connexion FTP se fige.
    try:
        ftp.sock.settimeout(30)
    except Exception:
        pass
    try:
        ftp.cwd(f"/{path}")
    except Exception:
        ftp.mkd(f"/{path}")
        ftp.cwd(f"/{path}")
    upload(ftp, SITE, "")
    ftp.quit()
    print("==> OK")


if __name__ == "__main__":
    main()
