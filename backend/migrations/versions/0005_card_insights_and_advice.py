"""card insights and advice

Revision ID: 0005
Revises: 0004
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('spend_profiles',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('category', sa.String(length=40), nullable=False),
    sa.Column('monthly_amount', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('monthly_amount > 0', name=op.f('ck_spend_profiles_amount')),
    sa.ForeignKeyConstraint(['category'], ['spend_categories.key'], name=op.f('fk_spend_profiles_category'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_spend_profiles_user_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'category', name=op.f('pk_spend_profiles'))
    )
    op.create_table('card_recommendations',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('rec_type', sa.String(length=10), nullable=False),
    sa.Column('card_product_id', sa.Uuid(), nullable=True),
    sa.Column('rule_version_id', sa.Uuid(), nullable=True),
    sa.Column('confidence', sa.String(length=6), nullable=False),
    sa.Column('yearly_spend', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('current_value', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('threshold', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('net_benefit', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('breakdown', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('basis_hash', sa.String(length=64), nullable=False),
    sa.Column('engine_version', sa.String(length=20), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('dismiss_reason', sa.String(length=200), nullable=True),
    sa.Column('hidden_until', sa.Date(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("confidence IN ('LOW', 'MEDIUM', 'HIGH')", name=op.f('ck_card_recommendations_confidence')),
    sa.CheckConstraint("rec_type = 'NO_CHANGE' OR card_product_id IS NOT NULL", name=op.f('ck_card_recommendations_card')),
    sa.CheckConstraint("rec_type IN ('ADD_CARD', 'NO_CHANGE')", name=op.f('ck_card_recommendations_type')),
    sa.CheckConstraint("status IN ('NEW', 'SAVED', 'DISMISSED', 'OUTDATED')", name=op.f('ck_card_recommendations_status')),
    sa.ForeignKeyConstraint(['card_product_id'], ['card_products.id'], name=op.f('fk_card_recommendations_card_product_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['rule_version_id'], ['card_rule_versions.id'], name=op.f('fk_card_recommendations_rule_version_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_card_recommendations_user_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_card_recommendations'))
    )
    op.create_index('ix_card_recommendations_history', 'card_recommendations', ['user_id', sa.literal_column('id DESC')], unique=False)
    op.create_index('uq_card_recommendations_active', 'card_recommendations', ['user_id'], unique=True, postgresql_where=sa.text("rec_type = 'ADD_CARD' AND status IN ('NEW', 'SAVED')"))


def downgrade() -> None:
    op.drop_index('uq_card_recommendations_active', table_name='card_recommendations', postgresql_where=sa.text("rec_type = 'ADD_CARD' AND status IN ('NEW', 'SAVED')"))
    op.drop_index('ix_card_recommendations_history', table_name='card_recommendations')
    op.drop_table('card_recommendations')
    op.drop_table('spend_profiles')
