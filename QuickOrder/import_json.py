"""Nạp dữ liệu từ file JSON (hoặc URL JSON) vào database SQLite của QuickOrder.

Cách dùng:
    python import_json.py data.json              # xóa dữ liệu cũ (nếu có) và nạp từ file
    python import_json.py data.json --if-empty   # chỉ nạp nếu database chưa có user nào
    python import_json.py https://.../data.json  # tải trực tiếp từ URL rồi nạp
"""
import json
import os
import sqlite3
import sys
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("QO_DB") or os.path.join(BASE, "database.db")
SCHEMA = os.path.join(BASE, "schema.sql")


def load_json(source: str) -> dict:
    """Đọc JSON từ đường dẫn file hoặc URL http(s)."""
    if source.startswith(("http://", "https://")):
        with urllib.request.urlopen(source, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    with open(source, "r", encoding="utf-8") as f:
        return json.load(f)


def import_db(source: str, db_path: str, if_empty: bool = False) -> dict[str, int]:
    """Khởi tạo schema.sql và nạp toàn bộ bảng từ dữ liệu JSON."""
    payload = load_json(source)
    tables = payload.get("tables")
    if not isinstance(tables, dict):
        raise ValueError("File JSON không đúng định dạng (thiếu khóa 'tables').")

    db_dir = os.path.dirname(os.path.abspath(db_path))
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    conn = sqlite3.connect(db_path)
    try:
        with open(SCHEMA, "r", encoding="utf-8") as f:
            conn.executescript(f.read())

        if if_empty and conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            print("Database đã có dữ liệu, bỏ qua (--if-empty).")
            return {}

        existing = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }

        conn.execute("PRAGMA foreign_keys = OFF")
        counts: dict[str, int] = {}
        with conn:
            for table in existing:
                conn.execute(f'DELETE FROM "{table}"')

            for table, rows in tables.items():
                if table not in existing or not rows:
                    continue
                valid_cols = {
                    r[1] for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()
                }
                cols = [c for c in rows[0].keys() if c in valid_cols]
                if not cols:
                    continue
                col_sql = ", ".join(f'"{c}"' for c in cols)
                placeholders = ", ".join("?" for _ in cols)
                sql = f'INSERT INTO "{table}" ({col_sql}) VALUES ({placeholders})'
                conn.executemany(sql, [[row.get(c) for c in cols] for row in rows])
                counts[table] = len(rows)

        conn.execute("PRAGMA foreign_keys = ON")
        fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_errors:
            raise RuntimeError(f"Lỗi ràng buộc khóa ngoại sau khi nạp: {fk_errors[:5]}")
        return counts
    finally:
        conn.close()


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    src = args[0] if args else os.path.join(BASE, "data.json")
    summary = import_db(src, DB, if_empty="--if-empty" in flags)
    if summary:
        print(f"Đã nạp dữ liệu vào {DB}:")
        for name, n in summary.items():
            print(f"  {name:24} {n:>5}")
