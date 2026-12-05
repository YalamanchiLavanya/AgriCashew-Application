import os
import re
from datetime import date, timedelta
from pathlib import Path

import bcrypt
from dotenv import load_dotenv
from flask import (Flask, abort, flash, redirect, render_template, request, session, url_for)
from mysql.connector import Error

from database import (AuthQueries, BuyerQueries, ContactQueries, FarmerQueries, MarketQueries,
                      RatingQueries, createTables)
from utils import csrf_ok, csrf_token, fmt_date, get_weather, inr, login_required, number

load_dotenv(Path(__file__).with_name(".env"))

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")
if not app.secret_key:
    raise RuntimeError("Set SECRET_KEY in .env before starting the app.")
# "Lax" -> the browser won't send your login cookie on cross-site POSTs
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=12)

ROLES = ("farmer", "buyer")

# make csrf_token() and the formatters available inside every template
app.jinja_env.globals["csrf_token"] = csrf_token
app.jinja_env.filters.update(fmt_date=fmt_date, number=number, inr=inr)


@app.before_request
def protect_forms():
    """Every POST must carry the hidden csrf_token field."""
    if request.method == "POST" and not csrf_ok(request.form.get("csrf_token")):
        abort(400)


# ======================================================================
#  PUBLIC PAGES
# ======================================================================
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/<role>")
def role_page(role):
    """/farmer or /buyer -> 'Create account' or 'Log in'"""
    if role not in ROLES:
        abort(404)
    return render_template("role.html", role=role)


# ======================================================================
#  REGISTER / LOGIN / LOGOUT
# ======================================================================
@app.route("/<role>/register", methods=["GET", "POST"])
def register(role):
    if role not in ROLES:
        abort(404)
    if request.method == "GET":
        return render_template("register.html", role=role, form={})

    form = {k: request.form.get(k, "").strip() for k in
            ("name", "phone", "address", "experience", "username")}
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")

    def fail(message):
        flash(message, "danger")
        return render_template("register.html", role=role, form=form), 400

    if not form["name"] or len(form["name"]) > 100:
        return fail("Enter a name up to 100 characters.")
    if not re.fullmatch(r"[0-9]{10}", form["phone"]):
        return fail("Enter a valid 10-digit mobile number.")
    if not form["address"] or len(form["address"]) > 255:
        return fail("Enter your address (up to 255 characters).")
    if not form["experience"].isdigit() or int(form["experience"]) > 80:
        return fail("Experience must be a number of years (0-80).")
    if not re.fullmatch(r"[A-Za-z0-9_.@-]{4,50}", form["username"]):
        return fail("User ID: 4-50 letters, numbers or _ . @ - (a phone number works too).")
    if len(password) < 6 or len(password.encode()) > 72:
        return fail("Password must be 6 to 72 characters.")
    if password != confirm:
        return fail("Passwords don't match.")

    taken = AuthQueries.userExists(form["username"], form["phone"])
    if taken == "username":
        return fail("That user ID is already taken. Choose another.")
    if taken == "phone":
        return fail("That phone number is already registered. Please log in.")

    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")
    AuthQueries.createAccount(role.upper(), form["name"], form["phone"], form["address"],
                              int(form["experience"]), form["username"], password_hash)
    flash("Account created. Please log in.", "success")
    return redirect(url_for("login", role=role, user=form["username"]))


