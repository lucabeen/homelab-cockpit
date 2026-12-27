-- ============================================================================
-- dispatch_queue — Brücke Zone 1 (n8n-Worker) <-> Zone 2 (Mac-Poller -> Hermes)
-- ============================================================================
-- PHASE: 4.5 (Prio-3-Worker). QUELLE: PLAN_PHASE45_DISPATCH.md.
-- STATUS: UMSETZUNG (Ben-GO 19.12., schrittweise Freigabe mit GO-Gate).
--         Dry-Run vorab: psql -d homelab mit BEGIN/ROLLBACK (Präzedenz
--         SQL_ORCHESTRATION_STATE.sql). Ausführung mit Ben-GO.
--
-- BENO-ENTSCHEDUNGEN (19.12.) -> DDL:
--   §5.1  kind-CHECK bewusst OFFEN (Vokabular wächst mit Sprint D);
--         nur Nicht-Leer-String erzwungen:  CHECK (btrim(kind) <> '')
--   §5.6  NocoDB-Spiegel: NEIN — v1 nur Postgres.
--   Nachschärfung 3  idempotency_key + partielles Unique-Index über die
--         OFFENEN States (queued/claimed/running). Werte z. B. 'kanban:<id>'.
--
-- LEASE:  gleiche Konstante wie orchestration_state.lock_expires_at = 15 min.
--
-- ZUGRIIFFSPFADE (analog orchestration_state):
--   n8n:      Postgres-Node, Credential 'Postgres Orchestrierung'
--             (P2WtX3aYa8YNBvyb, type postgres, homelab_net -> homelab-postgres)
--   Hermes/Mac: ssh zone1 -> docker exec -i homelab-postgres
--               psql -U homelab -d homelab -v ON_ERROR_STOP=1
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1) Haupt-Tabelle
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dispatch_queue (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    -- Auftragstyp. CHECK bewusst OFFEN (Konvention, keine Enum-Liste):
    --   'kanban_worker'  Prio-3-Kanban-Leerlauf (4.5)
    --   'dump_feedback'  Prio-2-Feedback aus dump_items (Sprint D)
    --   ...weitere später.  Erzwingen nur: Nicht-Leer-String.
    kind             text        NOT NULL CHECK (btrim(kind) <> ''),

    payload          jsonb       NOT NULL DEFAULT '{}'::jsonb,
    -- kanban_worker: {"kanban_id": <n>, "label": "Kurz|Groß/Nachts",
    --                 "tag": "prio3", "titel": "...", "body": "..."}

    state            text        NOT NULL DEFAULT 'queued'
                     CHECK (state IN ('queued','claimed','running',
                                      'done','failed','cancelled')),

    -- kleiner = zuerst.  Skala: 3 = Catch/Dringend · 5 = Worker (Default)
    --                          · 7 = Sweep
    priority         smallint    NOT NULL DEFAULT 5,

    -- Idempotenz (Nachschärfung 3): Dedup-Schlüssel, z. B. 'kanban:<card_id>'.
    -- Partielles Unique-Index (u. a.) verhindert zwei OFFENE Zeilen mit demselben
    -- Key; nach done/failed/cancelled darf derselbe Key erneut vor (Re-Dispatch).
    idempotency_key  text,

    -- Lease (analog orchestration_state: holder + Ablauf; 15-min-Konstante)
    lease_holder     text,          -- 'n8n-worker' | 'mac-poller' | 'hermes' | ...
    lease_expires_at timestamptz,   -- now() + 15 min bei jedem Halter-Schritt

    attempts         smallint    NOT NULL DEFAULT 0,   -- Claim-Zähler (Zombie-Schutz)
    last_error       text,

    -- Audit
    created_at       timestamptz NOT NULL DEFAULT now(),
    claimed_at       timestamptz,
    finished_at      timestamptz,
    updated_at       timestamptz NOT NULL DEFAULT now(),
    updated_by       text
);

-- Prädikat muss IMMUTABLE sein (kein now() im WHERE) -> State-Liste statt Zeitfilter:
CREATE INDEX IF NOT EXISTS dispatch_queue_open_idx
    ON dispatch_queue (priority, id)
    WHERE state IN ('queued','claimed','running');

-- Idempotenz (Nachschärfung 3): pro Key max. EINE offene Zeile.
CREATE UNIQUE INDEX IF NOT EXISTS dispatch_queue_idem_open_uidx
    ON dispatch_queue (idempotency_key)
    WHERE idempotency_key IS NOT NULL
      AND state IN ('queued','claimed','running');

COMMENT ON TABLE  dispatch_queue IS 'Auftrags-Queue n8n(Zone1) -> Mac-Poller(Zone2) -> Hermes-Kanban. Lease analog orchestration_state (15 min).';
COMMENT ON COLUMN dispatch_queue.attempts IS 'Wird bei JEDEM Claim inkrementiert (auch Reclaims nach Lease-Ablauf); Claim erzwingt attempts < 3; >= 3 + Lease abgelaufen -> Sweep setzt failed + räumt auf.';
COMMENT ON COLUMN dispatch_queue.idempotency_key IS 'Dedup-Schlüssel (z. B. kanban:<card_id>). Partielles Unique-Index über offene States; vor hermes kanban create zusätzlich gegenBoard-Existenz prüfen.';

