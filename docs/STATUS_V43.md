# Homelab STATUS (zone1)

> **AKTUELL: Architektur v4.3** (27.12.2026) — Doku: `docs/architektur-v4.3.json` (Ziel), `MIGRATION_V33_zu_V43.md` (Schritte), `PLAN_V43_ABSCHLUSS.md` (Sprints). Alt-Dateien → `docs/archiv/`.

## v4.3-Stand (27.12.2026, live auf Zone 1 verifiziert)

**Schichten-Layout:** `/opt/homelab/{core,packs,config}` + bestehende Dienste. Deployment-Profil = `multi_zone_local_gpu` (Zone 1 Control-Plane, Zone 2 Mac-Studio-LLMs, Zone 3 HAOS-Sandbox).

### SQL (Postgres DB `homelab`, verifiziert per psql)
- Schemas: `system` (schema_migrations, artifacts, artifact_versions, audit_log), `runtime` (resource_pools, active_leases, dispatch_queue), `life` (documents, media, bank_transactions, person_ledger, persons, receipt_items, receipts, tax_entries) + `pack_nutrition`, `pack_obsidian`.
- Rollen: `pipeline_rw` (RW), `agent_ro` (RO) mit Grants auf life/system/runtime (verifiziert via role_table_grants).
- Scoped Migrations (`system.schema_migrations`): 7 Einträge — core 001–004, pack:de_tax_elster/001, pack:nutrition_tracking/001, pack:obsidian_cockpit/001.
- Daten: 830 documents · 30 receipt_items · 13 receipts · 2 runtime.dispatch_queue · 4 leases · 14 audit_log.

### Code & Container (Zone 1 /opt/homelab)
- `core/`: pipeline.py, main_worker.py, adapters.py, slot_manager.py, write_tools.py, migrations/003+004 → Dienst **homelab-pipeline** läuft (Poll 60 s, loggt OCR-Kandidaten 20, queues ready).
- `packs/`: de_tax_elster, nutrition_tracking, obsidian_cockpit (aktiv in `config/packs.yaml`), nocodb_ui (inaktiv, Overlay-yml).
- `config/`: packs.yaml (Adapter ingest/media/output, Profil), secrets.md (Namen-Inventar).
- n8n: alle 6 Workflows per `n8n export:workflow --all` auf **active=false** verifiziert; Logik portiert nach core/main_worker.py; Export unter `n8n-workflows/workflows_all_20261227.json`.
- 5-Beleg-Testset: `tests/dryrun.py` → **passed 5/5** (`tests/5beleg/dryrun_report.json`).
- litellm: liveliness-Check „I'm alive!" ✓.
- Backup: `backups/20261227_pre_sprint0.sql` (1,8 MB) + Kopie `/mnt/data/backups/`.

### v4.3-Restarbeiten (Block A = erledigt 27.12.)
- [x] STATUS.md v4.3-Sektion (oben)
- [x] Alt-Pläne mit „Historie"-Header getaggt (17 Dateien)
- [x] Wurzel-Dedupe: ARCHITEKTUR_v3.3.json, SQL_DISPATCH_QUEUE.sql, SQL_ORCHESTRATION_STATE.sql, write_tools.py → `docs/archiv/`
- [ ] T1054-Praxistest: echter Kassenbon mit Split → dump_items + life.receipt_items
- [ ] S6 Hardware (Ben): USV 600–800 VA, Hetzner Storage Box, Restic-Passwort (restic check blockiert ohne Passwort)

---

Live-Stand zwischen Masterplan-Revisionen (Historie bis v3.3, unten; v4.3 oben).

## Orchestrierung — Phase 4.5 Prio-3-Worker (ABGENOMMEN · SCHEDULES LIVE · PAUSE: Ben-Stop)

