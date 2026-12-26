# Experimental LOINC Candidate Classifier (Phase 5 Prototype)

- **Scope:** Experimental CPU-only `test_name -> LOINC` candidate ranking trained on NidaanKosha `EXACT_OBSERVED_MAPPING` and `HIGH_CONSISTENCY_CANDIDATE` records using strict `document_id`-grouped and unseen-name-grouped splits.
- **Safety:** Not deployed to production. Outputs `ML_CANDIDATE`, `LOW_CONFIDENCE`, or `UNRESOLVED` with `requires_external_verification=True`. Never predicts diseases, diagnoses, treatments, or clinical reference intervals.
