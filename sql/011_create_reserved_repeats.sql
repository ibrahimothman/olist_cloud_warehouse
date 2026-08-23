-- Incremental add for existing simulator_control schemas.
-- Full baseline seed already creates this table in 008.

CREATE TABLE IF NOT EXISTS simulator_control.reserved_repeats (
    run_id text NOT NULL,
    customer_id text NOT NULL,
    not_before_date date NOT NULL,
    fulfilled_order_id text,
    fulfilled_date date,
    created_at timestamptz NOT NULL,

    PRIMARY KEY (run_id, customer_id, not_before_date),
    FOREIGN KEY (run_id) REFERENCES simulator_control.runs (run_id),
    CONSTRAINT reserved_repeats_fulfillment_complete
        CHECK (
            (fulfilled_order_id IS NULL AND fulfilled_date IS NULL)
            OR (fulfilled_order_id IS NOT NULL AND fulfilled_date IS NOT NULL)
        )
);

CREATE INDEX IF NOT EXISTS reserved_repeats_due_idx
    ON simulator_control.reserved_repeats (run_id, not_before_date)
    WHERE fulfilled_order_id IS NULL;
