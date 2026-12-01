-- Regular stock moves through Finance (Ahmed, 2026-12-01).
--
-- A movement on a regular (not credit) inventory item is asked for here and
-- waits: stock does not move. When Finance approves, the row of
-- inventory_transactions is written (its trigger moves the stock) and named
-- in transaction_id. Declined or withdrawn, nothing moves.
--
-- One-shot. Re-running fails on the existing table, which is safe.

CREATE TABLE inventory_movement_request (
    id INT NOT NULL AUTO_INCREMENT,
    item_id INT NOT NULL,
    transaction_type VARCHAR(20) NOT NULL,
    quantity DECIMAL(10,2) NOT NULL,
    unit_cost DECIMAL(15,2) NOT NULL DEFAULT 0,
    reference_type VARCHAR(50) DEFAULT NULL,
    reference_id INT DEFAULT NULL,
    lot_code VARCHAR(50) DEFAULT NULL,
    supplier_id INT DEFAULT NULL,
    client_id INT DEFAULT NULL,
    notes TEXT,
    status ENUM('pending', 'approved', 'rejected', 'cancelled') NOT NULL DEFAULT 'pending',
    requested_by INT DEFAULT NULL,
    requested_by_name VARCHAR(150) DEFAULT NULL,
    requested_by_username VARCHAR(100) DEFAULT NULL,
    requested_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
    decided_by INT DEFAULT NULL,
    decided_by_name VARCHAR(150) DEFAULT NULL,
    decided_at TIMESTAMP NULL DEFAULT NULL,
    decision_note VARCHAR(500) DEFAULT NULL,
    transaction_id INT DEFAULT NULL,
    PRIMARY KEY (id),
    KEY idx_movement_request_status (status),
    KEY idx_movement_request_item (item_id),
    CONSTRAINT fk_movement_request_item FOREIGN KEY (item_id) REFERENCES inventory_items (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
