-- ConcertHub temporary demo inventory; this is not the final team seed file.
-- Safe to run repeatedly: existing demo concerts, seats, and assignments are kept.
-- DML only. No schema objects, financial records, or scan history are changed.

START TRANSACTION;

SET @demo_admin_id = (
    SELECT user_id
    FROM Users
    WHERE role = 'ADMIN' AND is_active = TRUE
    ORDER BY user_id
    LIMIT 1
);

INSERT INTO Concerts (
    title, description, event_datetime, doors_open_time, sales_start, sales_end,
    max_seats_per_order, hold_duration_minutes, refund_policy_text, status, created_by
)
SELECT
    demo.title,
    demo.description,
    DATE_ADD(NOW(), INTERVAL demo.event_days DAY),
    DATE_SUB(DATE_ADD(NOW(), INTERVAL demo.event_days DAY), INTERVAL 1 HOUR),
    DATE_SUB(NOW(), INTERVAL 1 DAY),
    DATE_SUB(DATE_ADD(NOW(), INTERVAL demo.event_days DAY), INTERVAL 1 DAY),
    6,
    10,
    'Demo policy: refund eligibility follows the configured ConcertHub database rules.',
    'ON_SALE',
    @demo_admin_id
FROM (
    SELECT
        '[DEMO] Midnight Skyline Live in Istanbul' AS title,
        'An atmospheric indie-pop night with a full live band.' AS description,
        45 AS event_days
    UNION ALL
    SELECT
        '[DEMO] Anatolian Echoes Spring Session',
        'Contemporary Anatolian sounds with acoustic and electric sets.',
        74
    UNION ALL
    SELECT
        '[DEMO] The Neon Atlas Tour',
        'A high-energy electronic live show with immersive stage lighting.',
        105
) AS demo
WHERE NOT EXISTS (
    SELECT 1 FROM Concerts existing WHERE existing.title = demo.title
);

INSERT INTO Seats (block, row_no, seat_no, pos_x, pos_y)
SELECT
    blocks.block_name,
    1,
    seat_numbers.seat_no,
    seat_numbers.seat_no,
    blocks.pos_y
FROM (
    SELECT 'DEMO-A-VIP' AS block_name, 1 AS pos_y
    UNION ALL SELECT 'DEMO-A-ORCH', 2
    UNION ALL SELECT 'DEMO-A-BALC', 3
    UNION ALL SELECT 'DEMO-B-VIP', 1
    UNION ALL SELECT 'DEMO-B-ORCH', 2
    UNION ALL SELECT 'DEMO-B-BALC', 3
    UNION ALL SELECT 'DEMO-C-VIP', 1
    UNION ALL SELECT 'DEMO-C-ORCH', 2
    UNION ALL SELECT 'DEMO-C-BALC', 3
) AS blocks
CROSS JOIN (
    SELECT 1 AS seat_no
    UNION ALL SELECT 2
    UNION ALL SELECT 3
    UNION ALL SELECT 4
    UNION ALL SELECT 5
    UNION ALL SELECT 6
) AS seat_numbers
WHERE NOT EXISTS (
    SELECT 1
    FROM Seats existing
    WHERE existing.block = blocks.block_name
      AND existing.row_no = 1
      AND existing.seat_no = seat_numbers.seat_no
);

INSERT INTO ConcertSeats (concert_id, seat_id, price)
SELECT concert.concert_id, seat.seat_id, assignment.price
FROM (
    SELECT '[DEMO] Midnight Skyline Live in Istanbul' AS title,
           'DEMO-A-VIP' AS block_name, 2400.00 AS price
    UNION ALL SELECT '[DEMO] Midnight Skyline Live in Istanbul', 'DEMO-A-ORCH', 1450.00
    UNION ALL SELECT '[DEMO] Midnight Skyline Live in Istanbul', 'DEMO-A-BALC', 850.00
    UNION ALL SELECT '[DEMO] Anatolian Echoes Spring Session', 'DEMO-B-VIP', 1850.00
    UNION ALL SELECT '[DEMO] Anatolian Echoes Spring Session', 'DEMO-B-ORCH', 1125.00
    UNION ALL SELECT '[DEMO] Anatolian Echoes Spring Session', 'DEMO-B-BALC', 725.00
    UNION ALL SELECT '[DEMO] The Neon Atlas Tour', 'DEMO-C-VIP', 2100.00
    UNION ALL SELECT '[DEMO] The Neon Atlas Tour', 'DEMO-C-ORCH', 1300.00
    UNION ALL SELECT '[DEMO] The Neon Atlas Tour', 'DEMO-C-BALC', 775.00
) AS assignment
JOIN Concerts concert ON concert.title = assignment.title
JOIN Seats seat ON seat.block = assignment.block_name
WHERE NOT EXISTS (
    SELECT 1
    FROM ConcertSeats existing
    WHERE existing.concert_id = concert.concert_id
      AND existing.seat_id = seat.seat_id
);

COMMIT;
