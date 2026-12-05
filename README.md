# AgriCashew

A platform connecting cashew farmers and buyers in Andhra Pradesh.
Built the same way as the Ecommerce_Application: Flask + MySQL, forms, sessions, a `database/` package, Jinja templates.

**Start with `GUIDE.md`** - it walks you from an empty folder to this finished project, one step at a time.

## Quick run (finished project)
```bash
# 1. create the empty database (once)
mysql -u root -p -e "CREATE DATABASE agricashew"

# 2. edit .env  ->  put your MySQL password in DB_PASSWORD and any long random text in SECRET_KEY

# 3. install + start
python -m venv venv
venv\Scripts\activate            # Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
python app.py                    # creates the tables, then serves http://127.0.0.1:5000

# 4. (optional) demo data - in a second terminal, same folder, venv active
python -m database.seed
```
Demo logins: farmer `ravi123` / `farmer123`, buyer `abcfoods` / `buyer123`.

## Structure
```
AgriCashew_Application/
├── database/
│   ├── __init__.py       exports the query classes
│   ├── connection.py     DatabaseConnection() + query() helper
│   ├── tables.py         createTables()
│   ├── AuthDB.py         AuthQueries     (sign up / log in)
│   ├── FarmerDB.py       FarmerQueries   (profile, harvest, nearby, equipment)
│   ├── BuyerDB.py        BuyerQueries
│   ├── utilsDB.py        MarketQueries, ContactQueries, RatingQueries
│   └── seed.py           demo data
├── static/css/style.css
├── templates/            base, scene, home, role, register, login, error, farmer/, buyer/
├── .env   .gitignore   requirements.txt
├── app.py                routes
├── utils.py              login guard, CSRF, weather, formatters
├── project_structure.py  builds the empty skeleton (Step 1 of the guide)
├── GUIDE.md
└── README.md
```
