-- Incremental: allow two reserved orders per customer, add sequence plans.

ALTER TABLE simulator_control.reserved_repeats
    DROP CONSTRAINT IF EXISTS reserved_repeats_pkey;

ALTER TABLE simulator_control.reserved_repeats
    ADD PRIMARY KEY (run_id, customer_id, not_before_date);

CREATE TABLE IF NOT EXISTS simulator_control.address_sequences (
    run_id text NOT NULL,
    customer_id text NOT NULL,
    before_date date NOT NULL,
    change_date date NOT NULL,
    before_zip_code_prefix text NOT NULL,
    before_city text NOT NULL,
    before_state text NOT NULL,
    after_zip_code_prefix text,
    after_city text,
    after_state text,
    before_order_id text,
    after_order_id text,
    created_at timestamptz NOT NULL,

    PRIMARY KEY (run_id, customer_id),
    FOREIGN KEY (run_id) REFERENCES simulator_control.runs (run_id),
    CONSTRAINT address_sequences_change_after_before
        CHECK (change_date > before_date)
);

CREATE INDEX IF NOT EXISTS address_sequences_run_before_idx
    ON simulator_control.address_sequences (run_id, before_date);

CREATE INDEX IF NOT EXISTS address_sequences_run_change_idx
    ON simulator_control.address_sequences (run_id, change_date);
