from math import asin, cos, radians, sin, sqrt
from datetime import date

from mysql.connector import IntegrityError

from database.connection import execute, query, transaction

FARMER_SELECT = """
SELECT f.farmer_id, f.user_id, f.farmer_code, f.full_name,
       f.address, f.experience_years, f.profile_image, u.phone,
  (SELECT ROUND(AVG(r.rating),1)
   FROM buyer_ratings r WHERE r.farmer_id = f.farmer_id) AS avg_rating,

  (SELECT COUNT(*)
   FROM buyer_ratings r WHERE r.farmer_id = f.farmer_id) AS rating_count,

  (SELECT h.quantity_kg
   FROM harvests h WHERE h.farmer_id = f.farmer_id
   ORDER BY h.harvest_date DESC, h.harvest_id DESC LIMIT 1) AS latest_quantity_kg,

  (SELECT h.quality_grade
   FROM harvests h WHERE h.farmer_id = f.farmer_id
   ORDER BY h.harvest_date DESC, h.harvest_id DESC LIMIT 1) AS latest_grade,

  (SELECT h.harvest_date
   FROM harvests h WHERE h.farmer_id = f.farmer_id
   ORDER BY h.harvest_date DESC, h.harvest_id DESC LIMIT 1) AS latest_harvest_date,

  (SELECT COALESCE(SUM(h.quantity_kg),0)
   FROM harvests h WHERE h.farmer_id = f.farmer_id) AS total_quantity_kg

FROM farmers f
JOIN users u ON u.user_id = f.user_id
"""


def _km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(radians, [float(lat1), float(lon1), float(lat2), float(lon2)])
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))
def _area(address):
    """'Srikakulam, Andhra Pradesh' -> 'srikakulam' (the town/district part)."""
    return (address or "").split(",")[0].strip().lower()


