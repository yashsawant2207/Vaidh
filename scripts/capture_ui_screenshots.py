"""Capture crisp real screenshots of the live Vaidh frontend (http://127.0.0.1:8000)
across all 5 tabs + key interactive states (v2 reply, Matter B isolation) for docs/USER_GUIDE.md.

Uses the already-installed Google Chrome binary (zero browser download required).
"""

from __future__ import annotations

import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "screenshots"
BASE_URL = "http://127.0.0.1:8000"
CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
EDGE_EXE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def pick_browser_exe() -> str:
    if Path(CHROME_EXE).exists():
        return CHROME_EXE
    if Path(EDGE_EXE).exists():
        return EDGE_EXE
    raise FileNotFoundError("Neither Google Chrome nor Microsoft Edge found.")


def wait_settled(page, ms: int = 1200) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    page.wait_for_timeout(ms)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    exe = pick_browser_exe()
    print(f"Using browser binary: {exe}", flush=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe, headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        page = context.new_page()

        # Reset server state first so screenshots start cleanly on Matter A / v1
        page.request.post(f"{BASE_URL}/api/system/reset")

        # 1. Files (initial screen)
        page.goto(BASE_URL, wait_until="networkidle")
        wait_settled(page, 1800)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT_DIR / "01_document_ingestion.png"), full_page=False)
        print("Saved 01_document_ingestion.png", flush=True)

        # 1b. Toggle Page view in Original Source pane
        view_pdf_btn = page.get_by_role("button", name="Page", exact=True)
        if view_pdf_btn.count() > 0:
            view_pdf_btn.click()
            wait_settled(page, 800)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT_DIR / "01b_inspector_pdf_view.png"), full_page=False)
        print("Saved 01b_inspector_pdf_view.png", flush=True)

        # 2. Find Law (click quick example 'Penalty limit (Sec. 74)')
        page.get_by_role("button", name="Find Law").click()
        wait_settled(page, 700)
        sample_btn = page.get_by_role("button", name="Penalty limit (Sec. 74)")
        if sample_btn.count() > 0:
            sample_btn.click()
        else:
            page.get_by_role("button", name="Search law").click()
        page.wait_for_timeout(5000)
        wait_settled(page, 1200)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(250)
        page.screenshot(path=str(OUT_DIR / "02_library_search.png"), full_page=False)
        print("Saved 02_library_search.png", flush=True)

        page.screenshot(path=str(OUT_DIR / "02b_library_search_full.png"), full_page=True)
        print("Saved 02b_library_search_full.png", flush=True)

        # 3. Check Claims
        page.get_by_role("button", name="Check Claims").click()
        page.wait_for_timeout(2000)
        wait_settled(page, 1200)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(250)
        page.screenshot(path=str(OUT_DIR / "03_case_review.png"), full_page=False)
        print("Saved 03_case_review.png", flush=True)

        # 3b. Switch to corrected reply (v2) & open old v1 quote
        v2_btn = page.get_by_role("button", name="Corrected reply (v2)")
        if v2_btn.count() > 0:
            v2_btn.click()
            wait_settled(page, 1200)
            old_v1 = page.get_by_role("button", name="Open old v1 quote")
            if old_v1.count() > 0:
                old_v1.click()
                wait_settled(page, 1000)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(250)
        page.screenshot(path=str(OUT_DIR / "03b_case_review_v2_superseded.png"), full_page=False)
        print("Saved 03b_case_review_v2_superseded.png", flush=True)

        # 4. Meeting Notes
        page.get_by_role("button", name="Meeting Notes").click()
        page.wait_for_timeout(3000)
        wait_settled(page, 1200)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(250)
        page.screenshot(path=str(OUT_DIR / "04_meeting_minutes.png"), full_page=False)
        print("Saved 04_meeting_minutes.png", flush=True)

        # 5. Benchmarks
        page.get_by_role("button", name="Benchmarks").click()
        wait_settled(page, 1200)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(250)
        page.screenshot(path=str(OUT_DIR / "05_system_stats.png"), full_page=False)
        print("Saved 05_system_stats.png", flush=True)

        # 6. Client B Isolation
        page.request.post(f"{BASE_URL}/api/system/state", data={"active_client": "matter-b"})
        page.reload(wait_until="networkidle")
        wait_settled(page, 1500)
        page.get_by_role("button", name="Meeting Notes").click()
        wait_settled(page, 1200)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(250)
        page.screenshot(path=str(OUT_DIR / "06_client_b_isolation.png"), full_page=False)
        print("Saved 06_client_b_isolation.png", flush=True)

        # Reset demo back to clean initial state (Matter A, v1)
        page.request.post(f"{BASE_URL}/api/system/reset")
        browser.close()
    print(f"All screenshots saved to {OUT_DIR}")


if __name__ == "__main__":
    main()
