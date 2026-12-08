
import os
import re
from datetime import date, timedelta
from pathlib import Path

import bcrypt

from dotenv import load_dotenv
from flask import (
    Flask, abort, flash, redirect, render_template,
    render_template_string, request, session, url_for
)
from mysql.connector import Error

from database import (
    AuthQueries, BuyerQueries, ContactQueries, FarmerQueries,
    MarketQueries, RatingQueries, createTables
)
from utils import (
    csrf_ok, csrf_token, fmt_date, get_weather,
    inr, login_required, number
)

load_dotenv(Path(__file__).with_name(".env"))

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("Set SECRET_KEY in .env before starting the app.")

app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=12)

ROLES = ("farmer", "buyer")

app.jinja_env.globals["csrf_token"] = csrf_token
app.jinja_env.filters.update(
    fmt_date=fmt_date,
    number=number,
    inr=inr
)


@app.before_request
def protect_forms():
    """Every POST must carry the hidden csrf_token field."""
    if request.method == "POST" and not csrf_ok(
        request.form.get("csrf_token")
    ):
        abort(400)


# ======================================================================
# PUBLIC PAGES
# ======================================================================

@app.route("/")
def home():
    return render_template("home.html")


@app.get("/<role>")
def role_page(role):
    role = role.lower()

    if role not in ("farmer", "buyer"):
        abort(404)

    return render_template("role.html", role=role)


# ======================================================================
# REGISTER / LOGIN / LOGOUT
# ======================================================================

@app.route("/<role>/register", methods=["GET", "POST"])
def register(role):

    if role not in ROLES:
        abort(404)

    if request.method == "GET":
        return render_template(
            "register.html",
            role=role,
            form={}
        )

    form = {
        k: request.form.get(k, "").strip()
        for k in (
            "name",
            "phone",
            "address",
            "experience",
            "username"
        )
    }

    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")

    def fail(message):
        flash(message, "danger")
        return render_template(
            "register.html",
            role=role,
            form=form
        ), 400

    if not form["name"] or len(form["name"]) > 100:
        return fail("Enter a name up to 100 characters.")

    if not re.fullmatch(r"[0-9]{10}", form["phone"]):
        return fail("Enter a valid 10-digit mobile number.")

    if not form["address"] or len(form["address"]) > 255:
        return fail("Enter your address (up to 255 characters).")

    if (
        not form["experience"].isdigit()
        or int(form["experience"]) > 80
    ):
        return fail("Experience must be a number of years (0-80).")

    if not re.fullmatch(
        r"[A-Za-z0-9_.@-]{4,50}",
        form["username"]
    ):
        return fail(
            "User ID: 4-50 letters, numbers or _ . @ - "
            "(a phone number works too)."
        )

    if len(password) < 6 or len(password.encode()) > 72:
        return fail("Password must be 6 to 72 characters.")

    if password != confirm:
        return fail("Passwords don't match.")

    taken = AuthQueries.userExists(
        form["username"],
        form["phone"]
    )

    if taken == "username":
        return fail("That user ID is already taken. Choose another.")

    if taken == "phone":
        return fail(
            "That phone number is already registered. Please log in."
        )

    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("ascii")

    AuthQueries.createAccount(
        role.upper(),
        form["name"],
        form["phone"],
        form["address"],
        int(form["experience"]),
        form["username"],
        password_hash
    )

    flash("Account created. Please log in.", "success")

    return redirect(
        url_for("login", role=role, user=form["username"])
    )



