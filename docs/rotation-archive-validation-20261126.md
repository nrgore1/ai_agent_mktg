# Offline backup-generation preservation — 2026-11-26

Status: preparatory implementation tested; production rotation remains incomplete.

## Purpose
Preserve the entire current managed backup generation before changing the exposed consent/recovery signing key. Mixing old-key receipts with a new-key retention scan blocks retention. This helper preserves the old generation, including every distinct snapshot, without deleting or overwriting backups.

## Implementation
`growthpilot/rotation_archive.py` accepts a checksum-pinned preflight manifest and verifies all set names, receipts, file sizes and SHA-256 values under the existing generation lock. It writes and syncs the manifest, atomically renames the generation into a digest-specific archive, syncs the parent directories and revalidates the preserved bytes. Interrupted execution can resume before a new active generation exists. Stale manifests, changed bytes, symlinks, wrong pins and ambiguous generations are refused.

## Validation
- Local Ubuntu: 18 preflight/archive tests passed.
- VPS: the same 18 tests passed in a disposable container using deployed image `sha256:f7bfb5a73e48ee8cf2faa7be96d46302bef376248b09e488b1d98aba117262af`.
- Container had no network and no production data mounts; synthetic signing keys only.
- Integration test: archive old generation; create 17 replacement-key backups; retain 14; restore each generation with its respective key; reject the old bundle with the new key.
- Failure tests cover interruption before/after rename, changed manifests and tampered archive bytes.
- VPS evidence: `/home/liqmintadmin/agentvire-rotation-archive-20261126/evidence.json`.

## Limits and remaining gates
This is an offline primitive, not a production cutover command. `writers_stopped=True` is a caller assertion, not independent proof that all writers have stopped. A production procedure must discover and stop all writers, verify that state, take a fresh pinned manifest, preserve independent historical-key custody, recheck key-dependent records and privacy journals, install the replacement securely, validate new retention/recovery, and define rollback. Keep writers stopped after preservation until that procedure completes. Archived snapshots are outside active retention and need a separate reviewed retention policy; they are not automatically deleted. A signature made with the exposed old key is not independent proof of authenticity.

No production signing key, backup generation, service configuration or email setting was changed by this work. The security case remains in progress. Affected email integrations remain disabled. This implementation does not authorize production rotation or email restoration.
