# Cron-Inventar v4.3 (Stand 27.12.2026)

## Zone 1 — systemd (aktiv)
| Unit | Zeitplan | Status |
|---|---|---|
| homelab-backup.timer | täglich 03:00 | aktiv (pg_dump → /opt/homelab/backups + /mnt/data/backups) |
| homelab-haos-backup.timer | täglich 03:30 | aktiv |
| homelab-bitrot.timer | 01.01. jährlich 05:00 | aktiv |

## Zone 2 (Mac) — Hermes jobs.json (15 Jobs)
| Job | Cron | Status |
|---|---|---|
| Memory-Hygiene (#2) | 0 18 * * 0 | disabled |
| Morgen-Briefing (#5) | 30 7 * * 1-5 | disabled |
| Weekly-Digest (#6) | 30 18 * * 0 | disabled |
| Skill-Harvesting (#7) | 0 16 * * 6 | disabled |
| Daily-Tip (#8) | 0 12 * * * | disabled |
| SSD-RAM-Wächter (#19) | 0 22 * * * | disabled |
| Beleg-Matching-Sweep | */30 * * * * | disabled |
| Datei-Sweep Inbox | 15,45 * * * * | **enabled** |
| Monatsbericht | 0 8 1 * * | **enabled** |
| Ideen-Hub-Durcharbeitung | 0 10,15,20 * * * | disabled |
| Quartiermeister-Tick | */30 * * * * | disabled |
| Quartiermeister-Digest | 0 17 * * * | disabled |
| DEEP-Reaper | */5 * * * * | disabled |
| Aktivitäts-Sampler | */5 * * * * | disabled |
| Dispatch-Poller (4.5) | */2 * * * * | disabled |

Reaktivierungs-Regel: disabled = Umbau PLAN_V343 pausiert → nach Umbau-Abschluss wieder aktivieren (Memory-Kürzung 20.12.). DEEP-Reaper bleibt dauerhaft disabled.
