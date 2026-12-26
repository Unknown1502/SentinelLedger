"""A case can only become CLOSED_BENIGN with a recorded policy decision or analyst override (ADR-006)."""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION require_closure_record() RETURNS trigger AS $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM ledger_entries WHERE case_id = NEW.id AND (
                    (action_type = 'policy.decided' AND output_json->>'auto_close' = 'true')
                    OR action_type = 'approval.override_benign')
            ) THEN
                RAISE EXCEPTION 'case % cannot be closed without a policy decision or an analyst override', NEW.id
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NULL;
        END $$ LANGUAGE plpgsql
    """)
    # Deferred to commit: the ledger entry is written in the same transaction as the status.
    op.execute("""
        CREATE CONSTRAINT TRIGGER cases_closure_needs_record
        AFTER INSERT OR UPDATE OF status ON cases
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW WHEN (NEW.status = 'CLOSED_BENIGN')
        EXECUTE FUNCTION require_closure_record()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER cases_closure_needs_record ON cases")
    op.execute("DROP FUNCTION require_closure_record()")
