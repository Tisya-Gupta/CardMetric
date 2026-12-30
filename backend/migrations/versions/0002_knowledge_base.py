"""knowledge_base

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table('card_issuers',
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('short_code', sa.String(length=30), nullable=False),
    sa.Column('website_url', sa.Text(), nullable=True),
    sa.Column('is_demo', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_card_issuers')),
    sa.UniqueConstraint('name', name=op.f('uq_card_issuers_name')),
    sa.UniqueConstraint('short_code', name=op.f('uq_card_issuers_short_code'))
    )
    op.create_table('spend_categories',
    sa.Column('key', sa.String(length=40), nullable=False),
    sa.Column('label', sa.String(length=60), nullable=False),
    sa.Column('portfolio_group', sa.String(length=20), nullable=False),
    sa.Column('txn_type', sa.String(length=15), server_default='PURCHASE', nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.CheckConstraint("portfolio_group IN ('ONLINE_SHOPPING', 'OFFLINE_SHOPPING', 'DINING', 'TRAVEL', 'ENTERTAINMENT', 'OTHER')", name=op.f('ck_spend_categories_portfolio_group')),
    sa.PrimaryKeyConstraint('key', name=op.f('pk_spend_categories'))
    )
    op.create_table('tax_rates',
    sa.Column('tax_key', sa.String(length=40), nullable=False),
    sa.Column('rate', sa.Numeric(precision=12, scale=6), nullable=False),
    sa.Column('valid_from', sa.Date(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_tax_rates')),
    sa.UniqueConstraint('tax_key', 'valid_from', name=op.f('uq_tax_rates_tax_key_valid_from'))
    )
    op.create_table('card_products',
    sa.Column('issuer_id', sa.Uuid(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('network', sa.String(length=12), nullable=False),
    sa.Column('slug', sa.String(length=80), nullable=False),
    sa.Column('status', sa.String(length=15), server_default='ACTIVE', nullable=False),
    sa.Column('summary', sa.String(length=240), server_default='', nullable=False),
    sa.Column('official_product_url', sa.Text(), nullable=False),
    sa.Column('official_terms_url', sa.Text(), nullable=True),
    sa.Column('is_demo', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("network IN ('VISA', 'MASTERCARD', 'RUPAY', 'AMEX', 'DINERS')", name=op.f('ck_card_products_network')),
    sa.CheckConstraint("status IN ('ACTIVE', 'CLOSED_TO_NEW', 'RETIRED')", name=op.f('ck_card_products_status')),
    sa.ForeignKeyConstraint(['issuer_id'], ['card_issuers.id'], name=op.f('fk_card_products_issuer_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_card_products')),
    sa.UniqueConstraint('issuer_id', 'name', 'network', name=op.f('uq_card_products_issuer_id_name_network')),
    sa.UniqueConstraint('slug', name=op.f('uq_card_products_slug'))
    )
    op.create_index('ix_card_products_name_trgm', 'card_products', ['name'], unique=False, postgresql_using='gin', postgresql_ops={'name': 'gin_trgm_ops'})
    op.create_table('merchants',
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('slug', sa.String(length=80), nullable=False),
    sa.Column('channel', sa.String(length=10), nullable=False),
    sa.Column('primary_domain', sa.Text(), nullable=True),
    sa.Column('default_category', sa.String(length=40), nullable=False),
    sa.Column('is_demo', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("channel IN ('ONLINE', 'OFFLINE', 'BOTH')", name=op.f('ck_merchants_channel')),
    sa.ForeignKeyConstraint(['default_category'], ['spend_categories.key'], name=op.f('fk_merchants_default_category'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_merchants')),
    sa.UniqueConstraint('name', name=op.f('uq_merchants_name')),
    sa.UniqueConstraint('primary_domain', name=op.f('uq_merchants_primary_domain')),
    sa.UniqueConstraint('slug', name=op.f('uq_merchants_slug'))
    )
    op.create_index('ix_merchants_name_trgm', 'merchants', ['name'], unique=False, postgresql_using='gin', postgresql_ops={'name': 'gin_trgm_ops'})
    op.create_table('source_documents',
    sa.Column('issuer_id', sa.Uuid(), nullable=True),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('url', sa.Text(), nullable=False),
    sa.Column('retrieval_method', sa.String(length=15), nullable=False),
    sa.Column('retrieved_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('content_sha256', sa.String(length=64), nullable=False),
    sa.Column('byte_size', sa.Integer(), nullable=False),
    sa.Column('storage_key', sa.String(length=120), nullable=True),
    sa.Column('pages', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('is_demo', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("retrieval_method IN ('UPLOAD', 'MANUAL_TEXT')", name=op.f('ck_source_documents_method')),
    sa.ForeignKeyConstraint(['created_by'], ['admin_users.id'], name=op.f('fk_source_documents_created_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['issuer_id'], ['card_issuers.id'], name=op.f('fk_source_documents_issuer_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_source_documents')),
    sa.UniqueConstraint('content_sha256', name=op.f('uq_source_documents_content_sha256'))
    )
    op.create_table('card_rule_versions',
    sa.Column('card_product_id', sa.Uuid(), nullable=False),
    sa.Column('version_number', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=12), server_default='DRAFT', nullable=False),
    sa.Column('change_reason', sa.String(length=15), nullable=False),
    sa.Column('change_summary', sa.String(length=400), server_default='', nullable=False),
    sa.Column('valid_from', sa.Date(), nullable=True),
    sa.Column('valid_to', sa.Date(), nullable=True),
    sa.Column('valid_period', postgresql.DATERANGE(), sa.Computed("daterange(valid_from, valid_to, '[)')", persisted=True), nullable=False),
    sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('superseded_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('knowledge_period', postgresql.TSTZRANGE(), sa.Computed("tstzrange(published_at, superseded_at, '[)')", persisted=True), nullable=False),
    sa.Column('supersedes_version_id', sa.Uuid(), nullable=True),
    sa.Column('rules_schema_version', sa.Integer(), server_default='1', nullable=False),
    sa.Column('points_expiry_months', sa.Integer(), nullable=True),
    sa.Column('content_hash', sa.String(length=64), nullable=True),
    sa.Column('rejection_reason', sa.Text(), nullable=True),
    sa.Column('created_by', sa.Uuid(), nullable=False),
    sa.Column('reviewed_by', sa.Uuid(), nullable=True),
    sa.Column('published_by', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    postgresql.ExcludeConstraint((sa.column('card_product_id'), '='), (sa.column('valid_period'), '&&'), where=sa.text("status = 'PUBLISHED'"), using='gist', name='no_overlapping_published'),
    sa.CheckConstraint("change_reason IN ('INITIAL', 'ISSUER_CHANGE', 'CORRECTION')", name=op.f('ck_card_rule_versions_change_reason')),
    sa.CheckConstraint("status IN ('DRAFT', 'IN_REVIEW', 'APPROVED', 'PUBLISHED', 'SUPERSEDED')", name=op.f('ck_card_rule_versions_status')),
    sa.CheckConstraint("status NOT IN ('PUBLISHED','SUPERSEDED') OR (valid_from IS NOT NULL AND published_at IS NOT NULL AND content_hash IS NOT NULL AND reviewed_by IS NOT NULL)", name=op.f('ck_card_rule_versions_published_complete')),
    sa.CheckConstraint('reviewed_by IS NULL OR reviewed_by <> created_by', name=op.f('ck_card_rule_versions_maker_checker')),
    sa.CheckConstraint('valid_to IS NULL OR valid_to > valid_from', name=op.f('ck_card_rule_versions_valid_order')),
    sa.ForeignKeyConstraint(['card_product_id'], ['card_products.id'], name=op.f('fk_card_rule_versions_card_product_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['created_by'], ['admin_users.id'], name=op.f('fk_card_rule_versions_created_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['published_by'], ['admin_users.id'], name=op.f('fk_card_rule_versions_published_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['reviewed_by'], ['admin_users.id'], name=op.f('fk_card_rule_versions_reviewed_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['supersedes_version_id'], ['card_rule_versions.id'], name=op.f('fk_card_rule_versions_supersedes_version_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_card_rule_versions')),
    sa.UniqueConstraint('card_product_id', 'version_number', name=op.f('uq_card_rule_versions_card_product_id_version_number'))
    )
    op.create_table('merchant_aliases',
    sa.Column('alias', sa.String(length=100), nullable=False),
    sa.Column('merchant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_merchant_aliases_merchant_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('alias', name=op.f('pk_merchant_aliases'))
    )
    op.create_index(op.f('ix_merchant_aliases_merchant_id'), 'merchant_aliases', ['merchant_id'], unique=False)
    op.create_table('merchant_mcc_evidence',
    sa.Column('merchant_id', sa.Uuid(), nullable=False),
    sa.Column('mcc', sa.String(length=4), nullable=False),
    sa.Column('confidence', sa.String(length=10), nullable=False),
    sa.Column('observed_on', sa.Date(), nullable=False),
    sa.Column('notes', sa.String(length=300), server_default='', nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("confidence IN ('CONFIRMED', 'LIKELY', 'POSSIBLE')", name=op.f('ck_merchant_mcc_evidence_confidence')),
    sa.CheckConstraint("mcc ~ '^[0-9]{4}$'", name=op.f('ck_merchant_mcc_evidence_mcc')),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_merchant_mcc_evidence_merchant_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_merchant_mcc_evidence')),
    sa.UniqueConstraint('merchant_id', 'mcc', name=op.f('uq_merchant_mcc_evidence_merchant_id_mcc'))
    )
    op.create_table('source_citations',
    sa.Column('source_document_id', sa.Uuid(), nullable=False),
    sa.Column('page', sa.Integer(), nullable=False),
    sa.Column('quoted_text', sa.Text(), nullable=False),
    sa.Column('quote_verified', sa.Boolean(), nullable=False),
    sa.Column('reviewer_note', sa.String(length=400), server_default='', nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['created_by'], ['admin_users.id'], name=op.f('fk_source_citations_created_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['source_document_id'], ['source_documents.id'], name=op.f('fk_source_citations_source_document_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_source_citations'))
    )
    op.create_index(op.f('ix_source_citations_source_document_id'), 'source_citations', ['source_document_id'], unique=False)
    op.create_table('user_cards',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('card_product_id', sa.Uuid(), nullable=False),
    sa.Column('nickname', sa.String(length=40), nullable=True),
    sa.Column('statement_day', sa.Integer(), nullable=True),
    sa.Column('added_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('removed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint('statement_day BETWEEN 1 AND 31', name=op.f('ck_user_cards_statement_day')),
    sa.ForeignKeyConstraint(['card_product_id'], ['card_products.id'], name=op.f('fk_user_cards_card_product_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_user_cards_user_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_user_cards'))
    )
    op.create_index('uq_user_cards_active', 'user_cards', ['user_id', 'card_product_id'], unique=True, postgresql_where=sa.text('removed_at IS NULL'))
    op.create_table('card_fee_rules',
    sa.Column('rule_version_id', sa.Uuid(), nullable=False),
    sa.Column('fee_key', sa.String(length=60), nullable=False),
    sa.Column('fee_type', sa.String(length=20), nullable=False),
    sa.Column('amount', sa.Numeric(precision=12, scale=6), nullable=False),
    sa.Column('gst_applicable', sa.Boolean(), nullable=False),
    sa.Column('waiver_annual_spend', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('citation_id', sa.Uuid(), nullable=True),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['citation_id'], ['source_citations.id'], name=op.f('fk_card_fee_rules_citation_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_card_fee_rules_rule_version_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_card_fee_rules')),
    sa.UniqueConstraint('rule_version_id', 'fee_key', name=op.f('uq_card_fee_rules_rule_version_id_fee_key'))
    )
    op.create_table('extraction_candidates',
    sa.Column('source_document_id', sa.Uuid(), nullable=False),
    sa.Column('candidate_type', sa.String(length=20), nullable=False),
    sa.Column('proposed', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('quote', sa.Text(), nullable=False),
    sa.Column('page', sa.Integer(), nullable=False),
    sa.Column('checks', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('triage', sa.String(length=6), nullable=False),
    sa.Column('extractor', sa.String(length=80), nullable=False),
    sa.Column('review_status', sa.String(length=10), server_default='PENDING', nullable=False),
    sa.Column('reviewed_by', sa.Uuid(), nullable=True),
    sa.Column('rule_version_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("review_status IN ('PENDING', 'ACCEPTED', 'REJECTED')", name=op.f('ck_extraction_candidates_review_status')),
    sa.CheckConstraint("triage IN ('GREEN', 'AMBER', 'RED')", name=op.f('ck_extraction_candidates_triage')),
    sa.ForeignKeyConstraint(['reviewed_by'], ['admin_users.id'], name=op.f('fk_extraction_candidates_reviewed_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_extraction_candidates_rule_version_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['source_document_id'], ['source_documents.id'], name=op.f('fk_extraction_candidates_source_document_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_extraction_candidates'))
    )
    op.create_index(op.f('ix_extraction_candidates_source_document_id'), 'extraction_candidates', ['source_document_id'], unique=False)
    op.create_table('redemption_options',
    sa.Column('rule_version_id', sa.Uuid(), nullable=False),
    sa.Column('option_key', sa.String(length=60), nullable=False),
    sa.Column('label', sa.String(length=120), nullable=False),
    sa.Column('channel', sa.String(length=20), nullable=False),
    sa.Column('inr_per_point', sa.Numeric(precision=12, scale=6), nullable=True),
    sa.Column('points_per_target_unit', sa.Numeric(precision=12, scale=6), nullable=True),
    sa.Column('target_unit_value_estimate', sa.Numeric(precision=12, scale=6), nullable=True),
    sa.Column('min_points', sa.Numeric(precision=16, scale=4), nullable=True),
    sa.Column('redemption_fee', sa.Numeric(precision=14, scale=2), server_default='0', nullable=False),
    sa.Column('fee_gst_applicable', sa.Boolean(), nullable=False),
    sa.Column('monthly_cap_points', sa.Numeric(precision=16, scale=4), nullable=True),
    sa.Column('max_share_of_booking', sa.Numeric(precision=12, scale=6), nullable=True),
    sa.Column('is_upper_bound', sa.Boolean(), nullable=False),
    sa.Column('has_conflicting_sources', sa.Boolean(), nullable=False),
    sa.Column('availability', sa.String(length=10), nullable=False),
    sa.Column('restrictions', sa.String(length=400), server_default='', nullable=False),
    sa.Column('citation_id', sa.Uuid(), nullable=True),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['citation_id'], ['source_citations.id'], name=op.f('fk_redemption_options_citation_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_redemption_options_rule_version_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_redemption_options')),
    sa.UniqueConstraint('rule_version_id', 'option_key', name=op.f('uq_redemption_options_rule_version_id_option_key'))
    )
    op.create_table('reward_caps',
    sa.Column('rule_version_id', sa.Uuid(), nullable=False),
    sa.Column('cap_key', sa.String(length=60), nullable=False),
    sa.Column('cap_unit', sa.String(length=10), nullable=False),
    sa.Column('cap_amount', sa.Numeric(precision=16, scale=4), nullable=False),
    sa.Column('period', sa.String(length=20), nullable=False),
    sa.Column('interpretation_note', sa.String(length=300), server_default='', nullable=False),
    sa.Column('citation_id', sa.Uuid(), nullable=True),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['citation_id'], ['source_citations.id'], name=op.f('fk_reward_caps_citation_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_reward_caps_rule_version_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reward_caps')),
    sa.UniqueConstraint('rule_version_id', 'cap_key', name=op.f('uq_reward_caps_rule_version_id_cap_key'))
    )
    op.create_table('rule_sets',
    sa.Column('rule_version_id', sa.Uuid(), nullable=False),
    sa.Column('kind', sa.String(length=10), nullable=False),
    sa.Column('set_key', sa.String(length=60), nullable=False),
    sa.Column('members', postgresql.ARRAY(sa.String(length=80)), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("kind IN ('MERCHANT', 'MCC')", name=op.f('ck_rule_sets_kind')),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_rule_sets_rule_version_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_rule_sets')),
    sa.UniqueConstraint('rule_version_id', 'kind', 'set_key', name=op.f('uq_rule_sets_rule_version_id_kind_set_key'))
    )
    op.create_table('rule_unmodelled_terms',
    sa.Column('rule_version_id', sa.Uuid(), nullable=False),
    sa.Column('description', sa.String(length=400), nullable=False),
    sa.Column('impact', sa.String(length=15), nullable=False),
    sa.Column('citation_id', sa.Uuid(), nullable=True),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['citation_id'], ['source_citations.id'], name=op.f('fk_rule_unmodelled_terms_citation_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_rule_unmodelled_terms_rule_version_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_rule_unmodelled_terms'))
    )
    op.create_index(op.f('ix_rule_unmodelled_terms_rule_version_id'), 'rule_unmodelled_terms', ['rule_version_id'], unique=False)
    op.create_table('source_verifications',
    sa.Column('rule_version_id', sa.Uuid(), nullable=False),
    sa.Column('verified_by', sa.Uuid(), nullable=False),
    sa.Column('verified_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('notes', sa.String(length=400), server_default='', nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_source_verifications_rule_version_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['verified_by'], ['admin_users.id'], name=op.f('fk_source_verifications_verified_by'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_source_verifications'))
    )
    op.create_index(op.f('ix_source_verifications_rule_version_id'), 'source_verifications', ['rule_version_id'], unique=False)
    op.create_table('reward_rules',
    sa.Column('rule_version_id', sa.Uuid(), nullable=False),
    sa.Column('rule_key', sa.String(length=60), nullable=False),
    sa.Column('rule_kind', sa.String(length=10), nullable=False),
    sa.Column('description', sa.String(length=200), nullable=False),
    sa.Column('reward_unit', sa.String(length=25), nullable=True),
    sa.Column('rate', sa.Numeric(precision=12, scale=6), nullable=True),
    sa.Column('rate_basis_amount', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('rate_semantics', sa.String(length=12), nullable=True),
    sa.Column('rounding_method', sa.String(length=20), nullable=True),
    sa.Column('reward_base', sa.String(length=20), nullable=True),
    sa.Column('min_txn_amount', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('per_txn_cap', sa.Numeric(precision=16, scale=4), nullable=True),
    sa.Column('cap_id', sa.Uuid(), nullable=True),
    sa.Column('exclusive_group', sa.String(length=60), nullable=True),
    sa.Column('priority', sa.Integer(), server_default='0', nullable=False),
    sa.Column('posting_lag_days', sa.Integer(), nullable=True),
    sa.Column('refund_method', sa.String(length=15), nullable=True),
    sa.Column('excludes_rule_keys', postgresql.ARRAY(sa.String(length=60)), server_default='{}', nullable=False),
    sa.Column('citation_id', sa.Uuid(), nullable=True),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("rule_kind = 'EXCLUSION' OR (rate IS NOT NULL AND rate_basis_amount > 0)", name=op.f('ck_reward_rules_earn_rate')),
    sa.CheckConstraint("rule_kind IN ('EARN', 'EXCLUSION')", name=op.f('ck_reward_rules_rule_kind')),
    sa.ForeignKeyConstraint(['cap_id'], ['reward_caps.id'], name=op.f('fk_reward_rules_cap_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['citation_id'], ['source_citations.id'], name=op.f('fk_reward_rules_citation_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_reward_rules_rule_version_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reward_rules')),
    sa.UniqueConstraint('rule_version_id', 'rule_key', name=op.f('uq_reward_rules_rule_version_id_rule_key'))
    )
    op.create_table('reward_conditions',
    sa.Column('reward_rule_id', sa.Uuid(), nullable=True),
    sa.Column('fee_rule_id', sa.Uuid(), nullable=True),
    sa.Column('condition_type', sa.String(length=30), nullable=False),
    sa.Column('operator', sa.String(length=12), nullable=False),
    sa.Column('params', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("operator IN ('REQUIRE', 'REQUIRE_NOT')", name=op.f('ck_reward_conditions_operator')),
    sa.CheckConstraint('num_nonnulls(reward_rule_id, fee_rule_id) = 1', name=op.f('ck_reward_conditions_one_owner')),
    sa.ForeignKeyConstraint(['fee_rule_id'], ['card_fee_rules.id'], name=op.f('fk_reward_conditions_fee_rule_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['reward_rule_id'], ['reward_rules.id'], name=op.f('fk_reward_conditions_reward_rule_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reward_conditions'))
    )
    op.create_index(op.f('ix_reward_conditions_fee_rule_id'), 'reward_conditions', ['fee_rule_id'], unique=False)
    op.create_index(op.f('ix_reward_conditions_reward_rule_id'), 'reward_conditions', ['reward_rule_id'], unique=False)

    # Published rules never change. The service enforces this too; these triggers are the last line.
    op.execute("""
        CREATE FUNCTION guard_rule_version() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            lifecycle CONSTANT text[] :=
                ARRAY['status','superseded_at','valid_to','valid_period','knowledge_period'];
        BEGIN
            IF TG_OP = 'DELETE' THEN
                IF OLD.status <> 'DRAFT' THEN
                    RAISE EXCEPTION 'only drafts can be deleted';
                END IF;
                RETURN OLD;
            END IF;
            IF OLD.status IN ('PUBLISHED','SUPERSEDED') THEN
                IF (to_jsonb(NEW) - lifecycle) IS DISTINCT FROM (to_jsonb(OLD) - lifecycle) THEN
                    RAISE EXCEPTION 'published rule version % is immutable', OLD.id;
                END IF;
                IF OLD.valid_to IS NOT NULL AND NEW.valid_to IS DISTINCT FROM OLD.valid_to THEN
                    RAISE EXCEPTION 'valid_to can be set only once';
                END IF;
                IF NEW.status <> OLD.status AND NOT (OLD.status = 'PUBLISHED' AND NEW.status = 'SUPERSEDED') THEN
                    RAISE EXCEPTION 'illegal status change % -> %', OLD.status, NEW.status;
                END IF;
            END IF;
            RETURN NEW;
        END $$
    """)
    op.execute(
        "CREATE TRIGGER rule_version_immutable BEFORE UPDATE OR DELETE ON card_rule_versions "
        "FOR EACH ROW EXECUTE FUNCTION guard_rule_version()"
    )
    op.execute("""
        CREATE FUNCTION guard_rule_content() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            item jsonb := to_jsonb(CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END);
            version uuid := (item ->> 'rule_version_id')::uuid;
            state text;
        BEGIN
            IF TG_TABLE_NAME = 'reward_conditions' THEN
                SELECT rule_version_id INTO version FROM reward_rules WHERE id = (item ->> 'reward_rule_id')::uuid;
                IF version IS NULL THEN
                    SELECT rule_version_id INTO version FROM card_fee_rules WHERE id = (item ->> 'fee_rule_id')::uuid;
                END IF;
            END IF;
            SELECT status INTO state FROM card_rule_versions WHERE id = version;
            -- state is NULL while a deleted draft cascades to its content
            IF state IS NOT NULL AND state <> 'DRAFT' THEN
                RAISE EXCEPTION 'content of a % rule version cannot change', lower(state);
            END IF;
            RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
        END $$
    """)
    for table in (
        "reward_rules", "reward_conditions", "reward_caps", "rule_sets", "card_fee_rules",
        "redemption_options", "rule_unmodelled_terms",
    ):
        op.execute(
            f"CREATE TRIGGER {table}_draft_only BEFORE INSERT OR UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION guard_rule_content()"
        )


def downgrade() -> None:
    op.drop_index(op.f('ix_reward_conditions_reward_rule_id'), table_name='reward_conditions')
    op.drop_index(op.f('ix_reward_conditions_fee_rule_id'), table_name='reward_conditions')
    op.drop_table('reward_conditions')
    op.drop_table('reward_rules')
    op.drop_index(op.f('ix_source_verifications_rule_version_id'), table_name='source_verifications')
    op.drop_table('source_verifications')
    op.drop_index(op.f('ix_rule_unmodelled_terms_rule_version_id'), table_name='rule_unmodelled_terms')
    op.drop_table('rule_unmodelled_terms')
    op.drop_table('rule_sets')
    op.drop_table('reward_caps')
    op.drop_table('redemption_options')
    op.drop_index(op.f('ix_extraction_candidates_source_document_id'), table_name='extraction_candidates')
    op.drop_table('extraction_candidates')
    op.drop_table('card_fee_rules')
    op.drop_index('uq_user_cards_active', table_name='user_cards', postgresql_where=sa.text('removed_at IS NULL'))
    op.drop_table('user_cards')
    op.drop_index(op.f('ix_source_citations_source_document_id'), table_name='source_citations')
    op.drop_table('source_citations')
    op.drop_table('merchant_mcc_evidence')
    op.drop_index(op.f('ix_merchant_aliases_merchant_id'), table_name='merchant_aliases')
    op.drop_table('merchant_aliases')
    op.drop_table('card_rule_versions')
    op.drop_table('source_documents')
    op.drop_index('ix_merchants_name_trgm', table_name='merchants', postgresql_using='gin', postgresql_ops={'name': 'gin_trgm_ops'})
    op.drop_table('merchants')
    op.drop_index('ix_card_products_name_trgm', table_name='card_products', postgresql_using='gin', postgresql_ops={'name': 'gin_trgm_ops'})
    op.drop_table('card_products')
    op.drop_table('tax_rates')
    op.drop_table('spend_categories')
    op.drop_table('card_issuers')
    op.execute('DROP FUNCTION guard_rule_content()')
    op.execute('DROP FUNCTION guard_rule_version()')
