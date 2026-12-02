"""Xuất toàn bộ dữ liệu từ database SQLite ra file JSON (dùng để sao lưu hoặc nạp lại trên Render).

Cách dùng:
    python export_json.py                 # xuất ra QuickOrder/data.json
    python export_json.py backup.json     # xuất ra đường dẫn chỉ định
"""
import json
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("QO_DB") or os.path.join(BASE, "database.db")

# Thứ tự bảng cha -> con để dễ đọc và khớp ràng buộc khóa ngoại
TABLE_ORDER = [
    "users",
    "shops",
    "shop_tables",
    "categories",
    "dishes",
    "option_groups",
    "options",
    "coupons",
    "orders",
    "order_items",
    "order_item_options",
    "reviews",
    "review_dishes",
    "complaints",
    "pending_signups",
    "payment_connections",
    "shop_payment_settings",
    "payment_checkouts",
    "payment_receipts",
    "payment_poll_locks",
    "payment_source_locks",
]


def export_db(db_path: str, out_path: str) -> dict[str, int]:
    """Đọc toàn bộ bảng trong SQLite và ghi ra file JSON."""
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Không tìm thấy database: {db_path}")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        existing = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        ordered = [t for t in TABLE_ORDER if t in existing] + sorted(existing - set(TABLE_ORDER))

        tables: dict[str, list[dict]] = {}
        counts: dict[str, int] = {}
        for table in ordered:
            rows = [dict(r) for r in conn.execute(f'SELECT * FROM "{table}"').fetchall()]
            tables[table] = rows
            counts[table] = len(rows)
    finally:
        conn.close()

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"tables": tables}, f, ensure_ascii=False, indent=2)
    return counts


if __name__ == "__main__":
    out_file = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "data.json")
    summary = export_db(DB, out_file)
    print(f"Đã xuất dữ liệu ra {out_file}:")
    for name, n in summary.items():
        if n:
            print(f"  {name:24} {n:>5}")
