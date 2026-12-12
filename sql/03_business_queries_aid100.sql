-- ConcertHub | Lab 3 | AID analytics and concurrency
USE concerthub_lab3_test;

-- Q1: occupancy and available capacity; uses the DD view's SOLD semantics.
SELECT c.concert_id,c.title,COUNT(v.concert_seat_id) AS total_seats,
       SUM(CASE WHEN v.seat_status='SOLD' THEN 1 ELSE 0 END) AS sold_seats,
       SUM(CASE WHEN v.seat_status='AVAILABLE' THEN 1 ELSE 0 END) AS available_seats,
       ROUND(100.0*SUM(CASE WHEN v.seat_status='SOLD' THEN 1 ELSE 0 END)
             /NULLIF(COUNT(v.concert_seat_id),0),2) AS occupancy_pct
FROM Concerts c LEFT JOIN v_concert_seat_status v ON v.concert_id=c.concert_id
GROUP BY c.concert_id,c.title ORDER BY occupancy_pct DESC;

-- Q2: gross collections, refunds and net collections by currency.
-- Separate aggregates avoid multiplying payment amounts by ticket/refund counts.
WITH gross AS (
    SELECT o.concert_id,p.currency,SUM(p.amount) AS gross_amount
    FROM Orders o JOIN Payments p ON p.order_id=o.order_id
    WHERE p.status='SUCCESS' GROUP BY o.concert_id,p.currency
), refunds AS (
    SELECT o.concert_id,p.currency,SUM(r.amount) AS refund_amount
    FROM Refunds r JOIN Payments p ON p.payment_id=r.payment_id
    JOIN Orders o ON o.order_id=p.order_id
    WHERE r.status='SUCCESS' GROUP BY o.concert_id,p.currency
)
SELECT c.title,g.currency,g.gross_amount,COALESCE(r.refund_amount,0) AS refund_amount,
       g.gross_amount-COALESCE(r.refund_amount,0) AS net_collections
FROM gross g JOIN Concerts c ON c.concert_id=g.concert_id
LEFT JOIN refunds r ON r.concert_id=g.concert_id AND r.currency=g.currency
ORDER BY g.currency,net_collections DESC;

-- Q3: rank concerts by non-voided ticket count; ties share a rank.
WITH ticket_counts AS (
    SELECT c.concert_id,c.title,COUNT(t.ticket_id) AS valid_tickets
    FROM Concerts c LEFT JOIN ConcertSeats cs ON cs.concert_id=c.concert_id
    LEFT JOIN Tickets t ON t.concert_seat_id=cs.concert_seat_id AND t.voided_at IS NULL
    GROUP BY c.concert_id,c.title
)
SELECT title,valid_tickets,DENSE_RANK() OVER(ORDER BY valid_tickets DESC) AS sales_rank
FROM ticket_counts ORDER BY sales_rank,concert_id;

-- Q4: entry validation performance and rejected scans.
SELECT c.concert_id,c.title,COUNT(s.scan_id) AS attempts,
       SUM(CASE WHEN s.result='VALID' THEN 1 ELSE 0 END) AS valid_scans,
       SUM(CASE WHEN s.result='ALREADY_USED' THEN 1 ELSE 0 END) AS duplicate_scans,
       SUM(CASE WHEN s.result='INVALID' THEN 1 ELSE 0 END) AS invalid_scans,
       SUM(CASE WHEN s.result='WRONG_CONCERT' THEN 1 ELSE 0 END) AS wrong_concert,
       SUM(CASE WHEN s.result='TOO_EARLY' THEN 1 ELSE 0 END) AS too_early,
       ROUND(100.0*SUM(CASE WHEN s.result='VALID' THEN 1 ELSE 0 END)
             /NULLIF(COUNT(s.scan_id),0),2) AS valid_pct
FROM Concerts c LEFT JOIN ScanLogs s ON s.concert_id=c.concert_id
GROUP BY c.concert_id,c.title ORDER BY c.concert_id;

-- Q5: delivery outcomes by channel; pending attempts remain visible.
SELECT channel,COUNT(*) AS attempts,
       SUM(CASE WHEN status='SENT' THEN 1 ELSE 0 END) AS sent,
       SUM(CASE WHEN status='FAILED' THEN 1 ELSE 0 END) AS failed,
       SUM(CASE WHEN status='PENDING' THEN 1 ELSE 0 END) AS pending,
       ROUND(100.0*SUM(CASE WHEN status='SENT' THEN 1 ELSE 0 END)/COUNT(*),2) AS sent_pct
FROM TicketDeliveries GROUP BY channel ORDER BY channel;

-- Q6: daily collections and cumulative totals (Window Function + CTE).
WITH daily AS (
    SELECT DATE(completed_at) AS payment_day,currency,SUM(amount) AS daily_amount
    FROM Payments WHERE status='SUCCESS' GROUP BY DATE(completed_at),currency
)
SELECT payment_day,currency,daily_amount,
       SUM(daily_amount) OVER(PARTITION BY currency ORDER BY payment_day ROWS UNBOUNDED PRECEDING) AS cumulative_amount
FROM daily ORDER BY currency,payment_day;

-- Read-only checks: each query should return zero rows on consistent seed data.
SELECT concert_seat_id,COUNT(*) AS active_count FROM Tickets
WHERE voided_at IS NULL GROUP BY concert_seat_id HAVING COUNT(*)>1;
SELECT ticket_id,COUNT(*) AS valid_count FROM ScanLogs
WHERE result='VALID' GROUP BY ticket_id HAVING COUNT(*)>1;
SELECT o.order_id FROM Orders o LEFT JOIN Payments p ON p.order_id=o.order_id AND p.status='SUCCESS'
WHERE o.status IN ('PAID','REFUNDED') AND p.payment_id IS NULL;
SELECT p.payment_id FROM Payments p JOIN Refunds r ON r.payment_id=p.payment_id AND r.status='SUCCESS'
GROUP BY p.payment_id,p.amount HAVING SUM(r.amount)>p.amount;

