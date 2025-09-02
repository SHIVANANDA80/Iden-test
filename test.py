import asyncio
import json
import os
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

# ==============================
# File storage
# ==============================
BASE_DIR = r"C:/Users/shiva/Desktop/identest"
os.makedirs(BASE_DIR, exist_ok=True)

SESSION_FILE = os.path.join(BASE_DIR, "authSession.json")
OUTPUT_FILE = os.path.join(BASE_DIR, "products.json")

# ==============================
# Credentials & Settings
# ==============================
EMAIL = "shivananda.ramesh@campusuvce.in"
PASSWORD = "QggOD1T1"
LOGIN_URL = "https://hiring.idenhq.com/"

MAX_ROWS = 3000   # since you mentioned ~2887 products
MAX_SCROLL_RETRIES = 8
ACTION_DELAY = 700


# ==============================
# Login
# ==============================
async def login(page, context):
    try:
        print("[ ACTION ] Typing email...")
        await page.fill("input#email", EMAIL)
        await page.wait_for_timeout(ACTION_DELAY)

        print("[ ACTION ] Typing password...")
        await page.fill("input#password", PASSWORD)
        await page.wait_for_timeout(ACTION_DELAY)

        print("[ ACTION ] Clicking login button...")
        await page.click("button[type='submit']")
        await page.wait_for_load_state("networkidle", timeout=8000)

        await context.storage_state(path=SESSION_FILE)
        print("[ INFO ] Logged in successfully. Session saved.")

    except PlaywrightTimeoutError:
        raise RuntimeError("[ ERROR ] Login failed or timed out.")


# ==============================
# Navigation Flow
# ==============================
async def navigate_to_table(page):
    try:
        print("[ ACTION ] Clicking 'Launch'...")
        await page.get_by_role("button", name="Launch").click()
        await page.wait_for_timeout(ACTION_DELAY)

        print("[ ACTION ] Opening sidebar menu (☰)...")
        await page.get_by_role("button", name="Menu").click()
        await page.wait_for_timeout(ACTION_DELAY)

        print("[ ACTION ] Expanding 'Data Management'...")
        await page.get_by_role("menuitem", name="Data Management").click()
        await page.wait_for_timeout(ACTION_DELAY)

        print("[ ACTION ] Expanding 'Inventory'...")
        await page.get_by_role("menuitem", name="Inventory").click()
        await page.wait_for_timeout(ACTION_DELAY)

        print("[ ACTION ] Clicking 'View All Products'...")
        await page.get_by_role("menuitem", name="View All Products").click()
        await page.wait_for_timeout(ACTION_DELAY)

        await page.wait_for_selector("table thead th", timeout=10000)
        print("[ INFO ] Product table loaded.")

    except PlaywrightTimeoutError:
        raise RuntimeError("[ ERROR ] Failed to load product table.")


# ==============================
# Smart Scroll (to load 2887 rows)
# ==============================
async def smart_scroll(page):
    print("[ INFO ] Starting smart scroll to load all products...")
    scroll_div = await page.query_selector("div.infinite-table")
    if not scroll_div:
        raise RuntimeError("[ ERROR ] Scroll container not found.")

    last_count, retries = 0, 0
    while True:
        await scroll_div.evaluate("(el) => el.scrollBy(0, el.scrollHeight)")
        await page.wait_for_timeout(500)

        rows = await page.query_selector_all("table tbody tr")
        current_count = len(rows)

        if current_count > last_count:
            print(f"[ INFO ] Loaded {current_count} rows...")
            last_count, retries = current_count, 0
        else:
            retries += 1
            print(f"[ INFO ] No new rows. Retry {retries}/{MAX_SCROLL_RETRIES}")
            if retries >= MAX_SCROLL_RETRIES:
                break

        if current_count >= MAX_ROWS:
            print(f"[ INFO ] Reached {MAX_ROWS} rows. Stopping scroll.")
            break


# ==============================
# Extract Product Data
# ==============================
async def extract_products(page, headers):
    rows = await page.query_selector_all("table tbody tr")
    print(f"[ INFO ] Final row count: {len(rows)}")

    products = []
    for row in rows:
        cols = await row.query_selector_all("td")
        values = []
        for idx, col in enumerate(cols):
            try:
                values.append((await col.inner_text()).strip())
            except Exception:
                values.append("N/A")
        products.append(dict(zip(headers, values)))
    return products


# ==============================
# Main Run Function
# ==============================
async def run(playwright):
    browser = await playwright.chromium.launch(headless=False)
    context, page = None, None

    try:
        if os.path.exists(SESSION_FILE):
            print("[ INFO ] Using saved session...")
            context = await browser.new_context(storage_state=SESSION_FILE)
        else:
            print("[ INFO ] No session found. Logging in...")
            context = await browser.new_context()

        page = await context.new_page()
        await page.goto(LOGIN_URL)

        if not os.path.exists(SESSION_FILE):
            await login(page, context)

        await navigate_to_table(page)

        headers = await page.locator("table thead th").all_inner_texts()
        headers = [h.strip() for h in headers]

        await smart_scroll(page)
        products = await extract_products(page, headers)

        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(products, f, indent=4, ensure_ascii=False)

        print(f"[ INFO ] Extracted {len(products)} products.")
        print(f"[ INFO ] Data saved to: {OUTPUT_FILE}")

    except Exception as e:
        print(f"[ ERROR ] Unexpected error: {e}")
    finally:
        await browser.close()
        print("[ INFO ] Browser closed.")


# ==============================
# Entry Point
# ==============================
async def main():
    async with async_playwright() as playwright:
        await run(playwright)


if __name__ == "_main_":
    asyncio.run(main())