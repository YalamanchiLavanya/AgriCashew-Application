from datetime import date

from mysql.connector import IntegrityError

from database.connection import execute, query


class MarketQueries:
    @staticmethod
    def todayPrices():
        """Prices of the most recent day that has any."""
        return query("SELECT * FROM cashew_prices WHERE price_date = "
                     "(SELECT MAX(price_date) FROM cashew_prices) ORDER BY quality_grade")

    @staticmethod
    def storedWeather(place):
        """Saved weather - the backup used when the live weather service can't be reached."""
        return query("SELECT * FROM weather WHERE location LIKE %s ORDER BY weather_date DESC LIMIT 1",
                     (f"%{place}%",), one=True)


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


class RatingQueries:
    @staticmethod
    def ofFarmer(farmer_id):
        """Reviews buyers gave this farmer."""
        return query("SELECT r.*, b.full_name AS buyer_name FROM buyer_ratings r "
                     "JOIN buyers b ON b.buyer_id = r.buyer_id WHERE r.farmer_id=%s "
                     "ORDER BY r.rating_id DESC", (farmer_id,))

    @staticmethod
    def rateFarmer(buyer_id, farmer_id, rating, review):
        query("INSERT INTO buyer_ratings(buyer_id, farmer_id, rating, review, rating_date) VALUES(%s,%s,%s,%s,%s)",
              (buyer_id, farmer_id, rating, review, date.today().isoformat()), commit=True)

    @staticmethod
    def rateBuyer(farmer_id, buyer_id, rating, review):
        query("INSERT INTO farmer_ratings(farmer_id, buyer_id, rating, review, rating_date) VALUES(%s,%s,%s,%s,%s)",
              (farmer_id, buyer_id, rating, review, date.today().isoformat()), commit=True)
