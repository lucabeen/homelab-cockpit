#!/usr/bin/env python3
"""adapters.py - v4.3 Adapter-Registry (S2, 27.12.2026).

Registriert die in config/packs.yaml aktiven Adapter.
Grundsatz: bestehende Anbindungen nur registrieren, nicht neu erfinden.
"""
import json

ADAPTERS = {}

def register(name):
    def deco(fn):
        ADAPTERS[name] = fn
        return fn
    return deco

@register("telegram_dropzone")
def telegram_dropzone():
    return {"status": "delegated", "detail": "homelab-dumppoller (Phase 4.4): T1054 -> NocoDB dump_items"}

@register("gmail_readonly")
def gmail_readonly():
    return {"status": "delegated", "detail": "OAuth2 published App, Konfiguration in compose .env"}

@register("smb_inbox")
def smb_inbox():
    return {"status": "delegated", "detail": "Container homelab-smb: /mnt/data/inbox/"}

@register("paperless_webhook")
def paperless_webhook():
    return {"status": "active", "detail": "core/pipeline.py (P4-Spec 12.12.): raw -> clean"}

@register("paperless_ngx")
def paperless_ngx():
    return {"status": "delegated", "detail": "Container homelab-paperless"}

@register("immich")
def immich():
    return {"status": "delegated", "detail": "Container homelab-immich-*"}

@register("obsidian_readonly_export")
def obsidian_export():
    return {"status": "delegated", "detail": "packs/obsidian_cockpit/exporter.py -> Zone 2 Dashboard/"}

@register("telegram_alerts")
def telegram_alerts():
    return {"status": "delegated", "detail": "T15 Verwaltung (Dead Man Switch)"}

@register("nocodb_ui")
def nocodb_ui():
    return {"status": "delegated", "detail": "packs/nocodb_ui/docker-compose.overlay.yml"}

def registry_summary():
    return {k: fn() for k, fn in ADAPTERS.items()}

if __name__ == "__main__":
    print(json.dumps(registry_summary(), indent=2, ensure_ascii=False))
