#!/usr/bin/env python3
"""main_worker.py - homelab-pipeline Worker (v4.3, S2-Rest)."""
import subprocess, time, os, json

POLL = int(os.environ.get("PIPELINE_POLL_SEC", "60"))
POSTGRES_USER = os.environ.get("POSTGRES_USER", "homelab")
POSTGRES_DB = os.environ.get("POSTGRES_DB", "homelab")

def sh(cmd, timeout=120):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, "timeout"

def log(msg): print(f"[pipeline] {msg}", flush=True)

def litellm_online():
    try:
        import urllib.request
        urllib.request.urlopen("http://homelab-litellm:4000/health/liveliness", timeout=5)
        return True
    except Exception:
        return False

def db():
    import psycopg2
    return psycopg2.connect(host="homelab-postgres", user="homelab", dbname="homelab", password="cc8d06e90ba97a7ae50bce70216a14f4b7e486ba6723b98a").cursor()

def ocr_kandidaten():
    if not litellm_online():
        log("litellm offline, Skip"); return
    try:
        c = db()
        c.execute("SELECT id, raw_name FROM life.receipt_items ORDER BY id DESC LIMIT 20")
        rows = c.fetchall()
    except Exception as e:
        log(f"OCR: DB-Fehler {e}"); return
    log(f"OCR-Kandidaten (receipt_items): {len(rows)}")

def dump_to_nocodb():
    try:
        c = db()
        c.execute("SELECT count(*) FROM runtime.dispatch_queue WHERE status='pending'")
        log(f"dump_queue pending: {c.fetchone()[0]}")
    except Exception as e:
        log(f"dump_queue Fehler: {e}")

def kanban_idle():
    try:
        c = db()
        c.execute("SELECT count(*) FROM runtime.dispatch_queue WHERE status='ready'")
        log(f"dispatch_queue ready: {c.fetchone()[0]}")
    except Exception as e:
        log(f"dispatch Fehler: {e}")

def obsidian_export():
    """obsidian_cockpit: Dashboard/-Export (abrechnung, steuerposten, systemstatus)."""
    try:
        import sys as _s; _s.path.insert(0, "/opt/homelab")
        from packs.obsidian_cockpit.exporter import CockpitExporter
        CockpitExporter(
            "host=homelab-postgres dbname=homelab user=homelab "
            "password=cc8d06e90ba97a7ae50bce70216a14f4b7e486ba6723b98a",
            target_dir="/opt/homelab/Dashboard/",
        ).export_all()
    except Exception as e:
        log(f"obsidian_export Fehler: {e}")

LAST_EXPORT = 0.0
EXPORT_EVERY = int(os.environ.get("OBSIDIAN_EXPORT_SEC", "1800"))  # 30 min

def git_auto_push():
    """Repo 1 (homelab-cockpit): nur bei echten Änderungen committen + pushen."""
    try:
        import subprocess
        def g(*a):
            return subprocess.run(["git", "-C", "/opt/homelab"] + list(a),
                                  capture_output=True, text=True, timeout=60).stdout.strip()
        g("add", "-A")
        if g("diff", "--cached", "--quiet") == "" :  #仍有 gestaged -> committen
            g("commit", "-m", "auto: Dashboard/Architektur-Änderungen")
            g("push", "origin", "main")
            log("git push:committed+pushed")
    except Exception as e:
        log(f"git_auto_push Fehler: {e}")

def loop():
    global LAST_EXPORT
    while True:
        try:
            ocr_kandidaten(); dump_to_nocodb(); kanban_idle()
            if time.time() - LAST_EXPORT >= EXPORT_EVERY:
                obsidian_export(); git_auto_push(); LAST_EXPORT = time.time()
        except Exception as e:
            log(f"Fehler: {e}")
        time.sleep(POLL)

if __name__ == "__main__":
    log("homelab-pipeline gestartet (S2-Rest)")
    loop()

def git_auto_push():
    """Repo homelab-cockpit: nur bei echten Änderungen committen + pushen."""
    try:
        import subprocess
        def g(*a):
            return subprocess.run(["git", "-C", "/opt/homelab"] + list(a), capture_output=True, text=True, timeout=90).stdout.strip()
        g("add", "-A")
        if g("diff", "--cached", "--quiet") == "":
            g("commit", "-m", "auto: Dashboard/Architektur-Änderungen")
            out = g("push", "origin", "main")
            log("git: committed + pushed")
        else:
            log("git: keine Änderungen")
    except Exception as e:
        log(f"git_auto_push Fehler: {e}")