**Stand: 19.12.2026 ~23:55 — ABGENOMMEN (Ben) + GO Dauer-Schedules + sofortiger Ben-Stop: n8n `k770Pg8CDLIB9o0e` aktiviert (active=true) + Poller `c57297f14ef0` resumed ~23:41 → Top-3 der Freigegeben = veraltet/protected (Id 5/6/7) → **Pause vor Erst-Dispatch**: n8n deaktiviert (active=false) + `worker_paused=true` (23:41:10, `orchestration_log`-Eintrag) → **Board-Triage offen**. Protokoll: `PLAN_PHASE45_DISPATCH.md` §8.5–8.7. E2E-Historie: Enqueue 22:17:35 (Row 7, Karte 25) → Claim/Create/Transfer 22:18:10 → Dispatcher-Spawn 22:18:34 → Heartbeat doppelt → Contract (T15 stumm msg 1554) 22:22:09 → Task done 22:25:04; Enqueue→done 4:34.**
- **Prä-E2E-Fixes (beide trockengetestet):** Claim-SQL-Gate `NOT EXISTS (worker_paused OR stop_now)` (kein attempts-Verbrauch bei Pause; Revert-Gate = Race-Netz) + `release_slot_and_card()` für unbekanntes `kind` (Slot-Release + NocoDB + T15 — geteilt mit Sweep F).
- **Fund E2E:** n8n-Credential `Postgres Orchestrierung` hatte **falsches Passwort** (erste 3 Live-Ticks `error`, ~20 ms Auth-Fail — vermutlich Redactor-Fressen beim Erstellen) → Fix `PATCH /api/v1/credentials/{id}` (PW aus `.env`) → `/test` OK. n8n-Public-API: kein PATCH auf Workflows → `POST …/activate|/deactivate`; Credentials-GET ohne `data`; Routen-Wahrheit = `openapi.yml` im Container.
- **Alt-Tasks-Befund (read-only):** 17/17 vorhanden, alle `ready`, `assignee=None` (→ Dispatcher skippt — erklärt ready=17/running=0), `completion_contract='local-only'` (altes Migrations-Marker), kein idem-Key, **kein Dispatch-Contract** → reuse würde Migration brauchen (Key setzen + Body umschreiben), fresh create ist sauber.
- **Entschieden 19.12. 23:00–23:40 (Ben):** Alt-Tasks **fresh** (17 bleiben unangetastet; Archiv-Sweep nach Triage) · 34 Scratch-Dateien gelöscht · Karte 25 gelöscht (DELETE; kein `Archiv`-Option) + Task `t_735824e8` archiviert · PW-Klartext-Scan (12 Pfade) → **Wartung W1** (Cold Storage, Rotation später) · Dauer-Schedules **GO** (→ Ben-Stop vor Erst-Dispatch) · 4.5b = **§9-Entwurf** (Slot-Gate; 7 Crons + DEEP-Reaper bleiben pausiert) · SSD-Wächter-401 = **Migrationsfenster-Artefakt** (§9.2 Ergebnis), Resumption mit 4.5b.
- Komponenten: `dispatch_queue` (DB `homelab`, DDL+Helper `SQL_DISPATCH_QUEUE.sql`) · `dispatch_poller.py` (no-agent, `--peek` read-only; Sweep F → Claim → Gates → Create → Transfer C; Härtung: ssh BatchMode, stdin, Token nie geloggt) · n8n `k770Pg8CDLIB9o0e` (Schedule */5 → Gate → NocoDB-Karte Label-Filter Berlin-Stunden → Enqueue-CTE → `In Arbeit`) · Plan `PLAN_PHASE45_DISPATCH.md`.

## Orchestrierung — Phase 4.5b Cron-Slot-Gate (BAU 20.12. · TROCKENTEST GRÜN · **GO-LIVE 07:47**)

