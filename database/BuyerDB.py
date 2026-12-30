
from mysql.connector import IntegrityError

from database.connection import execute, query, transaction


BUYER_SELECT = """
SELECT
    b.buyer_id,
    b.user_id,
    b.buyer_code,
    b.full_name,
    b.address,
    b.experience_years,
    b.profile_image,
    u.phone
FROM buyers b
JOIN users u ON u.user_id = b.user_id
"""


class BuyerQueries:

    # ---------- Profile ----------

    @staticmethod
    def getProfile(user_id):
        return query(
            BUYER_SELECT + " WHERE b.user_id=%s",
            (user_id,),
            one=True
        )

    @staticmethod
    def getBuyerId(user_id):
        row = query(
            "SELECT buyer_id FROM buyers WHERE user_id=%s",
            (user_id,),
            one=True
        )
        return row["buyer_id"] if row else None

    @staticmethod
    def updateProfile(user_id, full_name, address, experience_years, phone):
        """Returns 'saved' | 'not_found' | 'phone_taken'."""
        try:
            with transaction() as cur:
                cur.execute(
                    "SELECT buyer_id FROM buyers WHERE user_id=%s FOR UPDATE",
                    (user_id,)
                )

                if not cur.fetchone():
                    return "not_found"

                cur.execute(
                    """
                    UPDATE buyers
                    SET full_name=%s,
                        address=%s,
                        experience_years=%s
                    WHERE user_id=%s
                    """,
                    (full_name, address, experience_years, user_id)
                )

                cur.execute(
                    "UPDATE users SET phone=%s WHERE user_id=%s",
                    (phone, user_id)
                )

                return "saved"

        except IntegrityError:
            return "phone_taken"

    @staticmethod
    def updateProfileImage(user_id, image_filename):
        """Update the buyer's profile image filename."""
        return execute(
            "UPDATE buyers SET profile_image=%s WHERE user_id=%s",
            (image_filename, user_id)
        )

    # ---------- Buyer List ----------

    @staticmethod
    def listAll():
        """Used on the farmer dashboard - all buyers with profile images."""
        return query(
            BUYER_SELECT + " ORDER BY b.full_name"
        )
