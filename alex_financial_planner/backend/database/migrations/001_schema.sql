-- Enable pgvector extension for semantic search
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Users table (Clerk handles auth, we only store preferences)
CREATE TABLE IF NOT EXISTS users (
    clerk_user_id       VARCHAR(255) PRIMARY KEY,
    display_name        VARCHAR(255) NOT NULL,
    years_until_retirement INTEGER NOT NULL DEFAULT 20,
    target_retirement_income DECIMAL(12, 2) NOT NULL DEFAULT 80000.00,
    asset_class_targets JSONB NOT NULL DEFAULT '{"stocks": 70, "bonds": 20, "real_estate": 5, "commodities": 5}'::jsonb,
    region_targets      JSONB NOT NULL DEFAULT '{"north_america": 60, "europe": 20, "asia": 15, "other": 5}'::jsonb,
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Instruments reference table (ETFs, stocks)
CREATE TABLE IF NOT EXISTS instruments (
    symbol              VARCHAR(20) PRIMARY KEY,
    name                VARCHAR(255) NOT NULL,
    instrument_type     VARCHAR(50) NOT NULL DEFAULT 'etf',
    current_price       DECIMAL(12, 4),
    allocation_regions  JSONB NOT NULL DEFAULT '{}'::jsonb,
    allocation_sectors  JSONB NOT NULL DEFAULT '{}'::jsonb,
    allocation_asset_class JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Investment accounts
CREATE TABLE IF NOT EXISTS accounts (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    clerk_user_id       VARCHAR(255) NOT NULL REFERENCES users(clerk_user_id) ON DELETE CASCADE,
    account_name        VARCHAR(255) NOT NULL,
    account_purpose     TEXT,
    cash_balance        DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    cash_interest       DECIMAL(5, 4) NOT NULL DEFAULT 0.05,
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Holdings within accounts
CREATE TABLE IF NOT EXISTS positions (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    account_id          UUID NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    symbol              VARCHAR(20) NOT NULL REFERENCES instruments(symbol),
    quantity            DECIMAL(16, 6) NOT NULL DEFAULT 0,
    as_of_date          DATE NOT NULL DEFAULT CURRENT_DATE,
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(account_id, symbol)
);

-- Async analysis job tracking
CREATE TABLE IF NOT EXISTS jobs (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    clerk_user_id       VARCHAR(255) NOT NULL REFERENCES users(clerk_user_id) ON DELETE CASCADE,
    job_type            VARCHAR(50) NOT NULL DEFAULT 'portfolio_analysis',
    status              VARCHAR(50) NOT NULL DEFAULT 'pending',
    request_payload     JSONB,
    report_payload      JSONB,
    charts_payload      JSONB,
    retirement_payload  JSONB,
    summary_payload     JSONB,
    error_message       TEXT,
    started_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    completed_at        TIMESTAMP WITH TIME ZONE,
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Knowledge base for research articles (vector search)
CREATE TABLE IF NOT EXISTS knowledge_base (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    content             TEXT NOT NULL,
    topic               VARCHAR(255),
    source_url          TEXT,
    embedding           vector(1536),
    metadata            JSONB DEFAULT '{}'::jsonb,
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_accounts_user ON accounts(clerk_user_id);
CREATE INDEX IF NOT EXISTS idx_positions_account ON positions(account_id);
CREATE INDEX IF NOT EXISTS idx_jobs_user ON jobs(clerk_user_id);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_knowledge_embedding ON knowledge_base USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- Updated_at trigger function
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

DROP TRIGGER IF EXISTS update_users_updated_at ON users;
CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_instruments_updated_at ON instruments;
CREATE TRIGGER update_instruments_updated_at BEFORE UPDATE ON instruments
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_accounts_updated_at ON accounts;
CREATE TRIGGER update_accounts_updated_at BEFORE UPDATE ON accounts
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_positions_updated_at ON positions;
CREATE TRIGGER update_positions_updated_at BEFORE UPDATE ON positions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
