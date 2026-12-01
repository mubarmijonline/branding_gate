-- Manual journal entries (قيود اليومية): George, 2026-12-01.
--
-- Finance writes an entry by hand: a date, a description and two or more
-- lines, each on one account of the tree with a debit or a credit. The lines
-- of an entry balance. An entry is never edited or deleted; a wrong one is
-- reversed by a second entry (reverses_id), once.
--
-- A line on a payment method, a client or a supplier carries that id beside
-- the account it sits under (1101 / 1102, 1103, 2101).
--
-- One-shot. Re-running fails on the existing table, which is safe.

CREATE TABLE journal_entry (
    id INT NOT NULL AUTO_INCREMENT,
    entry_number INT NOT NULL,
    entry_date DATE NOT NULL,
    description VARCHAR(500) DEFAULT NULL,
    reverses_id INT DEFAULT NULL,
    created_by INT DEFAULT NULL,
    created_by_name VARCHAR(150) DEFAULT NULL,
    created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_journal_entry_number (entry_number),
    UNIQUE KEY uq_journal_entry_reverses (reverses_id),
    KEY idx_journal_entry_date (entry_date),
    CONSTRAINT fk_journal_entry_reverses FOREIGN KEY (reverses_id) REFERENCES journal_entry (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE journal_entry_line (
    id INT NOT NULL AUTO_INCREMENT,
    entry_id INT NOT NULL,
    line_no INT NOT NULL,
    account_id INT NOT NULL,
    payment_method_id INT DEFAULT NULL,
    supplier_id INT DEFAULT NULL,
    client_id INT DEFAULT NULL,
    debit DECIMAL(15,2) NOT NULL DEFAULT 0,
    credit DECIMAL(15,2) NOT NULL DEFAULT 0,
    memo VARCHAR(300) DEFAULT NULL,
    PRIMARY KEY (id),
    KEY idx_journal_line_entry (entry_id),
    KEY idx_journal_line_account (account_id),
    KEY idx_journal_line_client (client_id),
    KEY idx_journal_line_supplier (supplier_id),
    CONSTRAINT fk_journal_line_entry FOREIGN KEY (entry_id) REFERENCES journal_entry (id) ON DELETE CASCADE,
    CONSTRAINT fk_journal_line_account FOREIGN KEY (account_id) REFERENCES finance_categories (id),
    CONSTRAINT chk_journal_line_one_side CHECK ((debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
