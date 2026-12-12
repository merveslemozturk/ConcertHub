-- ConcertHub | Lab 3 | AID seed data
-- Run once, immediately after 01_schema_ddl.sql on a fresh DEMO database.
-- All people, payments and delivery attempts below are synthetic.
USE concerthub_lab3_test;
SET @base = NOW();
START TRANSACTION;
INSERT INTO Users (user_id,full_name,email,password_hash,role) VALUES
(1,'Demo Admin','admin@example.test','DEMO_ONLY_NOT_A_LOGIN_HASH','ADMIN'),
(2,'Demo Gate','gate@example.test','DEMO_ONLY_NOT_A_LOGIN_HASH','GATE_STAFF'),
(3,'Demo Finance','finance@example.test','DEMO_ONLY_NOT_A_LOGIN_HASH','FINANCE'),
(4,'Demo Gate Two','gate2@example.test','DEMO_ONLY_NOT_A_LOGIN_HASH','GATE_STAFF');
-- The CED must configure valid demo password hashes separately for real login.
INSERT INTO Concerts (concert_id,title,event_datetime,doors_open_time,sales_start,sales_end,status,created_by,created_at) VALUES
(1,'Rock Night',@base - INTERVAL 2 DAY,@base - INTERVAL 2 DAY - INTERVAL 1 HOUR,@base - INTERVAL 30 DAY,@base - INTERVAL 3 DAY,'ON_SALE',1,@base - INTERVAL 31 DAY),
(2,'Jazz Evening',@base - INTERVAL 1 DAY,@base - INTERVAL 1 DAY - INTERVAL 1 HOUR,@base - INTERVAL 30 DAY,@base - INTERVAL 2 DAY,'ON_SALE',1,@base - INTERVAL 31 DAY),
(3,'Acoustic Sessions',@base + INTERVAL 10 DAY,@base + INTERVAL 10 DAY - INTERVAL 1 HOUR,@base - INTERVAL 10 DAY,@base + INTERVAL 9 DAY,'ON_SALE',1,@base - INTERVAL 11 DAY),
(4,'Indie Festival',@base + INTERVAL 4 DAY,@base + INTERVAL 4 DAY - INTERVAL 1 HOUR,@base - INTERVAL 10 DAY,@base + INTERVAL 3 DAY,'ON_SALE',1,@base - INTERVAL 11 DAY);
-- 100 physical seats: two blocks, five curved rows per block, ten seats per row.
INSERT INTO Seats (seat_id,block,row_no,seat_no,pos_x,pos_y,is_active) VALUES
(1,'A',1,1,64,40,TRUE),
(2,'A',1,2,67,44,TRUE),
(3,'A',1,3,70,48,TRUE),
(4,'A',1,4,74,52,TRUE),
(5,'A',1,5,78,55,TRUE),
(6,'A',1,6,83,58,TRUE),
(7,'A',2,1,53,47,TRUE),
(8,'A',2,2,57,52,TRUE),
(9,'A',2,3,61,57,TRUE),
(10,'A',2,4,66,62,TRUE),
(11,'A',2,5,71,66,TRUE),
(12,'A',2,6,77,69,TRUE),
(13,'B',1,1,117,65,TRUE),
(14,'B',1,2,122,64,TRUE),
(15,'B',1,3,127,62,TRUE),
(16,'B',1,4,132,60,TRUE),
(17,'B',1,5,137,58,TRUE),
(18,'B',1,6,142,55,TRUE),
(19,'B',2,1,119,77,TRUE),
(20,'B',2,2,125,76,TRUE),
(21,'B',2,3,132,74,TRUE),
(22,'B',2,4,138,72,TRUE),
(23,'B',2,5,143,69,TRUE),
(24,'B',2,6,149,66,TRUE),
(25,'A',1,7,88,60,TRUE),
(26,'A',1,8,93,62,TRUE),
(27,'A',1,9,98,64,TRUE),
(28,'A',1,10,103,65,TRUE),
(29,'A',2,7,82,72,TRUE),
(30,'A',2,8,88,74,TRUE),
(31,'A',2,9,95,76,TRUE),
(32,'A',2,10,101,77,TRUE),
(33,'A',3,1,42,54,TRUE),
(34,'A',3,2,47,60,TRUE),
(35,'A',3,3,52,66,TRUE),
(36,'A',3,4,57,72,TRUE),
(37,'A',3,5,64,76,TRUE),
(38,'A',3,6,70,80,TRUE),
(39,'A',3,7,77,84,TRUE),
(40,'A',3,8,84,87,TRUE),
(41,'A',3,9,92,89,TRUE),
(42,'A',3,10,99,90,TRUE),
(43,'A',4,1,31,61,TRUE),
(44,'A',4,2,36,69,TRUE),
(45,'A',4,3,42,75,TRUE),
(46,'A',4,4,49,81,TRUE),
(47,'A',4,5,56,87,TRUE),
(48,'A',4,6,64,92,TRUE),
(49,'A',4,7,72,96,TRUE),
(50,'A',4,8,80,99,TRUE),
(51,'A',4,9,89,102,TRUE),
(52,'A',4,10,98,103,TRUE),
(53,'A',5,1,20,68,TRUE),
(54,'A',5,2,26,77,TRUE),
(55,'A',5,3,33,84,TRUE),
(56,'A',5,4,41,91,TRUE),
(57,'A',5,5,49,98,TRUE),
(58,'A',5,6,57,103,TRUE),
(59,'A',5,7,66,108,TRUE),
(60,'A',5,8,76,111,TRUE),
(61,'A',5,9,86,114,TRUE),
(62,'A',5,10,96,116,TRUE),
(63,'B',1,7,146,52,TRUE),
(64,'B',1,8,150,48,TRUE),
(65,'B',1,9,153,44,TRUE),
(66,'B',1,10,156,40,TRUE),
(67,'B',2,7,154,62,TRUE),
(68,'B',2,8,159,57,TRUE),
(69,'B',2,9,163,52,TRUE),
(70,'B',2,10,167,47,TRUE),
(71,'B',3,1,121,90,TRUE),
(72,'B',3,2,128,89,TRUE),
(73,'B',3,3,136,87,TRUE),
(74,'B',3,4,143,84,TRUE),
(75,'B',3,5,150,80,TRUE),
(76,'B',3,6,156,76,TRUE),
(77,'B',3,7,163,72,TRUE),
(78,'B',3,8,168,66,TRUE),
(79,'B',3,9,173,60,TRUE),
(80,'B',3,10,178,54,TRUE),
(81,'B',4,1,122,103,TRUE),
(82,'B',4,2,131,102,TRUE),
(83,'B',4,3,140,99,TRUE),
(84,'B',4,4,148,96,TRUE),
(85,'B',4,5,156,92,TRUE),
(86,'B',4,6,164,87,TRUE),
(87,'B',4,7,171,81,TRUE),
(88,'B',4,8,178,75,TRUE),
(89,'B',4,9,184,69,TRUE),
(90,'B',4,10,189,61,TRUE),
(91,'B',5,1,124,116,TRUE),
(92,'B',5,2,134,114,TRUE),
(93,'B',5,3,144,111,TRUE),
(94,'B',5,4,154,108,TRUE),
(95,'B',5,5,163,103,TRUE),
(96,'B',5,6,171,98,TRUE),
(97,'B',5,7,179,91,TRUE),
(98,'B',5,8,187,84,TRUE),
(99,'B',5,9,194,77,TRUE),
(100,'B',5,10,200,68,TRUE);
-- Preserve legacy concert-seat IDs 1–96 for existing orders, tickets and tests.
INSERT INTO ConcertSeats (concert_seat_id,concert_id,seat_id,price)
SELECT CASE WHEN s.seat_id <= 24 THEN (c.concert_id-1)*24+s.seat_id
            ELSE 96+(c.concert_id-1)*76+(s.seat_id-24) END,
       c.concert_id,s.seat_id, CASE WHEN s.block='A' THEN 800.00 ELSE 500.00 END
