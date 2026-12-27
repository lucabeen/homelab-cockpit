-- ============================================================================
-- orchestration_state — Single-Slot-Orchestrierung (v3.3, Phase 4)
-- ============================================================================
-- STATUS: FREIGEGEBEN (Ben, 18.12.) — noch NICHT ausgeführt (Ausführung in Phase 4).
--         Dry-Run zone1 (BEGIN/ROLLBACK): bestanden, Rest-Zählung 0.
-- Ziel:   Postgres-DB "homelab" auf Zone 1
--         (ssh zone1 → docker exec -i homelab-postgres psql -U homelab -d homelab)
-- Rolle: zentrales Slot-Flag (Single-Slot) für LiteLLM-Pre-Hook, n8n-Worker,
--         Hermes und RAM-Guard. Single-Row-Tabelle (id=1, CHECK erzwungen).
--
-- LEASE-SEMANTIK (lock_expires_at, Ben-Forderung 18.12.):
--   * Slot gilt als belegt NUR wenn: slot_busy = true  UND  lock_expires_at > now()
--   * Wer den Slot holt, setzt lock_holder + lock_expires_at = now() + 15 min.
--   * Der Worker verlängert pro Microstep/Heartbeat (now() + 15 min) — wie
--     kanban.db claim_expires (+15 min), gleiche Konstante = LEASE.
--   * Crash: kein Verlängerner → Lease läuft in <= 15 min ab → Gate wertet den
--     Slot automatisch als FREI (slot_busy darf hängen bleiben, blockiert aber
--     nicht mehr). Ein optionales Sweeper-Cron räumt die Zeile nach (s. u.).
--   * Release (Job fertig/abgebrochen): slot_busy=false + Felder leeren.
--
-- ZUGRIFFSPFADE:
--   * n8n:      Postgres-Node (homelab_net → homelab-postgres:5432, User homelab)
--   * Hermes:   ssh zone1 + psql (Supervisor/Rolle)
--   * LiteLLM:  token_pings-Callback nutzt BEWUSST das Datei-State
--               (/app/state/token_pings.json), nicht diese Tabelle —
--               kein DB-Treiber im Callback, kein Verbindungs-Fail-Modus.
--   * optional: NocoDB-Spiegel-Tabelle (n8n schreibt mit) für Bens Sicht im UI.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1) Haupt-Tabelle
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS orchestration_state (
    id                     smallint      PRIMARY KEY DEFAULT 1 CHECK (id = 1),

    -- Slot-Belegung
    slot_busy              boolean       NOT NULL DEFAULT false,
    active_task            text,                             -- Task-ID/Titel des laufenden Jobs
    active_task_started_at timestamptz,

    -- Lease (Crash-Schutz)
    lock_holder            text,                             -- 'n8n-worker' | 'hermes' | 'ram-guard' | …
    lock_expires_at        timestamptz,                      -- now() + LEASE (15 min) bei jedem Halter-Schritt

    -- Prioritäten-Logik
    last_user_activity     timestamptz   NOT NULL DEFAULT now(),  -- Prio-3-Gate: > 30 min her
    worker_paused          boolean       NOT NULL DEFAULT false,  -- RAM-Guard / HA-Schalter "Worker pausieren"
    stop_now               boolean       NOT NULL DEFAULT false,  -- !DRINGEND / HA-Schalter "Sofort stoppen"

    -- Audit
    updated_at             timestamptz   NOT NULL DEFAULT now(),
    updated_by             text
);

COMMENT ON TABLE  orchestration_state IS 'Single-Slot-Flag (id=1). Belegt nur wenn slot_busy AND lock_expires_at > now().';
COMMENT ON COLUMN orchestration_state.lock_expires_at IS 'Lease: Holder verlängert pro Microstep auf now()+15min; Ablauf => Slot automatisch frei (Crash-Schutz).';
COMMENT ON COLUMN orchestration_state.last_user_activity IS 'Writer: Hermes/Cron (state.db-Chat-Aktivität). Prio-3-Worker startet erst > 30 min danach.';
COMMENT ON COLUMN orchestration_state.stop_now IS 'Not-Override: !DRINGEND oder HA-Schalter. Worker bricht ab und räumt auf (false).';

INSERT INTO orchestration_state (id) VALUES (1) ON CONFLICT (id) DO NOTHING;

-- ----------------------------------------------------------------------------
-- 2) Helper-Statements (Betriebsbuch der Komponenten)
--    Nota: Interpolation via psql-Variable-Syntax (:'var'); n8n/Hermes
--    substituieren die Werte clientseitig. Dry-Run: psql -v var='wert'.
-- ----------------------------------------------------------------------------

