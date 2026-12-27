# Phase 6: Finaler Stand v4.3 (Modular Core + Domain Packs)

## Durchgeführt
- **Phase 1:** Digest-Pinning (postgres, litellm, paperless-ngx, immich-server, n8n, nocodb, sidecar), Storage-Umzug /mnt/data/docker → /opt/homelab/docker
- **Phase 2:** Schemas system/runtime/life + Rollen pipeline_rw/agent_ro + life.v_monthly_summary
- **Phase 3:** slot_manager.py (Pool-Leasing FOR UPDATE / Job-Claim SKIP LOCKED) + write_tools.py (user_locked-Schutz)
- **Phase 4:** Domain-Packs de_tax_elster (tax_entries, v_elster_export), nutrition_tracking (diet_labels, v_vegan_analyse), obsidian_cockpit (exporter) — scope='pack:<name>'
- **Phase 5:** Alt-Daten NocoDB → life.* (3786 bank_transactions, 10 receipts, 30 items), E2E-Beleg-Testlauf (documents clean, audit_log, pipeline_rw-Trigger)
- **Phase 6:** n8n-Workflows deaktiviert (6 Workflows, active=false), NocoDB gestoppt, Dead-Man-Checks (Backup <36h ✅, dead_letter 0 ✅, Worker aktiv ✅)

## Offene Prioritäten
- [ ] USV 600–800 VA (Zone 1 + USB-SSD + FRITZ!Box + 2.5GbE-Switch)
- [ ] Hetzner Storage Box als 3-2-1-Offsite (Backup-Sync)

## Rollback-Netz
- /mnt/data/backup/20261226_pre_v43/ (6 pg_dump-Dateien, beide Formate)