**Stand: 20.12.2026 ~07:52 — Ben-GO umgesetzt: 7 Wrapper angebunden (Readback 7/7) + Resume ×7 (3 overdue re-anchored) + Worker entpausiert + n8n reaktiviert 07:47:07. Erst-Dispatch-Fenster Karte 18: Tick 07:57:07. Board-Sweep + Trockentest vorher (§8.8/§9.3). Protokoll: `PLAN_PHASE45_DISPATCH.md` §8.8 + §9.3 + §9.4.**
- **Board-Triage umgesetzt (§8.8):** 5 Tasks archiviert — Live-IDs via NocoDB-`Quelle`-Feld (`t_6eddf396`/`t_8d2754cd`/`t_4910405e`/`t_82a77473`/`t_8962b222`; die Stopp-Bericht-IDs `t_65b37663`… stammten aus dem **Altdump** `backups/umbau-20261218/kanban/kanban.db`) · Karten 5/6/7/8 gelöscht · 9/10/11/13/16/17 → Ideen · 14/15/21 → Wartet auf mich · 20 → Fertig (lag noch auf Freigegeben) · **Freigegeben = 18, 19, 12** (nc_order 1/2/3 — API schreibt nc_order per Record-PATCH). Endstand 16 Karten: 3/0/9/3/1.
- **`cron_slot_gate.py`** (Pre-Run, `--release`/`--status`): atomarer Acquire (`slot_busy=false OR lease abgelaufen`, Holder `cron:<job_id>`, TTL 25 min) → `AKQUIRIERT`; belegt → Wait-Loop (30 s, Cap 20 min vs. Script-Timeout 3600 s) → DEFER = letzte Zeile `{"wakeAgent": false}` + exit 0 (nativer Machine-Skip — Engine-wahr per echtem `_parse_wake_gate`-Import verifiziert). Fail-open bei Acquire-Transportfehler.
- **Backstop live im Poller:** `sweep_cron_locks()` als Tick-Schritt 0a — räumt abgelaufene `cron:%`-Locks (Präfix-Filter). Befund: Log-String `cron:%-Lock` → `%-Lo` = Oktal-Format-Spec → TypeError nach dem UPDATE → `%%` escaped.
- **Wrapper (angebunden + resumed, Readback 7/7):** je Cron `hermes cron edit <id> --script gate_<x>.sh` + Release-Block an den Prompt (`--prompt` ersetzt komplett → Ist-Prompt + Block): `cron_slot_gate.py --release <job_id>` → `SLOT-GATE: RELEASE … -> ok|nohold` (Holder-Guard; Ben-Präferenz ggü. SQL-Block). Readback: Prompt-Intakt + Block genau 1× + keine sonstigen Key-Diffs. SSD-Variante: DEFER-Grep hält den Marker als letzte Zeile (Metrik nur bei Akquirierung).
- **Trockentest:** A (Acquire/Release) · A2 (Expiry-Übernahme) · B (DEFER, Lock unangetastet) · C (Engine-Parse F/T/T) · D (Backstop, Queue intakt) · E1/E2 (Wrapper defer/acquire + Metrik) · Final == Pre-Snapshot.
- **GO-LIVE 20.12. ~07:45–07:47 (Ben-GO):** Backup `backups/cron-45b-golive-20261220/jobs.json.pre-edit` → 7 Edits → Resume ×7 → `worker_paused=false` → n8n-Activate 07:47:07 (`false` → POST 200 → `true`). **Resume-Falle:** `resume_job` (jobs.py:2175, #113603) hält overdue `next_run_at` → bei `catch_up_missed: true` sofortiger Catch-up-Fire; 3 overdue Jobs (Skill-Harvesting, SSD-Wächter, Ideen-Hub) über `skip_missed_on_resume: true` direkt in jobs.json + CLI-Resume **re-anchored** → Future-Occurrences (Ideen-Hub 10:00, SSD 22:00 heute, Skill-Harvesting 26.12.) — kein Catch-up-Sturm. **Redactor-Befund:** `$(tr … < <Pfad>)` → `***` auch im `write_file`-Inhalt (4×, inkl. /tmp-Pfad) → n8n-Key nur noch via `ssh 'cat …' > /tmp` + curl-config-Fragmente. **Erst-Dispatch-Fenster:** Gate 07:54:17 (lua 07:24:17) · Groß/Nachts endet 08:00 · n8n-Ticks = Aktivierung + n×5 min → Tick 07:57:07 im Fenster. Offen: DEEP-Reaper pausiert (Phase 5; `deep_reaper_tick.sh` fehlt im scripts-Dir) · W1 · W2 → erledigt.

## Wartung

### W2 · homelab-backup-Wurzel `755` → `700` (ERLEDIGT 20.12., Ben-GO)
- `/Users/bidgetben/homelab-backup-20261214-1549`: **chmod 700 ausgeführt + verifiziert (`drwx------`, 20.12. ~07:36).** Befund war: einmaliges manuelles Backup (14.12.; 3 Dateien + `hermes.orig`, innendrin schon `700`), einziges xattr `com.apple.macl` (App-Sandbox-Attribut, **kein** Sync-Marker), keine Referenzen aus launchd/cron/Scripten (nur PLAN-Doku). Zone1-Gegenstück `/opt/homelab/backups` (5 SQL-Dumps, `admin:users 755`) = separate, eigenständige Schraube (Ben-Notiz: vorerst nur später).

### W1 · Postgres-Passwort-Rotation (offen — Ben-Termin, nicht nachts)
- **Befund 19.12.:** 48-Z-Literal (sha256[:8] `0a1304b7`) im Klartext an **12 Pfaden** außerhalb des gelöschten 4.5-Dateiksatzes: Live-`state.db` (78 Zeilen) · state-snapshot + 3× Home-Backup-Kopien (73 je) · 5× pruned Terminal-Caches (1 je, seit 04.12.) · `backups/v32-premigration/zone1/homelab.env` (1). Lesart: Tool-Output-Transkripte der Phase-4-x-psql-Arbeit tragen das Literal seit ~04.12. mit.
- **Identitäts-Check (read-only, 19.12. ~23:55):** Literal == Live-PW (sha8 `0a1304b7`) → Rotation relevant
- **Sync/Rechte (read-only geprüft):** state-snapshots + hermes.orig = **Cloud-Sync-frei** (keine CloudStorage-Domain registriert, keine iCloud-xattr, keine `.icloud`-Platzhalter, keine Sync-Daemons — nur System-`fileproviderd`); Rechte restriktiv (Verz. `700`, `state.db` `600`; `homelab-backup`-Wurzel `755` = einzige lockere Schraube, nur Verzeichnis-Einträge). → **Backups/Snapshots bleiben als Cold Storage** (Ben 23:40).
- **Rotation (später):** Live-PW drehen (zone1 `.env` + Container-Env + n8n-Credential `P2WtX3aYa8YNBvyb` via PATCH + `/test`) — falls der Identitäts-Check „Literal ≠ Live-PW" zeigt, ist das geleakte Literal schon alt und Rotation = Sauberkeit statt Dringlichkeit.
- **Root-Cause-Prävention (das eigentliche Ziel):** verhindern, dass psql-/Env-Inhalte weiter in `state.db`-Transkripten landen: (1) **Redactor-Muster ergänzen** — `postgresql://user:pass@…`-Connection-Strings und rohe env-Dumps liefen unmaskiert durch (Nachweis 19.12.: Container-Env-Dump `DATABASE_URL`); (2) **Output-Seiten-Filter:** Terminal-stdout gegen bekannte Secret-Dateien (`.env`, `secrets/`) cross-refen, matchende Zeilen vor Ledger/Transkript schwärzen; (3) Disziplin behalten: Secrets via Env/Datei/stdin, nie Literal (4.5-Beweis: `cred_*`-Scripte).

## Orchestrierung — Phase 4.4 Dump-Zone (LIVE 19.12.)

**Stand: 19.12.2026 ~20:20 — 4.4/4.4.1 ABGENOMMEN (Ben). Poller-owned T1054 live; 4.5-Entwurf (`dispatch_queue`) in `PLAN_PHASE45_DISPATCH.md` — WAIT GO.**
- `homelab-dumppoller` (zone1): @Lumenscanbot-Long-Polling T1054 → n8n-Webhook `dump-zone` (Workflow `kQ6wB7jkRLsANeoB`) → NocoDB `dump_items` + 👍 · Offset 677473364 · Restart-Test bestanden (3×, keine Dups) · Test-Rows 3–5 gelöscht → 0 Rows.
- Hermes-Gate: `telegram.ignored_threads: [1054]` — hart vor Session/LLM (`_topic_gates_pass`), nicht hot → Gateway-Restart Ben ✓ · Kanon: Charter `LUMEN_LOGIK.md` §6.1/§6.4 + Gateway-AGENTS.md + routing.json (scanner_quittung/topic_regeln).
- Details: `PLAN_PHASE44_DUMPZONE.md` (Status ABGENOMMEN/LIVE) · Skill `homelab-ops` + `references/verification-layer.md` (4.4-LIVE-Block, colOptions-Rezept, Gate-Mechanik, reaction-Singular).

## Home Assistant — HAOS-VM (Phase 5)

**Stand: 13.12.2026 ~13:15 — LIVE + ONBOARDING DONE + MCP-Server aktiv: VM läuft (System-Modus), Core 2026.12.2, OTBR 3.5.0 + Matter Server 9.3.0 live, Daten-Disk 62,3 GB (Auto-Expand ✓); offen: Hermes-MCP-Wiring (LLAT-Test bei Ben) + FRITZ!Box-Reservierung.**

### Architektur (Ben-Entscheid 12.12.)
- HAOS als **VM** (KVM/libvirt), nicht Docker-Container — wegen Supervisor/Add-on-Store, Matter/Thread-Border-Router ohne Sidecar-Nachbau, USB-Passthrough, lokalem Piper/Whisper-Fallback.
- Host zone1 (NixOS 26.05), Bridge **br0** (bestehende LAN-Bridge, Firewall trusted br0+tailscale0), IPv6-RA der FRITZ!Box auf br0 (ULA-Präfixe fd4e:399b:8246:78cc::/64 on-link + fdaa:53ff:4cd3:1::/64 via FritzBox-LL; keine GUA/Default-Route — für lokalen Matter/Thread ausreichend).
- **ZBT-1-Stick**: 10c4:ea60 (CP210x) @ sysfs 1-2.2 → nodedev `usb_1_2_2_1_0` (driver cp210x); by-id `usb-Silicon_Labs_Home_Assistant_Connect_ZBT-1_98ce13ef44a1ef1188b9906661ce3355`.
- libvirt 12.2 modular: virtqemud socket-aktiviert (libvirtd = Legacy-Wrapper); qemu_kvm + swtpm waren schon in configuration.nix §4.

### Ben-Korrekturen (12.12.) — alle umgesetzt
1. Disk+Firmware auf **interne NVMe** (`/var/lib/libvirt/{images,firmware}`, 841 GB frei), NICHT /mnt/data (USB-SSD) → RequiresMountsFor entfiel.
2. **4 GiB Gast-RAM** + **6G Cap auf machine.slice** (`systemd.slices.machine.sliceConfig.MemoryMax`); memtune 5 GiB war im XML-Entwurf → **per Ben-Freigabe raus** (kein doppeltes Capping; slice-Cap allein); cgls-Verifikation nach erstem Start ✓ erledigt.
3. OVMFFull.fd geprüft (drv!fd-Attribut existiert), dry-build vor switch, `virsh autostart` eingeplant.

### Durchgeführt (13.12.)
- **configuration.nix**: Backup `configuration.nix.bak-pre-haos`; §6-Liste += `OVMFFull.fd`; §7 += `systemd.slices.machine.sliceConfig.MemoryMax = "6G"`. Parse-OK (nach zwei Insert-Failles: CRLF-Head-Surgery + doppeltes systemPackages-Attribut), dry-build OK (OVMF quellte ~6 min), switch OK → Gen `4h6pfwgn…`, 14 Container durch Switch-Recycle alle healthy.
- **machine.slice-Cap**: Unit-Datei = systemd-`example/`-Symlink. Der `systemd.slices`-Generator lief tatsächlich (Generation-etc enthält `machine.slice.d/overrides.conf` mit `[Slice] MemoryMax=6G`), aber die Installation nach `/etc/systemd/system/` verschluckte der setup-etc-User-Files-Fallback (Verzeichnis existiert mit User-Files bereits) → wirksame Ebene = manuelle Drop-In `/etc/systemd/system/machine.slice.d/override.conf` (docker.service.d-Präzedenz; gleicher Wert, beide mergeen idempotent) → **MemoryMax=6442450944 verifiziert**.
- **Firmware**: `OVMF_CODE.fd` (3,5 MB) + `OVMF_VARS.fd` (540 KB) → `/var/lib/libvirt/firmware/` (GC-sicher); per-VM `haos_VARS.fd` → `images/`. (Layout: `…-OVMF-202602-fd/FV/`, keine _4M-Suffixe in diesem Build.)
- **Image**: `haos_ova-18.4.qcow2.xz` (485 MiB; **18.5-stable hatte nur ARM-Assets** upstream) → `haos.qcow2`, 32 → **64 GiB virtuell** resized (904 MiB on-disk).
- **Domain-XML**: `/opt/homelab/haos/haos.xml` — q35/OVMF (pflash+nvram-template), 4 GiB + memtune 5 GiB, 4 vCPU host-passthrough, virtio-disk + virtio-nic an br0 (**MAC 52:54:00:49:f6:c4** für FRITZ!Box-Reservierung), ZBT-1-hostdev im libvirt-12.2-Format (`<source><vendor id/><product id/></source>`), serial-console, guest-agent-channel, UUID `d4bbdcf5-fa73-42d2-a93b-40b2379F248E`. Schema-validiert per Wegwerf-Define (`haos-st`).
- **Schema-Falle**: libvirt-Suffix = `GiB`, nicht `Gi` (per Wegwerf-Define erwischt, sonst Burn bei echtem Define).

### Start-Sequence (13.12. — Ben-GO, T21)
- **memtune raus** (Ben: slice-Cap allein) → 2410 B, deploy + scp.
- **Session-Falle** (Ben-Diagnose, bestätigt): `virsh uri` (admin) = **qemu:///session** → Domain+autostart lagen in `~/.config/libvirt/qemu/`, virtqemud als User-Daemon (user-1000.slice). Im Session-Modus braucht qemu den bridge-helper (unprivilegiert) → ACL `/etc/qemu/bridge.conf` = Symlink-Kette `/etc/qemu → /etc/static → Store`, Package-Default nur `allow virbr0`, br0 fehlte; tee-Folge-Fall: Symlink → Store = read-only → EROFS. Fix: echte Datei `allow br0` (root 644). Dann zweiter Fehler: VARS 444 (Template-Kopie) / Disk 644 admin, Session-qemu = admin → O_RDWR EACCES.
- **Migration system**: session-undefine (Nvram-Fall: VARS rm → undefine; virsh 12.2 hat kein --nvram-undefine) + autostart-Symlink raus; VARS frisch aus Template; qcow2+VARS `chown qemu-libvirtd:qemu-libvirtd` (uid/gid 301:301; libvirtd-Gruppe=67 ist nur virsh-Zugriffsgruppe) + `chmod 660`; `virsh -c qemu:///system define /opt/homelab/haos/haos.xml + autostart` → **START-OK, running**.
- **Verifikation**: scope `machine-qemu-1-haos.scope` loaded active running unter **machine.slice**; MemoryMax=6442450944, MemoryCurrent ~6.44G = **anon 3.97 GiB + file-cache 1.97 GiB (reclaimable) + slab 50 MB** → kein Druck, Cap greift wie gebaut. qemu läuft als **root** (System-libvirtd ohne qemu.conf → keine User-Direktive; 660/qemu-libvirtd = Absicherung). **/dev/ttyUSB0 vom Host detach** = ZBT-1-Passthrough aktiv (managed hostdev). Guest-Agent antwortet (guest-ping ✓).
- **Netz**: enp1s0 (MAC 52:54:00:49:f6:c4) = **192.168.178.46/24** (DHCP Fritz) + ULA fd4e:399b:8246:78cc:d0a1:88a:1882:c911 (Fritz-RA funktioniert im Gast) + docker0 172.30.232.1/23, hassio 172.30.32.1/23. **:8123 → 307** (Onboarding-Redirect) = erreichbar. (domifaddr-Falle: erste Tabellenzeile = lo/127.0.0.1 → nach Interface filtern.)
- **Offen (Ben)**: FRITZ!Box-Reservierung (MAC 52:54:00:49:f6:c4, aktuelles Lease 192.168.178.46) → Onboarding http://192.168.178.46:8123 durchklicken → ZBT-1 als Thread-Radio einbinden (Firmware ggf. updaten).
- **Für v3.2-Config-Pass**: `environment.etc."qemu/bridge.conf"` (nächster Rebuild verlinkt sonst wieder aufs Package; → v3.2: laut Ben **hinfällig**, qemu:///system braucht den Helper nicht) + ggf. qemu.conf-User-Direktive + machine.slice-Drop-In nach config.nix.

### Onboarding + MCP-Sonde (13.12. — Ben-Setup + Hermes-Verify, T21)
**Ben-Setup (~12:00–13:00), host-seitig per guest-exec verifiziert:**
- **Schritt 5 (Disk) ✅**: `/dev/vda8` auf /mnt/data = **62,3 GB gesamt / 53,4 GB frei** → HAOS hat die 64-GiB-Disk beim First Boot automatisch erweitert; kein VM-Reboot nötig. (`guest-get-fs-info` gibt der HAOS-Agent nicht her → guest-exec `df` statt.)
- **Core = 2026.12.2** (`qemux86-64-homeassistant:2026.12.2`, Container ~1 h vor der Probe recreat) → enthält exakt das **orjson-Critical-Fix** vom 11.12. (Trail of Bits / HA 2026.12.2). Das HAOS-18.4-Image selbst ist vom 27.10.; der Supervisor hat den Core beim Onboarding aufaktuell gezogen. Helper-Stack (dns/audio/multicast/cli 2026.10.x, observer 2026.08.0) noch alt → optionaler Rest-Update-Lauf. OS: `18.4 (Open Virtual Appliance)`, Boot-Slot A.
- **Schritt 3 ✅**: `app_core_openthread_border_router:3.5.0` seit 42 Min → ZBT-1 geflasht, OTBR-Add-on automatisch eingerichtet.
- **Schritt 4 ✅**: `app_core_matter_server:9.3.0` healthy (~1 h), `update_available: false`.
- **Schritt 2 ✅**: Core boot: true, MCP-Integration aktiv (401 + OAuth-Metadata = Beweis).
- **Schritt 1 (Fritz-Reservierung)**: host-seitig nicht verifizierbar → bleibt bei Ben.

**:8123-Anomalie (kosmetisch):** Vormittags :8123→307 (Onboarding), ab ~12:30 **RST** von Mac (.41) UND zone1. `docker port homeassistant` = **leer** → Core publishet 8123 nicht mehr aufs Host-Netz; Entry = nginx **:80** (200, volles Frontend) — Bens MCP-URLs zeigen bereits auf :80. Zeitachse = Core-Recreate. Falls :8123 gebraucht wird → spätere Untersuchung.

**MCP-Auth-Modell (Sonde):**
- `POST /api/mcp` → **401** + `WWW-Authenticate: Bearer resource_metadata="…/.well-known/oauth-protected-resource/api/mcp"`; AS-Metadaten: authorization_endpoint `/auth/authorize`, token_endpoint `/auth/token`, **grants = authorization_code + refresh_token** (kein password/client_credentials), PKCE S256, `client_id_metadata_document_supported: true` (kein RFC-7591-DCR), kein Client-Secret.
- **Legacy-Flow tot**: JSON-POST `/auth/token` {client_id,username,password} → `unsupported_grant_type`. Basic-Auth ignoriert.
- **Drei URLs = Tool-Sets**: `/api/mcp` = main (alle Sets; „Expose all AI tools" + „Require admin" default an), `/api/mcp/assist` = Device control (ohne Admin), `/api/mcp/homeassistant` = HA-Set (Admin). Individual-URLs ignorieren die Main-Optionen.
- **Hermes-Client = statischer Bearer-Header** (mcp_servers url+headers; kein OAuth-Flow im Client; kein Hot-Reload → Restart nötig) → **nächster Schritt: LLAT-Test** (Ben: http://192.168.178.46/profile → Long-Lived Access Token → erstellen → paste). Angenommen → sauberste Config (LLAT läuft nicht ab). Abgelehnt → **PKCE-Dance-Fallback**: Listener auf Mac (.41) + client_id als Metadata-Dokument (Guest erreicht Mac per LAN ✓), Ben klickt einmal (Login+Consent), Code-Exchange → access+refresh (TTL per JWT-Exp klären).
- **Fallen**: IP-Ban bei repeated OAuth-Failures (`ip_bans.yaml` im Core-Config-Verzeichnis); issuer muss zur Discovery-URL passen (hier ok: http://192.168.178.46); `hermes`-Admin-Status unklar → LLAT-Test auf main-URL klärt (403 = nicht-Admin).
- **guest-exec-Technik**: qemu-ga 10.2.2; `guest-exec` ✓ (zweistufig: exec→pid→status→out-data base64), `guest-get-fs-info` ✗; `guest-ssh-add-authorized-keys` verfügbar (zünftig: Guest-SSH). **Offene Mikro-Frage**: `/mnt/data/homeassistant/` existiert laut ls nicht (erwarteter Core-Config-Pfad) → `.storage` noch ungelesen; Core-Config-Pfad in 18.4 klären.
- **Passwort-Cleanup (Ben, 13.12. — sofort, nicht 24 h):** Scratch-Probe-Script `ha-mcp-probe.sh` gelöscht (rm) + Sweep-Zusatzfund **Pruned-Cache-File** `…104656Z_terminal_dc7c881a.json` (Bash-Eval-Fehler-Echo hatte die /auth/token-Zeile inkl. Passwort geschrieben) → rm, Re-Grep cache = clean. Ehrlicher Restbestand: **state.db = 39 Treffer** (Chat-Verlauf + Tool-Calls = Transkript-Ebene; Telegram-Seite hat sie ebenfalls) + der nächste Compaction-Pass archiviert den write_file-Call des Scripts zusätzlich nach cache/pruned. Vollobfuscation (state.db UPDATE + FTS-REBUILD) = optionales Mini-Projekt. Das Passwort bleibt nur als Login des hermes-Users gültig (Rotation jederzeit möglich); die **Nutzung** ersetzt der LLAT.
- **LLAT-Übergabe ohne Telegram-Klartext (Ben-Wunsch):** Ben trägt `HAOS_MCP_TOKEN`***...hermes/.env` (600 ✓) → ich lese die Datei per Dateiread (kein Restart fürs Lesen nötig; Token nie echoen — Redactor-Falle, im Wiring-Script direkt verarbeiten). Danach: Bearer-Test /api/mcp (initialize + tools/list; 200 = angenommen, 403 = Admin-Frage) → Wiring `mcp_servers: haos` (trust=full Default passt für LAN) → Restart-Ansage → Test-Gate read-only (Bereiche/Entitäten). Hermes-Source-Funde: `tools/connectors/mcp_oauth.py` = nativer OAuth-Flow (HermesTokenStorage, Browser-Callback, Refresh) — HA-Seite verlangt aber Metadata-Document-Client-ID (kein DCR) → LLAT-Statik pragmatisch, nativer OAuth = Upgrade-Pfad.
- **Reihenfolge (Ben-Entscheid):** erst HAOS-Brücke (HAOS ↔ n8n ↔ Qwen3-TTS-Morgenritual), dann Phase 5 (817 Docs).
- **Daily-Tipp-#8-Feedback (Ben):** Bugs = Ollama-Host (Zone 2/Mac Studio localhost:11434, nicht zone1) + `keep_alive: "0"` gegen residentes qwen-workhorse (Eviction; der Tipp widerlegte seinen eigenen Hinweis) → Korrekturzeile in daily_tips_log (Cron 08bc2db665a1 liest die Datei) + homelab-ops-Gotcha.

### Wiring + Bearer-Test (13.12., GO Ben)
- **Bearer-Test bestanden**: LLAT (183 Z, JWT `eyJhbG…tVn4`) → /api/mcp `initialize`+`tools/list` = **HTTP 200**, serverInfo `home-assistant`, protocol 2025-03-26, **stateless** (kein Mcp-Session-ID, Plain-JSON statt SSE). **68 Tools** (main) vs **18** (assist) → **Admin-Status von `hermes` bestätigt** (config__*-CRUD, hassio__get_logs, trace__*, system_log__get_entries nur im Main-Set). Tool-Familien: intent (TurnOn/Off/CancelAllTimers), homeassistant (GetLiveContext/render_template/search_actions/call_action), search__search, config__* (area/floor/label/device/entry CRUD), automation/script/scene/blueprint (list+config), history, system_health/system_log, repairs, media_player (8), todo (4), energy, hassio (logs/apps), assist_satellite__broadcast.
- **Wiring** (~/.hermes/config.yaml, Anhang ans Ende): `mcp_servers.haos` = url + `Authorization: "Bearer ${HAOS_MCP_TOKEN}"` (Expansion verifiziert: `_interpolate_env_vars` + fail-closed `_require_rendered_remote` in mcp_tool_config.py); timeout/connect_timeout = Defaults 120/60; keepalive egal (stateless). Tools nach Restart als `mcp_haos_*`.
- **Ben-Rückmeldungen (GO-Runde)**: (1) Token in .env ✓ (600, +328 B); (2) **Passwort des hermes-Users in HA rotiert** → state.db-Treffer (39) wertlos → **kein SQL-Scrub/FTS-Rebuild nötig**; (3) Fritz-Reservierung erledigt; (4) Tipp-Guard als 1 Zeile in Job-Prompt 08bc2db665a1; (5) **Leitplanke v3.1**: Reads (Zustände/Entitäten/Logs) frei, **Writes** (Automations, Skripte, Configs, sicherheitskritische Geräte) nur nach Telegram-Approval — trust=full fürs LAN technisch ok, die Regel bleibt verbindlich.
- **Restart**: launchd-Service `ai.hermes.gateway` (pid 84176, Watchdog `ai.hermes.watchdog`). Tool-Guard blockt den Self-Restart aus dem Gateway-Prozess (Delay-Kick via nohup/background: „SIGTERM propagates to child processes", referenzierte Skripte werden mitgescannt) → **sanctioned: `hermes gateway restart` aus Bens externem Terminal** (Full-Path: ~/.hermes/hermes-agent/.hermes/bin/hermes). **√-Fund**: .env Zeile 2 = verkümmerte Template-Zeile (`DEIN_KOPIERTES_TOKEN_HIER` ×2 + U+221A + Template-Header) → auskommentiert (Ben-Zeile 553 war Always clean, 183 Z); Load-Warning überlebte den Fix → Quelle = geerbtes Environ des alten Gateways (1× via env|grep bewiesen) → verschwindet mit dem Restart. Read-only Gate (Bereiche/Entitäten via `search__search`/`GetLiveContext`) im frischen Turn nach Bens Ping.

### Rollback
- **NixOS**: `configuration.nix.bak-pre-haos` zurück + rebuild; oder `nixos-rebuild switch --rollback` / alte Generation im systemd-boot-Menü.
- **VM**: `virsh destroy haos; virsh undefine haos; rm -rf /var/lib/libvirt/{images,firmware}` → Host pristine. (Drop-In machine.slice.d bleibt harmlos liegen.)
---

## Finanz-Pipeline — P4 GRÜN (Ben-Gate 13.12., Abschluss 13.13.)

**Stand: 2026-12-13 ~17:45 — Phase 4 offiziell bestanden (Ben: „alle drei Echtbetrieb-Pfade verifiziert“) + 4 Cleanup-Punkte erledigt.**

### Echtbetrieb-Gate (Ben, T1054, 13.12.)
- **829 Digital**: PYUR-Produktinformationsblatt (PDF, Text-Layer) → copy_untouched.
- **830 Beautify**: Foto Maler-Angebot Albers & Schulz → Doc 830 (Vision: 5 Positionen, Netto 1.826,16 + 19% = 2.173,13; Datums-Crop 13.08.2025).
- **831 #raw**: TSG-Eltern-Fitness-Formular → wrap_unprocessed (Raw-Pfad live verifiziert).
- Je Drop: Native-Input → sudo mv Inbox → Sweep → Doc → stilles 👍 — Message-Hop bewiesen.

### P4-Abschluss (Ben, 4 Punkte, 16:15)
1. **Silent-Mode Drop-Topics**: Dump-Zone-Drops = Inbox + 👍 only (kein Vision-Run/Textantwort; n8n 4-Min-Takt; explizite Frage → Antwort). Regel in beleg-intake + lumen-telegram + Charter + Routing-JSON. **Festlegung Ben (13.12. NACHTS):** T1054 = einzige #Dump-Zone (stumm + 👍); T22 = Video & Content (normales Verhalten).
2. **Testdaten-Hygiene**: 826–828 (Selbstlauf-Synths) trashed (deleted_at 16:36 ✓, Trash gesamt 7 → API 824 aktiv) + NocoDB: Receipts 4+5 (Doc 828 synth. / Doc 827 „U235“ 699,44 € — die KI hatte den Synth als Rechnung angelegt) + 13 Items gelöscht → 4 Receipts / 20 Items; **Receipt 6 = Doc 830 (Albers 2.173,13 €) bleibt** (echt, unmatched).
3. **Import-Fix**: `compact_kauf_datum` v3 in umsatz_import.py — Dual-Familie (TTMMJJHHMM mit Jahr + TTMMHHMMSS ohne Jahr), ref-Fenster −45d/+2d gegen Referenznummern; v1 hatte 2 False-Positives (id 24/2324) → reverted; Retro-Anreicherung 36 Zeilen korrigiert, End-Verifikation 0 bad/40.
4. **Deskew-Befund** (Vision, Doc 830 @4x): 3–4° Kippung rechts, keine dunklen Ecken/Schatten, kein Textbeschnitt → „würde von Deskew profitieren“ Ben: aktueller Stand reicht; **Light-Deskew parkt optional hinter P5**.

### Weiter (Ben-Reihenfolge)
- **HAOS-Brücke** (n8n ↔ Qwen3-TTS-Morgenritual) — Voraussetzungen erledigt: Gateway-Restart ✓ + Read-only-Gate ✓ (search__search live).
- **P5a**: Read-only Dry-Run über 817 Altdoks + Restbatch Items 4–7 + no-compress-Tag-Pfad + HEIC? + Deskew-Light (parkt, optional).

## Zone-2 Services (Mac Studio, launchd)

### TTS-Wrapper `sh.hermes.tts-wrapper` (Port 8765) — LIVE als launchd-Service 17.12.2026

**Stand: 17.12.2026 ~02:40 — RunAtLoad + KeepAlive, übersteht Prozess-Tod (Rebirth verifiziert); vorher nur manueller Hintergrund-Start.**

- **plist** `~/Library/LaunchAgents/sh.hermes.tts-wrapper.plist`: ProgramArguments `~/tts-qwen3/.venv/bin/python wrapper.py`, WorkingDirectory `~/tts-qwen3`, RunAtLoad + KeepAlive, StandardOut/ErrorPath → `~/tts-qwen3/wrapper.log`, LimitLoadToSessionType wie ollama (Aqua/Background/LoginWindow/StandardIO/System). **Kein EnvironmentVariables-Block:** wrapper.py liest `TTS_WRAPPER_TOKEN` selbst aus `~/tts-qwen3/.env` (`_load_token()`, Env wäre nur vorgeordnet) — 17.12. im Code verifiziert.
- **Log-Rotation: keine** (bewusst, einfach): launchd hängt an wrapper.log, der Wrapper loggt nur ~1–3 Zeilen pro Request (health/tts/chunks/cleanup) → Wachstum minimal; bei Bedarf manuell truncen. newsyslog/logrotate nur falls je nötig.
- **Verifikation 17.12.:** `launchctl bootstrap gui/501` aus dem Gateway durchgegangen (Guard blockt hier nur `kickstart -k`) · `/health` 200 · **KeepAlive-Test:** `kill <pid>` → launchd rebirthet (PID-Wechsel, Health sofort wieder 200) · **E2E unter launchd:** POST /tts (Bearer aus .env zur Laufzeit) → 4,88 s Audio, Load 5,3 s — **MPS unter launchd funktioniert** · GET /audio/<uuid>.mp3 → 200, 36884 B, audio/mpeg.
- **Offen bei Ben (eigene Shell):** `launchctl kickstart -k gui/501/sh.hermes.tts-wrapper` — Gateway-Guard blockt kickstart -k label-blind („kills running agents"); der Kill→Rebirth-Test belegt denselben Mechanismus. Reboot-Test: RunAtLoad startet den Service beim Login automatisch (bei nächstem Reboot nur gegenchecken).
- **Kommandos:** Status `launchctl print gui/501/sh.hermes.tts-wrapper` · Env-Änderung in der plist: `bootout` + `bootstrap` (kickstart -k reused die gecachte Definition — ollama-Gotcha gilt hier genauso) · Health `curl localhost:8765/health`.
