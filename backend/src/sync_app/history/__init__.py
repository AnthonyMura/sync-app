from datetime import datetime, timezone

from sync_app.models import OperationAction, OperationStatus, PlanStatus, SyncMode, SyncOperation, SyncPlan
from sync_app.storage.database import Database


class SyncHistory:
    def __init__(self, database: Database):
        self.database = database

    def save(self, plan: SyncPlan):
        with self.database.transaction(write=True) as connection:
            connection.execute("INSERT INTO sync_plans VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (
                plan.id, plan.project_id, plan.source_snapshot_id, plan.destination_snapshot_id,
                plan.source_location_id, plan.destination_location_id, plan.created_at, plan.mode, plan.status,
            ))
            connection.executemany("INSERT INTO sync_operations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
                (item.id, plan.id, index, item.action, item.source_path, item.destination_path,
                 item.source_size, item.source_hash, item.destination_hash, item.status, item.message)
                for index, item in enumerate(plan.operations)
            ))

    def get(self, project_id: str, plan_id: str) -> SyncPlan:
        with self.database.transaction() as connection:
            return self._get(connection, project_id, plan_id)

    @staticmethod
    def _get(connection, project_id: str, plan_id: str) -> SyncPlan:
        row = connection.execute(
            "SELECT * FROM sync_plans WHERE project_id = ? AND id = ?", (project_id, plan_id)
        ).fetchone()
        if row is None:
            raise KeyError("Synchronization plan not found")
        values = dict(row)
        values["mode"] = SyncMode(values["mode"])
        values["status"] = PlanStatus(values["status"])
        operations = []
        for row in connection.execute(
            "SELECT id, action, source_path, destination_path, source_size, source_hash, destination_hash, status, message "
            "FROM sync_operations WHERE plan_id = ? ORDER BY position", (plan_id,)
        ):
            item = dict(row)
            item["action"] = OperationAction(item["action"])
            item["status"] = OperationStatus(item["status"])
            operations.append(SyncOperation(**item))
        return SyncPlan(**values, operations=tuple(operations))

    def list(self, project_id: str) -> list[SyncPlan]:
        with self.database.transaction() as connection:
            ids = connection.execute(
                "SELECT id FROM sync_plans WHERE project_id = ? ORDER BY created_at DESC, id", (project_id,)
            ).fetchall()
            return [self._get(connection, project_id, row["id"]) for row in ids]

    def active(self) -> bool:
        with self.database.transaction() as connection:
            return connection.execute("SELECT 1 FROM sync_plans WHERE status = 'running'").fetchone() is not None

    def claim(self, project_id: str, plan_id: str) -> SyncPlan:
        with self.database.transaction(write=True) as connection:
            plan = self._get(connection, project_id, plan_id)
            if plan.status not in (PlanStatus.PREVIEW, PlanStatus.PARTIAL, PlanStatus.CANCELLED, PlanStatus.INTERRUPTED):
                raise ValueError("This synchronization plan cannot be executed again")
            if connection.execute("SELECT 1 FROM sync_plans WHERE status = 'running'").fetchone():
                raise ValueError("Another synchronization is running")
            connection.execute("UPDATE sync_plans SET status = 'running' WHERE id = ?", (plan.id,))
            return self._get(connection, project_id, plan_id)

    @staticmethod
    def _record(connection, operation_id: str, status: OperationStatus, message: str | None):
        connection.execute("UPDATE sync_operations SET status = ?, message = ? WHERE id = ?",
                           (status, message, operation_id))
        connection.execute("INSERT INTO sync_attempts(operation_id, status, message, recorded_at) VALUES (?, ?, ?, ?)",
                           (operation_id, status, message, datetime.now(timezone.utc).isoformat()))

    def record(self, operation_id: str, status: OperationStatus, message: str | None = None):
        with self.database.transaction(write=True) as connection:
            self._record(connection, operation_id, status, message)

    def finish(self, plan_id: str, *, cancelled: bool = False):
        with self.database.transaction(write=True) as connection:
            if cancelled:
                rows = connection.execute(
                    "SELECT id FROM sync_operations WHERE plan_id = ? AND status IN ('pending', 'running')",
                    (plan_id,),
                ).fetchall()
                for row in rows:
                    self._record(connection, row["id"], OperationStatus.CANCELLED, "Cancelled before completion")
            incomplete = connection.execute(
                "SELECT 1 FROM sync_operations WHERE plan_id = ? AND status != 'succeeded'", (plan_id,)
            ).fetchone()
            status = PlanStatus.COMPLETED if not incomplete else PlanStatus.CANCELLED if cancelled else PlanStatus.PARTIAL
            connection.execute("UPDATE sync_plans SET status = ? WHERE id = ?", (status, plan_id))

    def recover(self):
        """Recover abandoned runs after acquiring exclusive local backend ownership."""
        with self.database.transaction(write=True) as connection:
            rows = connection.execute(
                "SELECT id FROM sync_operations WHERE status = 'running' AND "
                "plan_id IN (SELECT id FROM sync_plans WHERE status = 'running')"
            ).fetchall()
            for row in rows:
                self._record(connection, row["id"], OperationStatus.INTERRUPTED, "Previous process stopped during operation")
            connection.execute("UPDATE sync_plans SET status = 'interrupted' WHERE status = 'running'")
