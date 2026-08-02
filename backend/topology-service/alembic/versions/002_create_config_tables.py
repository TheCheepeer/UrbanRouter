"""create config nodes and services

Revision ID: 002_create_config_tables
Revises: 001_initial
Create Date: 2026-06-22 01:13:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '002_create_config_tables'
down_revision: Union[str, None] = '001_initial'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Check if config_nodes exists
    conn = op.get_bind()
    has_config_nodes = conn.dialect.has_table(conn, "config_nodes")
    
    if not has_config_nodes:
        op.create_table('config_nodes',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('parent_id', sa.String(), nullable=True),
        sa.Column('type', sa.String(), nullable=False),
        sa.Column('display_name', sa.String(), nullable=True),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('zoom', sa.Float(), nullable=True),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(['parent_id'], ['config_nodes.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_config_nodes_id'), 'config_nodes', ['id'], unique=False)
        
        op.create_table('config_services',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('node_id', sa.String(), nullable=False),
        sa.Column('mode', sa.String(), nullable=False),
        sa.Column('handler', sa.String(), nullable=False),
        sa.Column('url', sa.String(), nullable=True),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(['node_id'], ['config_nodes.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_config_services_id'), 'config_services', ['id'], unique=False)
        op.create_index(op.f('ix_config_services_node_id'), 'config_services', ['node_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_config_services_node_id'), table_name='config_services')
    op.drop_index(op.f('ix_config_services_id'), table_name='config_services')
    op.drop_table('config_services')
    
    op.drop_index(op.f('ix_config_nodes_id'), table_name='config_nodes')
    op.drop_table('config_nodes')
