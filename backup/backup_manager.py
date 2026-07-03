"""
Backup and Restore manager.
Exports and imports an encrypted JSON file.
Passwords remain encrypted at all times — no plaintext is ever written to disk.
"""

import json
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

BACKUP_SIGNATURE = "PM_BACKUP_V1"


class BackupManager:

    def export_backup(self, db_manager, file_path: str) -> bool:
        """
        Export all credentials to a JSON backup file.
        Passwords are already stored encrypted in the database —
        they are written as-is (still encrypted) to the file.
        """
        try:
            raw_data = db_manager.export_all_raw()
            backup = {
                "signature": BACKUP_SIGNATURE,
                "exported_at": datetime.now().isoformat(),
                "version": 1,
                "credentials": raw_data["credentials"],
            }
            path = Path(file_path)
            path.write_text(json.dumps(backup, indent=2), encoding="utf-8")
            logger.info("Backup exported to %s (%d records)", path, len(raw_data["credentials"]))
            return True
        except Exception as exc:
            logger.error("Export failed: %s", exc)
            raise

    def import_backup(self, db_manager, file_path: str) -> int:
        """
        Import credentials from a backup file.
        Returns the number of records imported.
        Raises ValueError if the file format is invalid.
        """
        try:
            path = Path(file_path)
            if not path.exists():
                raise FileNotFoundError(f"Backup file not found: {file_path}")

            content = path.read_text(encoding="utf-8")
            backup = json.loads(content)

            if backup.get("signature") != BACKUP_SIGNATURE:
                raise ValueError("Invalid backup file: unrecognized format or signature.")

            credentials = backup.get("credentials", [])
            if not isinstance(credentials, list):
                raise ValueError("Invalid backup file: 'credentials' must be a list.")

            db_manager.import_credentials(credentials)
            logger.info("Imported %d credentials from %s", len(credentials), path)
            return len(credentials)
        except (json.JSONDecodeError, KeyError) as exc:
            raise ValueError(f"Corrupt or invalid backup file: {exc}") from exc
