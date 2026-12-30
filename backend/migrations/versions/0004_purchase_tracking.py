"""purchase tracking

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('user_transactions',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('user_card_id', sa.Uuid(), nullable=False),
    sa.Column('client_key', sa.Uuid(), nullable=False),
    sa.Column('scenario_id', sa.Uuid(), nullable=True),
    sa.Column('offer_ids', postgresql.ARRAY(sa.Uuid()), nullable=False),
    sa.Column('product', sa.String(length=120), nullable=True),
    sa.Column('merchant_id', sa.Uuid(), nullable=True),
    sa.Column('merchant_name', sa.String(length=100), nullable=False),
    sa.Column('category', sa.String(length=40), nullable=False),
    sa.Column('transaction_date', sa.Date(), nullable=False),
    sa.Column('amount_charged', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('original_price', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('channel', sa.String(length=10), nullable=False),
    sa.Column('payment_mode', sa.String(length=15), nullable=False),
    sa.Column('emi_months', sa.Integer(), nullable=True),
    sa.Column('reported_mcc', sa.String(length=4), nullable=True),
    sa.Column('note', sa.String(length=500), nullable=True),
    sa.Column('facts', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('stated_usage', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('replies', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('reminded_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("channel IN ('ONLINE', 'OFFLINE')", name=op.f('ck_user_transactions_channel')),
    sa.CheckConstraint("reported_mcc ~ '^[0-9]{4}$'", name=op.f('ck_user_transactions_mcc')),
    sa.CheckConstraint('amount_charged > 0', name=op.f('ck_user_transactions_amount')),
    sa.CheckConstraint('original_price IS NULL OR original_price >= amount_charged', name=op.f('ck_user_transactions_original_price')),
    sa.ForeignKeyConstraint(['category'], ['spend_categories.key'], name=op.f('fk_user_transactions_category'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['merchant_id'], ['merchants.id'], name=op.f('fk_user_transactions_merchant_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['scenario_id'], ['purchase_scenarios.id'], name=op.f('fk_user_transactions_scenario_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_card_id'], ['user_cards.id'], name=op.f('fk_user_transactions_user_card_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_user_transactions_user_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_user_transactions')),
    sa.UniqueConstraint('user_id', 'client_key', name=op.f('uq_user_transactions_user_id_client_key'))
    )
    op.create_index('ix_user_transactions_card', 'user_transactions', ['user_card_id', 'transaction_date'], unique=False)
    op.create_index('ix_user_transactions_history', 'user_transactions', ['user_id', sa.literal_column('transaction_date DESC'), sa.literal_column('id DESC')], unique=False)
    op.create_index(op.f('ix_user_transactions_scenario_id'), 'user_transactions', ['scenario_id'], unique=False)
    op.create_table('actual_rewards',
    sa.Column('transaction_id', sa.Uuid(), nullable=False),
    sa.Column('reward_unit', sa.String(length=25), nullable=False),
    sa.Column('quantity', sa.Numeric(precision=16, scale=4), nullable=False),
    sa.Column('credited_on', sa.Date(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['transaction_id'], ['user_transactions.id'], name=op.f('fk_actual_rewards_transaction_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_actual_rewards'))
    )
    op.create_index(op.f('ix_actual_rewards_transaction_id'), 'actual_rewards', ['transaction_id'], unique=False)
    op.create_table('reward_predictions',
    sa.Column('transaction_id', sa.Uuid(), nullable=False),
    sa.Column('sequence', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=30), nullable=False),
    sa.Column('rule_version_id', sa.Uuid(), nullable=False),
    sa.Column('reward_unit', sa.String(length=25), nullable=False),
    sa.Column('expected', sa.Numeric(precision=16, scale=4), nullable=False),
    sa.Column('worst', sa.Numeric(precision=16, scale=4), nullable=False),
    sa.Column('best', sa.Numeric(precision=16, scale=4), nullable=False),
    sa.Column('reward_value', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('components', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('expected_post_by', sa.Date(), nullable=False),
    sa.Column('trace_id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("kind IN ('AT_RECOMMENDATION', 'AT_TRANSACTION', 'REVISED_FACTS', 'REVISED_CAP_ALLOCATION', 'REVISED_ADJUSTMENT', 'REVISED_RULE_CORRECTION')", name=op.f('ck_reward_predictions_kind')),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_reward_predictions_rule_version_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['trace_id'], ['calculation_traces.id'], name=op.f('fk_reward_predictions_trace_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['transaction_id'], ['user_transactions.id'], name=op.f('fk_reward_predictions_transaction_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reward_predictions')),
    sa.UniqueConstraint('transaction_id', 'sequence', name=op.f('uq_reward_predictions_transaction_id_sequence'))
    )
    op.create_table('transaction_adjustments',
    sa.Column('transaction_id', sa.Uuid(), nullable=False),
    sa.Column('adjustment_type', sa.String(length=12), nullable=False),
    sa.Column('amount', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('adjustment_date', sa.Date(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("adjustment_type IN ('REFUND', 'REVERSAL', 'CHARGEBACK')", name=op.f('ck_transaction_adjustments_type')),
    sa.CheckConstraint('amount > 0', name=op.f('ck_transaction_adjustments_amount')),
    sa.ForeignKeyConstraint(['transaction_id'], ['user_transactions.id'], name=op.f('fk_transaction_adjustments_transaction_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_transaction_adjustments'))
    )
    op.create_index(op.f('ix_transaction_adjustments_transaction_id'), 'transaction_adjustments', ['transaction_id'], unique=False)
    op.create_table('reward_reconciliations',
    sa.Column('transaction_id', sa.Uuid(), nullable=False),
    sa.Column('prediction_id', sa.Uuid(), nullable=True),
    sa.Column('sequence', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=25), nullable=False),
    sa.Column('confidence', sa.String(length=10), nullable=False),
    sa.Column('causes', postgresql.ARRAY(sa.String(length=40)), nullable=False),
    sa.Column('expected', sa.Numeric(precision=16, scale=4), nullable=True),
    sa.Column('actual', sa.Numeric(precision=16, scale=4), nullable=True),
    sa.Column('report', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('engine_version', sa.String(length=20), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("status IN ('AWAITING_REWARDS', 'MATCHED', 'EXPLAINED_DIFFERENCE', 'NEEDS_INVESTIGATION', 'INSUFFICIENT_INFORMATION', 'INVALIDATED_BY_REFUND')", name=op.f('ck_reward_reconciliations_status')),
    sa.ForeignKeyConstraint(['prediction_id'], ['reward_predictions.id'], name=op.f('fk_reward_reconciliations_prediction_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['transaction_id'], ['user_transactions.id'], name=op.f('fk_reward_reconciliations_transaction_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reward_reconciliations')),
    sa.UniqueConstraint('transaction_id', 'sequence', name=op.f('uq_reward_reconciliations_transaction_id_sequence'))
    )
    op.create_index(op.f('ix_reward_reconciliations_prediction_id'), 'reward_reconciliations', ['prediction_id'], unique=False)
    for table in ("reward_predictions", "reward_reconciliations"):
        op.execute(
            f"CREATE TRIGGER {table}_immutable BEFORE UPDATE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION refuse_update()"
        )


def downgrade() -> None:
    op.drop_index(op.f('ix_reward_reconciliations_prediction_id'), table_name='reward_reconciliations')
    op.drop_table('reward_reconciliations')
    op.drop_index(op.f('ix_transaction_adjustments_transaction_id'), table_name='transaction_adjustments')
    op.drop_table('transaction_adjustments')
    op.drop_table('reward_predictions')
    op.drop_index(op.f('ix_actual_rewards_transaction_id'), table_name='actual_rewards')
    op.drop_table('actual_rewards')
    op.drop_index(op.f('ix_user_transactions_scenario_id'), table_name='user_transactions')
    op.drop_index('ix_user_transactions_history', table_name='user_transactions')
    op.drop_index('ix_user_transactions_card', table_name='user_transactions')
    op.drop_table('user_transactions')