@app.route("/<role>/login", methods=["GET", "POST"])
def login(role):
    if role not in ROLES:
        abort(404)
    if request.method == "GET":
        return render_template("login.html", role=role, username=request.args.get("user", ""))

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").encode("utf-8")
    user = AuthQueries.getLoginUser(username, role.upper())
    if (not user or not password or len(password) > 72
            or not bcrypt.checkpw(password, user["hash_password"].encode("ascii"))):
        flash("User ID or password is incorrect.", "danger")
        return render_template("login.html", role=role, username=username), 401
    if not user["is_active"]:
        flash("This account is inactive.", "danger")
        return render_template("login.html", role=role, username=username), 403

    session.clear()                     # drop any old session data, then start a fresh one
    session.permanent = True
    session["id"] = user["user_id"]
    session["role"] = user["role"]
    session["username"] = user["username"]
    return redirect(url_for(f"{role}_dashboard"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# ======================================================================
#  SHARED: contact messages (farmer <-> buyer)
# ======================================================================
@app.post("/contact/<int:receiver_user_id>")
def send_contact(receiver_user_id):
    if not session.get("id"):
        return redirect(url_for("home"))
    my_role = session["role"]
    other_role = "BUYER" if my_role == "FARMER" else "FARMER"
    back = "farmer_dashboard" if my_role == "FARMER" else "buyer_dashboard"
    if not ContactQueries.userExists(receiver_user_id, other_role):
        abort(404)
    message = request.form.get("message", "").strip()[:500] or "Hello, I would like to connect with you."
    if ContactQueries.send(session["id"], receiver_user_id, message):
        flash("Message sent.", "success")
    else:
        flash("You already have a request with this person.", "info")
    return redirect(url_for(back))


@app.post("/contact/<int:contact_id>/respond")
def respond_contact(contact_id):
    if not session.get("id"):
        return redirect(url_for("home"))
    status = request.form.get("status")
    if status not in ("ACCEPTED", "REJECTED"):
        abort(400)
    ContactQueries.respond(contact_id, session["id"], status)
    flash("Accepted. Their phone number is now visible." if status == "ACCEPTED" else "Declined.", "success")
    return redirect(url_for("farmer_dashboard" if session["role"] == "FARMER" else "buyer_dashboard"))


# ======================================================================
#  FARMER
# ======================================================================
@app.get("/farmer/dashboard")
@login_required("FARMER")
def farmer_dashboard():
    me = FarmerQueries.getProfile(session["id"])
    fid = me["farmer_id"]
    place = request.args.get("place", "").strip() or (me["address"] or "")

    # connections: other farmer's id -> what's going on between you two
    connections = {}
    for c in FarmerQueries.getConnections(fid):
        other = c["connected_farmer_id"] if c["farmer_id"] == fid else c["farmer_id"]
        connections[other] = {"id": c["connection_id"], "status": c["status"],
                              "incoming": c["connected_farmer_id"] == fid}
    sent_to = {}
    for c in reversed(ContactQueries.sent(session["id"])):      # newest wins
        sent_to[c["receiver_user_id"]] = c
    equipment = FarmerQueries.getEquipment()

    return render_template(
        "farmer/dashboard.html", me=me, place=place, weather=get_weather(place),
        unit="ton" if request.args.get("unit") == "ton" else "kg",
        prices=MarketQueries.todayPrices(), ratings=RatingQueries.ofFarmer(fid),
        harvests=FarmerQueries.getHarvests(fid), today=date.today().isoformat(),
        editing=request.args.get("edit") == "1",
        buyers=BuyerQueries.listAll(), sent_to=sent_to, inbox=ContactQueries.inbox(session["id"]),
        nearby=FarmerQueries.getNearby(fid), connections=connections,
        others_equipment=[e for e in equipment if e["farmer_id"] != fid],
        my_equipment=[e for e in equipment if e["farmer_id"] == fid],
        my_requests={r["equipment_id"]: r for r in FarmerQueries.getMyEquipmentRequests(fid)},
        incoming_requests=FarmerQueries.getIncomingEquipmentRequests(fid),
        rate_buyer_id=request.args.get("rate", type=int),
    )


def _my_farmer_id():
    return FarmerQueries.getProfile(session["id"])["farmer_id"]


@app.post("/farmer/profile")
@login_required("FARMER")
def farmer_profile():
    name = request.form.get("full_name", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    exp = request.form.get("experience_years", "").strip()
    if (not name or len(name) > 100 or not re.fullmatch(r"[0-9]{10}", phone)
            or not address or not exp.isdigit() or int(exp) > 80):
        flash("Please check your details (10-digit phone, experience in years).", "danger")
        return redirect(url_for("farmer_dashboard", edit=1))
    if AuthQueries.phoneTaken(phone, session["id"]):
        flash("That phone number belongs to another account.", "danger")
        return redirect(url_for("farmer_dashboard", edit=1))
    FarmerQueries.updateProfile(session["id"], name, address, int(exp), phone)
    flash("Details updated.", "success")
    return redirect(url_for("farmer_dashboard"))


@app.post("/farmer/harvest")
@login_required("FARMER")
def farmer_add_harvest():
    try:
        qty = float(request.form.get("quantity_kg", ""))
        day = date.fromisoformat(request.form.get("harvest_date", ""))
    except ValueError:
        flash("Enter a valid date and quantity.", "danger")
        return redirect(url_for("farmer_dashboard", _anchor="harvest"))
    grade = request.form.get("quality_grade")
    if qty <= 0 or qty > 1_000_000 or grade not in ("A", "B", "C") or day > date.today():
        flash("Quantity must be above 0, grade A/B/C, and the date can't be in the future.", "danger")
        return redirect(url_for("farmer_dashboard", _anchor="harvest"))
    FarmerQueries.addHarvest(_my_farmer_id(), day.isoformat(), qty, grade, request.form.get("notes", "").strip()[:255])
    flash("Harvest saved.", "success")
    return redirect(url_for("farmer_dashboard", _anchor="harvest"))


@app.post("/farmer/connect/<int:other_id>")
@login_required("FARMER")
def farmer_connect(other_id):
    fid = _my_farmer_id()
    if other_id == fid:
        abort(400)
    if FarmerQueries.requestConnection(fid, other_id):
        flash("Connection request sent.", "success")
    else:
        flash("You are already connected, or a request is pending.", "info")
    return redirect(url_for("farmer_dashboard", _anchor="nearby"))


@app.post("/farmer/connection/<int:connection_id>/respond")
@login_required("FARMER")
def farmer_respond_connection(connection_id):
    status = request.form.get("status")
    if status not in ("ACCEPTED", "REJECTED"):
        abort(400)
    FarmerQueries.respondConnection(connection_id, _my_farmer_id(), status)
    flash("Connected." if status == "ACCEPTED" else "Declined.", "success")
    return redirect(url_for("farmer_dashboard", _anchor="nearby"))


@app.post("/farmer/equipment")
@login_required("FARMER")
def farmer_add_equipment():
    name = request.form.get("equipment_name", "").strip()
    if not name or len(name) > 100:
        flash("Enter the equipment name.", "danger")
        return redirect(url_for("farmer_dashboard", _anchor="equipment"))
    me = FarmerQueries.getProfile(session["id"])
    FarmerQueries.addEquipment(me["farmer_id"], name, request.form.get("description", "").strip()[:255],
                               (me["address"] or "").split(",")[0].strip())
    flash("Equipment listed.", "success")
    return redirect(url_for("farmer_dashboard", _anchor="equipment"))


@app.post("/farmer/equipment/<int:equipment_id>/request")
@login_required("FARMER")
def farmer_request_equipment(equipment_id):
    if FarmerQueries.requestEquipment(equipment_id, _my_farmer_id()):
        flash("Borrow request sent to the owner.", "success")
    else:
        flash("Can't request this item (it's yours, or you already asked).", "info")
    return redirect(url_for("farmer_dashboard", _anchor="equipment"))


@app.post("/farmer/equipment-request/<int:request_id>/respond")
@login_required("FARMER")
def farmer_respond_equipment(request_id):
    status = request.form.get("status")
    if status not in ("APPROVED", "REJECTED", "RETURNED"):
        abort(400)
    FarmerQueries.respondEquipmentRequest(request_id, _my_farmer_id(), status)
    flash("Updated.", "success")
    return redirect(url_for("farmer_dashboard", _anchor="equipment"))


@app.post("/farmer/rate/<int:buyer_id>")
@login_required("FARMER")
def farmer_rate_buyer(buyer_id):
    rating = request.form.get("rating", type=int)
    if rating not in (1, 2, 3, 4, 5):
        abort(400)
    RatingQueries.rateBuyer(_my_farmer_id(), buyer_id, rating, request.form.get("review", "").strip()[:500])
    flash("Thanks for your rating.", "success")
    return redirect(url_for("farmer_dashboard", _anchor="buyers"))


# ======================================================================
#  BUYER
# ======================================================================
@app.get("/buyer/dashboard")
@login_required("BUYER")
def buyer_dashboard():
    me = BuyerQueries.getProfile(session["id"])
    sent_to = {}
    for c in reversed(ContactQueries.sent(session["id"])):
        sent_to[c["receiver_user_id"]] = c
    return render_template(
        "buyer/dashboard.html", me=me, weather=get_weather(me["address"]),
        unit="ton" if request.args.get("unit") == "ton" else "kg",
        prices=MarketQueries.todayPrices(), farmers=FarmerQueries.listAll(), sent_to=sent_to,
        inbox=ContactQueries.inbox(session["id"]), editing=request.args.get("edit") == "1",
        rate_farmer_id=request.args.get("rate", type=int))


@app.post("/buyer/profile")
@login_required("BUYER")
def buyer_profile():
    name = request.form.get("full_name", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    exp = request.form.get("experience_years", "").strip()
    if (not name or len(name) > 100 or not re.fullmatch(r"[0-9]{10}", phone)
            or not address or not exp.isdigit() or int(exp) > 80):
        flash("Please check your details (10-digit phone, experience in years).", "danger")
        return redirect(url_for("buyer_dashboard", edit=1))
    if AuthQueries.phoneTaken(phone, session["id"]):
        flash("That phone number belongs to another account.", "danger")
        return redirect(url_for("buyer_dashboard", edit=1))
    BuyerQueries.updateProfile(session["id"], name, address, int(exp), phone)
    flash("Details updated.", "success")
    return redirect(url_for("buyer_dashboard"))


@app.post("/buyer/rate/<int:farmer_id>")
@login_required("BUYER")
def buyer_rate_farmer(farmer_id):
    rating = request.form.get("rating", type=int)
    if rating not in (1, 2, 3, 4, 5):
        abort(400)
    RatingQueries.rateFarmer(BuyerQueries.getBuyerId(session["id"]), farmer_id, rating,
                             request.form.get("review", "").strip()[:500])
    flash("Thanks for your rating.", "success")
    return redirect(url_for("buyer_dashboard", _anchor="farmers"))


# ======================================================================
#  ERRORS
# ======================================================================
@app.errorhandler(Error)
def database_error(err):
    app.logger.exception(err)
    return render_template("error.html", code=503, title="Database problem",
                           message="The database could not be reached. Check the terminal where app.py is "
                                   "running, and the values in .env."), 503


@app.errorhandler(404)
def not_found(err):
    return render_template("error.html", code=404, title="Page not found",
                           message="That page doesn't exist."), 404


@app.errorhandler(400)
def bad_request(err):
    return render_template("error.html", code=400, title="Request not accepted",
                           message="The form expired or was invalid. Go back, refresh the page and try again."), 400


if __name__ == "__main__":
    print(createTables())
    app.run(host="127.0.0.1", port=5000, debug=True)