@app.route("/<role>/login", methods=["GET", "POST"])
def login(role):

    # Normalize role to lowercase
    role = role.lower()

    # Validate role
    if role not in ("farmer", "buyer"):
        abort(404)

    # Display login page
    if request.method == "GET":
        return render_template(
            "login.html",
            role=role,
            username=request.args.get("user", "")
        )

    # Get login form values
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

        # NEVER print or log request.form here - it contains the plaintext password.
    password_bytes = password.encode("utf-8")

    user = AuthQueries.getLoginUser(username, role.upper())

    password_valid = False
    if user and password_bytes and len(password_bytes) <= 72:
        stored_hash = user["hash_password"]
        if isinstance(stored_hash, str):
            stored_hash = stored_hash.encode("ascii")
        try:
            password_valid = bcrypt.checkpw(password_bytes, stored_hash)
        except (ValueError, TypeError):
            password_valid = False

    if not user or not password_valid:
        flash("User ID or password is incorrect.", "danger")
        return render_template("login.html", role=role, username=username), 401

    if not user["is_active"]:
        flash("This account is inactive.", "danger")
        return render_template("login.html", role=role, username=username), 403
    # Create user session
    session.clear()
    session.permanent = True

    session["id"] = user["user_id"]
    session["role"] = user["role"]
    session["username"] = user["username"]

    # Redirect to appropriate dashboard
    return redirect(
        url_for(f"{role}_dashboard")
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# ======================================================================
# SHARED: CONTACT MESSAGES
# ======================================================================

@app.post("/contact/<int:receiver_user_id>")
def send_contact(receiver_user_id):

    if not session.get("id"):
        return redirect(url_for("home"))

    my_role = session["role"]

    other_role = (
        "BUYER" if my_role == "FARMER" else "FARMER"
    )

    back = (
        "farmer_dashboard"
        if my_role == "FARMER"
        else "buyer_dashboard"
    )

    if not ContactQueries.userExists(
        receiver_user_id,
        other_role
    ):
        abort(404)

    message = (
        request.form.get("message", "").strip()[:500]
        or "Hello, I would like to connect with you."
    )

    if ContactQueries.send(
        session["id"],
        receiver_user_id,
        message
    ):
        flash("Message sent.", "success")
    else:
        flash(
            "You already have a pending or accepted request with this person. Check Messages.",
            "info"
        )

    return redirect(url_for(back))


@app.post("/contact/<int:contact_id>/respond")
def respond_contact(contact_id):

    if not session.get("id"):
        return redirect(url_for("home"))

    status = request.form.get("status")

    if status not in ("ACCEPTED", "REJECTED"):
        abort(400)

       # respond() returns how many rows changed. 0 = not addressed to you, already answered, or missing.
    if ContactQueries.respond(contact_id, session["id"], status):
        flash(
            "Accepted. Their phone number is now visible."
            if status == "ACCEPTED"
            else "Declined.",
            "success"
        )
    else:
        flash(
            "That request can't be answered. It isn't addressed to you, "
            "or it was already answered.",
            "danger"
        )
    return redirect(
        url_for(
            "farmer_dashboard"
            if session["role"] == "FARMER"
            else "buyer_dashboard"
        )
    )

RATING_MESSAGES = {
    "saved": ("Thanks, your review was saved.", "success"),
    "updated": ("Your review was updated.", "success"),
    "not_allowed": ("You can review someone only after they have accepted a contact request with you.", "danger"),
}
# ======================================================================
# FARMER
# ======================================================================

@app.get("/farmer/dashboard")
@login_required("FARMER")
def farmer_dashboard():

    me = FarmerQueries.getProfile(session["id"])
    fid = me["farmer_id"]

    place = (
        request.args.get("place", "").strip()
        or (me["address"] or "")
    )

    connections = {}

    for c in FarmerQueries.getConnections(fid):

        other = (
            c["connected_farmer_id"]
            if c["farmer_id"] == fid
            else c["farmer_id"]
        )

        connections[other] = {
            "id": c["connection_id"],
            "status": c["status"],
            "incoming": c["connected_farmer_id"] == fid
        }

    


    equipment = FarmerQueries.getEquipment()
    nearby, nearby_mode = FarmerQueries.getNearby(fid, me["address"])
    return render_template(
        "farmer/dashboard.html",
        me=me,
        place=place,
        weather=get_weather(place),
        unit=(
            "ton"
            if request.args.get("unit") == "ton"
            else "kg"
        ),
        prices=MarketQueries.latestPrices(),
        ratings=RatingQueries.ofFarmer(fid),
        harvests=FarmerQueries.getHarvests(fid),
        today=date.today().isoformat(),
        editing=request.args.get("edit") == "1",
        buyers=BuyerQueries.listAll(),
        contact_state=ContactQueries.stateWith(session["id"]),
        my_ratings=RatingQueries.givenByFarmer(fid),
        inbox=ContactQueries.inbox(session["id"]),
        nearby=nearby,
        nearby_mode=nearby_mode,
        farm=FarmerQueries.getFarm(fid),
        connections=connections,
        others_equipment=[
            e for e in equipment
            if e["farmer_id"] != fid
        ],
        my_equipment=[
            e for e in equipment
            if e["farmer_id"] == fid
        ],
        my_requests={
            r["equipment_id"]: r
            for r in FarmerQueries.getMyEquipmentRequests(fid)
        },
        incoming_requests=(
            FarmerQueries.getIncomingEquipmentRequests(fid)
        ),
        rate_buyer_id=request.args.get("rate", type=int)
    )


def _my_farmer_id():
    return FarmerQueries.getProfile(
        session["id"]
    )["farmer_id"]

@app.post("/farmer/farm-location")
@login_required("FARMER")
def farmer_farm_location():
    """Gives 'Nearby farmers' something to measure from. Either type the coordinates, or press
    'Use my address' and the town is looked up."""
    me = FarmerQueries.getProfile(session["id"])
    back = url_for("farmer_dashboard", _anchor="nearby")

    if request.form.get("use_address"):
        town = (me["address"] or "").split(",")[0].strip()
        found = geocode(town) if town else None
        if not found:
            flash("Couldn't look up your address right now. Type the latitude and longitude instead.", "danger")
            return redirect(back)
        lat, lon, label = found["latitude"], found["longitude"], found["label"]
    else:
        try:
            lat, lon = parse_coordinates(request.form.get("latitude"), request.form.get("longitude"))
        except ValueError as err:
            flash(str(err), "danger")
            return redirect(back)
        label = None

    FarmerQueries.setFarmLocation(me["farmer_id"], f"{me['full_name']}'s farm"[:100], me["address"], lat, lon)
    flash(f"Farm location saved{' (matched ' + label + ')' if label else ''}. "
          "Nearby farmers are now sorted by distance.", "success")
    return redirect(back)
@app.post("/farmer/profile")
@login_required("FARMER")
def farmer_profile():

    name = request.form.get("full_name", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    exp = request.form.get("experience_years", "").strip()

    if (
        not name
        or len(name) > 100
        or not re.fullmatch(r"[0-9]{10}", phone)
        or not address
        or not exp.isdigit()
        or int(exp) > 80
    ):
        flash(
            "Please check your details "
            "(10-digit phone, experience in years).",
            "danger"
        )
        return redirect(url_for("farmer_dashboard", edit=1))

    if AuthQueries.phoneTaken(phone, session["id"]):
        flash(
            "That phone number belongs to another account.",
            "danger"
        )
        return redirect(url_for("farmer_dashboard", edit=1))

    FarmerQueries.updateProfile(
        session["id"],
        name,
        address,
        int(exp),
        phone
    )

    flash("Details updated.", "success")
    return redirect(url_for("farmer_dashboard"))


@app.post("/farmer/harvest")
@login_required("FARMER")
def farmer_add_harvest():

    try:
        qty = float(request.form.get("quantity_kg", ""))
        day = date.fromisoformat(
            request.form.get("harvest_date", "")
        )

    except ValueError:
        flash("Enter a valid date and quantity.", "danger")
        return redirect(
            url_for("farmer_dashboard", _anchor="harvest")
        )

    grade = request.form.get("quality_grade")

    if (
        qty <= 0
        or qty > 1_000_000
        or grade not in ("A", "B", "C")
        or day > date.today()
    ):
        flash(
            "Quantity must be above 0, grade A/B/C, "
            "and the date can't be in the future.",
            "danger"
        )
        return redirect(
            url_for("farmer_dashboard", _anchor="harvest")
        )

    FarmerQueries.addHarvest(
        _my_farmer_id(),
        day.isoformat(),
        qty,
        grade,
        request.form.get("notes", "").strip()[:255]
    )

    flash("Harvest saved.", "success")

    return redirect(
        url_for("farmer_dashboard", _anchor="harvest")
    )


@app.post("/farmer/harvest/<int:harvest_id>/delete")
@login_required("FARMER")
def farmer_delete_harvest(harvest_id):

    fid = _my_farmer_id()

    FarmerQueries.deleteHarvest(harvest_id, fid)

    flash("Harvest record deleted.", "success")

    return redirect(
        url_for("farmer_dashboard", _anchor="harvest")
    )


@app.post("/farmer/connect/<int:other_id>")
@login_required("FARMER")
def farmer_connect(other_id):

    fid = _my_farmer_id()

    if other_id == fid:
        abort(400)

    if FarmerQueries.requestConnection(fid, other_id):
        flash("Connection request sent.", "success")
    else:
        flash(
            "You are already connected, or a request is pending.",
            "info"
        )

    return redirect(
        url_for("farmer_dashboard", _anchor="nearby")
    )


@app.post("/farmer/connection/<int:connection_id>/respond")
@login_required("FARMER")
def farmer_respond_connection(connection_id):

    status = request.form.get("status")

    if status not in ("ACCEPTED", "REJECTED"):
        abort(400)

    FarmerQueries.respondConnection(
        connection_id,
        _my_farmer_id(),
        status
    )

    flash(
        "Connected." if status == "ACCEPTED" else "Declined.",
        "success"
    )

    return redirect(
        url_for("farmer_dashboard", _anchor="nearby")
    )


@app.post("/farmer/equipment")
@login_required("FARMER")
def farmer_add_equipment():

    name = request.form.get("equipment_name", "").strip()

    if not name or len(name) > 100:
        flash("Enter the equipment name.", "danger")
        return redirect(
            url_for("farmer_dashboard", _anchor="equipment")
        )

    me = FarmerQueries.getProfile(session["id"])

    FarmerQueries.addEquipment(
        me["farmer_id"],
        name,
        request.form.get("description", "").strip()[:255],
        (me["address"] or "").split(",")[0].strip()
    )

    flash("Equipment listed.", "success")

    return redirect(
        url_for("farmer_dashboard", _anchor="equipment")
    )


@app.post("/farmer/equipment/<int:equipment_id>/request")
@login_required("FARMER")
def farmer_request_equipment(equipment_id):

    result = FarmerQueries.requestEquipment(equipment_id, _my_farmer_id())

    flash(*{
        "sent": ("Borrow request sent to the owner.", "success"),
        "missing": ("That equipment no longer exists.", "danger"),
        "own": ("That's your own equipment.", "info"),
        "busy": ("That item is on loan right now. Ask again once it is returned.", "info"),
        "duplicate": ("You already have a request waiting for this item.", "info"),
    }[result])

    return redirect(url_for("farmer_dashboard", _anchor="equipment"))


@app.post("/farmer/equipment-request/<int:request_id>/respond")
@login_required("FARMER")
def farmer_respond_equipment(request_id):

    status = request.form.get("status")

    if status not in ("APPROVED", "REJECTED", "RETURNED"):
        abort(400)

    result = FarmerQueries.respondEquipmentRequest(request_id, _my_farmer_id(), status)

    flash(*{
        "done": ({"APPROVED": "Approved. The item is now marked on loan.",
                  "REJECTED": "Request declined.",
                  "RETURNED": "Marked as returned. The item is available again."}[status], "success"),
        "not_found": ("That request doesn't exist or isn't for your equipment.", "danger"),
        "wrong_state": ("That request was already answered, so nothing changed.", "danger"),
        "on_loan": ("This item is already on loan to someone else. Mark it returned first.", "danger"),
    }[result])

    return redirect(url_for("farmer_dashboard", _anchor="equipment"))


@app.post("/farmer/equipment/<int:equipment_id>/delete")
@login_required("FARMER")
def farmer_delete_equipment(equipment_id):

    result = FarmerQueries.deleteEquipment(equipment_id, _my_farmer_id())

    flash(*{
        "deleted": ("Equipment listing deleted.", "success"),
        "not_found": ("Nothing was deleted. That listing doesn't exist or isn't yours.", "danger"),
        "on_loan": ("Can't delete this item while it is on loan. Mark it returned first.", "danger"),
    }[result])

    return redirect(url_for("farmer_dashboard", _anchor="equipment"))

@app.post("/farmer/rate/<int:buyer_id>")
@login_required("FARMER")
def farmer_rate_buyer(buyer_id):

    rating = request.form.get("rating", type=int)

    if rating not in (1, 2, 3, 4, 5):
        abort(400)

    result = RatingQueries.rateBuyer(
        _my_farmer_id(), buyer_id, rating,
        request.form.get("review", "").strip()[:500]
    )

    flash(*RATING_MESSAGES[result])

    return redirect(url_for("farmer_dashboard", _anchor="buyers"))



# ======================================================================
# BUYER
# ======================================================================

@app.get("/buyer/dashboard")
@login_required("BUYER")
def buyer_dashboard():

    me = BuyerQueries.getProfile(session["id"])


    return render_template(
        "buyer/dashboard.html",
        me=me,
        weather=get_weather(me["address"]),
        unit=(
            "ton"
            if request.args.get("unit") == "ton"
            else "kg"
        ),
        prices=MarketQueries.latestPrices(),
        farmers=FarmerQueries.listAll(),
        contact_state=ContactQueries.stateWith(session["id"]),
        my_ratings=RatingQueries.givenByBuyer(me["buyer_id"]),
        inbox=ContactQueries.inbox(session["id"]),
        editing=request.args.get("edit") == "1",
        rate_farmer_id=request.args.get("rate", type=int)
    )


@app.post("/buyer/profile")
@login_required("BUYER")
def buyer_profile():

    name = request.form.get("full_name", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    exp = request.form.get("experience_years", "").strip()

    if (
        not name
        or len(name) > 100
        or not re.fullmatch(r"[0-9]{10}", phone)
        or not address
        or not exp.isdigit()
        or int(exp) > 80
    ):
        flash(
            "Please check your details "
            "(10-digit phone, experience in years).",
            "danger"
        )
        return redirect(url_for("buyer_dashboard", edit=1))

    if AuthQueries.phoneTaken(phone, session["id"]):
        flash(
            "That phone number belongs to another account.",
            "danger"
        )
        return redirect(url_for("buyer_dashboard", edit=1))

    BuyerQueries.updateProfile(
        session["id"],
        name,
        address,
        int(exp),
        phone
    )

    flash("Details updated.", "success")
    return redirect(url_for("buyer_dashboard"))


@app.post("/buyer/rate/<int:farmer_id>")
@login_required("BUYER")
def buyer_rate_farmer(farmer_id):

    rating = request.form.get("rating", type=int)

    if rating not in (1, 2, 3, 4, 5):
        abort(400)

    result = RatingQueries.rateFarmer(
        BuyerQueries.getBuyerId(session["id"]), farmer_id, rating,
        request.form.get("review", "").strip()[:500]
    )

    flash(*RATING_MESSAGES[result])

    return redirect(url_for("buyer_dashboard", _anchor="farmers"))
# ======================================================================
# ERROR HANDLERS
# ======================================================================

ERROR_PAGE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ title }} - AgriCashew</title>
  <style>
    body {
      margin: 0;
      font-family: Arial, sans-serif;
      background: #f4f7f1;
      color: #263326;
    }

    main {
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
      padding: 24px;
      box-sizing: border-box;
    }

    h1 {
      margin: 0 0 12px;
      font-size: 3rem;
      color: #477a3b;
    }

    p {
      max-width: 560px;
      line-height: 1.6;
    }

    a {
      display: inline-block;
      margin-top: 12px;
      padding: 10px 18px;
      border-radius: 8px;
      background: #477a3b;
      color: white;
      text-decoration: none;
    }
  </style>
</head>
<body>
  <main>
    <h1>{{ code }}</h1>
    <p><strong>{{ title }}</strong></p>
    <p>{{ message }}</p>
    <a href="{{ url_for('home') }}">Go to home page</a>
  </main>
</body>
</html>
"""


@app.errorhandler(Error)
def database_error(err):

    app.logger.exception(err)

    return render_template_string(
        ERROR_PAGE,
        code=503,
        title="Database problem",
        message=(
            "The database could not be reached. "
            "Check the terminal where app.py is running, "
            "and the values in .env."
        )
    ), 503


@app.errorhandler(404)
def not_found(err):

    return render_template_string(
        ERROR_PAGE,
        code=404,
        title="Page not found",
        message="That page doesn't exist."
    ), 404


@app.errorhandler(400)
def bad_request(err):

    return render_template_string(
        ERROR_PAGE,
        code=400,
        title="Request not accepted",
        message=(
            "The form expired or was invalid. "
            "Go back, refresh the page and try again."
        )
    ), 400


# ======================================================================
# RUN APPLICATION
# ======================================================================

if __name__ == "__main__":
    print(createTables())
    # Debug mode exposes an interactive console. Turn it on locally only, with FLASK_DEBUG=1 in .env.
    app.run(host="127.0.0.1", port=5000,
            debug=os.getenv("FLASK_DEBUG", "").strip().lower() in ("1", "true", "yes"))