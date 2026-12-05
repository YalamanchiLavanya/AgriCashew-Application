# Build AgriCashew from the basics - step by step

This guide uses your **Ecommerce_Application** as the model. You build AgriCashew **in the same way**,
one small piece at a time, and test after every piece.
The finished project in this folder is your answer key: when you get stuck, open the matching file and compare.

---

## Part A - How your Ecommerce project works

Every page in the Ecommerce project goes through the same four layers. AgriCashew uses exactly the same idea.

```
Browser  ->  app.py (route)  ->  database/ (query class)  ->  MySQL
   ^              |
   +-- templates/ (HTML page filled with the data)
```

1. The browser asks for a URL, for example `/products`.
2. A **route** in `app.py` runs (`@app.route("/products")`).
3. The route calls a function in `database/` (`get_active_products()`), which runs SQL.
4. The route sends the data to a **template** (`render_template("user/products.html", products=...)`).
5. For a form (register, login), the browser sends a **POST**; the route checks it, saves it, then **redirects** (`redirect(url_for(...))`) so a refresh doesn't submit twice.

### What each Ecommerce file becomes in AgriCashew

| Ecommerce file | What it does there | AgriCashew file |
|---|---|---|
| `project_structure.py` | builds the empty folders and files | `project_structure.py` (same idea) |
| `.env` | secrets: DB login, SECRET_KEY | `.env` |
| `database/connection.py` | `DatabaseConnection()` | `database/connection.py` (+ a small `query()` helper) |
| `database/tables.py` | `createTables()` | `database/tables.py` |
| `database/utilsDB.py` -> `AuthQueries` | register / login SQL | `database/AuthDB.py` -> `AuthQueries` |
| `get_active_products()` etc. | product SQL | `database/FarmerDB.py` (harvests, equipment...) |
| `utils.py` | OTP + email helpers | `utils.py` (login guard, CSRF, weather) |
| `app.py` | all routes | `app.py` |
| `templates/base.html` | page frame | `templates/base.html` |
| `templates/register.html`, `login.html` | forms | same names, now for farmer **and** buyer |
| `templates/user/products.html` | product list | `templates/farmer/dashboard.html`, `templates/buyer/dashboard.html` |

### Ecommerce idea -> AgriCashew idea

| Ecommerce | AgriCashew |
|---|---|
| USERS (ADMIN / USER) | `users` (FARMER / BUYER) |
| PRODUCTS | `harvests` (what a farmer has to sell) |
| CART / ORDERS | `contact_requests` (a buyer asks a farmer, the farmer accepts) |
| Product search page | Buyer dashboard: list of farmers and their harvest |
| (nothing) | prices, weather, ratings, nearby farmers, equipment sharing |

---

## Part B - The steps

Do them in order. After each step, run the **Test** list before moving on.
In every step the working order is: **query function -> route -> template -> test.**

### Step 0 - Install and prepare (once)
- Python 3.10+, MySQL Server, VS Code.
- Create the empty database (the app creates the *tables*, but not the database itself):
  ```bash
  mysql -u root -p -e "CREATE DATABASE agricashew"
  ```

### Step 1 - Create the skeleton
1. Make an empty folder, save `project_structure.py` in it, and run:
   ```bash
   python project_structure.py
   ```
   It builds `AgriCashew_Application/` with every folder and an empty file for each part.
2. Open that folder in VS Code, then:
   ```bash
   python -m venv venv
   venv\Scripts\activate          # Mac/Linux: source venv/bin/activate
   ```
3. Put these four lines in `requirements.txt`, then `pip install -r requirements.txt`:
   ```
   flask
   mysql-connector-python
   bcrypt
   python-dotenv
   ```
   (Your Ecommerce file says `dotenv` - the correct package name is `python-dotenv`.)

**Test:** `pip list` shows Flask, bcrypt, mysql-connector-python.

