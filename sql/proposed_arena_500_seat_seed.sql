-- PROPOSAL ONLY: do not execute without explicit approval.
-- Adds the 446 missing physical seat records and completes each existing
-- [DEMO] concert's inventory to 500 seats. It is not the final team seed.
-- This DML-only script is idempotent and does not update/delete existing rows.
-- Prices and the illustrative block/category mapping below require team review.

START TRANSACTION;

INSERT INTO Seats (block, row_no, seat_no, pos_x, pos_y)
SELECT
    grid.block_name,
    seat_rows.row_no,
    seat_numbers.seat_no,
    seat_numbers.seat_no,
    grid.pos_y * 10 + seat_rows.row_no
FROM (
    SELECT '001' AS block_name, 4 AS max_row, 6 AS max_seat, 1 AS pos_y
    UNION ALL SELECT '002', 4, 6, 2
    UNION ALL SELECT '003', 4, 6, 3
    UNION ALL SELECT '004', 4, 6, 4
    UNION ALL SELECT '005', 4, 6, 5
    UNION ALL SELECT '006', 4, 6, 6
    UNION ALL SELECT 'L1', 5, 6, 7
    UNION ALL SELECT 'L2', 5, 6, 8
    UNION ALL SELECT 'L3', 5, 6, 9
    UNION ALL SELECT 'R1', 5, 6, 10
    UNION ALL SELECT 'R2', 5, 6, 11
    UNION ALL SELECT 'R3', 5, 6, 12
    UNION ALL SELECT 'B1', 2, 11, 13
    UNION ALL SELECT 'B2', 2, 11, 14
    UNION ALL SELECT 'B3', 2, 11, 15
    UNION ALL SELECT 'B4', 2, 11, 16
    UNION ALL SELECT 'B5', 2, 11, 17
    UNION ALL SELECT 'B6', 2, 11, 18
    UNION ALL SELECT 'B7', 2, 11, 19
    UNION ALL SELECT 'B8', 2, 11, 20
) AS grid
CROSS JOIN (
    SELECT 1 AS row_no
    UNION ALL SELECT 2
    UNION ALL SELECT 3
    UNION ALL SELECT 4
    UNION ALL SELECT 5
) AS seat_rows
CROSS JOIN (
    SELECT 1 AS seat_no
    UNION ALL SELECT 2
    UNION ALL SELECT 3
    UNION ALL SELECT 4
    UNION ALL SELECT 5
    UNION ALL SELECT 6
    UNION ALL SELECT 7
    UNION ALL SELECT 8
    UNION ALL SELECT 9
    UNION ALL SELECT 10
    UNION ALL SELECT 11
) AS seat_numbers
WHERE seat_rows.row_no <= grid.max_row
  AND seat_numbers.seat_no <= grid.max_seat
  -- The existing DEMO-A/B/C seats occupy these visual positions.
  AND NOT (
      grid.block_name IN (
          '001', '002', '003', '004', '005', '006', 'B1', 'B2', 'B3'
      )
      AND seat_rows.row_no = 1
      AND seat_numbers.seat_no BETWEEN 1 AND 6
  )
  AND NOT EXISTS (
      SELECT 1
      FROM Seats existing
      WHERE existing.block = grid.block_name
        AND existing.row_no = seat_rows.row_no
        AND existing.seat_no = seat_numbers.seat_no
  );

INSERT INTO ConcertSeats (concert_id, seat_id, price)
SELECT
    concert.concert_id,
    seat.seat_id,
    CASE
        WHEN seat.block IN ('001', '002', '003') OR seat.block LIKE '%-VIP'
            THEN prices.vip_price
        WHEN seat.block IN ('004', '005', '006') OR seat.block LIKE '%-ORCH'
            THEN prices.orchestra_price
        WHEN seat.block REGEXP '^[LR][1-3]$'
            THEN prices.tribune_price
        ELSE prices.balcony_price
    END
FROM Concerts AS concert
CROSS JOIN Seats AS seat
JOIN (
    SELECT
        '[DEMO] Midnight Skyline Live in Istanbul' AS title,
        2400.00 AS vip_price,
        1450.00 AS orchestra_price,
        1050.00 AS tribune_price,
        850.00 AS balcony_price
    UNION ALL
    SELECT
        '[DEMO] Anatolian Echoes Spring Session',
        1850.00,
        1125.00,
        800.00,
        725.00
    UNION ALL
    SELECT
        '[DEMO] The Neon Atlas Tour',
        2100.00,
        1300.00,
        900.00,
        775.00
) AS prices ON prices.title = concert.title
WHERE concert.status = 'ON_SALE'
  AND (
      seat.block IN (
          '001', '002', '003', '004', '005', '006',
          'L1', 'L2', 'L3', 'R1', 'R2', 'R3',
          'B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'B7', 'B8'
      )
      OR seat.block REGEXP '^DEMO-[ABC]-(VIP|ORCH|BALC)$'
  )
  AND NOT EXISTS (
      SELECT 1
      FROM ConcertSeats existing
      WHERE existing.concert_id = concert.concert_id
        AND existing.seat_id = seat.seat_id
  );

-- Expected after review and execution: 500 mapped arena seats and 500
-- assignments per demo concert. Other test fixtures remain unassigned.
-- Existing assignments and all financial/entry records are untouched.
COMMIT;