FROM Concerts c CROSS JOIN Seats s;

-- Order 1: PAID (concert 1)
SET @oid = '10000000-0000-4000-8000-000000000001';
SET @ordered = @base - INTERVAL 5 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,1,'Demo Customer 01','customer01@example.test','5550100001',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (1,2);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-001',1600,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-001',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000001',@oid,1,CONCAT('CH-',YEAR(@ordered),'-','00001'),SHA2('20000000-0000-4000-8000-000000000001',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (1,'20000000-0000-4000-8000-000000000001',2,'QR',SHA2('20000000-0000-4000-8000-000000000001',256),@base - INTERVAL 2 DAY,'VALID');
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (1,'20000000-0000-4000-8000-000000000001',4,'QR',SHA2('20000000-0000-4000-8000-000000000001',256),@base - INTERVAL 2 DAY + INTERVAL 1 MINUTE,'ALREADY_USED');
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000002',@oid,2,CONCAT('CH-',YEAR(@ordered),'-','00002'),SHA2('20000000-0000-4000-8000-000000000002',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (1,'20000000-0000-4000-8000-000000000002',2,'QR',SHA2('20000000-0000-4000-8000-000000000002',256),@base - INTERVAL 2 DAY,'VALID');
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer01@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100001','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);

-- Order 2: PAID (concert 1)
SET @oid = '10000000-0000-4000-8000-000000000002';
SET @ordered = @base - INTERVAL 5 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,1,'Demo Customer 02','customer02@example.test','5550100002',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (3,4,5);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-002',2400,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-002',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000003',@oid,3,CONCAT('CH-',YEAR(@ordered),'-','00003'),SHA2('20000000-0000-4000-8000-000000000003',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (1,'20000000-0000-4000-8000-000000000003',2,'QR',SHA2('20000000-0000-4000-8000-000000000003',256),@base - INTERVAL 2 DAY,'VALID');
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000004',@oid,4,CONCAT('CH-',YEAR(@ordered),'-','00004'),SHA2('20000000-0000-4000-8000-000000000004',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000005',@oid,5,CONCAT('CH-',YEAR(@ordered),'-','00005'),SHA2('20000000-0000-4000-8000-000000000005',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (1,'20000000-0000-4000-8000-000000000005',2,'QR',SHA2('20000000-0000-4000-8000-000000000005',256),@base - INTERVAL 2 DAY,'VALID');
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer02@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100002','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);

