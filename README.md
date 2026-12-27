# /opt/homelab — Infrastruktur-Formel (Git-Repo, rein lokal)

P1-T1 aus `PLAN_V343_UMSETZUNG.md` (Spec-Quelle: `homelab v3.4.3.json`,
`migration_plan.phases[0]`). Kein Remote — nur lokale Historie.
Baseline: `baseline-v3.3-pre-migration` (20.12.2026).

## Inhalt
- `docker-compose.yml` — Haupt-Compose (15 Container)
- `litellm/` — `config.yaml` + `token_pings.py` (Context-Gate-Callback)
- `sidecar/` — Bild-Pipeline (pipeline.py, Dockerfile, sweep.sh)
- `dump-poller/` — Telegram-Dump-Zone-Poller (T1054 → n8n)
- `minecraft/`, `minecraft-paper/` — MC-Compose + Paper-Cutover-RUNBOOK
- `haos/haos.xml` — libvirt-Definition der HAOS-VM
- `configs/n8n/` — historische Workflow-Exporte (12.12.)
- `n8n-workflows/` — kanonischer Export aller aktiven Workflows (20.12., via `GET /api/v1/workflows`)
- `nixos/configuration.nix` — READ-ONLY-Kopie von `/etc/nixos/configuration.nix` (Snapshot 13.12.)
- `scripts/` — `backup.sh` (P1-T2), `git-autocommit.sh` (P1-T1)

## Refresh-Register
- **configuration.nix-Kopie:** `cp /etc/nixos/configuration.nix nixos/configuration.nix` + Commit (nach jedem Ben-Rebuild).
- **n8n-Export:** `GET /api/v1/workflows` mit Key aus `secrets/n8n_api_key.txt` (Redactor-sicheres curlrc-Pattern, s. homelab-ops-Skill) → `n8n-workflows/<id>_<slug>.json`; Commit bei Diff.

## Commit-Disziplin (Spec-Regel)
Nach jeder abgeschlossenen Struktur-Änderung sofort semantischer Commit
(`litellm(config): …`, `compose(paperless): …`, `scripts(backup): …`).
Secrets, binäre DBs und Daten-Volumes werden nie committen (`.gitignore`).
Auto-Snapshot als Auffangnetz: täglich per Trigger vom Zone-2-launchd-Job
(`sh.hermes.git-autocommit`); permanenter Zone-1-systemd-Timer folgt im
P1-T3-Ben-Fenster (configuration.nix).