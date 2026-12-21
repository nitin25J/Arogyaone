"""add_clinical_navigation_tables

Revision ID: ce1c86df94c5
Revises: abe17b40e99d
Create Date: 2026-12-21 02:17:50.917721

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ce1c86df94c5'
down_revision: Union[str, Sequence[str], None] = 'abe17b40e99d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CLINICAL_TABLES = (
    'clinical_sources',
    'clinical_review_audit_log',
    'canonical_specialties',
    'symptom_concepts',
    'emergency_red_flag_rules',
    'facility_specialty_code_dictionary',
    'symptom_specialty_mappings',
)

LIFECYCLE_STATES_SQL = (
    "'unverified_pending_review', 'source_supported', "
    "'clinically_reviewed', 'approved_for_production', 'deprecated_superseded'"
)
REUSE_PERMISSION_STATES_SQL = (
    "'permitted', 'restricted_permission_required', 'prohibited', 'unverified'"
)


def upgrade() -> None:
    """Create the seven normalized clinical navigation infrastructure tables."""
    op.create_table(
        'clinical_sources',
        sa.Column('clinical_source_id', sa.Text(), nullable=False),
        sa.Column('source_title', sa.Text(), nullable=False),
        sa.Column('issuing_organization', sa.Text(), nullable=False),
        sa.Column('source_url', sa.Text(), nullable=True),
        sa.Column('publication_date', sa.Date(), nullable=True),
        sa.Column('revision_date', sa.Date(), nullable=True),
        sa.Column('geographic_applicability', sa.String(length=200), nullable=False),
        sa.Column('intended_population', sa.String(length=200), nullable=False),
        sa.Column('clinical_scope', sa.Text(), nullable=False),
        sa.Column('license_type', sa.String(length=128), nullable=False),
        sa.Column('reuse_permission_status', sa.String(length=64), nullable=False),
        sa.Column('source_verification_status', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            f'reuse_permission_status IN ({REUSE_PERMISSION_STATES_SQL})',
            name=op.f('ck_clinical_sources_valid_reuse_permission_status'),
        ),
        sa.CheckConstraint(
            "source_verification_status IN ('verified', 'unverified', 'unavailable')",
            name=op.f('ck_clinical_sources_valid_source_verification_status'),
        ),
        sa.CheckConstraint(
            'publication_date IS NULL OR revision_date IS NULL OR revision_date >= publication_date',
            name=op.f('ck_clinical_sources_valid_publication_revision_dates'),
        ),
        sa.PrimaryKeyConstraint('clinical_source_id', name=op.f('pk_clinical_sources')),
    )

    op.create_table(
        'clinical_review_audit_log',
        sa.Column('review_id', sa.Text(), nullable=False),
        sa.Column('entity_type', sa.String(length=64), nullable=False),
        sa.Column('entity_id', sa.Text(), nullable=False),
        sa.Column('reviewer_identifier', sa.Text(), nullable=False),
        sa.Column('reviewer_qualification', sa.Text(), nullable=False),
        sa.Column('verification_status', sa.String(length=64), nullable=False),
        sa.Column('review_decision', sa.String(length=64), nullable=False),
        sa.Column('review_notes', sa.Text(), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            "entity_type IN ('canonical_specialty', 'symptom_concept', "
            "'symptom_specialty_mapping', 'emergency_red_flag_rule', "
            "'facility_specialty_code_dictionary')",
            name=op.f('ck_clinical_review_audit_log_valid_entity_type'),
        ),
        sa.CheckConstraint(
            f'verification_status IN ({LIFECYCLE_STATES_SQL})',
            name=op.f('ck_clinical_review_audit_log_valid_verification_status'),
        ),
        sa.CheckConstraint(
            "review_decision IN ('approve_source_support', 'record_clinical_review', "
            "'approve_production', 'reject_keep_unverified', 'deprecate_supersede')",
            name=op.f('ck_clinical_review_audit_log_valid_review_decision'),
        ),
        sa.PrimaryKeyConstraint('review_id', name=op.f('pk_clinical_review_audit_log')),
    )
    op.create_index(
        op.f('ix_clinical_review_audit_log_entity_id'),
        'clinical_review_audit_log',
        ['entity_id'],
        unique=False,
    )
    op.create_index(
        'ix_clinical_review_audit_log_entity_history',
        'clinical_review_audit_log',
        ['entity_type', 'entity_id', 'reviewed_at'],
        unique=False,
    )

    op.create_table(
        'canonical_specialties',
        sa.Column('specialty_id', sa.Text(), nullable=False),
        sa.Column('canonical_name', sa.Text(), nullable=False),
        sa.Column('authoritative_source_id', sa.Text(), nullable=False),
        sa.Column('authoritative_source_reference', sa.Text(), nullable=False),
        sa.Column('specialty_status', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            f'specialty_status IN ({LIFECYCLE_STATES_SQL})',
            name=op.f('ck_canonical_specialties_valid_specialty_status'),
        ),
        sa.ForeignKeyConstraint(
            ['authoritative_source_id'],
            ['clinical_sources.clinical_source_id'],
            name=op.f('fk_canonical_specialties_authoritative_source_id_clinical_sources'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('specialty_id', name=op.f('pk_canonical_specialties')),
        sa.UniqueConstraint('canonical_name', name=op.f('uq_canonical_specialties_canonical_name')),
    )
    op.create_index(
        op.f('ix_canonical_specialties_authoritative_source_id'),
        'canonical_specialties',
        ['authoritative_source_id'],
        unique=False,
    )

    op.create_table(
        'symptom_concepts',
        sa.Column('symptom_id', sa.Text(), nullable=False),
        sa.Column('canonical_term', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('terminology_system', sa.String(length=100), nullable=True),
        sa.Column('terminology_code', sa.String(length=100), nullable=True),
        sa.Column('language', sa.String(length=32), nullable=False),
        sa.Column('source_id', sa.Text(), nullable=False),
        sa.Column('verification_status', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            f'verification_status IN ({LIFECYCLE_STATES_SQL})',
            name=op.f('ck_symptom_concepts_valid_verification_status'),
        ),
        sa.ForeignKeyConstraint(
            ['source_id'],
            ['clinical_sources.clinical_source_id'],
            name=op.f('fk_symptom_concepts_source_id_clinical_sources'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('symptom_id', name=op.f('pk_symptom_concepts')),
        sa.UniqueConstraint('canonical_term', 'language', name='symptom_term_language_pair'),
    )
    op.create_index(op.f('ix_symptom_concepts_canonical_term'), 'symptom_concepts', ['canonical_term'], unique=False)
    op.create_index(op.f('ix_symptom_concepts_source_id'), 'symptom_concepts', ['source_id'], unique=False)

    op.create_table(
        'emergency_red_flag_rules',
        sa.Column('rule_id', sa.Text(), nullable=False),
        sa.Column('rule_identifier', sa.String(length=128), nullable=False),
        sa.Column('rule_description', sa.Text(), nullable=False),
        sa.Column('source_id', sa.Text(), nullable=False),
        sa.Column('source_document_version', sa.String(length=64), nullable=False),
        sa.Column('evidence_locator', sa.Text(), nullable=False),
        sa.Column('clinical_review_status', sa.String(length=64), nullable=False),
        sa.Column('approval_status', sa.String(length=64), nullable=False),
        sa.Column('effective_from', sa.Date(), nullable=True),
        sa.Column('effective_until', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            f'clinical_review_status IN ({LIFECYCLE_STATES_SQL})',
            name=op.f('ck_emergency_red_flag_rules_valid_clinical_review_status'),
        ),
        sa.CheckConstraint(
            f'approval_status IN ({LIFECYCLE_STATES_SQL})',
            name=op.f('ck_emergency_red_flag_rules_valid_approval_status'),
        ),
        sa.CheckConstraint(
            "(approval_status <> 'approved_for_production') OR "
            "(clinical_review_status IN ('clinically_reviewed', 'approved_for_production'))",
            name=op.f('ck_emergency_red_flag_rules_production_approval_requires_clinical_review'),
        ),
        sa.CheckConstraint(
            'effective_from IS NULL OR effective_until IS NULL OR effective_until >= effective_from',
            name=op.f('ck_emergency_red_flag_rules_valid_effective_window'),
        ),
        sa.ForeignKeyConstraint(
            ['source_id'],
            ['clinical_sources.clinical_source_id'],
            name=op.f('fk_emergency_red_flag_rules_source_id_clinical_sources'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('rule_id', name=op.f('pk_emergency_red_flag_rules')),
        sa.UniqueConstraint('rule_identifier', name=op.f('uq_emergency_red_flag_rules_rule_identifier')),
    )
    op.create_index(op.f('ix_emergency_red_flag_rules_approval_status'), 'emergency_red_flag_rules', ['approval_status'], unique=False)
    op.create_index(op.f('ix_emergency_red_flag_rules_source_id'), 'emergency_red_flag_rules', ['source_id'], unique=False)

    op.create_table(
        'facility_specialty_code_dictionary',
        sa.Column('dictionary_id', sa.Text(), nullable=False),
        sa.Column('source_system', sa.String(length=64), nullable=False),
        sa.Column('original_specialty_code', sa.String(length=64), nullable=False),
        sa.Column('canonical_specialty_id', sa.Text(), nullable=True),
        sa.Column('source_id', sa.Text(), nullable=False),
        sa.Column('evidence_reference', sa.Text(), nullable=False),
        sa.Column('verification_status', sa.String(length=64), nullable=False),
        sa.Column('approval_status', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(
            f'verification_status IN ({LIFECYCLE_STATES_SQL})',
            name=op.f('ck_facility_specialty_code_dictionary_valid_verification_status'),
        ),
        sa.CheckConstraint(
            f'approval_status IN ({LIFECYCLE_STATES_SQL})',
            name=op.f('ck_facility_specialty_code_dictionary_valid_approval_status'),
        ),
        sa.CheckConstraint(
            "(approval_status <> 'approved_for_production') OR "
            "(verification_status IN ('clinically_reviewed', 'approved_for_production') AND canonical_specialty_id IS NOT NULL)",
            name=op.f('ck_facility_specialty_code_dictionary_production_approval_requires_canonical_mapping'),
        ),
        sa.ForeignKeyConstraint(
            ['canonical_specialty_id'],
            ['canonical_specialties.specialty_id'],
            name=op.f('fk_facility_specialty_code_dictionary_canonical_specialty_id_canonical_specialties'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['source_id'],
            ['clinical_sources.clinical_source_id'],
            name=op.f('fk_facility_specialty_code_dictionary_source_id_clinical_sources'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('dictionary_id', name=op.f('pk_facility_specialty_code_dictionary')),
        sa.UniqueConstraint('source_system', 'original_specialty_code', name='source_system_code_pair'),
    )
    op.create_index(op.f('ix_facility_specialty_code_dictionary_approval_status'), 'facility_specialty_code_dictionary', ['approval_status'], unique=False)
    op.create_index(op.f('ix_facility_specialty_code_dictionary_canonical_specialty_id'), 'facility_specialty_code_dictionary', ['canonical_specialty_id'], unique=False)
    op.create_index(op.f('ix_facility_specialty_code_dictionary_source_id'), 'facility_specialty_code_dictionary', ['source_id'], unique=False)

    op.create_table(
        'symptom_specialty_mappings',
        sa.Column('mapping_id', sa.Text(), nullable=False),
        sa.Column('symptom_id', sa.Text(), nullable=False),
        sa.Column('specialty_id', sa.Text(), nullable=False),
        sa.Column('source_id', sa.Text(), nullable=False),
        sa.Column('source_document_version', sa.String(length=64), nullable=False),
        sa.Column('evidence_locator', sa.Text(), nullable=False),
        sa.Column('evidence_reference', sa.Text(), nullable=False),
        sa.Column('evidence_reuse_status', sa.String(length=64), nullable=False),
        sa.Column('clinical_review_status', sa.String(length=64), nullable=False),
        sa.Column('approval_status', sa.String(length=64), nullable=False),
        sa.Column('mapping_version', sa.Integer(), nullable=False),
        sa.Column('effective_from', sa.Date(), nullable=True),
        sa.Column('effective_until', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('mapping_version > 0', name=op.f('ck_symptom_specialty_mappings_positive_mapping_version')),
        sa.CheckConstraint(
            f'evidence_reuse_status IN ({REUSE_PERMISSION_STATES_SQL})',
            name=op.f('ck_symptom_specialty_mappings_valid_evidence_reuse_status'),
        ),
        sa.CheckConstraint(
            f'clinical_review_status IN ({LIFECYCLE_STATES_SQL})',
            name=op.f('ck_symptom_specialty_mappings_valid_clinical_review_status'),
        ),
        sa.CheckConstraint(
            f'approval_status IN ({LIFECYCLE_STATES_SQL})',
            name=op.f('ck_symptom_specialty_mappings_valid_approval_status'),
        ),
        sa.CheckConstraint(
            "(approval_status <> 'approved_for_production') OR "
            "(evidence_reuse_status = 'permitted' AND clinical_review_status IN ('clinically_reviewed', 'approved_for_production'))",
            name=op.f('ck_symptom_specialty_mappings_production_approval_requires_review_and_permission'),
        ),
        sa.CheckConstraint(
            'effective_from IS NULL OR effective_until IS NULL OR effective_until >= effective_from',
            name=op.f('ck_symptom_specialty_mappings_valid_effective_window'),
        ),
        sa.ForeignKeyConstraint(
            ['source_id'],
            ['clinical_sources.clinical_source_id'],
            name=op.f('fk_symptom_specialty_mappings_source_id_clinical_sources'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['specialty_id'],
            ['canonical_specialties.specialty_id'],
            name=op.f('fk_symptom_specialty_mappings_specialty_id_canonical_specialties'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['symptom_id'],
            ['symptom_concepts.symptom_id'],
            name=op.f('fk_symptom_specialty_mappings_symptom_id_symptom_concepts'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('mapping_id', name=op.f('pk_symptom_specialty_mappings')),
        sa.UniqueConstraint('symptom_id', 'specialty_id', 'mapping_version', name='symptom_specialty_version'),
    )
    op.create_index(op.f('ix_symptom_specialty_mappings_approval_status'), 'symptom_specialty_mappings', ['approval_status'], unique=False)
    op.create_index(op.f('ix_symptom_specialty_mappings_source_id'), 'symptom_specialty_mappings', ['source_id'], unique=False)
    op.create_index(op.f('ix_symptom_specialty_mappings_specialty_id'), 'symptom_specialty_mappings', ['specialty_id'], unique=False)
    op.create_index(op.f('ix_symptom_specialty_mappings_symptom_id'), 'symptom_specialty_mappings', ['symptom_id'], unique=False)

    # Enable Row Level Security and revoke unintended public/Data API access on all 7 tables.
    for table_name in CLINICAL_TABLES:
        op.execute(f'ALTER TABLE public.{table_name} ENABLE ROW LEVEL SECURITY;')
        op.execute(f'REVOKE ALL ON TABLE public.{table_name} FROM PUBLIC;')
        op.execute(
            f"""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                    EXECUTE 'REVOKE ALL ON TABLE public.{table_name} FROM anon';
                END IF;
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                    EXECUTE 'REVOKE ALL ON TABLE public.{table_name} FROM authenticated';
                END IF;
            END $$;
            """
        )


def downgrade() -> None:
    """Drop the seven clinical navigation infrastructure tables cleanly."""
    op.drop_index(op.f('ix_symptom_specialty_mappings_symptom_id'), table_name='symptom_specialty_mappings')
    op.drop_index(op.f('ix_symptom_specialty_mappings_specialty_id'), table_name='symptom_specialty_mappings')
    op.drop_index(op.f('ix_symptom_specialty_mappings_source_id'), table_name='symptom_specialty_mappings')
    op.drop_index(op.f('ix_symptom_specialty_mappings_approval_status'), table_name='symptom_specialty_mappings')
    op.drop_table('symptom_specialty_mappings')

    op.drop_index(op.f('ix_facility_specialty_code_dictionary_source_id'), table_name='facility_specialty_code_dictionary')
    op.drop_index(op.f('ix_facility_specialty_code_dictionary_canonical_specialty_id'), table_name='facility_specialty_code_dictionary')
    op.drop_index(op.f('ix_facility_specialty_code_dictionary_approval_status'), table_name='facility_specialty_code_dictionary')
    op.drop_table('facility_specialty_code_dictionary')

    op.drop_index(op.f('ix_emergency_red_flag_rules_source_id'), table_name='emergency_red_flag_rules')
    op.drop_index(op.f('ix_emergency_red_flag_rules_approval_status'), table_name='emergency_red_flag_rules')
    op.drop_table('emergency_red_flag_rules')

    op.drop_index(op.f('ix_symptom_concepts_source_id'), table_name='symptom_concepts')
    op.drop_index(op.f('ix_symptom_concepts_canonical_term'), table_name='symptom_concepts')
    op.drop_table('symptom_concepts')

    op.drop_index(op.f('ix_canonical_specialties_authoritative_source_id'), table_name='canonical_specialties')
    op.drop_table('canonical_specialties')

    op.drop_index('ix_clinical_review_audit_log_entity_history', table_name='clinical_review_audit_log')
    op.drop_index(op.f('ix_clinical_review_audit_log_entity_id'), table_name='clinical_review_audit_log')
    op.drop_table('clinical_review_audit_log')

    op.drop_table('clinical_sources')
