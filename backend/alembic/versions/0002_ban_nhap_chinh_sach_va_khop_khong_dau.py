"""ban nhap chinh sach (D3 = c) va khop khong dau (D2 = g)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0002'
down_revision: Union[str, None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('policies', sa.Column('is_draft', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.create_index('ix_policies_mot_ban_nhap', 'policies', ['dept_id'], unique=True,
                    postgresql_where=sa.text('is_draft'))
    op.create_check_constraint(op.f('ck_policies_nhap_khong_dang_bat'), 'policies', 'NOT (is_draft AND is_active)')
    op.add_column('policy_rules', sa.Column('match_unaccented', sa.Boolean(), server_default=sa.text('true'),
                                            nullable=False))


def downgrade() -> None:
    op.drop_column('policy_rules', 'match_unaccented')
    op.drop_constraint(op.f('ck_policies_nhap_khong_dang_bat'), 'policies', type_='check')
    op.drop_index('ix_policies_mot_ban_nhap', table_name='policies', postgresql_where=sa.text('is_draft'))
    op.drop_column('policies', 'is_draft')
