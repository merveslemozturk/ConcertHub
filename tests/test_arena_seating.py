import unittest
from decimal import Decimal

from app.views.arena import (
    MAX_VENUE_CAPACITY,
    ZONE_CAPACITIES,
    build_arena_seats,
    is_seat_selectable,
    seat_row_label,
    ticket_category,
)


class ArenaSeatingTests(unittest.TestCase):
    def test_map_has_500_unique_positions_and_blocks_unconfigured_seats(self):
        positions, unplaced = build_arena_seats([])

        self.assertEqual(len(positions), MAX_VENUE_CAPACITY)
        self.assertEqual(sum(ZONE_CAPACITIES.values()), MAX_VENUE_CAPACITY)
        self.assertEqual(len({(seat["x"], seat["y"]) for seat in positions}), 500)
        self.assertEqual(unplaced, [])
        self.assertTrue(all(seat["seat_id"] is None for seat in positions))
        self.assertTrue(all(seat["status"] == "BLOCKED" for seat in positions))
        self.assertTrue(all(seat["price"] is None for seat in positions))

    def test_only_database_inventory_is_placed_and_preserves_live_status_price(self):
        database_seats = [
            {
                "concert_seat_id": 101,
                "block": "DEMO-A-VIP",
                "row_no": 1,
                "seat_no": 1,
                "price": Decimal("2400.00"),
                "seat_status": "AVAILABLE",
            },
            {
                "concert_seat_id": 102,
                "block": "DEMO-A-ORCH",
                "row_no": 1,
                "seat_no": 1,
                "price": Decimal("1450.00"),
                "seat_status": "HELD",
            },
            {
                "concert_seat_id": 103,
                "block": "DEMO-A-BALC",
                "row_no": 1,
                "seat_no": 1,
                "price": Decimal("850.00"),
                "seat_status": "SOLD",
            },
            {
                "concert_seat_id": 104,
                "block": "001",
                "row_no": 2,
                "seat_no": 3,
                "price": Decimal("2300.00"),
                "seat_status": "AVAILABLE",
            },
            {
                "concert_seat_id": 105,
                "block": "UNKNOWN-BLOCK",
                "row_no": 1,
                "seat_no": 1,
                "price": Decimal("99.00"),
                "seat_status": "AVAILABLE",
            },
        ]

        positions, unplaced = build_arena_seats(database_seats)
        real_positions = {
            seat["seat_id"]: seat for seat in positions if seat["seat_id"] is not None
        }

        self.assertEqual(set(real_positions), {101, 102, 103, 104})
        self.assertEqual(unplaced, [database_seats[-1]])
        self.assertEqual(real_positions[101]["zone"], "001")
        self.assertEqual(real_positions[101]["category"], "VIP")
        self.assertEqual(real_positions[102]["zone"], "004")
        self.assertEqual(real_positions[102]["status"], "HELD")
        self.assertEqual(real_positions[103]["zone"], "B1")
        self.assertEqual(real_positions[103]["status"], "SOLD")
        self.assertEqual(real_positions[104]["seat_no"], 3)
        self.assertEqual(real_positions[104]["price"], Decimal("2300.00"))

    def test_admin_map_exposes_only_real_inventory_and_configurable_positions(self):
        inventory = [
            {
                "seat_id": 501,
                "concert_seat_id": None,
                "block": "001",
                "row_no": 1,
                "seat_no": 1,
                "price": None,
                "seat_status": "UNASSIGNED",
                "is_active": True,
            },
            {
                "seat_id": 502,
                "concert_seat_id": 601,
                "block": "001",
                "row_no": 1,
                "seat_no": 2,
                "price": Decimal("125.00"),
                "seat_status": "SOLD",
                "is_active": True,
            },
        ]

        positions, unplaced = build_arena_seats(inventory, admin_mode=True)
        by_location = {
            (seat["block"], seat["row_no"], seat["seat_no"]): seat
            for seat in positions
        }
        existing_unassigned = by_location[("001", 1, 1)]
        sold = by_location[("001", 1, 2)]
        empty = by_location[("001", 1, 3)]

        self.assertEqual(unplaced, [])
        self.assertEqual(existing_unassigned["physical_seat_id"], 501)
        self.assertTrue(existing_unassigned["admin_selectable"])
        self.assertEqual(sold["seat_id"], 601)
        self.assertFalse(sold["admin_selectable"])
        self.assertIsNone(empty["physical_seat_id"])
        self.assertTrue(empty["admin_selectable"])
        self.assertIsNone(empty["price"])

    def test_selectability_and_seat_labels_follow_database_status(self):
        self.assertTrue(is_seat_selectable("AVAILABLE"))
        self.assertFalse(is_seat_selectable("HELD"))
        self.assertFalse(is_seat_selectable("SOLD"))
        self.assertFalse(is_seat_selectable("BLOCKED"))
        self.assertEqual(seat_row_label(1), "A")
        self.assertEqual(seat_row_label(26), "Z")
        self.assertEqual(seat_row_label(27), "AA")
        self.assertEqual(ticket_category("DEMO-A-VIP"), "VIP")
        self.assertEqual(ticket_category("DEMO-A-ORCH"), "Orchestra")
        self.assertEqual(ticket_category("DEMO-A-BALC"), "Balcony")

    def test_aid_100_seats_are_all_mapped_without_extra_fake_inventory(self):
        database_seats = []
        concert_seat_id = 1
        for block in ("A", "B"):
            for row_no in range(1, 6):
                for seat_no in range(1, 11):
                    database_seats.append(
                        {
                            "concert_seat_id": concert_seat_id,
                            "seat_id": concert_seat_id,
                            "block": block,
                            "row_no": row_no,
                            "seat_no": seat_no,
                            "price": Decimal("800.00" if block == "A" else "500.00"),
                            "seat_status": "AVAILABLE",
                            "is_active": True,
                        }
                    )
                    concert_seat_id += 1

        positions, unplaced = build_arena_seats(database_seats)
        placed = [seat for seat in positions if seat["seat_id"] is not None]

        self.assertEqual(unplaced, [])
        self.assertEqual(len(placed), 100)
        self.assertEqual(
            len({(seat["block"], seat["row_no"], seat["seat_no"]) for seat in placed}),
            100,
        )


if __name__ == "__main__":
    unittest.main()