-- Order 3: PAID (concert 1)
SET @oid = '10000000-0000-4000-8000-000000000003';
SET @ordered = @base - INTERVAL 5 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,1,'Demo Customer 03','customer03@example.test','5550100003',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (6);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-003',800,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-003',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000006',@oid,6,CONCAT('CH-',YEAR(@ordered),'-','00006'),SHA2('20000000-0000-4000-8000-000000000006',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (1,'20000000-0000-4000-8000-000000000006',2,'QR',SHA2('20000000-0000-4000-8000-000000000006',256),@base - INTERVAL 2 DAY,'VALID');
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (1,'20000000-0000-4000-8000-000000000006',4,'QR',SHA2('20000000-0000-4000-8000-000000000006',256),@base - INTERVAL 2 DAY + INTERVAL 1 MINUTE,'ALREADY_USED');
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer03@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100003','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);

-- Order 4: PAID (concert 1)
SET @oid = '10000000-0000-4000-8000-000000000004';
SET @ordered = @base - INTERVAL 5 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,1,'Demo Customer 04','customer04@example.test','5550100004',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (13,14);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-004',1000,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-004',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000007',@oid,13,CONCAT('CH-',YEAR(@ordered),'-','00007'),SHA2('20000000-0000-4000-8000-000000000007',256),500,@ordered + INTERVAL 2 MINUTE);
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (1,'20000000-0000-4000-8000-000000000007',2,'QR',SHA2('20000000-0000-4000-8000-000000000007',256),@base - INTERVAL 2 DAY,'VALID');
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000008',@oid,14,CONCAT('CH-',YEAR(@ordered),'-','00008'),SHA2('20000000-0000-4000-8000-000000000008',256),500,@ordered + INTERVAL 2 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer04@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100004','FAILED','Demo delivery failure',@ordered + INTERVAL 2 MINUTE,NULL);

-- Order 5: PAID (concert 1)
SET @oid = '10000000-0000-4000-8000-000000000005';
SET @ordered = @base - INTERVAL 5 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,1,'Demo Customer 05','customer05@example.test','5550100005',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (15,16);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-005',1000,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-005',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000009',@oid,15,CONCAT('CH-',YEAR(@ordered),'-','00009'),SHA2('20000000-0000-4000-8000-000000000009',256),500,@ordered + INTERVAL 2 MINUTE);
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (1,'20000000-0000-4000-8000-000000000009',2,'QR',SHA2('20000000-0000-4000-8000-000000000009',256),@base - INTERVAL 2 DAY,'VALID');
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000010',@oid,16,CONCAT('CH-',YEAR(@ordered),'-','00010'),SHA2('20000000-0000-4000-8000-000000000010',256),500,@ordered + INTERVAL 2 MINUTE);
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (1,'20000000-0000-4000-8000-000000000010',2,'QR',SHA2('20000000-0000-4000-8000-000000000010',256),@base - INTERVAL 2 DAY,'VALID');
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer05@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100005','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);

