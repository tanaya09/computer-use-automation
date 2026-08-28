"""
Fake local banking app.
Supports: login -> member search -> member detail -> transfer -> confirmation.
Intentionally simple. This is the "target application" our automation
system will operate, per the assignment brief.
"""

from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import uuid

from app.data import MEMBERS, VALID_USERNAME, VALID_PASSWORD

app = FastAPI()

# Extremely simple in-memory "session" store (dict), fine for a local demo app.
SESSIONS = {}


def get_session(request: Request):
    session_id = request.cookies.get("session_id")
    return SESSIONS.get(session_id)


@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    session = get_session(request)
    if not session:
        return RedirectResponse("/login")
    return RedirectResponse("/search")


@app.get("/login", response_class=HTMLResponse)
def login_page():
    return """
    <html><body>
    <h1>Bank Login</h1>
    <form action="/login" method="post">
        <label>Username</label><br>
        <input type="text" name="username"><br>
        <label>Password</label><br>
        <input type="password" name="password"><br><br>
        <button type="submit">Login</button>
    </form>
    </body></html>
    """


@app.post("/login")
def login_submit(username: str = Form(...), password: str = Form(...)):
    if username == VALID_USERNAME and password == VALID_PASSWORD:
        session_id = str(uuid.uuid4())
        SESSIONS[session_id] = {"username": username}
        response = RedirectResponse("/search", status_code=303)
        response.set_cookie("session_id", session_id)
        return response
    return HTMLResponse("<h1>Invalid login</h1><a href='/login'>Try again</a>", status_code=401)



@app.get("/search", response_class=HTMLResponse)
def search_page(request: Request):
    session = get_session(request)
    if not session:
        return RedirectResponse("/login")
    return """
    <html><body>
    <h1>Member Search</h1>
    <form action="/search" method="post">
        <label>Member ID</label><br>
        <input type="text" name="member_id"><br><br>
        <button type="submit">Search</button>
    </form>
    </body></html>
    """


@app.post("/search", response_class=HTMLResponse)
def search_submit(request: Request, member_id: str = Form(...)):
    session = get_session(request)
    if not session:
        return RedirectResponse("/login")

    member = MEMBERS.get(member_id)
    if not member:
        return HTMLResponse(
            f"<h1>Member Not Found</h1><p>No member with ID {member_id}.</p>"
            f"<a href='/search'>Search again</a>",
            status_code=404,
        )

    return f"""
    <html><body>
    <h1>{member['name']}</h1>
    <p id="checking-balance">Checking: ${member['checking']:.2f}</p>
    <p id="savings-balance">Savings: ${member['savings']:.2f}</p>
    <a href="/transfer/{member_id}"><button>Transfer Money</button></a>
    </body></html>
    """

@app.get("/transfer/{member_id}", response_class=HTMLResponse)
def transfer_page(request: Request, member_id: str):
    session = get_session(request)
    if not session:
        return RedirectResponse("/login")

    member = MEMBERS.get(member_id)
    if not member:
        return HTMLResponse(f"<h1>Member Not Found</h1><p>No member with ID {member_id}.</p>", status_code=404)

    return f"""
    <html><body>
    <h1>Transfer Money for {member['name']}</h1>
    <p>Checking: ${member['checking']:.2f} | Savings: ${member['savings']:.2f}</p>
    <form action="/transfer/{member_id}" method="post">
        <label>From</label><br>
        <select name="from_account">
            <option value="checking">Checking</option>
            <option value="savings">Savings</option>
        </select><br>
        <label>To</label><br>
        <select name="to_account">
            <option value="savings">Savings</option>
            <option value="checking">Checking</option>
        </select><br>
        <label>Amount</label><br>
        <input type="text" name="amount"><br><br>
        <button type="submit">Continue</button>
    </form>
    </body></html>
    """


@app.post("/transfer/{member_id}", response_class=HTMLResponse)
def transfer_submit(request: Request, member_id: str, from_account: str = Form(...), to_account: str = Form(...), amount: str = Form(...)):
    session = get_session(request)
    if not session:
        return RedirectResponse("/login")

    member = MEMBERS.get(member_id)
    if not member:
        return HTMLResponse(f"<h1>Member Not Found</h1>", status_code=404)

    try:
        amount_val = float(amount)
    except ValueError:
        return HTMLResponse("<h1>Invalid amount</h1><p>Please enter a valid number.</p>", status_code=400)

    if amount_val <= 0:
        return HTMLResponse("<h1>Invalid amount</h1><p>Amount must be positive.</p>", status_code=400)

    if member[from_account] < amount_val:
        return HTMLResponse("<h1>Insufficient Funds</h1><p>Not enough balance in source account.</p>", status_code=400)

    # Store pending transfer in session for confirmation step (not yet applied to balances).
    session["pending_transfer"] = {
        "member_id": member_id,
        "from_account": from_account,
        "to_account": to_account,
        "amount": amount_val,
    }

    new_from_balance = member[from_account] - amount_val
    new_to_balance = member[to_account] + amount_val

    return f"""
    <html><body>
    <h1>Confirm Transfer</h1>
    <p>From: {from_account}</p>
    <p>To: {to_account}</p>
    <p>Amount: ${amount_val:.2f}</p>
    <p>New {from_account} balance will be: ${new_from_balance:.2f}</p>
    <p>New {to_account} balance will be: ${new_to_balance:.2f}</p>
    <form action="/transfer/{member_id}/confirm" method="post">
        <button type="submit" name="action" value="confirm">Confirm Transfer</button>
        <button type="submit" name="action" value="cancel">Cancel</button>
    </form>
    </body></html>
    """


@app.post("/transfer/{member_id}/confirm", response_class=HTMLResponse)
def transfer_confirm(request: Request, member_id: str, action: str = Form(...)):
    session = get_session(request)
    if not session:
        return RedirectResponse("/login")

    pending = session.get("pending_transfer")

    if action == "cancel" or not pending:
        session.pop("pending_transfer", None)
        return HTMLResponse("<h1>Transfer Cancelled</h1><p>No changes were made.</p>")

    member = MEMBERS[pending["member_id"]]
    member[pending["from_account"]] -= pending["amount"]
    member[pending["to_account"]] += pending["amount"]
    session.pop("pending_transfer", None)

    return f"""
    <html><body>
    <h1 id="transfer-success">Transfer Successful</h1>
    <p id="new-checking-balance">New Checking Balance: ${member['checking']:.2f}</p>
    <p id="new-savings-balance">New Savings Balance: ${member['savings']:.2f}</p>
    </body></html>
    """