import sqlite3

from notification_engine import WalletRepository


class SQLiteWalletRepository(WalletRepository):

    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def get_status(self, msg_id: str) -> str:
        cursor = self.connection.execute(
            """
            SELECT status
            FROM messages
            WHERE msg_id = ?
            """,
            (msg_id,)
        )

        row = cursor.fetchone()

        if row:
            return row[0]

        return None

    def save_status(
        self,
        msg_id: str,
        phone: str,
        status: str
    ):
        self.connection.execute(
            """
            INSERT INTO messages (msg_id, phone, status)
            VALUES (?, ?, ?)
            """,
            (msg_id, phone, status)
        )

        self.connection.commit()