-- Order 6: PAID (concert 2)
SET @oid = '10000000-0000-4000-8000-000000000006';
SET @ordered = @base - INTERVAL 5 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,2,'Demo Customer 06','customer06@example.test','5550100006',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (25,26);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-006',1600,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-006',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000011',@oid,25,CONCAT('CH-',YEAR(@ordered),'-','00011'),SHA2('20000000-0000-4000-8000-000000000011',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (2,'20000000-0000-4000-8000-000000000011',2,'QR',SHA2('20000000-0000-4000-8000-000000000011',256),@base - INTERVAL 1 DAY,'VALID');
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (2,'20000000-0000-4000-8000-000000000011',4,'QR',SHA2('20000000-0000-4000-8000-000000000011',256),@base - INTERVAL 1 DAY + INTERVAL 1 MINUTE,'ALREADY_USED');
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000012',@oid,26,CONCAT('CH-',YEAR(@ordered),'-','00012'),SHA2('20000000-0000-4000-8000-000000000012',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer06@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100006','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);

-- Order 7: PAID (concert 2)
SET @oid = '10000000-0000-4000-8000-000000000007';
SET @ordered = @base - INTERVAL 5 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,2,'Demo Customer 07','customer07@example.test','5550100007',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (27);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-007',800,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-007',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000013',@oid,27,CONCAT('CH-',YEAR(@ordered),'-','00013'),SHA2('20000000-0000-4000-8000-000000000013',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (2,'20000000-0000-4000-8000-000000000013',2,'QR',SHA2('20000000-0000-4000-8000-000000000013',256),@base - INTERVAL 1 DAY,'VALID');
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer07@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100007','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);

-- Order 8: PAID (concert 2)
SET @oid = '10000000-0000-4000-8000-000000000008';
SET @ordered = @base - INTERVAL 5 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,2,'Demo Customer 08','customer08@example.test','5550100008',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (37,38);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-008',1000,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-008',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000014',@oid,37,CONCAT('CH-',YEAR(@ordered),'-','00014'),SHA2('20000000-0000-4000-8000-000000000014',256),500,@ordered + INTERVAL 2 MINUTE);
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (2,'20000000-0000-4000-8000-000000000014',2,'QR',SHA2('20000000-0000-4000-8000-000000000014',256),@base - INTERVAL 1 DAY,'VALID');
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000015',@oid,38,CONCAT('CH-',YEAR(@ordered),'-','00015'),SHA2('20000000-0000-4000-8000-000000000015',256),500,@ordered + INTERVAL 2 MINUTE);
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES (2,'20000000-0000-4000-8000-000000000015',2,'QR',SHA2('20000000-0000-4000-8000-000000000015',256),@base - INTERVAL 1 DAY,'VALID');
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer08@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100008','FAILED','Demo delivery failure',@ordered + INTERVAL 2 MINUTE,NULL);

-- Order 9: PAID (concert 2)
SET @oid = '10000000-0000-4000-8000-000000000009';
SET @ordered = @base - INTERVAL 5 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,2,'Demo Customer 09','customer09@example.test','5550100009',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (39);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-009',500,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-009',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000016',@oid,39,CONCAT('CH-',YEAR(@ordered),'-','00016'),SHA2('20000000-0000-4000-8000-000000000016',256),500,@ordered + INTERVAL 2 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer09@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100009','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);

