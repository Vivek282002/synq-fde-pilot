-- Company rows are stable lock targets even before the first document arrives.
CREATE TABLE companies (
    company TEXT PRIMARY KEY
);
INSERT INTO companies(company) VALUES ('Alder'), ('Birch');

-- Every distinct accepted document revision, including stale revisions.
CREATE TABLE document_revisions (
    company TEXT NOT NULL REFERENCES companies(company),
    document_id TEXT NOT NULL,
    revision BIGINT NOT NULL CHECK (revision > 0),
    business JSONB NOT NULL,
    supplier_key TEXT,
    PRIMARY KEY (company, document_id, revision)
);

-- The pointer is moved only to a higher revision. Withdrawals have a pointer too.
CREATE TABLE current_documents (
    company TEXT NOT NULL,
    document_id TEXT NOT NULL,
    revision BIGINT NOT NULL,
    PRIMARY KEY (company, document_id),
    FOREIGN KEY (company, document_id, revision)
        REFERENCES document_revisions(company, document_id, revision)
);

-- Accepted event IDs (including stale and duplicate-revision events).
CREATE TABLE feed_events (
    company TEXT NOT NULL REFERENCES companies(company),
    event_id TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('applied', 'stale', 'duplicate_revision')),
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (company, event_id)
);
