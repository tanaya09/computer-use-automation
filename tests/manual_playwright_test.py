"""
Manual Playwright test: proves that Playwright can reliably operate
the fake bank app end-to-end, BEFORE any LLM is involved.

This corresponds to Phase 10 of the project plan.
"""

from playwright.sync_api import sync_playwright

BASE_URL = "http://127.0.0.1:8000"


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=500)  # visible browser, slowed down so you can watch
        page = browser.new_page()

        # Step 1: Login
        page.goto(f"{BASE_URL}/login")
        page.fill("input[name='username']", "testuser")
        page.fill("input[name='password']", "testpass123")
        page.click("button[type='submit']")

        # Step 2: Search for member 10001
        page.wait_for_selector("input[name='member_id']")
        page.fill("input[name='member_id']", "10001")
        page.click("button[type='submit']")

        # Step 3: Click "Transfer Money"
        page.wait_for_selector("text=Transfer Money")
        page.click("text=Transfer Money")

        # Step 4: Fill transfer form (From=Checking, To=Savings already default)
        page.wait_for_selector("input[name='amount']")
        page.fill("input[name='amount']", "50")
        page.click("button[type='submit']")

        # Step 5: Confirm the transfer
        page.wait_for_selector("text=Confirm Transfer")
        page.click("button[value='confirm']")

        # Step 6: Verify success checkpoint
        page.wait_for_selector("#transfer-success")
        success_text = page.inner_text("#transfer-success")
        new_checking = page.inner_text("#new-checking-balance")
        new_savings = page.inner_text("#new-savings-balance")

        print("CHECKPOINT REACHED:", success_text)
        print(new_checking)
        print(new_savings)

        browser.close()


if __name__ == "__main__":
    run()