-- ----------------------------------------------------------------------------
-- 2) Helper-Statements (Betriebsbuch der Komponenten)
--    Interpolation via psql-Variable-Syntax (:'var'); n8n/Hermes substituieren
--    clientseitig (Code-Node baut escaped SQL). Dry-Run: psql -v var='wert'.
-- ----------------------------------------------------------------------------

-- A) CLAIM (Mac-Poller, atomar; 0 Zeilen = nichts zu tun / jemand hält ihn).
--    Claimt queued ODER lease-abgelaufene claimed/running (Reclaim).
--    Nachschärfung 2:  AND attempts < 3  im Kandidaten-Set erzwungen.
UPDATE dispatch_queue
SET state            = 'claimed',
    lease_holder     = :'holder',
    lease_expires_at = now() + interval '15 min',
    claimed_at       = now(),
    attempts         = attempts + 1,
    updated_at       = now(),
    updated_by       = :'holder'
WHERE id = (
    SELECT id FROM dispatch_queue
    WHERE (state = 'queued'
           OR (state IN ('claimed','running') AND lease_expires_at <= now()))
      AND attempts < 3
    ORDER BY priority, id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
RETURNING id, kind, payload, idempotency_key, attempts;

-- B) HEARTBEAT (pro Microstep; Nachschärfung 1: DOPPELT — beide Leases).
--    Holder-Check verhindert Fremd-Schreiben. 0 Zeilen in EINER der beiden
--    Tabellen -> Lease verloren -> Holder stoppt sauber (Zombie-Schutz).
UPDATE dispatch_queue
SET lease_expires_at = now() + interval '15 min',
    updated_at       = now()
WHERE id = :'row_id' AND lease_holder = :'holder' AND state = 'running'
RETURNING id;

UPDATE orchestration_state
SET lock_expires_at  = now() + interval '15 min',
    updated_at       = now()
WHERE id = 1 AND lock_holder = :'holder'
RETURNING id;

-- C) ÜBERGABE claimed -> running (Mac-Poller nach erfolgreichem kanban create).
--    Slot-Übergabe n8n-worker -> hermes (Ben-Lenkung Checkpoint 10:
--    "Holder n8n-worker->hermes"); ab hier heartbeattet der Worker BEIDE Leases.
UPDATE dispatch_queue
SET state            = 'running',
    lease_holder     = 'hermes',
    lease_expires_at = now() + interval '15 min',
    updated_at       = now(),
    updated_by       = 'mac-poller'
WHERE id = :'row_id' AND lease_holder = 'mac-poller'
RETURNING id;

UPDATE orchestration_state
SET lock_holder      = 'hermes',
    updated_at       = now(),
    updated_by       = 'mac-poller'
WHERE id = 1 AND lock_holder = 'n8n-worker'
RETURNING id;

-- D) RELEASE (Completion-Contract am Ende; Worker oder n8n):
UPDATE dispatch_queue
SET state       = 'done',
    finished_at = now(),
    updated_at  = now(),
    updated_by  = :'holder'
WHERE id = :'row_id'
RETURNING id;
-- Parallel (Worker): orchestration_state-Release (SQL_ORCHESTRATION_STATE 2d)
--                    + NocoDB-Karte -> 'Wartet auf mich' + 3-Zeiler
--                    + Telegram T15 (22-08 stumm).

-- E) CANCEL (!DRINGEND / HA-Schalter / Ben — 4.7):
UPDATE dispatch_queue
SET state       = 'cancelled',
    finished_at = now(),
    updated_at  = now(),
    updated_by  = :'actor'
WHERE id = :'row_id' AND state IN ('queued','claimed','running')
RETURNING id;

-- F) SWEEP Zombie -> FAILED (Nachschärfung 2). Läuft pro Poller-Tick vor dem
--    Claim. Markiert lease-abgelaufene claimed/running-Zeilen mit attempts >= 3
--    und gibt sie zurück (Cleanup: orchestration_state freigeben, NocoDB-Karte
--    aus 'In Arbeit' lösen -> 'Wartet auf mich' + Fehler-Notiz, T15-Meldung,
--    disable_notification=true zwischen 22:00-08:00).
UPDATE dispatch_queue
SET state        = 'failed',
    finished_at  = now(),
    updated_at   = now(),
    updated_by   = 'mac-poller',
    last_error   = coalesce(last_error, 'lease abgelaufen, attempts >= 3')
WHERE state IN ('claimed','running')
  AND lease_expires_at <= now()
  AND attempts >= 3
RETURNING id, payload, attempts, last_error;