# Hash Chain — SAS Multimetric Tribunal v1.4.2
# Date: 2026-12-28
# Last commit: e6d19d3
# Registry: TAD EX-2026-18792778

======================================================================
WHAT IS THIS?
======================================================================

This is the forensic chain of custody for the entire SAS-API system.
Every `.py` file in the repository has its individual SHA-256 hash,
and the upper levels nest those hashes into a self-referential chain.

Anyone can verify that the system has not been tampered with by
reproducing the same hashes from the source code.

======================================================================
CHAIN STRUCTURE
======================================================================

Level 1 — hashes_individuales.txt
  SHA-256 of every `.py` file in SAS-API (123 files).
  Sorted alphabetically by relative path.

Level 2 — core_modules_concatenated
  SHA-256 of the concatenation of the 15 tribunal module files:
    core/tribunal_multimetrico.py  (contains lexical_baseline + source_target_guard)
    core/r3_1_differential.py
    core/r3_2_topological.py
    core/r3_3_drift.py
    core/r3_4_entropy.py
    core/r3_5_kolmogorov.py
    core/r3_6_surprisal.py
    core/r3_7_numeric_consistency.py
    core/r3_8_logical_reasoning.py
    core/r3_9_synonym.py
    core/negation_probe.py
    core/flow_coherence.py
    core/ricci_enhanced_cre.py
    core/arithmetic_detector.py
    core/reference_check.py

Level 3 — app/main.py
  SHA-256 of the API entry point.

Level 4 — requirements.txt
  SHA-256 of the system dependencies.

Level 5 — docker-compose.yml
  SHA-256 of the deployment configuration.

Level 6 — chain.txt (self-hash)
  SHA-256 of chain.txt itself, including all previous levels.
  Self-referential: any modification invalidates the hash.

======================================================================
HASHES (2026-12-29 — rebuilt)
======================================================================

  934d1c8b794c8cfaf92a370e5689fa293bed27d203a367e89656e94e59dec5bd  hashes_individuales.txt
  fa18c44f570baacc876f7b45ecf85069ebcc818a150648cc4b6442a4d4a4169c  core_modules_concatenated
  f7df6adff6733d750af98f3921c89ccd69958fd23b80bee6f031f1d78d1b8517  app/main.py
  3f0fe473610f461e052876bb46b9f7ae51cd0d3da08b206de07dbc3f5468cf87  requirements.txt
  1324758fa91afbd5044f711105e58810489d63264def0a33157761915b636a5d  docker-compose.yml
  bf3ceb2f8235d0f9d93927c1a35a0adb71c94d5732db185168ba6f29d1c14b52  chain.txt (self-hash)

======================================================================
OPEN TIMESTAMPS (Bitcoin-anchored)
======================================================================

  hashes_individuales.txt.ots  — re-stamped 2026-12-28
  chain.txt.ots               — re-stamped 2026-12-28

These `.ots` files prove that the hash chain existed before the
Bitcoin block timestamp. They can be verified with:

  ots verify hashes_individuales.txt.ots
  ots verify chain.txt.ots

No third party, no authority, no platform approval needed.
The proof is in the blockchain.

======================================================================
VERIFICATION
======================================================================

To reproduce the chain from scratch:

  python hash_chain/build_hash_chain.py

The script reproduces all hashes and compares them with chain.txt.
If any file has been modified, the hash will not match.

======================================================================
FILES
======================================================================

  build_hash_chain.py              — Script to reproduce the chain
  hashes_individuales.txt          — SHA-256 of every .py file (123)
  hashes_individuales.txt.ots      — OpenTimestamps proof
  chain.txt                        — Nested chain (6 levels)
  chain.txt.ots                    — OpenTimestamps proof
  README.md                        — This file