-- BR-01 / BR-17: a concrete two-seat atomic reservation procedure.
-- Call only on a dedicated connection without an already open transaction.
-- Locks seats in ascending PK order. The DDL triggers enforce further rules.
DROP PROCEDURE IF EXISTS sp_aid_hold_two_seats;
DELIMITER $$
CREATE PROCEDURE sp_aid_hold_two_seats(
    IN p_concert INT UNSIGNED, IN p_seat1 INT UNSIGNED, IN p_seat2 INT UNSIGNED,
    IN p_name VARCHAR(100), IN p_email VARCHAR(150), IN p_phone VARCHAR(20),
    OUT p_order CHAR(36)
)
BEGIN
    DECLARE v_first INT UNSIGNED;
    DECLARE v_second INT UNSIGNED;
    DECLARE v_found1 INT UNSIGNED DEFAULT NULL;
    DECLARE v_found2 INT UNSIGNED DEFAULT NULL;
    DECLARE v_hold1 CHAR(36);
    DECLARE v_hold2 CHAR(36);
    DECLARE v_count INT DEFAULT 0;
    DECLARE v_status VARCHAR(10);
    DECLARE v_start DATETIME;
    DECLARE v_end DATETIME;
    DECLARE v_max INT;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_order=NULL;
        RESIGNAL;
    END;
    SET p_order=NULL;
    START TRANSACTION;
    IF p_seat1 IS NULL OR p_seat2 IS NULL OR p_seat1=p_seat2 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Select two different seats';
    END IF;
    SET v_first=LEAST(p_seat1,p_seat2);
    SET v_second=GREATEST(p_seat1,p_seat2);
    -- Lock both exact ConcertSeats records before checking availability.
    SELECT concert_seat_id,hold_order_id INTO v_found1,v_hold1
    FROM ConcertSeats WHERE concert_seat_id=v_first AND concert_id=p_concert FOR UPDATE;
    SELECT concert_seat_id,hold_order_id INTO v_found2,v_hold2
    FROM ConcertSeats WHERE concert_seat_id=v_second AND concert_id=p_concert FOR UPDATE;
    IF v_found1 IS NULL OR v_found2 IS NULL OR v_hold1 IS NOT NULL OR v_hold2 IS NOT NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='BR-17: one or more seats are unavailable';
    END IF;
    SELECT status,sales_start,sales_end,max_seats_per_order INTO v_status,v_start,v_end,v_max
    FROM Concerts WHERE concert_id=p_concert;
    IF v_status IS NULL OR v_status<>'ON_SALE' OR NOW()<v_start OR NOW()>=v_end OR v_max<2 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='BR-02/06: sale or seat limit not satisfied';
    END IF;
    SELECT COUNT(*) INTO v_count FROM v_concert_seat_status
    WHERE concert_id=p_concert AND concert_seat_id IN (v_first,v_second) AND seat_status='AVAILABLE';
    IF v_count<>2 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='BR-17: both seats must be available';
    END IF;
    SET p_order=UUID();
    INSERT INTO Orders(order_id,concert_id,customer_name,customer_email,customer_phone)
    VALUES(p_order,p_concert,p_name,p_email,p_phone);
    UPDATE ConcertSeats SET hold_order_id=p_order WHERE concert_seat_id IN(v_first,v_second) AND hold_order_id IS NULL;
    IF ROW_COUNT()<>2 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='BR-17: incomplete group reservation';
    END IF;
    COMMIT;
END$$
DELIMITER ;

-- TWO-CONNECTION LIVE TEST (run the commented commands manually, not all at once).
-- Seed concert 3: seats 69,70,71 are available. Run soon after seed, within the sales window.
-- First verify availability: SELECT * FROM v_concert_seat_status WHERE concert_seat_id IN (69,70,71);
-- Session A:
-- START TRANSACTION;
-- SELECT concert_seat_id,hold_order_id FROM ConcertSeats WHERE concert_seat_id=69 FOR UPDATE;
-- SET @a=UUID();
-- INSERT INTO Orders(order_id,concert_id,customer_name,customer_email,customer_phone)
-- VALUES(@a,3,'Demo Lock A','locka@example.test','5550109991');
-- UPDATE ConcertSeats SET hold_order_id=@a WHERE concert_seat_id=69;
-- Do NOT commit yet.
-- Session B (different connection):
-- CALL sp_aid_hold_two_seats(3,69,70,'Demo Lock B','lockb@example.test','5550109992',@b);
-- B waits on 69. Now run COMMIT; in Session A.
-- B should fail with 1644 / BR-17; seat 70 should still be AVAILABLE (no partial hold).
-- SELECT concert_seat_id,hold_order_id,seat_status FROM v_concert_seat_status WHERE concert_seat_id IN(69,70,71);
-- Optional successful test (B):
-- CALL sp_aid_hold_two_seats(3,70,71,'Demo Lock C','lockc@example.test','5550109993',@c);
-- SELECT @c; SELECT concert_seat_id,hold_order_id FROM ConcertSeats WHERE concert_seat_id IN(70,71);
-- Cleanup A: UPDATE Orders SET status='EXPIRED' WHERE order_id=@a AND status='PENDING';
-- Cleanup B: UPDATE Orders SET status='EXPIRED' WHERE order_id=@c AND status='PENDING';
