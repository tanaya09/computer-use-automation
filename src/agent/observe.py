"""
Turns the current Playwright page into a simple, text-based description
of interactive elements, for Gemini to reason over. This is the
"accessibility/DOM" observation channel, not a screenshot.
"""

from playwright.sync_api import Page


def observe_page(page: Page) -> str:
    """
    Return a plain-text summary of the interactive elements on the page:
    inputs (with their name attribute) and buttons/links (with visible text).
    """
    lines = [f"URL: {page.url}", ""]

    # Inputs
    inputs = page.locator("input").all()
    if inputs:
        lines.append("INPUTS:")
        for el in inputs:
            name = el.get_attribute("name") or "(no name)"
            input_type = el.get_attribute("type") or "text"
            lines.append(f"  - name='{name}' type='{input_type}'")

    # Buttons
    buttons = page.locator("button").all()
    if buttons:
        lines.append("BUTTONS:")
        for el in buttons:
            text = el.inner_text().strip()
            value = el.get_attribute("value") or ""
            lines.append(f"  - text='{text}' value='{value}'")

    # Links (in case "Transfer Money" etc. are rendered as links)
    links = page.locator("a").all()
    if links:
        lines.append("LINKS:")
        for el in links:
            text = el.inner_text().strip()
            if text:
                lines.append(f"  - text='{text}'")

    # Visible headings/paragraphs, useful for detecting states like
    # "Member Not Found" or "Transfer Successful"
    headings = page.locator("h1").all()
    if headings:
        lines.append("HEADING:")
        for el in headings:
            lines.append(f"  - {el.inner_text().strip()}")

    return "\n".join(lines)