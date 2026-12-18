-- Additive migration; no existing records are rewritten or deleted.
CREATE INDEX document_revisions_supplier_idx
    ON document_revisions(company, supplier_key);
