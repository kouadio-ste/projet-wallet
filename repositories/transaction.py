from datetime import datetime
from dependencies.database import get_db_connection


def init_transactions_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER NOT NULL,
            type TEXT NOT NULL,
            amount REAL NOT NULL,
            balance_after REAL NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (account_id) REFERENCES accounts (account_id)
        )
    """)
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_transactions_account_date "
        "ON transactions (account_id, created_at)"
    )
    conn.commit()
    conn.close()


def apply_operation(account_id: int, op_type: str, amount: float) -> float:
    """Modifie le solde ET enregistre la transaction. Retourne le nouveau solde."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT balance FROM accounts WHERE account_id = ?", (account_id,))
    balance = cursor.fetchone()["balance"]

    new_balance = balance + amount if op_type == "deposit" else balance - amount
    now = str(datetime.now())

    cursor.execute(
        "UPDATE accounts SET balance = ?, updated_at = ? WHERE account_id = ?",
        (new_balance, now, account_id),
    )
    cursor.execute(
        "INSERT INTO transactions (account_id, type, amount, balance_after, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (account_id, op_type, amount, new_balance, now),
    )
    conn.commit()
    conn.close()
    return new_balance
import csv
import io


def get_transactions(account_id: int, start: str | None = None, end: str | None = None) -> list[dict]:
    """Transactions d'un compte, filtrées par période (dates au format AAAA-MM-JJ)."""
    query = (
        "SELECT transaction_id, account_id, type, amount, balance_after, created_at "
        "FROM transactions WHERE account_id = ?"
    )
    params = [account_id]
    if start:
        query += " AND created_at >= ?"
        params.append(start)
    if end:
        query += " AND created_at <= ?"
        params.append(end + " 23:59:59.999999")
    query += " ORDER BY created_at"

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return rows


def transactions_to_csv(rows: list[dict]) -> str:
    """Transforme une liste de transactions en texte CSV."""
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=["transaction_id", "account_id", "type", "amount", "balance_after", "created_at"],
    )
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()

init_transactions_table()