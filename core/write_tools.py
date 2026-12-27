"""
Validierte Write-Tools für Agenten (Welt B)
Nur enge, auditierte Tools: WHERE id = ..., user_locked=true, Audit-Log in system.audit_log
"""
import uuid
import psycopg2
import psycopg2.extras
from contextlib import contextmanager
from typing import Dict, Any, List, Optional
from datetime import datetime


class HomelabWriteTools:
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
    
    def _log_audit(self, actor: str, target_table: str, target_id: str, action: str, diff_json: Optional[Dict[str, Any]] = None):
        """Log to system.audit_log."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO system.audit_log (actor, target_table, target_id, action, diff_json)
                    VALUES (%s, %s, %s, %s, %s)
                """, (actor, target_table, target_id, action, 
                      psycopg2.extras.Json(diff_json) if diff_json else None))
    
    def update_receipt(self, receipt_id: str, updates: Dict[str, Any]) -> bool:
        """Update a receipt. Only fields that are explicitly provided."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                # Build dynamic UPDATE
                set_clauses = []
                values = []
                
                for key, value in updates.items():
                    if key in ['match_status', 'purchased_at', 'merchant', 'total_amount', 
                               'currency', 'payment_method', 'extra_meta']:
                        set_clauses.append(f"{key} = %s")
                        values.append(value)
                
                if not set_clauses:
                    return False
                
                # Always update processed_at and user_locked
                set_clauses.extend(["processed_at = now()", "user_locked = true"])
                
                query = f"""
                    UPDATE life.receipts
                    SET {', '.join(set_clauses)}
                    WHERE id = %s AND user_locked = false
                """
                values.append(receipt_id)
                
                cur.execute(query, values)
                
                if cur.rowcount == 0:
                    return False
                
                # Audit log
                self._log_audit('agent_tool', 'life.receipts', receipt_id, 'update', updates)
                
                return True
    
    def update_document(self, document_id: str, updates: Dict[str, Any]) -> bool:
        """Update a document."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                set_clauses = []
                values = []
                
                for key, value in updates.items():
                    if key in ['status', 'needs_review']:
                        set_clauses.append(f"{key} = %s")
                        values.append(value)
                
                if not set_clauses:
                    return False
                
                set_clauses.extend(["processed_at = now()", "user_locked = true"])
                
                query = f"""
                    UPDATE life.documents
                    SET {', '.join(set_clauses)}
                    WHERE id = %s AND user_locked = false
                """
                values.append(document_id)
                
                cur.execute(query, values)
                
                if cur.rowcount == 0:
                    return False
                
                self._log_audit('agent_tool', 'life.documents', document_id, 'update', updates)
                
                return True
    
    def update_receipt_item(self, item_id: str, updates: Dict[str, Any]) -> bool:
        """Update a receipt item."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                set_clauses = []
                values = []
                
                for key, value in updates.items():
                    if key in ['clean_name', 'brand', 'quantity', 'unit', 'total_price', 
                               'tax_rate', 'main_category', 'sub_category', 'tags', 'extra_attrs']:
                        set_clauses.append(f"{key} = %s")
                        values.append(value)
                
                if not set_clauses:
                    return False
                
                query = f"""
                    UPDATE life.receipt_items
                    SET {', '.join(set_clauses)}
                    WHERE id = %s
                """
                values.append(item_id)
                
                cur.execute(query, values)
                
                if cur.rowcount == 0:
                    return False
                
                self._log_audit('agent_tool', 'life.receipt_items', item_id, 'update', updates)
                
                return True
    
    def insert_bank_transaction(self, tx_data: Dict[str, Any]) -> Optional[str]:
        """Insert a bank transaction."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO life.bank_transactions 
                    (tx_hash, booked_at, counterparty, amount, currency, purpose, category)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (tx_hash) DO NOTHING
                    RETURNING id
                """, (
                    tx_data['tx_hash'],
                    tx_data['booked_at'],
                    tx_data['counterparty'],
                    tx_data['amount'],
                    tx_data.get('currency', 'EUR'),
                    tx_data.get('purpose'),
                    tx_data.get('category')
                ))
                
                row = cur.fetchone()
                if row:
                    tx_id = str(row[0])
                    self._log_audit('agent_tool', 'life.bank_transactions', tx_id, 'insert', tx_data)
                    return tx_id
                return None
    
    def insert_receipt(self, receipt_data: Dict[str, Any]) -> Optional[str]:
        """Insert a receipt."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO life.receipts
                    (document_id, paperless_doc_id, bank_tx_id, match_status, purchased_at, 
                     merchant, total_amount, currency, payment_method, extra_meta)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (paperless_doc_id) DO NOTHING
                    RETURNING id
                """, (
                    receipt_data.get('document_id'),
                    receipt_data['paperless_doc_id'],
                    receipt_data.get('bank_tx_id'),
                    receipt_data.get('match_status', 'unmatched'),
                    receipt_data['purchased_at'],
                    receipt_data.get('merchant'),
                    receipt_data.get('total_amount'),
                    receipt_data.get('currency', 'EUR'),
                    receipt_data.get('payment_method'),
                    psycopg2.extras.Json(receipt_data.get('extra_meta', {}))
                ))
                
                row = cur.fetchone()
                if row:
                    receipt_id = str(row[0])
                    self._log_audit('agent_tool', 'life.receipts', receipt_id, 'insert', receipt_data)
                    return receipt_id
                return None
# ── Ben-Spec: pipeline_rw-Re-Run-Regel ──────────────────────────────────────
# pipeline_rw: user_locked darf bei Re-Runs NICHT hochkippen, außer der Datensatz
# ist bereits user_locked=true. Manuelle Edits (actor='manual_sql') setzen
# user_locked=true + Audit-Log.

class UserLockedRules:
    """Stellt sicher, dass user_locked-Verhalten in write_tools.py korrekt ist."""

    @staticmethod
    def pipeline_rw_update(table: str, record_id: str, updates: dict, already_locked: bool) -> dict:
        """
        Update für pipeline_rw: user_locked nur setzen, wenn bereits true.
        Re-Runs (already_locked=False) lassen user_locked unberührt.
        """
        if already_locked:
            updates['user_locked'] = True
        # else: already_locked=False → user_locked nicht anfassen (Re-Run-Regel)
        return updates

    @staticmethod
    def manual_sql_update(table: str, record_id: str, updates: dict) -> dict:
        """
        Update für manuelle SQL-Edits (actor='manual_sql'):
        user_locked=true + Audit-Log.
        """
        updates['user_locked'] = True
        return updates
