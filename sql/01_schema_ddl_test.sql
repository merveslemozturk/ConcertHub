DROP DATABASE IF EXISTS concerthub_lab3_test;
CREATE DATABASE concerthub_lab3_test
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;
USE concerthub_lab3_test;

CREATE TABLE Users (
    user_id        INT UNSIGNED     NOT NULL AUTO_INCREMENT,
    full_name      VARCHAR(100)     NOT NULL,
    email          VARCHAR(150)     NOT NULL,
    password_hash  VARCHAR(255)     NOT NULL,
    role           ENUM('ADMIN','GATE_STAFF','FINANCE') NOT NULL,
    is_active      BOOLEAN          NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMP        NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_users        PRIMARY KEY (user_id),
    CONSTRAINT uq_users_email  UNIQUE (email),
    CONSTRAINT chk_users_email CHECK (email LIKE '%_@_%._%')
) ENGINE = InnoDB;

CREATE TABLE DocumentSequences (
    doc_type  ENUM('RECEIPT','REFUND') NOT NULL,
    seq_year  INT UNSIGNED  NOT NULL,
    last_no   INT UNSIGNED  NOT NULL,

    CONSTRAINT pk_document_sequences PRIMARY KEY (doc_type, seq_year),
    CONSTRAINT chk_document_sequences_no CHECK (last_no >= 1)
) ENGINE = InnoDB;

