-- Private anomaly evidence. Must not be ingested with ops_olist.

CREATE TABLE IF NOT EXISTS simulator_control.anomaly_events (
    event_id text PRIMARY KEY,
    run_id text NOT NULL,
    sim_date date NOT NULL,
    scenario_code text NOT NULL,
    entity_type text NOT NULL,
    entity_id text NOT NULL,
    related_ids jsonb NOT NULL DEFAULT '{}',
    before_state jsonb NOT NULL,
    after_state jsonb NOT NULL,
    generator_version text NOT NULL,
    created_at timestamptz NOT NULL,

    FOREIGN KEY (run_id) REFERENCES simulator_control.runs (run_id)
);

CREATE INDEX IF NOT EXISTS anomaly_events_run_date_idx
    ON simulator_control.anomaly_events (run_id, sim_date);
