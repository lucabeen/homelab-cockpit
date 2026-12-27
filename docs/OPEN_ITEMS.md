# Offene Prioritäten (Risiko-Blocker)

## 1. USV 600–800 VA
- [ ] Auswahl + Beschaffung: Zone 1 + USB-SSD + FRITZ!Box + 2.5GbE-Switch
- [ ] Verkabelung & Test (Shutdown-Skript bei Ausfall)

## 2. Hetzner Storage Box (3-2-1-Offsite)
- [ ] Anbindung /mnt/data/backup -> Hetzner (rsync/restic/borg)
- [ ] Sync-Plan (z. B. täglich, retention 7/4/2)

## 3. Restic (Passwort)
- [ ] Neues, bekanntes Restic-Passwort setzen (Repo /mnt/data/backup/restic-zone1)
- [ ] Backup-Job: pg_dump -> restic backup (täglich)

## 4. Rollback-Netz
- /mnt/data/backup/20261226_pre_v43/ (6 pg_dump-Dateien, beide Formate) — intakt
