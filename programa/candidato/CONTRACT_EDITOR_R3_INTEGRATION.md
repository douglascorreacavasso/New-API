# R3 + opt-in contract editor candidate

Exact R3 parent c23ce1a51b69853a8c5c3bd618d2968f6c72e4bb; editor source 59d151ca5f958c2754785197110db8ea8adc0c89. R3 server blob unchanged from V0.1 before applying editor; editor files byte-exact to approved recovery candidate. No historical V0.2 claimed recovered.

26/26 unit/integration tests on real native server: Forja, learning, read-only CCS mocked status and readback, generated Python client import, version CAS/diff, contract restrictions, new status-session scope when editor absent or explicitly enabled. The status-only mock is keyless; old readback tests use synthetic fixture key only. All interactions loopback or mock. Production Docker, n8n, CCS, ECO/PACTO unchanged and not executed. No UI rerun, no claim of full homologation. Review before promotion.

Run in programa/candidato: python -B -m unittest -v test_server test_learning test_ccs_n8n test_contract_editor_recovery test_contract_editor_r3. Editor remains disabled without --contracts-editor.
