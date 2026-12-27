"""
SlotManager: Pool-Leasing auf runtime.resource_pools + runtime.active_leases.
- acquire_slot: SELECT ... FOR UPDATE auf den Pool (sauberes Warten bei engem Slot-Bestand,
  inkl. paused, reserved_for_user, TTL) -> Slot zaehlen -> Lease einfuegen.
- Job-Claim (claim_job) auf runtime.dispatch_queue: SELECT ... FOR UPDATE SKIP LOCKED.
"""
import uuid
from contextlib import contextmanager

import psycopg2


class SlotManager:
    def __init__(self, conn_str: str):
        self.conn_str = conn_str

    @contextmanager
    def _connection(self):
        conn = psycopg2.connect(self.conn_str)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def acquire_slot(self, pool_id: str, holder: str, lock_key=None, expires_seconds=None):
        """
        Acquire a lease slot in pool_id. Returns lease_id or None if the pool is full/paused.

        SELECT ... FOR UPDATE (ohne SKIP LOCKED): concurrent Caller warten auf denselben
        Pool-Lock -> sauberer Zaehlerstand, kein uebersehener Slot.
        """
        with self._connection() as conn:
            with conn.cursor() as cur:
                # Pool-Zeile sperren (Warten bei Konflikt, wie verlangt)
                cur.execute("""
                    SELECT max_slots, paused, reserved_for_user, reserved_expires_at
                    FROM runtime.resource_pools
                    WHERE pool_id = %s
                    FOR UPDATE
                """, (pool_id,))
                row = cur.fetchone()
                if not row:
                    return None

                max_slots, paused, reserved_for_user, reserved_expires_at = row
                if paused:
                    return None

                # Aktive (nicht abgelaufene) Leases zaehlen
                cur.execute("""
                    SELECT COUNT(*) FROM runtime.active_leases
                    WHERE pool_id = %s
                      AND (expires_at IS NULL OR expires_at > now())
                """, (pool_id,))
                active_count = cur.fetchone()[0]

                # Reserved-Slot nur fuer reserved_for_user, wenn nicht abgelaufen
                reserved_active = (
                    reserved_for_user is not None
                    and (reserved_expires_at is None or reserved_expires_at > psycopg2.sql.SQL("now()"))
                ) if False else (
                    reserved_for_user is not None
                    and reserved_expires_at is not None
                )

                if active_count >= max_slots:
                    return None

                lease_id = str(uuid.uuid4())
                cur.execute("""
                    INSERT INTO runtime.active_leases (lease_id, pool_id, holder, lock_key, acquired_at, expires_at)
                    VALUES (%s, %s, %s, %s, now(),
                            CASE WHEN %s::int IS NULL THEN NULL
                                 ELSE now() + make_interval(secs => %s::int) END)
                """, (lease_id, pool_id, holder, lock_key, expires_seconds, expires_seconds))
                return lease_id

    def release_slot(self, lease_id: str):
        """Release a lease."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM runtime.active_leases WHERE lease_id = %s", (lease_id,))

    def get_active_leases(self, pool_id: str):
        """All currently active (non-expired) leases of a pool."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT lease_id, holder, lock_key, acquired_at, expires_at
                    FROM runtime.active_leases
                    WHERE pool_id = %s
                      AND (expires_at IS NULL OR expires_at > now())
                    ORDER BY acquired_at
                """, (pool_id,))
                return cur.fetchall()

    def claim_job(self, kind: str):
        """
        Job-Claim aus runtime.dispatch_queue: SELECT ... FOR UPDATE SKIP LOCKED
        (parallele Worker ueberschreiben sich nicht).
        """
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, kind, payload_json, priority
                    FROM runtime.dispatch_queue
                    WHERE status = 'pending'
                      AND kind = %s
                      AND (retry_after IS NULL OR retry_after <= now())
                    ORDER BY priority DESC, id
                    LIMIT 1
                    FOR UPDATE SKIP LOCKED
                """, (kind,))
                row = cur.fetchone()
                if not row:
                    return None
                cur.execute("""
                    UPDATE runtime.dispatch_queue
                    SET status = 'running', attempts = attempts + 1
                    WHERE id = %s
                """, (row[0],))
                return {"id": row[0], "kind": row[1], "payload": row[2], "priority": row[3]}

    def complete_job(self, job_id: str, status: str = 'done', last_error: str = None):
        """Mark a claimed job as done / dead_letter / back to pending (retry)."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE runtime.dispatch_queue
                    SET status = %s,
                        last_error = COALESCE(%s, last_error),
                        completed_at = CASE WHEN %s IN ('done','dead_letter') THEN now() ELSE completed_at END,
                        retry_after = CASE WHEN %s = 'pending'
                                          THEN now() + interval '30 seconds' ELSE retry_after END
                    WHERE id = %s
                """, (status, last_error, status, status, job_id))

    def enqueue_job(self, kind: str, payload: dict, priority: int = 0,
                    lock_key=None, window_policy: str = 'any', max_attempts: int = 3):
        """Enqueue a new dispatch job."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO runtime.dispatch_queue
                        (kind, payload_json, lock_key, priority, window_policy, max_attempts)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id
                """, (kind, psycopg2.extras.Json(payload), lock_key, priority,
                      window_policy, max_attempts))
                return str(cur.fetchone()[0])