class FarmerQueries:
    # ---------- profile ----------
    @staticmethod
    def getProfile(user_id):
        return query(FARMER_SELECT + " WHERE f.user_id=%s", (user_id,), one=True)

    @staticmethod
    def updateProfile(user_id, full_name, address, experience_years, phone):
        """Returns 'saved' | 'not_found' | 'phone_taken'."""
        try:
            with transaction() as cur:
                cur.execute("SELECT farmer_id FROM farmers WHERE user_id=%s FOR UPDATE", (user_id,))
                if not cur.fetchone():
                    return "not_found"
                cur.execute("UPDATE farmers SET full_name=%s, address=%s, experience_years=%s WHERE user_id=%s",
                            (full_name, address, experience_years, user_id))
                cur.execute("UPDATE users SET phone=%s WHERE user_id=%s", (phone, user_id))
                return "saved"
        except IntegrityError:
            return "phone_taken"
    @staticmethod
    def updateProfileImage(user_id, image_filename):
        """Update the farmer's profile image filename."""
        return execute(
            "UPDATE farmers SET profile_image=%s WHERE user_id=%s",
            (image_filename, user_id)
        )    

    @staticmethod
    def listAll():
        """Used on the buyer dashboard - every farmer with address, rating and latest harvest."""
        return query(FARMER_SELECT + " ORDER BY f.full_name")

    # ---------- harvest ----------
    @staticmethod
    def getHarvests(farmer_id):
        return query("SELECT * FROM harvests WHERE farmer_id=%s ORDER BY harvest_date DESC, harvest_id DESC",
                     (farmer_id,))

    @staticmethod
    def addHarvest(farmer_id, harvest_date, quantity_kg, quality_grade, notes):
        return query(
            "INSERT INTO harvests(farmer_id, harvest_date, quantity_kg, quality_grade, notes) "
            "VALUES(%s,%s,%s,%s,%s)",
            (farmer_id, harvest_date, quantity_kg, quality_grade, notes), commit=True)

    @staticmethod
    def deleteHarvest(harvest_id, farmer_id):
        return execute(
            "DELETE FROM harvests WHERE harvest_id=%s AND farmer_id=%s",
            (harvest_id, farmer_id))
    # ---------- nearby farmers ----------
    @staticmethod
    def getFarm(farmer_id):
        return query("SELECT farm_id, latitude, longitude FROM farms WHERE farmer_id=%s", (farmer_id,), one=True)

    @staticmethod
    def setFarmLocation(farmer_id, farm_name, address, latitude, longitude):
        """Save the farm coordinates (creates the farm row if an older account has none)."""
        execute(
            "INSERT INTO farms(farmer_id, farm_name, address, latitude, longitude) VALUES(%s,%s,%s,%s,%s) "
            "ON DUPLICATE KEY UPDATE latitude=VALUES(latitude), longitude=VALUES(longitude)",
            (farmer_id, farm_name, address, latitude, longitude))

    @staticmethod
    def getNearby(farmer_id, my_address):
        """Other farmers -> (rows, mode).

        mode 'distance': my farm has coordinates -> nearest first (a farmer whose own farm has no
                         coordinates yet is listed last, without a distance).
        mode 'area'    : my farm has NO coordinates yet -> farmers from my own town/district first
                         (row['same_area']), then everyone else. Nobody sees an empty list.
        """
        rows = query(FARMER_SELECT + " WHERE f.farmer_id != %s ORDER BY f.full_name", (farmer_id,))
        mine = query("SELECT latitude, longitude FROM farms WHERE farmer_id=%s "
                     "AND latitude IS NOT NULL AND longitude IS NOT NULL", (farmer_id,), one=True)
        if mine:
            farms = {r["farmer_id"]: r for r in query(
                "SELECT farmer_id, latitude, longitude FROM farms "
                "WHERE latitude IS NOT NULL AND longitude IS NOT NULL")}
            for r in rows:
                other = farms.get(r["farmer_id"])
                r["distance_km"] = (round(_km(mine["latitude"], mine["longitude"],
                                              other["latitude"], other["longitude"]), 1) if other else None)
            rows.sort(key=lambda r: (r["distance_km"] is None, r["distance_km"] or 0))
            return rows, "distance"

        area = _area(my_address)
        for r in rows:
            r["same_area"] = bool(area) and _area(r["address"]) == area
        rows.sort(key=lambda r: (not r["same_area"], r["full_name"].lower()))
        return rows, "area"

    @staticmethod
    def getConnections(farmer_id):
        return query("SELECT * FROM farmer_connections WHERE farmer_id=%s OR connected_farmer_id=%s",
                     (farmer_id, farmer_id))

    @staticmethod
    def requestConnection(farmer_id, other_id):
        """Returns False if a connection (either direction) already exists."""
        if query("SELECT 1 AS found FROM farmer_connections WHERE (farmer_id=%s AND connected_farmer_id=%s) "
                 "OR (farmer_id=%s AND connected_farmer_id=%s)",
                 (farmer_id, other_id, other_id, farmer_id), one=True):
            return False
        query("INSERT INTO farmer_connections(farmer_id, connected_farmer_id) VALUES(%s,%s)",
              (farmer_id, other_id), commit=True)
        return True

    @staticmethod
    def respondConnection(connection_id, farmer_id, status):
        return execute(
            "UPDATE farmer_connections SET status=%s "
            "WHERE connection_id=%s AND connected_farmer_id=%s AND status='PENDING'",
            (status, connection_id, farmer_id))

    # ---------- equipment sharing ----------
    @staticmethod
    def getEquipment():
        return query(
            "SELECT e.*, f.full_name AS owner_name, u.phone AS owner_phone FROM equipment e "
            "JOIN farmers f ON f.farmer_id = e.farmer_id JOIN users u ON u.user_id = f.user_id "
            "ORDER BY e.equipment_id DESC")

    @staticmethod
    def addEquipment(farmer_id, name, description, location):
        return query(
            "INSERT INTO equipment(farmer_id, equipment_name, description, location) VALUES(%s,%s,%s,%s)",
            (farmer_id, name, description, location), commit=True)

    @staticmethod
    def requestEquipment(equipment_id, farmer_id):
        """Returns 'sent', 'missing', 'own', 'busy' (on loan) or 'duplicate' (already asked).
        A fresh request IS allowed after an earlier one was returned or rejected."""
        try:
            with transaction() as cur:
                cur.execute("SELECT farmer_id, availability_status FROM equipment "
                            "WHERE equipment_id=%s FOR UPDATE", (equipment_id,))
                item = cur.fetchone()
                if not item:
                    return "missing"
                if item["farmer_id"] == farmer_id:
                    return "own"
                if item["availability_status"] != "AVAILABLE":
                    return "busy"
                cur.execute("SELECT 1 AS found FROM equipment_requests WHERE equipment_id=%s "
                            "AND requester_farmer_id=%s AND status='PENDING'", (equipment_id, farmer_id))
                if cur.fetchone():
                    return "duplicate"
                cur.execute("INSERT INTO equipment_requests(equipment_id, requester_farmer_id, request_date) "
                            "VALUES(%s,%s,%s)", (equipment_id, farmer_id, date.today().isoformat()))
                return "sent"
        except IntegrityError:
            return "duplicate"

    @staticmethod
    def getIncomingEquipmentRequests(farmer_id):
        """Requests for MY equipment. The borrower's phone is only filled in once I approved."""
        return query(
            "SELECT r.*, e.equipment_name, e.availability_status AS equipment_status, "
            "f.full_name AS requester_name, "
            "CASE WHEN r.status = 'APPROVED' THEN u.phone END AS requester_phone "
            "FROM equipment_requests r JOIN equipment e ON e.equipment_id = r.equipment_id "
            "JOIN farmers f ON f.farmer_id = r.requester_farmer_id JOIN users u ON u.user_id = f.user_id "
            "WHERE e.farmer_id=%s ORDER BY r.request_id DESC", (farmer_id,))

    @staticmethod
    def getMyEquipmentRequests(farmer_id):
        """OLDEST first, so when app.py builds a dict the NEWEST request per item wins."""
        return query("SELECT * FROM equipment_requests WHERE requester_farmer_id=%s ORDER BY request_id",
                     (farmer_id,))

    @staticmethod
    def respondEquipmentRequest(request_id, owner_farmer_id, status):
        """The OWNER approves / rejects / marks returned. Returns a result code:
        'done' | 'not_found' | 'wrong_state' | 'on_loan'

        APPROVED: request -> APPROVED and equipment -> UNAVAILABLE in ONE transaction.
        RETURNED: request -> RETURNED and equipment -> AVAILABLE again, in ONE transaction.
        SELECT ... FOR UPDATE locks the item, so two approvals at the same moment cannot both win."""
        needs = {"APPROVED": "PENDING", "REJECTED": "PENDING", "RETURNED": "APPROVED"}[status]
        try:
            with transaction() as cur:
                cur.execute(
                    "SELECT r.status, e.equipment_id, e.availability_status "
                    "FROM equipment_requests r JOIN equipment e ON e.equipment_id = r.equipment_id "
                    "WHERE r.request_id=%s AND e.farmer_id=%s FOR UPDATE", (request_id, owner_farmer_id))
                row = cur.fetchone()
                if not row:
                    return "not_found"
                if row["status"] != needs:
                    return "wrong_state"
                if status == "APPROVED" and row["availability_status"] != "AVAILABLE":
                    return "on_loan"
                cur.execute("UPDATE equipment_requests SET status=%s WHERE request_id=%s AND status=%s",
                            (status, request_id, needs))
                if cur.rowcount != 1:
                    raise RuntimeError("request changed while updating")      # rolls everything back
                if status in ("APPROVED", "RETURNED"):
                    cur.execute("UPDATE equipment SET availability_status=%s WHERE equipment_id=%s",
                                ("UNAVAILABLE" if status == "APPROVED" else "AVAILABLE", row["equipment_id"]))
                return "done"
        except IntegrityError:      # the one-active-loan index refused a second approval
            return "on_loan"

    @staticmethod
    def deleteEquipment(equipment_id, farmer_id):
        """Returns 'deleted' | 'not_found' | 'on_loan' (blocked while someone has it)."""
        with transaction() as cur:
            cur.execute("SELECT equipment_id FROM equipment WHERE equipment_id=%s AND farmer_id=%s FOR UPDATE",
                        (equipment_id, farmer_id))
            if not cur.fetchone():
                return "not_found"
            cur.execute("SELECT 1 AS found FROM equipment_requests WHERE equipment_id=%s AND status='APPROVED'",
                        (equipment_id,))
            if cur.fetchone():
                return "on_loan"
            cur.execute("DELETE FROM equipment_requests WHERE equipment_id=%s", (equipment_id,))
            cur.execute("DELETE FROM equipment WHERE equipment_id=%s", (equipment_id,))
            return "deleted" if cur.rowcount == 1 else "not_found"

        return query(
            "DELETE FROM equipment WHERE equipment_id=%s AND farmer_id=%s",
            (equipment_id, farmer_id),
            commit=True
        )     