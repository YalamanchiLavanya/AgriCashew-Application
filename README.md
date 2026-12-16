# AgriCashew

A web platform that connects cashew farmers and buyers in Andhra Pradesh.

## Features

**Farmers**
- Register, log in and manage a profile
- Save a farm location and find nearby farmers
- Add and delete harvest records
- Send and respond to farmer connection requests
- List, request, approve and delete shared equipment
- Rate buyers

**Buyers**
- Register, log in and manage a profile
- View farmers and rate them

**Both**
- Send and respond to contact requests
- View cashew prices and weather

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python, Flask |
| Database | MySQL (`mysql-connector-python`) |
| Frontend | Jinja templates, HTML, CSS, JavaScript |
| Security | bcrypt password hashing, sessions, form protection |
| Weather | [Open-Meteo](https://open-meteo.com/) (no API key needed) |

## Prerequisites

- Python 3
- MySQL Server 8, running
- Git

## Setup

1. Clone the repository:
```bash
git clone https://github.com/YalamanchiLavanya/AgriCashew-Application.git
cd AgriCashew-Application
```

2. Create the database:
```bash
mysql -u root -p -e "CREATE DATABASE agricashew"
```

3. Create a `.env` file in the project root:
```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=agricashew
SECRET_KEY=a_long_random_string
FLASK_DEBUG=0
SESSION_COOKIE_SECURE=0
```

4. Create a virtual environment and install the dependencies:
```bash
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
```

5. Start the app:
```bash
python app.py
```
The tables are created on startup. Open http://127.0.0.1:5000.

## Demo data (optional)

With the app's tables created, run this in a second terminal with the virtual environment active:
```bash
python -m database.seed
```

| Role | Username | Password |
|---|---|---|
| Farmer | `ravi123` | `farmer123` |
| Buyer | `abcfoods` | `buyer123` |

Demo prices and weather records are sample data, not real market figures. Use these accounts for local testing only.

## Project structure

```
├── app.py              Routes and app entry point
├── utils.py            Login guard, CSRF, weather, formatters
├── database/
│   ├── connection.py   MySQL connection and query helpers
│   ├── tables.py       Schema and upgrades
│   ├── AuthDB.py       Sign up and log in
│   ├── FarmerDB.py     Farmer queries
│   ├── BuyerDB.py      Buyer queries
│   ├── utilsDB.py      Market, contact and rating queries
│   └── seed.py         Demo data
├── templates/          Jinja pages
├── static/
│   ├── css/            Stylesheets
│   ├── js/             Client scripts
│   └── images/         Background images
├── requirements.txt
└── GUIDE.md            Step-by-step build guide
```

## Database tables

`users`, `farmers`, `buyers`, `farms`, `harvests`, `cashew_prices`, `weather`, `buyer_ratings`, `farmer_ratings`, `farmer_connections`, `equipment`, `equipment_requests`, `contact_requests`

## Troubleshooting

| Problem | Fix |
|---|---|
| `Access denied for user` | Check `DB_USER` and `DB_PASSWORD` in `.env` |
| `Unknown database` | Run step 2 |
| Cannot connect to MySQL | Start the MySQL service |
| `ModuleNotFoundError` | Activate the virtual environment and reinstall |
| Cannot log in locally | Set `SESSION_COOKIE_SECURE=0` |
| Old styles showing | Press Ctrl+F5 |

## Security notes

- Never commit `.env`.
- Keep `FLASK_DEBUG=0` outside local development.
- Set `SESSION_COOKIE_SECURE=1` when hosting over HTTPS.

## Author

Yalamanchi Lavanya