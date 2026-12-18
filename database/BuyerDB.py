from mysql.connector import IntegrityError

from database.connection import query, transaction

BUYER_SELECT = """
SELECT b.buyer_id, b.user_id, b.buyer_code, b.full_name, b.address, b.experience_years, u.phone,
  (SELECT ROUND(AVG(r.rating),1) FROM farmer_ratings r WHERE r.buyer_id = b.buyer_id) AS avg_rating,
  (SELECT COUNT(*) FROM farmer_ratings r WHERE r.buyer_id = b.buyer_id) AS rating_count
FROM buyers b JOIN users u ON u.user_id = b.user_id
"""


class BuyerQueries:
    @staticmethod
    def getProfile(user_id):
        return query(BUYER_SELECT + " WHERE b.user_id=%s", (user_id,), one=True)

    @staticmethod
    def getBuyerId(user_id):
        row = query("SELECT buyer_id FROM buyers WHERE user_id=%s", (user_id,), one=True)
        return row["buyer_id"] if row else None

    @staticmethod
    def updateProfile(user_id, full_name, address, experience_years, phone):
        try:
            with transaction() as cur:
                cur.execute("SELECT buyer_id FROM buyers WHERE user_id=%s FOR UPDATE", (user_id,))
                if not cur.fetchone():
                    return "not_found"
                cur.execute("UPDATE buyers SET full_name=%s, address=%s, experience_years=%s WHERE user_id=%s",
                            (full_name, address, experience_years, user_id))
                cur.execute("UPDATE users SET phone=%s WHERE user_id=%s", (phone, user_id))
                return "saved"
        except IntegrityError:
            return "phone_taken"

    @staticmethod
    def listAll():
        """Used on the farmer dashboard - all buyers with phone and rating."""
        return query(BUYER_SELECT + " ORDER BY b.full_name")
