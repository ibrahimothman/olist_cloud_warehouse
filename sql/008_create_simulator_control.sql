CREATE SCHEMA IF NOT EXISTS simulator_control;

DROP TABLE IF EXISTS simulator_control.anomaly_events;
DROP TABLE IF EXISTS simulator_control.product_sequences;
DROP TABLE IF EXISTS simulator_control.address_sequences;
DROP TABLE IF EXISTS simulator_control.reserved_repeats;
DROP TABLE IF EXISTS simulator_control.generated_orders;
DROP TABLE IF EXISTS simulator_control.generated_customers;
DROP TABLE IF EXISTS simulator_control.runs;

CREATE TABLE simulator_control.runs (
    run_id text PRIMARY KEY,
    generator_version text NOT NULL,
    start_date date NOT NULL,
    end_date date NOT NULL,
    last_completed_date date,
    status text NOT NULL,
    seed_ref text NOT NULL,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,

    CONSTRAINT runs_status_valid
        CHECK (status IN ('running', 'completed', 'failed')),
    CONSTRAINT runs_dates_valid
        CHECK (end_date >= start_date),
    CONSTRAINT runs_progress_in_range
        CHECK (
            last_completed_date IS NULL
            OR (
                last_completed_date >= start_date
                AND last_completed_date <= end_date
            )
        )
);

CREATE TABLE simulator_control.generated_customers (
    customer_id text PRIMARY KEY,
    run_id text NOT NULL,
    sim_created_date date NOT NULL,
    created_at timestamptz NOT NULL,

    FOREIGN KEY (run_id) REFERENCES simulator_control.runs (run_id)
);

CREATE TABLE simulator_control.generated_orders (
    order_id text PRIMARY KEY,
    run_id text NOT NULL,
    customer_id text NOT NULL,
    sim_created_date date NOT NULL,
    created_at timestamptz NOT NULL,

    FOREIGN KEY (run_id) REFERENCES simulator_control.runs (run_id)
);

CREATE INDEX generated_orders_run_date_idx
    ON simulator_control.generated_orders (run_id, sim_created_date);

CREATE INDEX generated_customers_run_date_idx
    ON simulator_control.generated_customers (run_id, sim_created_date);

CREATE TABLE simulator_control.reserved_repeats (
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

CREATE INDEX reserved_repeats_due_idx
    ON simulator_control.reserved_repeats (run_id, not_before_date)
    WHERE fulfilled_order_id IS NULL;

CREATE TABLE simulator_control.address_sequences (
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

CREATE INDEX address_sequences_run_before_idx
    ON simulator_control.address_sequences (run_id, before_date);

CREATE INDEX address_sequences_run_change_idx
    ON simulator_control.address_sequences (run_id, change_date);

CREATE TABLE simulator_control.product_sequences (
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

CREATE INDEX product_sequences_run_before_idx
    ON simulator_control.product_sequences (run_id, before_date);

CREATE INDEX product_sequences_run_change_idx
    ON simulator_control.product_sequences (run_id, change_date);
