"""purchase comparison

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('calculation_traces',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('engine_version', sa.String(length=20), nullable=False),
    sa.Column('trace_hash', sa.String(length=64), nullable=False),
    sa.Column('trace', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_calculation_traces_user_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_calculation_traces'))
    )
    op.create_index(op.f('ix_calculation_traces_user_id'), 'calculation_traces', ['user_id'], unique=False)
    op.create_table('purchase_scenarios',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('parent_id', sa.Uuid(), nullable=True),
    sa.Column('product', sa.String(length=120), nullable=True),
    sa.Column('merchant_id', sa.Uuid(), nullable=True),
    sa.Column('merchant_name', sa.String(length=100), nullable=False),
    sa.Column('category', sa.String(length=40), nullable=False),
    sa.Column('amount', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('purchase_date', sa.Date(), nullable=False),
    sa.Column('channel', sa.String(length=10), nullable=False),
    sa.Column('payment_mode', sa.String(length=15), nullable=False),
    sa.Column('emi_months', sa.Integer(), nullable=True),
    sa.Column('inputs', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('input_hash', sa.String(length=64), nullable=False),
    sa.Column('engine_version', sa.String(length=20), nullable=False),
    sa.Column('rankings', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('questions', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("channel IN ('ONLINE', 'OFFLINE')", name=op.f('ck_purchase_scenarios_channel')),
    sa.CheckConstraint('amount > 0', name=op.f('ck_purchase_scenarios_amount')),
    sa.ForeignKeyConstraint(['category'], ['spend_categories.key'], name=op.f('fk_purchase_scenarios_category'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_purchase_scenarios_merchant_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['parent_id'], ['purchase_scenarios.id'], name=op.f('fk_purchase_scenarios_parent_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_purchase_scenarios_user_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_purchase_scenarios'))
    )
    op.create_index('ix_purchase_scenarios_history', 'purchase_scenarios', ['user_id', sa.literal_column('id DESC')], unique=False)
    op.create_index(op.f('ix_purchase_scenarios_parent_id'), 'purchase_scenarios', ['parent_id'], unique=False)
    op.create_table('merchant_offers',
    sa.Column('merchant_id', sa.Uuid(), nullable=True),
    sa.Column('title', sa.String(length=120), nullable=False),
    sa.Column('offer_type', sa.String(length=20), nullable=False),
    sa.Column('value_type', sa.String(length=10), nullable=False),
    sa.Column('value', sa.Numeric(precision=12, scale=6), nullable=False),
    sa.Column('max_benefit', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('conditions', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('once_per_card', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('card_rewards_policy', sa.String(length=20), server_default='REWARDS_ON_NET', nullable=False),
    sa.Column('first_day', sa.Date(), nullable=False),
    sa.Column('last_day', sa.Date(), nullable=False),
    sa.Column('posting_lag_days', sa.Integer(), server_default='60', nullable=False),
    sa.Column('status', sa.String(length=10), server_default='DRAFT', nullable=False),
    sa.Column('rejection_reason', sa.Text(), nullable=True),
    sa.Column('citation_id', sa.Uuid(), nullable=True),
    sa.Column('is_demo', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=False),
    sa.Column('reviewed_by', sa.Uuid(), nullable=True),
    sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('withdrawn_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("offer_type IN ('INSTANT_DISCOUNT', 'POSTED_CASHBACK')", name=op.f('ck_merchant_offers_offer_type')),
    sa.CheckConstraint("status <> 'PUBLISHED' OR citation_id IS NOT NULL", name=op.f('ck_merchant_offers_published_has_source')),
    sa.CheckConstraint("status IN ('DRAFT', 'IN_REVIEW', 'PUBLISHED', 'WITHDRAWN')", name=op.f('ck_merchant_offers_status')),
    sa.CheckConstraint("value > 0 AND (value_type = 'FLAT' OR value <= 100)", name=op.f('ck_merchant_offers_value')),
    sa.CheckConstraint("value_type IN ('FLAT', 'PERCENT')", name=op.f('ck_merchant_offers_value_type')),
    sa.CheckConstraint('last_day >= first_day', name=op.f('ck_merchant_offers_dates')),
    sa.CheckConstraint('reviewed_by IS NULL OR reviewed_by <> created_by', name=op.f('ck_merchant_offers_maker_checker')),
    sa.ForeignKeyConstraint(['citation_id'], ['source_citations.id'], name=op.f('fk_merchant_offers_citation_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['created_by'], ['admin_users.id'], name=op.f('fk_merchant_offers_created_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_merchant_offers_merchant_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['reviewed_by'], ['admin_users.id'], name=op.f('fk_merchant_offers_reviewed_by'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_merchant_offers'))
    )
    op.create_index('ix_merchant_offers_lookup', 'merchant_offers', ['merchant_id', 'first_day', 'last_day'], unique=False, postgresql_where=sa.text("status = 'PUBLISHED'"))
    op.create_table('purchase_option_results',
    sa.Column('scenario_id', sa.Uuid(), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('option_key', sa.String(length=400), nullable=False),
    sa.Column('card_product_id', sa.Uuid(), nullable=False),
    sa.Column('user_card_id', sa.Uuid(), nullable=False),
    sa.Column('rule_version_id', sa.Uuid(), nullable=True),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('reason', sa.String(length=40), nullable=True),
    sa.Column('confidence', sa.String(length=6), nullable=True),
    sa.Column('offers', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('amount_payable', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('reward_value', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('effective_cost', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('effective_cost_worst', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('effective_cost_best', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('points', sa.Numeric(precision=16, scale=4), nullable=True),
    sa.Column('trace_id', sa.Uuid(), nullable=True),
    sa.Column('reworded_summary', sa.String(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("status IN ('ELIGIBLE', 'UNCERTAIN', 'UNSUPPORTED', 'INELIGIBLE')", name=op.f('ck_purchase_option_results_status')),
    sa.ForeignKeyConstraint(['card_product_id'], ['card_products.id'], name=op.f('fk_purchase_option_results_card_product_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_purchase_option_results_rule_version_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['scenario_id'], ['purchase_scenarios.id'], name=op.f('fk_purchase_option_results_scenario_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['trace_id'], ['calculation_traces.id'], name=op.f('fk_purchase_option_results_trace_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_card_id'], ['user_cards.id'], name=op.f('fk_purchase_option_results_user_card_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_purchase_option_results')),
    sa.UniqueConstraint('scenario_id', 'position', name=op.f('uq_purchase_option_results_scenario_id_position'))
    )
    op.create_index(op.f('ix_purchase_option_results_user_card_id'), 'purchase_option_results', ['user_card_id'], unique=False)
    op.create_table('reward_valuation_records',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('card_product_id', sa.Uuid(), nullable=False),
    sa.Column('rule_version_id', sa.Uuid(), nullable=False),
    sa.Column('profile', sa.String(length=20), nullable=False),
    sa.Column('option_key', sa.String(length=60), nullable=True),
    sa.Column('points', sa.Numeric(precision=16, scale=4), nullable=False),
    sa.Column('value', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['card_product_id'], ['card_products.id'], name=op.f('fk_reward_valuation_records_card_product_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_reward_valuation_records_rule_version_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_reward_valuation_records_user_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reward_valuation_records'))
    )
    op.create_index(op.f('ix_reward_valuation_records_user_id'), 'reward_valuation_records', ['user_id'], unique=False)
    op.create_table('rule_test_cases',
    sa.Column('rule_version_id', sa.Uuid(), nullable=False),
    sa.Column('case_key', sa.String(length=60), nullable=False),
    sa.Column('description', sa.String(length=200), nullable=False),
    sa.Column('amount', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('merchant_slug', sa.String(length=80), nullable=True),
    sa.Column('category', sa.String(length=60), nullable=False),
    sa.Column('channel', sa.String(length=10), nullable=False),
    sa.Column('txn_type', sa.String(length=15), nullable=False),
    sa.Column('payment_mode', sa.String(length=15), nullable=False),
    sa.Column('mcc', sa.String(length=4), nullable=True),
    sa.Column('facts', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('expected_points', sa.Numeric(precision=16, scale=4), nullable=False),
    sa.Column('expected_cashback', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_rule_test_cases_rule_version_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_rule_test_cases')),
    sa.UniqueConstraint('rule_version_id', 'case_key', name=op.f('uq_rule_test_cases_rule_version_id_case_key'))
    )
    op.create_table('offer_compatibility',
    sa.Column('first_offer_id', sa.Uuid(), nullable=False),
    sa.Column('second_offer_id', sa.Uuid(), nullable=False),
    sa.Column('confirmed_by', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('first_offer_id < second_offer_id', name=op.f('ck_offer_compatibility_ordered')),
    sa.ForeignKeyConstraint(['confirmed_by'], ['admin_users.id'], name=op.f('fk_offer_compatibility_confirmed_by'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['first_offer_id'], ['merchant_offers.id'], name=op.f('fk_offer_compatibility_first_offer_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['second_offer_id'], ['merchant_offers.id'], name=op.f('fk_offer_compatibility_second_offer_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('first_offer_id', 'second_offer_id', name=op.f('pk_offer_compatibility'))
    )
    op.execute(
        "CREATE TRIGGER rule_test_cases_draft_only BEFORE INSERT OR UPDATE OR DELETE ON rule_test_cases "
        "FOR EACH ROW EXECUTE FUNCTION guard_rule_content()"
    )
    op.execute("""
        CREATE FUNCTION guard_offer() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            lifecycle CONSTANT text[] := ARRAY['status','withdrawn_at'];
        BEGIN
            IF OLD.status NOT IN ('PUBLISHED', 'WITHDRAWN') THEN
                RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
            END IF;
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'published offers cannot be deleted';
            END IF;
            IF NEW.status NOT IN ('PUBLISHED', 'WITHDRAWN')
                OR (OLD.status = 'WITHDRAWN' AND NEW.status <> 'WITHDRAWN')
                OR (to_jsonb(NEW) - lifecycle) IS DISTINCT FROM (to_jsonb(OLD) - lifecycle) THEN
                RAISE EXCEPTION 'published offers cannot be changed';
            END IF;
            RETURN NEW;
        END $$
    """)
    op.execute(
        "CREATE TRIGGER offer_immutable BEFORE UPDATE OR DELETE ON merchant_offers "
        "FOR EACH ROW EXECUTE FUNCTION guard_offer()"
    )
    op.execute("""
        CREATE FUNCTION refuse_update() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '% rows are never changed', TG_TABLE_NAME;
        END $$
    """)
    op.execute(
        "CREATE TRIGGER trace_immutable BEFORE UPDATE ON calculation_traces "
        "FOR EACH ROW EXECUTE FUNCTION refuse_update()"
    )


def downgrade() -> None:
    op.drop_table('offer_compatibility')
    op.drop_table('rule_test_cases')
    op.drop_index(op.f('ix_reward_valuation_records_user_id'), table_name='reward_valuation_records')
    op.drop_table('reward_valuation_records')
    op.drop_index(op.f('ix_purchase_option_results_user_card_id'), table_name='purchase_option_results')
    op.drop_table('purchase_option_results')
    op.drop_index('ix_merchant_offers_lookup', table_name='merchant_offers', postgresql_where=sa.text("status = 'PUBLISHED'"))
    op.drop_table('merchant_offers')
    op.drop_index(op.f('ix_purchase_scenarios_parent_id'), table_name='purchase_scenarios')
    op.drop_index('ix_purchase_scenarios_history', table_name='purchase_scenarios')
    op.drop_table('purchase_scenarios')
    op.drop_index(op.f('ix_calculation_traces_user_id'), table_name='calculation_traces')
    op.drop_table('calculation_traces')
    op.execute("DROP FUNCTION guard_offer()")
    op.execute("DROP FUNCTION refuse_update()")