### Step 2 - `.env` and the database connection
1. Fill `.env`:
   ```
   DB_HOST=localhost
   DB_PORT=3306
   DB_USER=root
   DB_PASSWORD=your_mysql_password
   DB_NAME=agricashew
   SECRET_KEY=any_long_random_text
   ```
2. Write `database/connection.py` - copy your Ecommerce one, and add `load_dotenv()` at the top.
3. Add the `query(sql, params, one, commit)` helper (see the finished file). It opens a connection, runs one SQL statement and closes it, so you don't repeat that code in every function.

**Test** (run from the project folder):
```bash
python -c "from database.connection import DatabaseConnection; print(DatabaseConnection().is_connected())"
```
It must print `True`. If not: wrong password in `.env`, MySQL not running, or the database wasn't created in Step 0.

**Remember:** values go into SQL through `%s` placeholders, never f-strings. That is what blocks SQL injection.

### Step 3 - Design and create the tables
1. Write `database/tables.py` the way your Ecommerce `createTables()` is written: one `CREATE TABLE IF NOT EXISTS` string per table, run in a loop.
2. Start with just **`users`, `farmers`, `buyers`**. Add the other tables later, when a step needs them (or paste them all now - the finished file has all 13).
3. **Order matters:** a table must exist before another table points a FOREIGN KEY at it (`users` first, then `farmers`...).
4. **`database/__init__.py`** lists what the rest of the app can import. Start it with one line, `from database.tables import createTables`, and **add one line each time you finish a query class** (`from database.AuthDB import AuthQueries` in Step 5, and so on). If you paste all the lines in at once while the other files are still empty, Python will say `ImportError`.
5. Why two profile tables? `users` holds what every account needs (login ID, password hash, phone, role). `farmers` / `buyers` hold the extra details. `user_id` links them.

**Test:**
```bash
python -c "from database.tables import createTables; print(createTables())"
```
Then in MySQL: `USE agricashew; SHOW TABLES; DESCRIBE users;`

### Step 4 - First page: Flask app, base template, landing page
1. `app.py` - start tiny:
   ```python
   import os
   from pathlib import Path
   from dotenv import load_dotenv
   from flask import Flask, render_template
   from database import createTables

   load_dotenv(Path(__file__).with_name(".env"))
   app = Flask(__name__)
   app.secret_key = os.getenv("SECRET_KEY")

   @app.route("/")
   def home():
       return render_template("home.html")

   if __name__ == "__main__":
       print(createTables())
       app.run(host="127.0.0.1", port=5000, debug=True)
   ```
2. `templates/base.html` - the frame every page extends (`{% block content %}`), like your Ecommerce `base.html`.
3. `templates/home.html` - the "Welcome to AgriCashew" page with the cashew-tree background and the two cards, **Farmer** and **Buyer**. The finished project puts the background in `scene.html`, so register/login can reuse it.
4. Copy `static/css/style.css`.

**Test:** `python app.py`, open `http://127.0.0.1:5000`. You should see the welcome page. Flask's `debug=True` reloads when you save.

### Step 5 - Register, login, logout
This is your Ecommerce `register()` / `login()` again, with three changes: **role** (farmer or buyer), **user ID** instead of email, and **no OTP email** (the requirement is user ID + password).

1. **Routes:** `/farmer`, `/buyer` (Create account / Log in), `/<role>/register`, `/<role>/login`, `/logout`.
2. **`AuthQueries`** (`database/AuthDB.py`): `userExists`, `createAccount`, `getLoginUser`.
   - `createAccount` inserts into `users` **and** `farmers`/`buyers` in one go; if the second insert fails, `rollback()` undoes the first.