-- Order 10: PAID (concert 3)
SET @oid = '10000000-0000-4000-8000-000000000010';
SET @ordered = @base - INTERVAL 1 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,3,'Demo Customer 10','customer10@example.test','5550100010',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (49,50,51);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-010',2400,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-010',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000017',@oid,49,CONCAT('CH-',YEAR(@ordered),'-','00017'),SHA2('20000000-0000-4000-8000-000000000017',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000018',@oid,50,CONCAT('CH-',YEAR(@ordered),'-','00018'),SHA2('20000000-0000-4000-8000-000000000018',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000019',@oid,51,CONCAT('CH-',YEAR(@ordered),'-','00019'),SHA2('20000000-0000-4000-8000-000000000019',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer10@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100010','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);

-- Order 11: REFUNDED (concert 3)
SET @oid = '10000000-0000-4000-8000-000000000011';
SET @ordered = @base - INTERVAL 1 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,3,'Demo Customer 11','customer11@example.test','5550100011',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (52,53);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-011',1600,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-011',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000020',@oid,52,CONCAT('CH-',YEAR(@ordered),'-','00020'),SHA2('20000000-0000-4000-8000-000000000020',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000021',@oid,53,CONCAT('CH-',YEAR(@ordered),'-','00021'),SHA2('20000000-0000-4000-8000-000000000021',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer11@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100011','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO Refunds (payment_id,amount,reason,processed_by,created_at) SELECT payment_id,1600,'CUSTOMER_REQUEST',1,@base FROM Payments WHERE order_id=@oid;
UPDATE Refunds SET status='SUCCESS',external_refund_id='DEMO-REF-011',completed_at=@base WHERE payment_id=(SELECT payment_id FROM Payments WHERE order_id=@oid);

-- Order 12: PAID (concert 3)
SET @oid = '10000000-0000-4000-8000-000000000012';
SET @ordered = @base - INTERVAL 1 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,3,'Demo Customer 12','customer12@example.test','5550100012',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (54,55);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-012',1600,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-012',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000022',@oid,54,CONCAT('CH-',YEAR(@ordered),'-','00022'),SHA2('20000000-0000-4000-8000-000000000022',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000023',@oid,55,CONCAT('CH-',YEAR(@ordered),'-','00023'),SHA2('20000000-0000-4000-8000-000000000023',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer12@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100012','FAILED','Demo delivery failure',@ordered + INTERVAL 2 MINUTE,NULL);

-- Order 13: FAILED (concert 3)
SET @oid = '10000000-0000-4000-8000-000000000013';
SET @ordered = @base - INTERVAL 1 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,3,'Demo Customer 13','customer13@example.test','5550100013',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (61,62);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-013',1000,'TRY',@ordered);
UPDATE Payments SET status='FAILURE',error_code='DEMO_DECLINED',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='FAILED' WHERE order_id=@oid;

-- Order 14: EXPIRED (concert 3)
SET @oid = '10000000-0000-4000-8000-000000000014';
SET @ordered = @base - INTERVAL 2 HOUR;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,3,'Demo Customer 14','customer14@example.test','5550100014',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (63,64);
UPDATE Orders SET status='EXPIRED' WHERE order_id=@oid;

-- Order 15: PENDING (concert 3)
SET @oid = '10000000-0000-4000-8000-000000000015';
SET @ordered = @base;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,3,'Demo Customer 15','customer15@example.test','5550100015',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (65);

-- Order 16: PAID (concert 4)
SET @oid = '10000000-0000-4000-8000-000000000016';
SET @ordered = @base - INTERVAL 1 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,4,'Demo Customer 16','customer16@example.test','5550100016',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (73,74);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-016',1600,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-016',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000024',@oid,73,CONCAT('CH-',YEAR(@ordered),'-','00024'),SHA2('20000000-0000-4000-8000-000000000024',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000025',@oid,74,CONCAT('CH-',YEAR(@ordered),'-','00025'),SHA2('20000000-0000-4000-8000-000000000025',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer16@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100016','FAILED','Demo delivery failure',@ordered + INTERVAL 2 MINUTE,NULL);

-- Order 17: REFUNDED (concert 4)
SET @oid = '10000000-0000-4000-8000-000000000017';
SET @ordered = @base - INTERVAL 1 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,4,'Demo Customer 17','customer17@example.test','5550100017',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (75,76);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-017',1600,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-017',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000026',@oid,75,CONCAT('CH-',YEAR(@ordered),'-','00026'),SHA2('20000000-0000-4000-8000-000000000026',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000027',@oid,76,CONCAT('CH-',YEAR(@ordered),'-','00027'),SHA2('20000000-0000-4000-8000-000000000027',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer17@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100017','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO Refunds (payment_id,amount,reason,processed_by,created_at) SELECT payment_id,800,'CUSTOMER_REQUEST',1,@base FROM Payments WHERE order_id=@oid;
UPDATE Refunds SET status='SUCCESS',external_refund_id='DEMO-REF-017',completed_at=@base WHERE payment_id=(SELECT payment_id FROM Payments WHERE order_id=@oid);

-- Order 18: PAID (concert 4)
SET @oid = '10000000-0000-4000-8000-000000000018';
SET @ordered = @base - INTERVAL 1 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,4,'Demo Customer 18','customer18@example.test','5550100018',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (77,78,79);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-018',2400,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-018',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000028',@oid,77,CONCAT('CH-',YEAR(@ordered),'-','00028'),SHA2('20000000-0000-4000-8000-000000000028',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000029',@oid,78,CONCAT('CH-',YEAR(@ordered),'-','00029'),SHA2('20000000-0000-4000-8000-000000000029',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000030',@oid,79,CONCAT('CH-',YEAR(@ordered),'-','00030'),SHA2('20000000-0000-4000-8000-000000000030',256),800,@ordered + INTERVAL 2 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer18@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100018','PENDING',NULL,@ordered + INTERVAL 2 MINUTE,NULL);

-- Order 19: PAID (concert 4)
SET @oid = '10000000-0000-4000-8000-000000000019';
SET @ordered = @base - INTERVAL 1 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,4,'Demo Customer 19','customer19@example.test','5550100019',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (85);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-019',500,'TRY',@ordered);
UPDATE Payments SET status='SUCCESS',external_payment_id='DEMO-PAY-019',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='PAID' WHERE order_id=@oid;
INSERT INTO Tickets (ticket_id,order_id,concert_seat_id,serial_no,qr_token,price_paid,issued_at) VALUES ('20000000-0000-4000-8000-000000000031',@oid,85,CONCAT('CH-',YEAR(@ordered),'-','00031'),SHA2('20000000-0000-4000-8000-000000000031',256),500,@ordered + INTERVAL 2 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'EMAIL','customer19@example.test','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);
INSERT INTO TicketDeliveries (order_id,channel,destination,status,error_message,created_at,sent_at) VALUES (@oid,'SMS','5550100019','SENT',NULL,@ordered + INTERVAL 2 MINUTE,@ordered + INTERVAL 3 MINUTE);

-- Order 20: FAILED (concert 4)
SET @oid = '10000000-0000-4000-8000-000000000020';
SET @ordered = @base - INTERVAL 1 DAY;
INSERT INTO Orders (order_id,concert_id,customer_name,customer_email,customer_phone,created_at) VALUES (@oid,4,'Demo Customer 20','customer20@example.test','5550100020',@ordered);
UPDATE ConcertSeats SET hold_order_id=@oid WHERE concert_seat_id IN (86,87);
INSERT INTO Payments (order_id,conversation_id,amount,currency,created_at) VALUES (@oid,'DEMO-CONV-020',1000,'TRY',@ordered);
UPDATE Payments SET status='FAILURE',error_code='DEMO_DECLINED',completed_at=@ordered + INTERVAL 1 MINUTE WHERE order_id=@oid;
UPDATE Orders SET status='FAILED' WHERE order_id=@oid;
-- An unknown QR and rejected entry attempts, for analytics.
INSERT INTO ScanLogs (concert_id,ticket_id,scanned_by,input_method,submitted_value,scanned_at,result) VALUES
(1,NULL,2,'QR','DEMO-INVALID',@base - INTERVAL 2 DAY,'INVALID'),
(2,'20000000-0000-4000-8000-000000000001',2,'QR',SHA2('20000000-0000-4000-8000-000000000001',256),@base - INTERVAL 1 DAY,'WRONG_CONCERT'),
(1,'20000000-0000-4000-8000-000000000001',2,'QR',SHA2('20000000-0000-4000-8000-000000000001',256),@base - INTERVAL 2 DAY - INTERVAL 2 HOUR,'TOO_EARLY');
UPDATE Concerts SET status='CLOSED' WHERE concert_id IN (1,2);
COMMIT;
-- Count rows and inspect state after seeding.
SELECT 'Users' AS table_name, COUNT(*) AS row_count FROM Users
UNION ALL SELECT 'Concerts',COUNT(*) FROM Concerts
UNION ALL SELECT 'Seats',COUNT(*) FROM Seats
UNION ALL SELECT 'ConcertSeats',COUNT(*) FROM ConcertSeats
UNION ALL SELECT 'Orders',COUNT(*) FROM Orders
UNION ALL SELECT 'Payments',COUNT(*) FROM Payments
UNION ALL SELECT 'Refunds',COUNT(*) FROM Refunds
UNION ALL SELECT 'Tickets',COUNT(*) FROM Tickets
UNION ALL SELECT 'TicketDeliveries',COUNT(*) FROM TicketDeliveries
UNION ALL SELECT 'ScanLogs',COUNT(*) FROM ScanLogs
UNION ALL SELECT 'DocumentSequences',COUNT(*) FROM DocumentSequences;
SELECT status,COUNT(*) AS orders_count FROM Orders GROUP BY status;
SELECT * FROM v_concert_sales_summary ORDER BY concert_id;
