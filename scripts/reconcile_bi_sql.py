import os
import re

import psycopg2
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()

MB_URL = os.environ.get("SUPERSET_URL", "http://localhost:13000")
USER = os.environ.get("SUPERSET_ADMIN_USERNAME", "admin")
PASSWORD = os.environ.get("SUPERSET_ADMIN_PASSWORD", "admin")
SLUG = "characters-dashboard"


def bi_kpi(page, status=None):
    page.goto(f"{MB_URL}/superset/dashboard/{SLUG}/", wait_until="networkidle")
    page.wait_for_timeout(12000)
    if status:
        page.locator('[role="combobox"]').nth(0).click()
        page.wait_for_timeout(1500)
        page.get_by_text(status, exact=True).last.click()
        page.wait_for_timeout(1000)
        page.get_by_text("Apply filters", exact=True).click()
        page.wait_for_timeout(8000)
    body = page.inner_text("body")
    seg = body[body.find("Всего персонажей"):body.find("Живые персонажи")]
    nums = re.findall(r"[0-9.,]+", seg)
    if not nums:
        return None
    return int(nums[-1].replace(",", ""))


def sql_kpi(conn, status=None):
    q = "SELECT SUM(total_characters) FROM dm.characters_stats"
    if status:
        q += f" WHERE status_bucket = '{status}'"
    with conn.cursor() as cur:
        cur.execute(q)
        return cur.fetchone()[0]


def main():
    conn = psycopg2.connect(
        host="localhost",
        port=5432,
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    checks = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page()
        page.goto(f"{MB_URL}/login/", wait_until="networkidle")
        page.fill("#username", USER)
        page.fill("#password", PASSWORD)
        page.click("button[type='submit']")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(3000)

        for label, status in [("total", None), ("Dead", "Dead"), ("Alive", "Alive")]:
            bi = bi_kpi(page, status)
            sql = sql_kpi(conn, status)
            ok = bi == sql
            checks.append(ok)
            print(f"[reconcile {label}] BI={bi} SQL={sql} -> {'PASS' if ok else 'FAIL'}")
        browser.close()
    conn.close()
    print(f"RESULT: {'ALL PASS' if all(checks) else 'SOME FAILED'}")


if __name__ == "__main__":
    main()