3. **Register route:** read the form -> check each value -> `bcrypt.hashpw(...)` -> `createAccount` -> `flash("Account created")` -> redirect to login.
4. **Login route:** find the user -> `bcrypt.checkpw(...)` -> `session.clear()` -> `session["id"] = ...` -> redirect to the dashboard.
5. **Login guard** (`utils.py`): a decorator, `@login_required("FARMER")`, put above every private route, so a buyer can't open a farmer page and nobody can open one while logged out.
6. **CSRF** (`utils.py` + `before_request` in `app.py`): every form has a hidden `csrf_token`; a POST without it is rejected with 400. Your Ecommerce cart does the same thing with `cart_token`; here it is applied to all forms.
7. Templates: `role.html`, `register.html`, `login.html`.

**Test (write each as a checklist and tick it):**
- [ ] Register with a 5-digit phone -> error message, form keeps what you typed.
- [ ] Register properly -> lands on the login page with your user ID filled in.
- [ ] In MySQL: `SELECT user_id, username, hash_password FROM users;` - the password is a long `$2b$...` hash, **not** your password.
- [ ] Register the same user ID again -> "already taken".
- [ ] Log in with a wrong password -> error. Log in correctly -> dashboard (it will 404 until Step 6; that's fine).
- [ ] A farmer account can't log in on the buyer form.

### Step 6 - Farmer dashboard, part 1: weather, price, details, harvest
(This replaces your products list.)

1. **Prices.** Add the day's prices by hand in MySQL (the dashboard shows the latest date):
   ```sql
   INSERT INTO cashew_prices (price_date, quality_grade, price_per_kg, price_per_ton)
   VALUES (CURDATE(),'A',875,875000),(CURDATE(),'B',720,720000),(CURDATE(),'C',570,570000);
   ```
2. **Queries** (`FarmerDB.py`, `utilsDB.py`): `getProfile`, `updateProfile`, `getHarvests`, `addHarvest`, `todayPrices`.
3. **Weather** (`utils.py`): `get_weather(address)` asks the free Open-Meteo service for live weather; if it can't be reached it falls back to the `weather` table. The page has a small form (`?place=Srikakulam`) so the farmer can check another town.
4. **Routes:** `GET /farmer/dashboard`, `POST /farmer/profile`, `POST /farmer/harvest`.
5. **Template:** `farmer/dashboard.html` - cards for weather, price (kg / ton toggle with `?unit=ton`), my details (Edit toggles with `?edit=1`), harvest form + table.
6. **Always validate on the server** (quantity > 0, grade A/B/C, date not in the future). Browser checks can be bypassed.

**Test:** [ ] weather shows (or "from saved data") [ ] kg/ton toggle changes the numbers [ ] add a harvest -> it appears in the table [ ] a future date is rejected [ ] Edit -> change experience -> Save.

### Step 7 - Buyers list, contact, inbox
(This replaces cart and orders.)

1. Tables: `contact_requests` (sender, receiver, message, status PENDING / ACCEPTED / REJECTED).
2. **Queries:** `BuyerQueries.listAll`, `ContactQueries.send / sent / inbox / respond`.
3. **Routes:** `POST /contact/<user_id>` (send), `POST /contact/<contact_id>/respond` (accept / decline).
4. **Rule that matters:** `respond` runs `UPDATE ... WHERE contact_id=%s AND receiver_user_id=%s`. Only the person who *received* the message can answer it. Never trust an ID that came from the browser.
5. **Phone numbers** are shown only after a message is ACCEPTED.

**Test with two browsers** (one normal, one private window): farmer sends to a buyer -> buyer logs in, sees it in "Messages", accepts -> farmer's page now shows the buyer's phone.

### Step 8 - Nearby farmers and equipment sharing
1. Tables: `farmer_connections`, `equipment`, `equipment_requests`, and `farms` (latitude / longitude, used to sort by distance).
2. **Nearby farmers:** list other farmers -> **Connect** -> the other farmer **Accepts** -> phones appear. This is how farmers contact each other for farming advice.
3. **Equipment:** farmers list equipment; others **Request**; the owner **Approves / Declines / Marks returned**.
4. **Same ownership rule:** every UPDATE checks that the person acting is the receiver / owner (see `respondEquipmentRequest`).

**Test:** [ ] connect, accept from the other account [ ] request equipment you don't own [ ] you can't request your own equipment [ ] you can't approve a request for someone else's equipment.

### Step 9 - Buyer dashboard and ratings
1. `BuyerQueries.getProfile`, `FarmerQueries.listAll` (address, latest harvest in kg, quality, rating).
2. **Routes:** `GET /buyer/dashboard`, `POST /buyer/profile`, `POST /buyer/rate/<farmer_id>`; the farmer side has `POST /farmer/rate/<buyer_id>`.
3. **Template:** `buyer/dashboard.html` - weather, price, details, farmers list with **Contact farmer** and **Rate this farmer**.
4. Ratings: 1-5 stars + a short review. Averages are calculated in SQL (`ROUND(AVG(rating),1)`).

**Test:** [ ] buyer sees every farmer's address and kg [ ] contact + rate work [ ] the farmer's page shows the new rating and review.

### Step 10 - Demo data, final checks, going live
1. **Demo data:** `python -m database.seed` (run after the tables exist). Logins: `ravi123 / farmer123`, `abcfoods / buyer123`.
2. **Security checklist:**
   - [ ] `.env` is in `.gitignore`; never upload it, never share the zip with it inside.
   - [ ] Passwords only ever stored as bcrypt hashes.
   - [ ] Every SQL uses `%s` placeholders.
   - [ ] Every private route has `@login_required(...)`.
   - [ ] Every UPDATE checks who is acting.
   - [ ] Jinja escapes text by default - never use `|safe` on anything a user typed.
3. **Going live:** turn off `debug=True`, set a strong `SECRET_KEY`, run with `gunicorn app:app`, and put it behind HTTPS.

---

## Part C - Things to fix in the Ecommerce zip (so you don't copy them)

1. **`tables.py` and `utilsDB.py` disagree.** `AuthQueries` uses `IS_VERIFIED`, `OTP_HASH`, `OTP_EXPIRES_AT`, `OTP_ATTEMPTS`, but the `USERS` table has none of these columns, so registering will fail with *Unknown column*. Add the four columns to the `CREATE TABLE`, or drop the OTP code.
2. **`requirements.txt`** lists `dotenv`; it should be `python-dotenv`.
3. **`app.secret_key`** is read from `OTP_SECRET`, but the error message says `SECRET_KEY`. Pick one.
4. **`update_cart`** is declared as `/cart/update/<int:produt_id>` (typo) with a function argument `product_id`, has no `methods=["POST"]`, and never finishes its work. In `add_to_cart`, one `redirect(url_for("product_details"),product_id=...)` has its bracket in the wrong place.
5. **`database/AuthDB.py`** is not used anywhere (the app imports `AuthQueries` from `utilsDB.py`).
6. **`app.run(host="0.0.0.0", debug=True)`** lets anyone on your network reach the debugger. Use `127.0.0.1` while developing.
7. **The `.env` inside the zip** has keys for your database password and SMTP password. If those are real values, change them, and don't send the zip to anyone.

## Part D - Common errors

| Message | Cause and fix |
|---|---|
| `KeyError: 'DB_HOST'` | `.env` not found or not loaded. Run from the project folder; check the file is named exactly `.env`. |
| `Access denied for user 'root'` | Wrong `DB_PASSWORD`. |
| `Unknown database 'agricashew'` | Step 0 (create the database) was skipped. |
| `Table ... doesn't exist` | `createTables()` hasn't run: start with `python app.py`. |
| `TemplateNotFound` | Template name/folder doesn't match `render_template("farmer/dashboard.html")`. |
| `400 Bad Request` after submitting a form | The form is missing `{{ csrf() }}`, or the session cookie expired - reload the page. |
| `werkzeug.routing ... BuildError` | `url_for("name")` uses the **function** name, and every `<int:...>` argument must be passed. |
| Changes don't show | Browser cache: Ctrl+F5. |
