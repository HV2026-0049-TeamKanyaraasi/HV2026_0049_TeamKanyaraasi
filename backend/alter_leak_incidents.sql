ALTER TABLE leak_incidents ADD COLUMN IF NOT EXISTS report_source VARCHAR;
ALTER TABLE leak_incidents ADD COLUMN IF NOT EXISTS photo_reference VARCHAR;
ALTER TABLE leak_incidents ADD COLUMN IF NOT EXISTS user_description TEXT;
ALTER TABLE leak_incidents ADD COLUMN IF NOT EXISTS cv_classification VARCHAR;
ALTER TABLE leak_incidents ADD COLUMN IF NOT EXISTS cv_confidence FLOAT;
