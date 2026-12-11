import os

import psycopg2
from dotenv import load_dotenv

load_dotenv()


def connect():
    return psycopg2.connect(
        host="localhost",
        port=5432,
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )


def run(conn, sql):
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()


def main():
    conn = connect()
    try:
        total, missing, dup = run(
            conn,
            """
            SELECT
                COUNT(*),
                COUNT(*) FILTER (WHERE character_id IS NULL OR name IS NULL OR status IS NULL),
                COUNT(*) - COUNT(DISTINCT character_id)
            FROM dm.character_detail
            """,
        )
        structure_ok = missing == 0 and dup == 0
        print(f"[CHECK 1 structure detail] rows={total} missing_required={missing} dup_keys={dup} -> {'PASS' if structure_ok else 'FAIL'}")

        stats_rows, stats_dup = run(
            conn,
            """
            SELECT
                COUNT(*),
                COUNT(*) - COUNT(DISTINCT (status_bucket, origin_type))
            FROM dm.characters_stats
            """,
        )
        stats_ok = stats_dup == 0
        print(f"[CHECK 2 structure stats] rows={stats_rows} dup_keys={stats_dup} -> {'PASS' if stats_ok else 'FAIL'}")

        mart_alive, dds_alive = run(
            conn,
            """
            SELECT
                (SELECT SUM(alive_characters) FROM dm.characters_stats),
                (SELECT COUNT(*) FROM dds.dim_characters WHERE is_current AND status = 'Alive')
            """,
        )
        content_ok = mart_alive == dds_alive
        print(f"[CHECK 3 content alive] mart_alive={mart_alive} dds_alive={dds_alive} -> {'PASS' if content_ok else 'FAIL'}")

        mart_total, dds_total = run(
            conn,
            """
            SELECT
                (SELECT SUM(total_characters) FROM dm.characters_stats),
                (SELECT COUNT(*) FROM dds.dim_characters WHERE is_current)
            """,
        )
        total_ok = mart_total == dds_total
        print(f"[CHECK 4 content total] mart_total={mart_total} dds_total={dds_total} -> {'PASS' if total_ok else 'FAIL'}")

        ok = structure_ok and stats_ok and content_ok and total_ok
        print(f"RESULT: {'ALL PASS' if ok else 'SOME CHECKS FAILED'}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()