-- 2a) GATE — Slot frei? (n8n-Worker vor jedem Dispatch; LiteLLM-Catch bei busy)
--     Lease abgelaufen => automatisch frei, ohne dass jemand resetten musste.
SELECT NOT (slot_busy AND lock_expires_at > now()) AS slot_free
FROM orchestration_state WHERE id = 1;

-- 2b) LEASE HOLEN (Worker-Start) — atomar: 0 Zeilen = jemand hält ihn.
UPDATE orchestration_state
SET slot_busy              = true,
    active_task            = :'task_id_title',
    active_task_started_at = now(),
    lock_holder            = :'holder',
    lock_expires_at        = now() + interval '15 min',
    updated_at             = now(),
    updated_by             = :'holder'
WHERE id = 1
  AND (NOT slot_busy OR lock_expires_at <= now());

-- 2c) LEASE VERLÄNGERN (pro Microstep/Heartbeat;Holder-Check verhindert Fremd-Schreiben)
UPDATE orchestration_state
SET lock_expires_at = now() + interval '15 min',
    updated_at      = now()
WHERE id = 1 AND lock_holder = :'holder';

-- 2d) RELEASE (Job fertig oder abgebrochen)
UPDATE orchestration_state
SET slot_busy              = false,
    active_task            = NULL,
    active_task_started_at = NULL,
    lock_holder            = NULL,
    lock_expires_at        = NULL,
    updated_at             = now(),
    updated_by             = :'holder'
WHERE id = 1;

-- 2e) AKTIVITÄT SCHREIBEN (Chat-Eingang / Writer-Cron alle 5 min aus state.db)
UPDATE orchestration_state
SET last_user_activity = now(),
    updated_at         = now(),
    updated_by         = :'writer'
WHERE id = 1;

-- 2f) NOT-OVERRIDE SETZEN (HA-Schalter / !DRINGEND) — Worker prüft stop_now vor jedem Schritt
UPDATE orchestration_state
SET stop_now   = true,
    updated_at = now(),
    updated_by = :'actor'
WHERE id = 1;
-- Worker nach dem Abbruch: stop_now = false (2d deckt das mit ab, wenn stop_now im selben UPDATE gesetzt wird).

-- 2g) PAUSE (RAM-Guard / HA-Schalter "Kanban-Worker pausieren")
UPDATE orchestration_state
SET worker_paused = :'bool',
    updated_at    = now(),
    updated_by    = :'actor'
WHERE id = 1;

-- ----------------------------------------------------------------------------
-- 3) Optional: Sweeper (no-agent-Cron */10) — räumt lease-abgelaufene Slots auf
--    und macht den Crash sichtbar (Log-Eintrag). Ohne Sweeper bleibt das Gate
--    trotzdem korrekt (2a wertet die Lease mit aus) — der Sweeper ist Kosmetik
--    + Benachrichtigung, keine Korrektheits-Voraussetzung.
-- ----------------------------------------------------------------------------
UPDATE orchestration_state
SET slot_busy   = false,
    active_task = NULL,
    lock_holder = NULL,
    updated_at  = now(),
    updated_by  = 'sweeper'
WHERE id = 1
  AND slot_busy
  AND lock_expires_at <= now();
-- Vorher: affected row? → orchestration_log 'lease_expired' + Telegram (stumm nachts).

-- ----------------------------------------------------------------------------
-- 4) Optional: orchestration_log (Append-Only, macht den Slot debugbar)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS orchestration_log (
    id     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ts     timestamptz NOT NULL DEFAULT now(),
    actor  text        NOT NULL,   -- 'n8n-worker' | 'hermes' | 'litellm' | 'ram-guard' | 'ha' | 'sweeper' | 'ben'
    event  text        NOT NULL,   -- slot_acquired | released | lease_expired | paused | resumed |
                                   -- stop_requested | activity | catch_card | dump_feedback
    task   text,
    detail jsonb
);
-- Keine Indizes nötig (Kleinflüchtig, 7-Tage-Rotation via DELETE WHERE ts < now()-interval '7 days').

-- ----------------------------------------------------------------------------
-- 5) Abnahme-Checkliste (Phase 4)
-- ----------------------------------------------------------------------------
-- [ ] Tabelle + Seed angelegt (psql -d homelab)
-- [ ] Gate-Query (2a) liefert slot_free=true im Idle-Zustand
-- [ ] Worker nimmt Lease (2b) — 2. paralleler Versuch bekommt 0 Zeilen
-- [ ] Lease läuft bei kill -9 des Worker-Prozesses in <= 15 min ins Leere (Gate = frei)
-- [ ] last_user_activity-Writer-Cron läuft (*/5, state.db-Quelle)
-- [ ] stop_now via HA-Schalter gesetzt → Worker bricht im nächsten Microstep ab
-- [ ] orchestration_log befüllt (falls Tabelle 4 angelegt)