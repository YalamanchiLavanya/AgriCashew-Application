from math import asin, cos, radians, sin, sqrt
from datetime import date

from database.connection import query

FARMER_SELECT = """
SELECT f.farmer_id, f.user_id, f.farmer_code, f.full_name, f.address, f.experience_years, u.phone,
  (SELECT ROUND(AVG(r.rating),1) FROM buyer_ratings r WHERE r.farmer_id = f.farmer_id) AS avg_rating,
  (SELECT COUNT(*) FROM buyer_ratings r WHERE r.farmer_id = f.farmer_id) AS rating_count,
  (SELECT h.quantity_kg FROM harvests h WHERE h.farmer_id = f.farmer_id ORDER BY h.harvest_date DESC, h.harvest_id DESC LIMIT 1) AS latest_quantity_kg,
  (SELECT h.quality_grade FROM harvests h WHERE h.farmer_id = f.farmer_id ORDER BY h.harvest_date DESC, h.harvest_id DESC LIMIT 1) AS latest_grade,
  (SELECT h.harvest_date FROM harvests h WHERE h.farmer_id = f.farmer_id ORDER BY h.harvest_date DESC, h.harvest_id DESC LIMIT 1) AS latest_harvest_date,
  (SELECT COALESCE(SUM(h.quantity_kg),0) FROM harvests h WHERE h.farmer_id = f.farmer_id) AS total_quantity_kg
FROM farmers f JOIN users u ON u.user_id = f.user_id
"""


def _km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(radians, [float(lat1), float(lon1), float(lat2), float(lon2)])
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))


class FarmerQueries:
    # ---------- profile ----------
    @staticmethod
    def getProfile(user_id):
        return query(FARMER_SELECT + " WHERE f.user_id=%s", (user_id,), one=True)

    @staticmethod
    def updateProfile(user_id, full_name, address, experience_years, phone):
        query("UPDATE farmers SET full_name=%s, address=%s, experience_years=%s WHERE user_id=%s",
              (full_name, address, experience_years, user_id), commit=True)
        query("UPDATE users SET phone=%s WHERE user_id=%s", (phone, user_id), commit=True)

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
        """Delete only a harvest record belonging to this farmer."""
        return query(
            "DELETE FROM harvests WHERE harvest_id=%s AND farmer_id=%s",
            (harvest_id, farmer_id),
            commit=True
        )
    # ---------- nearby farmers ----------
    @staticmethod
    def getNearby(farmer_id):
        """Other farmers. Sorted by distance when both farms have coordinates."""
        rows = query(FARMER_SELECT + " WHERE f.farmer_id != %s ORDER BY f.full_name", (farmer_id,))
        mine = query("SELECT latitude, longitude FROM farms WHERE farmer_id=%s AND latitude IS NOT NULL LIMIT 1",
                     (farmer_id,), one=True)
        if mine:
            farms = {r["farmer_id"]: r for r in query(
                "SELECT farmer_id, latitude, longitude FROM farms WHERE latitude IS NOT NULL")}
            for r in rows:
                f = farms.get(r["farmer_id"])
                r["distance_km"] = (round(_km(mine["latitude"], mine["longitude"], f["latitude"], f["longitude"]), 1)
                                    if f else None)
            rows.sort(key=lambda r: (r["distance_km"] is None, r["distance_km"] or 0))
        return rows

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
        """Only the farmer who RECEIVED the request may answer it."""
        query("UPDATE farmer_connections SET status=%s WHERE connection_id=%s AND connected_farmer_id=%s",
              (status, connection_id, farmer_id), commit=True)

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
        owner = query("SELECT farmer_id FROM equipment WHERE equipment_id=%s", (equipment_id,), one=True)
        if not owner or owner["farmer_id"] == farmer_id:
            return False
        if query("SELECT 1 AS found FROM equipment_requests WHERE equipment_id=%s AND requester_farmer_id=%s",
                 (equipment_id, farmer_id), one=True):
            return False
        query("INSERT INTO equipment_requests(equipment_id, requester_farmer_id, request_date) VALUES(%s,%s,%s)",
              (equipment_id, farmer_id, date.today().isoformat()), commit=True)
        return True

    @staticmethod
    def getIncomingEquipmentRequests(farmer_id):
        return query(
            "SELECT r.*, e.equipment_name, f.full_name AS requester_name, u.phone AS requester_phone "
            "FROM equipment_requests r JOIN equipment e ON e.equipment_id = r.equipment_id "
            "JOIN farmers f ON f.farmer_id = r.requester_farmer_id JOIN users u ON u.user_id = f.user_id "
            "WHERE e.farmer_id=%s ORDER BY r.request_id DESC", (farmer_id,))

    @staticmethod
    def getMyEquipmentRequests(farmer_id):
        return query("SELECT * FROM equipment_requests WHERE requester_farmer_id=%s", (farmer_id,))

    @staticmethod
    def respondEquipmentRequest(request_id, owner_farmer_id, status):
        """Only the OWNER of the equipment may approve / reject / mark returned."""
        query("UPDATE equipment_requests SET status=%s WHERE request_id=%s AND equipment_id IN "
              "(SELECT equipment_id FROM equipment WHERE farmer_id=%s)",
              (status, request_id, owner_farmer_id), commit=True)

    @staticmethod
    def deleteEquipment(equipment_id, farmer_id):
        """Delete only equipment owned by this farmer."""
        query(
            "DELETE FROM equipment_requests WHERE equipment_id=%s "
            "AND equipment_id IN "
            "(SELECT equipment_id FROM equipment WHERE farmer_id=%s)",
            (equipment_id, farmer_id),
            commit=True
        )

        return query(
            "DELETE FROM equipment WHERE equipment_id=%s AND farmer_id=%s",
            (equipment_id, farmer_id),
            commit=True
        )     
