from database.connection import DatabaseConnection, query
from database.connection import query, transaction

class AuthQueries:
    """Everything about accounts: sign up and log in."""

    @staticmethod
    def userExists(username, phone):
        """Returns 'username', 'phone' or None - whichever is already taken."""
        if query("SELECT 1 AS found FROM users WHERE username=%s", (username,), one=True):
            return "username"
        if query("SELECT 1 AS found FROM users WHERE phone=%s", (phone,), one=True):
            return "phone"
        return None

    @staticmethod
    def createAccount(role, name, phone, address, experience, username, password_hash):
        """Creates the users row AND the farmers/buyers row (AND the farm row for a farmer)
        together. If any insert fails, all of them are rolled back."""
        with transaction() as cur:
            cur.execute(
                "INSERT INTO users(username, hash_password, role, phone) VALUES(%s,%s,%s,%s)",
                (username, password_hash, role, phone))
            user_id = cur.lastrowid
            if role == "FARMER":
                cur.execute(
                    "INSERT INTO farmers(user_id, farmer_code, full_name, address, experience_years) "
                    "VALUES(%s,%s,%s,%s,%s)",
                    (user_id, f"F{user_id:03d}", name, address, experience))
                # an empty-location farm row, so the farmer can save coordinates later
                cur.execute(
                    "INSERT INTO farms(farmer_id, farm_name, address) VALUES(%s,%s,%s)",
                    (cur.lastrowid, f"{name}'s farm"[:100], address))
            else:
                cur.execute(
                    "INSERT INTO buyers(user_id, buyer_code, full_name, address, experience_years) "
                    "VALUES(%s,%s,%s,%s,%s)",
                    (user_id, f"B{user_id:03d}", name, address, experience))
            return user_id
        
    @staticmethod
    def getLoginUser(username, role):
            return query(
                """
                SELECT user_id, username, hash_password, role, is_active
                FROM users
                WHERE (username = %s OR phone = %s)
                AND role = %s
                """,
                (username, username, role),
                one=True
            )

    @staticmethod
    def phoneTaken(phone, user_id):
                """True if ANOTHER account already uses this phone number."""
                return query("SELECT 1 AS found FROM users WHERE phone=%s AND user_id != %s",
                            (phone, user_id), one=True) is not None
