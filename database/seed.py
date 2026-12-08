"""Demo data.  Run ONCE after the app has created the tables:   python -m database.seed
Creates demo farmers/buyers (bcrypt-hashed passwords), prices, weather, harvests, ratings, equipment."""
from datetime import date, timedelta

import bcrypt

from database.connection import query

day = lambda n: (date.today() - timedelta(days=n)).isoformat()
hashed = lambda pw: bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode("ascii")

if query("SELECT 1 AS found FROM users WHERE username='ravi123'", one=True):
    print("Demo data already exists - nothing to do.")
    raise SystemExit

uid, fid, bid = {}, {}, {}
people = [  # username, password, role, phone, name, address, experience, farm lat, farm lon
    ("ravi123", "farmer123", "FARMER", "9876543210", "Ravi Kumar", "Srikakulam, Andhra Pradesh", 8, 18.2949, 83.8938),
    ("suresh123", "farmer123", "FARMER", "9876543211", "Suresh Rao", "Vizianagaram, Andhra Pradesh", 12, 18.1067, 83.3956),
    ("anitha123", "farmer123", "FARMER", "9876543212", "Anitha Devi", "Tekkali, Andhra Pradesh", 5, 18.6050, 84.2350),
    ("abcfoods", "buyer123", "BUYER", "9876543220", "ABC Foods Pvt Ltd", "Visakhapatnam, Andhra Pradesh", 10, None, None),
    ("greenmart", "buyer123", "BUYER", "9876543221", "Green Mart Traders", "Vijayawada, Andhra Pradesh", 7, None, None),
]
for username, pw, role, phone, name, address, exp, lat, lon in people:
    uid[username] = query("INSERT INTO users(username, hash_password, role, phone) VALUES(%s,%s,%s,%s)",
                          (username, hashed(pw), role, phone), commit=True)
    if role == "FARMER":
        fid[username] = query(
            "INSERT INTO farmers(user_id, farmer_code, full_name, address, experience_years) VALUES(%s,%s,%s,%s,%s)",
            (uid[username], f"F{uid[username]:03d}", name, address, exp), commit=True)
        query("INSERT INTO farms(farmer_id, farm_name, address, latitude, longitude) VALUES(%s,%s,%s,%s,%s)",
              (fid[username], name + "'s farm", address.split(",")[0], lat, lon), commit=True)
    else:
        bid[username] = query(
            "INSERT INTO buyers(user_id, buyer_code, full_name, address, experience_years) VALUES(%s,%s,%s,%s,%s)",
            (uid[username], f"B{uid[username]:03d}", name, address, exp), commit=True)

for who, ago, qty, grade, note in [("ravi123", 1, 250.5, "A", "Good quality"), ("ravi123", 0, 180, "B", "Medium quality"),
                                   ("suresh123", 1, 320, "A", "Premium nuts"), ("suresh123", 0, 275.5, "A", "Good quality"),
                                   ("anitha123", 1, 150, "B", "Normal harvest")]:
    query("INSERT INTO harvests(farmer_id, harvest_date, quantity_kg, quality_grade, notes) VALUES(%s,%s,%s,%s,%s)",
          (fid[who], day(ago), qty, grade, note), commit=True)

for ago, rates in [(1, (850, 700, 550)), (0, (875, 720, 570))]:
    for grade, per_kg in zip("ABC", rates):
        query("INSERT INTO cashew_prices(price_date, quality_grade, price_per_kg, price_per_ton, source) "
              "VALUES(%s,%s,%s,%s,%s)", (day(ago), grade, per_kg, per_kg * 1000, "Demo data"), commit=True)

for place, temp, hum, rain, text in [("Srikakulam", 29.5, 75, 2.5, "Partly Cloudy"), ("Vizianagaram", 30.2, 70, 0, "Sunny"),
                                     ("Tekkali", 28.8, 80, 5.2, "Rainy"), ("Visakhapatnam", 30.0, 72, 0.5, "Sunny"),
                                     ("Vijayawada", 33.1, 60, 0, "Sunny")]:
        query("INSERT INTO weather(location, weather_date, temperature_c, humidity_percent, rainfall_mm, "
          "condition_text, source) VALUES(%s,%s,%s,%s,%s,%s,%s)",
          (place, day(0), temp, hum, rain, text, "Demo data"), commit=True)
        
for buyer, farmer, stars, text in [("abcfoods", "ravi123", 5, "Excellent quality cashews"),
                                   ("abcfoods", "suresh123", 4, "Good quality and timely supply"),
                                   ("greenmart", "anitha123", 4, "Good farmer and quality products")]:
    query("INSERT INTO buyer_ratings(buyer_id, farmer_id, rating, review, rating_date) VALUES(%s,%s,%s,%s,%s)",
          (bid[buyer], fid[farmer], stars, text, day(1)), commit=True)
for farmer, buyer, stars, text in [("ravi123", "abcfoods", 5, "Reliable buyer with good payment"),
                                   ("suresh123", "abcfoods", 4, "Good communication"),
                                   ("anitha123", "greenmart", 5, "Very trustworthy buyer")]:
    query("INSERT INTO farmer_ratings(farmer_id, buyer_id, rating, review, rating_date) VALUES(%s,%s,%s,%s,%s)",
          (fid[farmer], bid[buyer], stars, text, day(1)), commit=True)

for a, b, status in [("ravi123", "suresh123", "ACCEPTED"), ("anitha123", "ravi123", "PENDING")]:
    query("INSERT INTO farmer_connections(farmer_id, connected_farmer_id, status) VALUES(%s,%s,%s)",
          (fid[a], fid[b], status), commit=True)

equip = {}
for who, name, desc, place, status in [("ravi123", "Cashew Harvester", "Mechanical harvesting machine", "Srikakulam", "AVAILABLE"),
                                       ("suresh123", "Sprayer Machine", "Agricultural pesticide sprayer", "Vizianagaram", "AVAILABLE"),
                                       ("anitha123", "Tractor", "Small farming tractor", "Tekkali", "UNAVAILABLE")]:
    equip[name] = query("INSERT INTO equipment(farmer_id, equipment_name, description, location, availability_status) "
                        "VALUES(%s,%s,%s,%s,%s)", (fid[who], name, desc, place, status), commit=True)
query("INSERT INTO equipment_requests(equipment_id, requester_farmer_id, request_date, status) VALUES(%s,%s,%s,%s)",
      (equip["Cashew Harvester"], fid["suresh123"], day(2), "APPROVED"), commit=True)
query("INSERT INTO equipment_requests(equipment_id, requester_farmer_id, request_date, status) VALUES(%s,%s,%s,%s)",
      (equip["Sprayer Machine"], fid["ravi123"], day(1), "PENDING"), commit=True)

for sender, receiver, text, status in [("abcfoods", "ravi123", "I am interested in your Grade A cashews.", "ACCEPTED"),
                                       ("greenmart", "suresh123", "Please share your available harvest quantity.", "PENDING"),
                                       ("ravi123", "abcfoods", "I have 250 kg of Grade A cashews available.", "ACCEPTED")]:
    query("INSERT INTO contact_requests(sender_user_id, receiver_user_id, message, status) VALUES(%s,%s,%s,%s)",
          (uid[sender], uid[receiver], text, status), commit=True)

print("Demo data loaded.\n  Farmer login: ravi123 / farmer123\n  Buyer login:  abcfoods / buyer123")