CREATE TABLE Concerts (
    concert_id             INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    title                  VARCHAR(150)  NOT NULL,
    description            TEXT          NULL,
    event_datetime         DATETIME      NOT NULL,
    doors_open_time        DATETIME      NOT NULL,
    sales_start            DATETIME      NOT NULL,
    sales_end              DATETIME      NOT NULL,
    max_seats_per_order    INT UNSIGNED  NOT NULL DEFAULT 6,
    hold_duration_minutes  INT UNSIGNED  NOT NULL DEFAULT 10,
    refund_policy_text     TEXT          NULL,
    status                 ENUM('DRAFT','ON_SALE','CLOSED','CANCELLED') NOT NULL DEFAULT 'DRAFT',
    created_by             INT UNSIGNED  NOT NULL,
    created_at             TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_concerts PRIMARY KEY (concert_id),
    CONSTRAINT fk_concerts_created_by FOREIGN KEY (created_by)
        REFERENCES Users (user_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_concerts_doors        CHECK (doors_open_time <= event_datetime),
    CONSTRAINT chk_concerts_sales_window CHECK (sales_start < sales_end AND sales_end < event_datetime),
    CONSTRAINT chk_concerts_seat_limit   CHECK (max_seats_per_order BETWEEN 1 AND 6),
    CONSTRAINT chk_concerts_hold_minutes CHECK (hold_duration_minutes BETWEEN 1 AND 60)
) ENGINE = InnoDB;

CREATE TABLE Seats (
    seat_id    INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    block      VARCHAR(20)   NOT NULL,
    row_no     INT UNSIGNED  NOT NULL,
    seat_no    INT UNSIGNED  NOT NULL,
    pos_x      INT           NOT NULL,
    pos_y      INT           NOT NULL,
    is_active  BOOLEAN       NOT NULL DEFAULT TRUE,

    CONSTRAINT pk_seats          PRIMARY KEY (seat_id),
    CONSTRAINT uq_seats_location UNIQUE (block, row_no, seat_no),
    CONSTRAINT chk_seats_numbers CHECK (row_no >= 1 AND seat_no >= 1)
) ENGINE = InnoDB;

CREATE TABLE Orders (
    order_id        CHAR(36)      NOT NULL,
    concert_id      INT UNSIGNED  NOT NULL,
    customer_name   VARCHAR(100)  NOT NULL,
    customer_email  VARCHAR(150)  NOT NULL,
    customer_phone  VARCHAR(20)   NOT NULL,
    status          ENUM('PENDING','PAID','FAILED','EXPIRED','REFUNDED') NOT NULL DEFAULT 'PENDING',
    created_at      TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_concert FOREIGN KEY (concert_id)
        REFERENCES Concerts (concert_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_orders_uuid  CHECK (CHAR_LENGTH(order_id) = 36),
    CONSTRAINT chk_orders_email CHECK (customer_email LIKE '%_@_%._%'),
    CONSTRAINT chk_orders_phone CHECK (customer_phone REGEXP '^[+]?[0-9]{10,15}$'),
    INDEX ix_orders_status_created (status, created_at)
) ENGINE = InnoDB;

CREATE TABLE ConcertSeats (
    concert_seat_id  INT UNSIGNED   NOT NULL AUTO_INCREMENT,
    concert_id       INT UNSIGNED   NOT NULL,
    seat_id          INT UNSIGNED   NOT NULL,
    price            DECIMAL(10,2)  NOT NULL,
    hold_order_id    CHAR(36)       NULL,

    CONSTRAINT pk_concert_seats PRIMARY KEY (concert_seat_id),
    CONSTRAINT uq_concert_seats_pair UNIQUE (concert_id, seat_id),
    CONSTRAINT fk_concert_seats_concert FOREIGN KEY (concert_id)
        REFERENCES Concerts (concert_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_concert_seats_seat FOREIGN KEY (seat_id)
        REFERENCES Seats (seat_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_concert_seats_hold_order FOREIGN KEY (hold_order_id)
        REFERENCES Orders (order_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_concert_seats_price CHECK (price > 0)
) ENGINE = InnoDB;

CREATE TABLE Payments (
    payment_id           INT UNSIGNED   NOT NULL AUTO_INCREMENT,
    order_id             CHAR(36)       NOT NULL,
    external_payment_id  VARCHAR(64)    NULL,
    conversation_id      VARCHAR(64)    NOT NULL,
    amount               DECIMAL(10,2)  NOT NULL,
    currency             CHAR(3)        NOT NULL DEFAULT 'TRY',
    status               ENUM('INITIATED','SUCCESS','FAILURE') NOT NULL DEFAULT 'INITIATED',
    error_code           VARCHAR(50)    NULL,
    receipt_no           VARCHAR(20)    NULL,
    created_at           TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at         DATETIME       NULL,

    CONSTRAINT pk_payments PRIMARY KEY (payment_id),
    CONSTRAINT uq_payments_order        UNIQUE (order_id),
    CONSTRAINT uq_payments_receipt      UNIQUE (receipt_no),
    CONSTRAINT uq_payments_external_id  UNIQUE (external_payment_id),
    CONSTRAINT uq_payments_conversation UNIQUE (conversation_id),
    CONSTRAINT fk_payments_order FOREIGN KEY (order_id)
        REFERENCES Orders (order_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_payments_amount   CHECK (amount > 0),
    CONSTRAINT chk_payments_currency CHECK (currency REGEXP '^[A-Z]{3}$'),
    CONSTRAINT chk_payments_success  CHECK (status <> 'SUCCESS'
                                            OR (external_payment_id IS NOT NULL AND completed_at IS NOT NULL)),
    CONSTRAINT chk_payments_open     CHECK (status <> 'INITIATED' OR completed_at IS NULL),
    CONSTRAINT chk_payments_receipt  CHECK ((status = 'SUCCESS') = (receipt_no IS NOT NULL))
) ENGINE = InnoDB;

CREATE TABLE Refunds (
    refund_id           INT UNSIGNED   NOT NULL AUTO_INCREMENT,
    payment_id          INT UNSIGNED   NOT NULL,
    external_refund_id  VARCHAR(64)    NULL,
    amount              DECIMAL(10,2)  NOT NULL,
    reason              ENUM('CUSTOMER_REQUEST','CONCERT_CANCELLED','LATE_PAYMENT') NOT NULL,
    status              ENUM('INITIATED','SUCCESS','FAILURE') NOT NULL DEFAULT 'INITIATED',
    processed_by        INT UNSIGNED   NOT NULL,
    refund_no           VARCHAR(20)    NULL,
    created_at          TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at        DATETIME       NULL,
    active_payment_key  INT UNSIGNED
        GENERATED ALWAYS AS (IF(status IN ('INITIATED','SUCCESS'), payment_id, NULL)) VIRTUAL,

    CONSTRAINT pk_refunds PRIMARY KEY (refund_id),
    CONSTRAINT uq_refunds_external_id    UNIQUE (external_refund_id),
    CONSTRAINT uq_refunds_active_payment UNIQUE (active_payment_key),
    CONSTRAINT uq_refunds_refund_no      UNIQUE (refund_no),
    CONSTRAINT fk_refunds_payment FOREIGN KEY (payment_id)
        REFERENCES Payments (payment_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_refunds_processed_by FOREIGN KEY (processed_by)
        REFERENCES Users (user_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_refunds_amount  CHECK (amount > 0),
    CONSTRAINT chk_refunds_success CHECK (status <> 'SUCCESS' OR completed_at IS NOT NULL),
    CONSTRAINT chk_refunds_number  CHECK ((status = 'SUCCESS') = (refund_no IS NOT NULL))
) ENGINE = InnoDB;

CREATE TABLE Tickets (
    ticket_id        CHAR(36)       NOT NULL,
    order_id         CHAR(36)       NOT NULL,
    concert_seat_id  INT UNSIGNED   NOT NULL,
    serial_no        VARCHAR(20)    NOT NULL,
    qr_token         CHAR(64)       NOT NULL,
    price_paid       DECIMAL(10,2)  NOT NULL,
    issued_at        TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    voided_at        DATETIME       NULL,
    active_seat_key  INT UNSIGNED
        GENERATED ALWAYS AS (IF(voided_at IS NULL, concert_seat_id, NULL)) VIRTUAL,

    CONSTRAINT pk_tickets PRIMARY KEY (ticket_id),
    CONSTRAINT uq_tickets_serial      UNIQUE (serial_no),
    CONSTRAINT uq_tickets_qr          UNIQUE (qr_token),
    CONSTRAINT uq_tickets_active_seat UNIQUE (active_seat_key),
    CONSTRAINT fk_tickets_order FOREIGN KEY (order_id)
        REFERENCES Orders (order_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_tickets_concert_seat FOREIGN KEY (concert_seat_id)
        REFERENCES ConcertSeats (concert_seat_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_tickets_uuid   CHECK (CHAR_LENGTH(ticket_id) = 36),
    CONSTRAINT chk_tickets_serial CHECK (serial_no REGEXP '^CH-[0-9]{4}-[A-Z0-9]{5}$'),
    CONSTRAINT chk_tickets_qr     CHECK (qr_token REGEXP '^[0-9a-f]{64}$'),
    CONSTRAINT chk_tickets_price  CHECK (price_paid > 0),
    CONSTRAINT chk_tickets_void   CHECK (voided_at IS NULL OR voided_at >= issued_at)
) ENGINE = InnoDB;

CREATE TABLE TicketDeliveries (
    delivery_id    INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    order_id       CHAR(36)      NOT NULL,
    channel        ENUM('EMAIL','SMS') NOT NULL,
    destination    VARCHAR(150)  NOT NULL,
    status         ENUM('PENDING','SENT','FAILED') NOT NULL DEFAULT 'PENDING',
    error_message  VARCHAR(255)  NULL,
    triggered_by   INT UNSIGNED  NULL,
    created_at     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at        DATETIME      NULL,

    CONSTRAINT pk_ticket_deliveries PRIMARY KEY (delivery_id),
    CONSTRAINT fk_ticket_deliveries_order FOREIGN KEY (order_id)
        REFERENCES Orders (order_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_ticket_deliveries_user FOREIGN KEY (triggered_by)
        REFERENCES Users (user_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_deliveries_sent   CHECK (status <> 'SENT' OR sent_at IS NOT NULL),
    CONSTRAINT chk_deliveries_failed CHECK (status <> 'FAILED' OR error_message IS NOT NULL)
) ENGINE = InnoDB;

CREATE TABLE ScanLogs (
    scan_id          INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    concert_id       INT UNSIGNED  NOT NULL,
    ticket_id        CHAR(36)      NULL,
    scanned_by       INT UNSIGNED  NOT NULL,
    input_method     ENUM('QR','SERIAL') NOT NULL,
    submitted_value  VARCHAR(64)   NOT NULL,
    scanned_at       TIMESTAMP(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    result           ENUM('VALID','ALREADY_USED','INVALID','WRONG_CONCERT','TOO_EARLY') NOT NULL,
    valid_ticket_id  CHAR(36)
        GENERATED ALWAYS AS (IF(result = 'VALID', ticket_id, NULL)) VIRTUAL,

    CONSTRAINT pk_scan_logs PRIMARY KEY (scan_id),
    CONSTRAINT uq_scan_logs_valid_ticket UNIQUE (valid_ticket_id),
    CONSTRAINT fk_scan_logs_concert FOREIGN KEY (concert_id)
        REFERENCES Concerts (concert_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_scan_logs_ticket FOREIGN KEY (ticket_id)
        REFERENCES Tickets (ticket_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_scan_logs_user FOREIGN KEY (scanned_by)
        REFERENCES Users (user_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_scan_logs_ticket CHECK (ticket_id IS NOT NULL OR result = 'INVALID')
) ENGINE = InnoDB;

DELIMITER $$

CREATE TRIGGER trg_seats_bi BEFORE INSERT ON Seats
FOR EACH ROW
BEGIN
    IF (SELECT COUNT(*) FROM Seats) >= 500 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Venue capacity is 500 seats';
    END IF;
END$$

CREATE TRIGGER trg_concerts_bi BEFORE INSERT ON Concerts
FOR EACH ROW
BEGIN
    IF NOT EXISTS (SELECT 1 FROM Users
                   WHERE user_id = NEW.created_by AND role = 'ADMIN' AND is_active = TRUE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-12: concerts can only be created by an active ADMIN';
    END IF;
END$$

CREATE TRIGGER trg_concerts_bu BEFORE UPDATE ON Concerts
FOR EACH ROW
BEGIN
    IF OLD.status = 'CANCELLED' AND NEW.status <> 'CANCELLED' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-13: a CANCELLED concert cannot be reopened';
    END IF;
    IF NEW.created_by <> OLD.created_by OR NEW.created_at <> OLD.created_at THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Concert creator and creation time are immutable';
    END IF;
END$$

CREATE TRIGGER trg_concerts_bd BEFORE DELETE ON Concerts
FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM Tickets t
               JOIN ConcertSeats cs ON cs.concert_seat_id = t.concert_seat_id
               WHERE cs.concert_id = OLD.concert_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-13: concert has tickets; set status to CANCELLED instead';
    END IF;
END$$

CREATE TRIGGER trg_orders_bi BEFORE INSERT ON Orders
FOR EACH ROW
BEGIN
    DECLARE v_status VARCHAR(10);
    DECLARE v_start  DATETIME;
    DECLARE v_end    DATETIME;

    IF NEW.created_at IS NULL THEN
        SET NEW.created_at = CURRENT_TIMESTAMP;
    END IF;
    IF NEW.status <> 'PENDING' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-09: a new order must start as PENDING';
    END IF;

    SELECT status, sales_start, sales_end INTO v_status, v_start, v_end
    FROM Concerts WHERE concert_id = NEW.concert_id;

    IF v_status IS NOT NULL
       AND (v_status <> 'ON_SALE' OR NEW.created_at < v_start OR NEW.created_at >= v_end) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-06: concert is not on sale at this time';
    END IF;
END$$

CREATE TRIGGER trg_orders_bu BEFORE UPDATE ON Orders
FOR EACH ROW
BEGIN
    IF NEW.concert_id <> OLD.concert_id OR NEW.created_at <> OLD.created_at THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Order concert and creation time are immutable';
    END IF;

    IF NEW.status <> OLD.status THEN
        IF NOT ((OLD.status = 'PENDING' AND NEW.status IN ('PAID','FAILED','EXPIRED'))
             OR (OLD.status = 'PAID'    AND NEW.status = 'REFUNDED')) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-09: invalid order status transition';
        END IF;

        IF NEW.status = 'PAID' AND NOT EXISTS (
               SELECT 1 FROM Payments WHERE order_id = NEW.order_id AND status = 'SUCCESS') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-05: order cannot be PAID without a SUCCESS payment';
        END IF;

        IF NEW.status = 'REFUNDED' AND NOT EXISTS (
               SELECT 1 FROM Refunds r JOIN Payments p ON p.payment_id = r.payment_id
               WHERE p.order_id = NEW.order_id AND r.status = 'SUCCESS') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-08: order cannot be REFUNDED without a SUCCESS refund';
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_orders_au AFTER UPDATE ON Orders
FOR EACH ROW
BEGIN
    IF NEW.status <> OLD.status AND NEW.status IN ('FAILED','EXPIRED','REFUNDED') THEN
        IF NEW.status = 'REFUNDED' THEN
            UPDATE Tickets SET voided_at = NOW()
            WHERE order_id = NEW.order_id AND voided_at IS NULL;
        END IF;
        UPDATE ConcertSeats SET hold_order_id = NULL
        WHERE hold_order_id = NEW.order_id;
    END IF;
END$$

CREATE TRIGGER trg_concert_seats_bi BEFORE INSERT ON ConcertSeats
FOR EACH ROW
BEGIN
    IF NEW.hold_order_id IS NOT NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'A concert seat must be created without a hold';
    END IF;
END$$

CREATE TRIGGER trg_concert_seats_bu BEFORE UPDATE ON ConcertSeats
FOR EACH ROW
BEGIN
    DECLARE v_order_status  VARCHAR(10);
    DECLARE v_order_concert INT UNSIGNED;
    DECLARE v_max           INT UNSIGNED;
    DECLARE v_count         INT;

    IF NEW.concert_id <> OLD.concert_id OR NEW.seat_id <> OLD.seat_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Concert seat identity (concert_id, seat_id) is immutable';
    END IF;

    IF NEW.price <> OLD.price AND (
           OLD.hold_order_id IS NOT NULL
           OR EXISTS (SELECT 1 FROM Tickets
                      WHERE concert_seat_id = OLD.concert_seat_id AND voided_at IS NULL)) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-14: price of a held or sold seat cannot change';
    END IF;

    IF NEW.hold_order_id IS NOT NULL AND NOT (NEW.hold_order_id <=> OLD.hold_order_id) THEN
        IF OLD.hold_order_id IS NOT NULL THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-01: seat is already held by another order';
        END IF;
        IF EXISTS (SELECT 1 FROM Tickets
                   WHERE concert_seat_id = OLD.concert_seat_id AND voided_at IS NULL) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-01: seat is already sold';
        END IF;
        IF EXISTS (SELECT 1 FROM Seats WHERE seat_id = NEW.seat_id AND is_active = FALSE) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Seat is out of service';
        END IF;

        SELECT status, concert_id INTO v_order_status, v_order_concert
        FROM Orders WHERE order_id = NEW.hold_order_id;

        IF v_order_status IS NOT NULL THEN
            IF v_order_status <> 'PENDING' THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only a PENDING order can hold seats';
            END IF;
            IF v_order_concert <> NEW.concert_id THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Order and seat belong to different concerts';
            END IF;

            SELECT max_seats_per_order INTO v_max FROM Concerts WHERE concert_id = NEW.concert_id;
            SELECT COUNT(*) INTO v_count FROM ConcertSeats WHERE hold_order_id = NEW.hold_order_id;
            IF v_count >= v_max THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-02: seat limit per order exceeded';
            END IF;
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_payments_bi BEFORE INSERT ON Payments
FOR EACH ROW
BEGIN
    DECLARE v_order_status VARCHAR(10);
    DECLARE v_total        DECIMAL(10,2);

    SET NEW.receipt_no = NULL;
    IF NEW.status <> 'INITIATED' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-05: a new payment must start as INITIATED';
    END IF;

    SELECT status INTO v_order_status FROM Orders WHERE order_id = NEW.order_id;
    IF v_order_status IS NOT NULL THEN
        IF v_order_status <> 'PENDING' THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Payment can only be started for a PENDING order';
        END IF;
        SELECT COALESCE(SUM(price), 0) INTO v_total
        FROM ConcertSeats WHERE hold_order_id = NEW.order_id;
        IF v_total = 0 OR NEW.amount <> v_total THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-05: payment amount must equal the held seats total';
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_payments_bu BEFORE UPDATE ON Payments
FOR EACH ROW
BEGIN
    DECLARE v_year INT UNSIGNED;
    DECLARE v_no   INT UNSIGNED;

    SET NEW.receipt_no = OLD.receipt_no;
    IF NEW.order_id <> OLD.order_id OR NEW.amount <> OLD.amount
       OR NEW.currency <> OLD.currency OR NEW.conversation_id <> OLD.conversation_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Payment order, amount, currency and conversation are immutable';
    END IF;
    IF NEW.status <> OLD.status
       AND NOT (OLD.status = 'INITIATED' AND NEW.status IN ('SUCCESS','FAILURE')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Invalid payment status transition';
    END IF;

    IF NEW.status = 'SUCCESS' AND OLD.status <> 'SUCCESS' THEN
        SET v_year = YEAR(COALESCE(NEW.completed_at, NOW()));
        INSERT INTO DocumentSequences (doc_type, seq_year, last_no)
        VALUES ('RECEIPT', v_year, 1)
        ON DUPLICATE KEY UPDATE last_no = last_no + 1;
        SELECT last_no INTO v_no FROM DocumentSequences
        WHERE doc_type = 'RECEIPT' AND seq_year = v_year;
        SET NEW.receipt_no = CONCAT('RCP-', v_year, '-', LPAD(v_no, 6, '0'));
    END IF;
END$$

CREATE TRIGGER trg_payments_bd BEFORE DELETE ON Payments
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Payments are financial records and cannot be deleted';
END$$

CREATE TRIGGER trg_refunds_bi BEFORE INSERT ON Refunds
FOR EACH ROW
BEGIN
    DECLARE v_pay_status     VARCHAR(10);
    DECLARE v_pay_amount     DECIMAL(10,2);
    DECLARE v_order_status   VARCHAR(10);
    DECLARE v_concert_status VARCHAR(10);
    DECLARE v_event          DATETIME;
    DECLARE v_hours          INT;
    DECLARE v_percent        INT;

    SET NEW.refund_no = NULL;
    IF NEW.created_at IS NULL THEN
        SET NEW.created_at = CURRENT_TIMESTAMP;
    END IF;
    IF NEW.status <> 'INITIATED' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'A new refund must start as INITIATED';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM Users
                   WHERE user_id = NEW.processed_by AND role = 'ADMIN' AND is_active = TRUE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-12: refunds can only be processed by an active ADMIN';
    END IF;

    SELECT p.status, p.amount, o.status, c.status, c.event_datetime
      INTO v_pay_status, v_pay_amount, v_order_status, v_concert_status, v_event
    FROM Payments p
    JOIN Orders   o ON o.order_id   = p.order_id
    JOIN Concerts c ON c.concert_id = o.concert_id
    WHERE p.payment_id = NEW.payment_id;

    IF v_pay_status IS NOT NULL THEN
        IF v_pay_status <> 'SUCCESS' THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-08: only a SUCCESS payment can be refunded';
        END IF;

        IF NEW.reason = 'LATE_PAYMENT' THEN
            IF v_order_status NOT IN ('EXPIRED','FAILED') THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'LATE_PAYMENT refund needs an EXPIRED or FAILED order';
            END IF;
            SET v_percent = 100;
        ELSE
            IF v_order_status <> 'PAID' THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-08: only a PAID order can be refunded';
            END IF;
            IF NEW.reason = 'CONCERT_CANCELLED' THEN
                IF v_concert_status <> 'CANCELLED' THEN
                    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-08: concert is not CANCELLED';
                END IF;
                SET v_percent = 100;
            ELSE
                SET v_hours = TIMESTAMPDIFF(HOUR, NEW.created_at, v_event);
                SET v_percent = CASE WHEN v_hours >= 168 THEN 100
                                     WHEN v_hours >= 48  THEN 50
                                     ELSE 0 END;
            END IF;
        END IF;

        IF v_percent = 0 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-08: no refund within 48 hours of the concert';
        END IF;
        IF NEW.amount > ROUND(v_pay_amount * v_percent / 100, 2) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-08: refund amount exceeds the policy limit';
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_refunds_bu BEFORE UPDATE ON Refunds
FOR EACH ROW
BEGIN
    DECLARE v_year INT UNSIGNED;
    DECLARE v_no   INT UNSIGNED;

    SET NEW.refund_no = OLD.refund_no;
    IF NEW.payment_id <> OLD.payment_id OR NEW.amount <> OLD.amount
       OR NEW.reason <> OLD.reason OR NEW.processed_by <> OLD.processed_by THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Refund payment, amount, reason and processor are immutable';
    END IF;
    IF NEW.status <> OLD.status
       AND NOT (OLD.status = 'INITIATED' AND NEW.status IN ('SUCCESS','FAILURE')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Invalid refund status transition';
    END IF;

    IF NEW.status = 'SUCCESS' AND OLD.status <> 'SUCCESS' THEN
        SET v_year = YEAR(COALESCE(NEW.completed_at, NOW()));
        INSERT INTO DocumentSequences (doc_type, seq_year, last_no)
        VALUES ('REFUND', v_year, 1)
        ON DUPLICATE KEY UPDATE last_no = last_no + 1;
        SELECT last_no INTO v_no FROM DocumentSequences
        WHERE doc_type = 'REFUND' AND seq_year = v_year;
        SET NEW.refund_no = CONCAT('RFN-', v_year, '-', LPAD(v_no, 6, '0'));
    END IF;
END$$

CREATE TRIGGER trg_refunds_au AFTER UPDATE ON Refunds
FOR EACH ROW
BEGIN
    IF NEW.status = 'SUCCESS' AND OLD.status <> 'SUCCESS' THEN
        UPDATE Orders o
        JOIN Payments p ON p.order_id = o.order_id
        SET o.status = 'REFUNDED'
        WHERE p.payment_id = NEW.payment_id AND o.status = 'PAID';
    END IF;
END$$

CREATE TRIGGER trg_refunds_bd BEFORE DELETE ON Refunds
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Refunds are financial records and cannot be deleted';
END$$

CREATE TRIGGER trg_tickets_bi BEFORE INSERT ON Tickets
FOR EACH ROW
BEGIN
    DECLARE v_order_status VARCHAR(10);
    DECLARE v_hold         CHAR(36);
    DECLARE v_price        DECIMAL(10,2);

    IF NEW.voided_at IS NOT NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'A new ticket cannot be voided';
    END IF;

    SELECT status INTO v_order_status FROM Orders WHERE order_id = NEW.order_id;
    IF v_order_status IS NOT NULL AND v_order_status <> 'PAID' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-05: tickets can only be issued for a PAID order';
    END IF;

    SELECT hold_order_id, price INTO v_hold, v_price
    FROM ConcertSeats WHERE concert_seat_id = NEW.concert_seat_id;
    IF v_price IS NOT NULL THEN
        IF NOT (v_hold <=> NEW.order_id) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-01: seat is not held by this order';
        END IF;
        IF NEW.price_paid <> v_price THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-14: price_paid must equal the seat price';
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_tickets_bu BEFORE UPDATE ON Tickets
FOR EACH ROW
BEGIN
    IF NEW.order_id <> OLD.order_id OR NEW.concert_seat_id <> OLD.concert_seat_id
       OR NEW.serial_no <> OLD.serial_no OR NEW.qr_token <> OLD.qr_token
       OR NEW.price_paid <> OLD.price_paid OR NEW.issued_at <> OLD.issued_at THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-14: issued ticket data is immutable';
    END IF;
    IF OLD.voided_at IS NOT NULL AND NOT (NEW.voided_at <=> OLD.voided_at) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'A voided ticket cannot be reactivated';
    END IF;
END$$

CREATE TRIGGER trg_tickets_bd BEFORE DELETE ON Tickets
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Tickets cannot be deleted; set voided_at instead';
END$$

CREATE TRIGGER trg_ticket_deliveries_bi BEFORE INSERT ON TicketDeliveries
FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM Orders WHERE order_id = NEW.order_id AND status <> 'PAID') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-15: tickets are delivered only for PAID orders';
    END IF;
    IF NEW.triggered_by IS NOT NULL AND NOT EXISTS (
           SELECT 1 FROM Users
           WHERE user_id = NEW.triggered_by AND role = 'ADMIN' AND is_active = TRUE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-12: only an active ADMIN can resend tickets';
    END IF;
END$$

CREATE TRIGGER trg_scan_logs_bi BEFORE INSERT ON ScanLogs
FOR EACH ROW
BEGIN
    DECLARE v_ticket_concert INT UNSIGNED;
    DECLARE v_voided         DATETIME;
    DECLARE v_doors          DATETIME;

    IF NEW.scanned_at IS NULL THEN
        SET NEW.scanned_at = CURRENT_TIMESTAMP(3);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM Users
                   WHERE user_id = NEW.scanned_by AND role = 'GATE_STAFF' AND is_active = TRUE) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-12: only active GATE_STAFF can scan tickets';
    END IF;

    IF NEW.result = 'VALID' THEN
        SELECT cs.concert_id, t.voided_at INTO v_ticket_concert, v_voided
        FROM Tickets t
        JOIN ConcertSeats cs ON cs.concert_seat_id = t.concert_seat_id
        WHERE t.ticket_id = NEW.ticket_id;

        SELECT doors_open_time INTO v_doors FROM Concerts WHERE concert_id = NEW.concert_id;

        IF v_ticket_concert IS NULL OR v_voided IS NOT NULL THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-10: VALID scan needs an existing, non-voided ticket';
        END IF;
        IF v_ticket_concert <> NEW.concert_id THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-11: ticket belongs to another concert (WRONG_CONCERT)';
        END IF;
        IF NEW.scanned_at < v_doors THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-11: doors are not open yet (TOO_EARLY)';
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_scan_logs_bu BEFORE UPDATE ON ScanLogs
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-10: scan logs are immutable';
END$$

CREATE TRIGGER trg_scan_logs_bd BEFORE DELETE ON ScanLogs
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'BR-10: scan logs are immutable';
END$$

DELIMITER ;

CREATE OR REPLACE VIEW v_concert_seat_status AS
SELECT
    cs.concert_seat_id,
    cs.concert_id,
    cs.seat_id,
    s.block,
    s.row_no,
    s.seat_no,
    s.pos_x,
    s.pos_y,
    cs.price,
    cs.hold_order_id,
    CASE WHEN o.status = 'PENDING'
         THEN o.created_at + INTERVAL c.hold_duration_minutes MINUTE
    END AS hold_expires_at,
    CASE
        WHEN EXISTS (SELECT 1 FROM Tickets t
                     WHERE t.concert_seat_id = cs.concert_seat_id
                       AND t.voided_at IS NULL)   THEN 'SOLD'
        WHEN o.status = 'PAID'                    THEN 'SOLD'
        WHEN o.status = 'PENDING'                 THEN 'HELD'
        WHEN s.is_active = FALSE                  THEN 'BLOCKED'
        ELSE 'AVAILABLE'
    END AS seat_status
FROM ConcertSeats cs
JOIN Seats     s ON s.seat_id    = cs.seat_id
JOIN Concerts  c ON c.concert_id = cs.concert_id
LEFT JOIN Orders o ON o.order_id = cs.hold_order_id;

CREATE OR REPLACE VIEW v_order_summary AS
SELECT
    o.order_id,
    o.concert_id,
    c.title                                              AS concert_title,
    o.customer_name,
    o.customer_email,
    o.status                                             AS order_status,
    o.created_at,
    o.created_at + INTERVAL c.hold_duration_minutes MINUTE AS hold_expires_at,
    COALESCE(tk.ticket_count, hs.held_count, 0)          AS seat_count,
    COALESCE(tk.ticket_total, hs.held_total, 0.00)       AS order_total,
    p.payment_id,
    p.status                                             AS payment_status,
    p.receipt_no,
    COALESCE(rf.refunded_total, 0.00)                    AS refunded_total
FROM Orders o
JOIN Concerts c ON c.concert_id = o.concert_id
LEFT JOIN (SELECT order_id, COUNT(*) AS ticket_count, SUM(price_paid) AS ticket_total
           FROM Tickets GROUP BY order_id) tk
       ON tk.order_id = o.order_id
LEFT JOIN (SELECT hold_order_id, COUNT(*) AS held_count, SUM(price) AS held_total
           FROM ConcertSeats WHERE hold_order_id IS NOT NULL GROUP BY hold_order_id) hs
       ON hs.hold_order_id = o.order_id
LEFT JOIN Payments p ON p.order_id = o.order_id
LEFT JOIN (SELECT payment_id, SUM(amount) AS refunded_total
           FROM Refunds WHERE status = 'SUCCESS' GROUP BY payment_id) rf
       ON rf.payment_id = p.payment_id;

CREATE OR REPLACE VIEW v_refund_eligibility AS
SELECT
    x.*,
    ROUND(x.paid_amount * x.refund_percent / 100, 2) AS eligible_amount
FROM (
    SELECT
        o.order_id,
        p.payment_id,
        c.concert_id,
        c.title                                          AS concert_title,
        c.status                                         AS concert_status,
        c.event_datetime,
        p.amount                                         AS paid_amount,
        TIMESTAMPDIFF(HOUR, NOW(), c.event_datetime)     AS hours_until_event,
        CASE
            WHEN c.status = 'CANCELLED'                                 THEN 100
            WHEN TIMESTAMPDIFF(HOUR, NOW(), c.event_datetime) >= 168    THEN 100
            WHEN TIMESTAMPDIFF(HOUR, NOW(), c.event_datetime) >= 48     THEN 50
            ELSE 0
        END                                              AS refund_percent
    FROM Orders o
    JOIN Payments p ON p.order_id   = o.order_id AND p.status = 'SUCCESS'
    JOIN Concerts c ON c.concert_id = o.concert_id
    WHERE o.status = 'PAID'
) x;

CREATE OR REPLACE VIEW v_concert_sales_summary AS
SELECT
    c.concert_id,
    c.title,
    c.status,
    c.event_datetime,
    COUNT(v.concert_seat_id)                             AS total_seats,
    COALESCE(SUM(v.seat_status = 'SOLD'), 0)             AS sold_seats,
    COALESCE(SUM(v.seat_status = 'HELD'), 0)             AS held_seats,
    COALESCE(SUM(v.seat_status = 'AVAILABLE'), 0)        AS available_seats,
    COALESCE(pay.gross, 0.00)                            AS gross_revenue,
    COALESCE(ref.refunded, 0.00)                         AS refunded_amount,
    COALESCE(pay.gross, 0.00) - COALESCE(ref.refunded, 0.00) AS net_revenue,
    COALESCE(sc.checked_in, 0)                           AS checked_in_count
FROM Concerts c
LEFT JOIN v_concert_seat_status v ON v.concert_id = c.concert_id
LEFT JOIN (SELECT o.concert_id, SUM(p.amount) AS gross
           FROM Payments p JOIN Orders o ON o.order_id = p.order_id
           WHERE p.status = 'SUCCESS'
           GROUP BY o.concert_id) pay
       ON pay.concert_id = c.concert_id
LEFT JOIN (SELECT o.concert_id, SUM(r.amount) AS refunded
           FROM Refunds r
           JOIN Payments p ON p.payment_id = r.payment_id
           JOIN Orders   o ON o.order_id   = p.order_id
           WHERE r.status = 'SUCCESS'
           GROUP BY o.concert_id) ref
       ON ref.concert_id = c.concert_id
LEFT JOIN (SELECT concert_id, COUNT(*) AS checked_in
           FROM ScanLogs WHERE result = 'VALID'
           GROUP BY concert_id) sc
       ON sc.concert_id = c.concert_id
GROUP BY c.concert_id, c.title, c.status, c.event_datetime,
         pay.gross, ref.refunded, sc.checked_in;

CREATE OR REPLACE VIEW v_orders_masked AS
SELECT
    o.order_id,
    o.concert_id,
    CASE
        WHEN LOCATE(' ', TRIM(o.customer_name)) > 0
        THEN CONCAT(LEFT(TRIM(o.customer_name), 1), '*** ',
                    LEFT(SUBSTRING_INDEX(TRIM(o.customer_name), ' ', -1), 1), '***')
        ELSE CONCAT(LEFT(TRIM(o.customer_name), 1), '***')
    END                                                          AS customer_name_masked,
    CONCAT(LEFT(o.customer_email, LEAST(2, LOCATE('@', o.customer_email) - 1)), '***',
           SUBSTRING(o.customer_email, LOCATE('@', o.customer_email))) AS customer_email_masked,
    CONCAT(REPEAT('*', CHAR_LENGTH(o.customer_phone) - 4),
           RIGHT(o.customer_phone, 4))                           AS customer_phone_masked,
    o.status,
    o.created_at
FROM Orders o;

CREATE OR REPLACE VIEW v_ticket_deliveries_masked AS
SELECT
    d.delivery_id,
    d.order_id,
    d.channel,
    CASE d.channel
        WHEN 'EMAIL' THEN CONCAT(LEFT(d.destination, LEAST(2, LOCATE('@', d.destination) - 1)), '***',
                                 SUBSTRING(d.destination, LOCATE('@', d.destination)))
        ELSE CONCAT(REPEAT('*', GREATEST(CHAR_LENGTH(d.destination) - 4, 0)),
                    RIGHT(d.destination, 4))
    END                                                          AS destination_masked,
    d.status,
    d.error_message,
    d.triggered_by,
    d.created_at,
    d.sent_at
FROM TicketDeliveries d;

DELIMITER $$

CREATE PROCEDURE sp_expire_stale_orders()
BEGIN
    UPDATE Orders o
    JOIN Concerts c ON c.concert_id = o.concert_id
    SET o.status = 'EXPIRED'
    WHERE o.status = 'PENDING'
      AND o.created_at + INTERVAL c.hold_duration_minutes MINUTE <= NOW();
END$$

DELIMITER ;

CREATE EVENT ev_expire_stale_orders
    ON SCHEDULE EVERY 1 MINUTE
    DO CALL sp_expire_stale_orders();
