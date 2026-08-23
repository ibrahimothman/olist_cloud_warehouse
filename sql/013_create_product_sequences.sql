CREATE TABLE IF NOT EXISTS simulator_control.product_sequences (
    run_id text NOT NULL,
    product_id text NOT NULL,
    before_date date NOT NULL,
    change_date date NOT NULL,
    before_category text NOT NULL,
    after_category text,
    before_order_id text,
    after_order_id text,
    created_at timestamptz NOT NULL,

    PRIMARY KEY (run_id, product_id),
    FOREIGN KEY (run_id) REFERENCES simulator_control.runs (run_id),
    CONSTRAINT product_sequences_change_after_before
        CHECK (change_date > before_date)
);

CREATE INDEX IF NOT EXISTS product_sequences_run_before_idx
    ON simulator_control.product_sequences (run_id, before_date);

CREATE INDEX IF NOT EXISTS product_sequences_run_change_idx
    ON simulator_control.product_sequences (run_id, change_date);
