from datetime import date

from mysql.connector import IntegrityError

from database.connection import execute, query

_RANK = {"REJECTED": 0, "PENDING": 1, "ACCEPTED": 2}
DEMO = "Demo data"
class MarketQueries:
    @staticmethod
    def latestPrices():
        """Prices of the most recent SAVED date (not necessarily today: the dashboards print the
        date and the source). Both dashboards use this one function, so per ton is calculated the
        same way everywhere:  per ton = per kg x 1000."""
        rows = query("SELECT price_date, quality_grade, price_per_kg AS per_kg, source FROM cashew_prices "
                     "WHERE price_date = (SELECT MAX(price_date) FROM cashew_prices) ORDER BY quality_grade")
        for r in rows:
            r["per_ton"] = r["per_kg"] * 1000
            r["is_demo"] = r["source"] == DEMO
        return rows

    @staticmethod
    def storedWeather(place):
        """Latest saved reading for exactly this place (the backup when the live service fails).
        An exact match, so a short text no longer finds the wrong town."""
        return query("SELECT * FROM weather WHERE LOWER(location) = LOWER(%s) "
                     "ORDER BY weather_date DESC, weather_id DESC LIMIT 1", (place,), one=True)


class ContactQueries:
    """The 'Contact buyer' / 'Contact farmer' messages."""

    @staticmethod
    def inbox(user_id):
        """Requests sent TO me. sender_phone is NULL unless the request is ACCEPTED."""
        return query(
            "SELECT c.*, CASE WHEN c.status = 'ACCEPTED' THEN u.phone END AS sender_phone, "
            "COALESCE(b.full_name, f.full_name) AS sender_name "
            "FROM contact_requests c JOIN users u ON u.user_id = c.sender_user_id "
            "LEFT JOIN buyers b ON b.user_id = u.user_id LEFT JOIN farmers f ON f.user_id = u.user_id "
            "WHERE c.receiver_user_id=%s ORDER BY c.contact_id DESC", (user_id,))

    @staticmethod
    def send(sender_user_id, receiver_user_id, message):
        """Returns False if a PENDING or ACCEPTED request already exists between these two
        people, in either direction. A declined one may be re-sent."""
        if query("SELECT 1 AS found FROM contact_requests WHERE status IN ('PENDING','ACCEPTED') AND "
                 "((sender_user_id=%s AND receiver_user_id=%s) OR (sender_user_id=%s AND receiver_user_id=%s))",
                 (sender_user_id, receiver_user_id, receiver_user_id, sender_user_id), one=True):
            return False
        try:
            execute("INSERT INTO contact_requests(sender_user_id, receiver_user_id, message) VALUES(%s,%s,%s)",
                    (sender_user_id, receiver_user_id, message))
        except IntegrityError:      # two clicks at once: the UNIQUE index in MySQL allows only one PENDING
            return False
        return True

    @staticmethod
    def respond(contact_id, user_id, status):
        """Only the RECEIVER may answer, and only while the request is PENDING.
        Returns the number of rows changed: 0 means nothing happened."""
        return execute(
            "UPDATE contact_requests SET status=%s "
            "WHERE contact_id=%s AND receiver_user_id=%s AND status='PENDING'",
            (status, contact_id, user_id))        

    @staticmethod
    def userExists(user_id, role):
        return query("SELECT 1 AS found FROM users WHERE user_id=%s AND role=%s", (user_id, role), one=True) is not None

    @staticmethod
    def stateWith(user_id):
        """{other_user_id: {'status', 'incoming', 'phone'}}: where I stand with each person,
        counting requests in BOTH directions (ACCEPTED beats PENDING beats REJECTED).
        'phone' is only filled in when the status is ACCEPTED."""
        rows = query(
            "SELECT c.sender_user_id, c.receiver_user_id, c.status, "
            "CASE WHEN c.status = 'ACCEPTED' THEN u.phone END AS other_phone "
            "FROM contact_requests c "
            "JOIN users u ON u.user_id = IF(c.sender_user_id=%s, c.receiver_user_id, c.sender_user_id) "
            "WHERE c.sender_user_id=%s OR c.receiver_user_id=%s ORDER BY c.contact_id",
            (user_id, user_id, user_id))
        state = {}
        for r in rows:
            other = r["receiver_user_id"] if r["sender_user_id"] == user_id else r["sender_user_id"]
            current = state.get(other)
            if current is None or _RANK[r["status"]] >= _RANK[current["status"]]:
                state[other] = {"status": r["status"], "incoming": r["receiver_user_id"] == user_id,
                                "phone": r["other_phone"]}
        return state

class RatingQueries:
    """One review per pair in each direction (a UNIQUE index in MySQL enforces it), and you can
    only review someone you have an ACCEPTED contact with. Rating again EDITS your review."""

    @staticmethod
    def hasAcceptedContact(buyer_id, farmer_id):
        return query(
            "SELECT 1 AS found FROM buyers b JOIN farmers f ON f.farmer_id=%s "
            "JOIN contact_requests c ON c.status='ACCEPTED' AND "
            "((c.sender_user_id=b.user_id AND c.receiver_user_id=f.user_id) OR "
            " (c.sender_user_id=f.user_id AND c.receiver_user_id=b.user_id)) "
            "WHERE b.buyer_id=%s LIMIT 1", (farmer_id, buyer_id), one=True) is not None

    @staticmethod
    def ofFarmer(farmer_id):
        """Reviews buyers gave this farmer."""
        return query("SELECT r.*, b.full_name AS buyer_name FROM buyer_ratings r "
                     "JOIN buyers b ON b.buyer_id = r.buyer_id WHERE r.farmer_id=%s "
                     "ORDER BY r.rating_id DESC", (farmer_id,))

    @staticmethod
    def givenByBuyer(buyer_id):
        """{farmer_id: my review}, used to pre-fill the edit form."""
        return {r["farmer_id"]: r for r in query(
            "SELECT farmer_id, rating, review FROM buyer_ratings WHERE buyer_id=%s", (buyer_id,))}

    @staticmethod
    def givenByFarmer(farmer_id):
        return {r["buyer_id"]: r for r in query(
            "SELECT buyer_id, rating, review FROM farmer_ratings WHERE farmer_id=%s", (farmer_id,))}

    @staticmethod
    def rateFarmer(buyer_id, farmer_id, rating, review):
        """Returns 'not_allowed' | 'saved' (first review) | 'updated' (edited review)."""
        if not RatingQueries.hasAcceptedContact(buyer_id, farmer_id):
            return "not_allowed"
        changed = execute(
            "INSERT INTO buyer_ratings(buyer_id, farmer_id, rating, review, rating_date) VALUES(%s,%s,%s,%s,%s) "
            "ON DUPLICATE KEY UPDATE rating=VALUES(rating), review=VALUES(review), rating_date=VALUES(rating_date)",
            (buyer_id, farmer_id, rating, review, date.today().isoformat()))
        return "saved" if changed == 1 else "updated"     # MySQL: 1 = inserted, 2 = updated, 0 = same values

    @staticmethod
    def rateBuyer(farmer_id, buyer_id, rating, review):
        if not RatingQueries.hasAcceptedContact(buyer_id, farmer_id):
            return "not_allowed"
        changed = execute(
            "INSERT INTO farmer_ratings(farmer_id, buyer_id, rating, review, rating_date) VALUES(%s,%s,%s,%s,%s) "
            "ON DUPLICATE KEY UPDATE rating=VALUES(rating), review=VALUES(review), rating_date=VALUES(rating_date)",
            (farmer_id, buyer_id, rating, review, date.today().isoformat()))
        return "saved" if changed == 1 else "updated"