# Pending QA cleanup: read-only verification

The November 27 deletion proposal remains unapproved. This change adds no deletion API and does not change the production application.

`growthpilot.qa_cleanup_verifier.verify` checks an exact SHA-256-pinned manifest for the stopped work-assignment QA volume. It refuses path traversal, symlinks, hard-linked files, sidecar-associated databases, missing or changed files, duplicate file names, invalid fingerprints, incorrect totals and candidates without an identical retained snapshot. Retained databases receive an SQLite integrity check. Successful verification explicitly returns `deletion_authorized: false` and `files_deleted: 0`.

The operator must independently verify the mount maps to the named QA volume and all writers are stopped. The function's volume and stopped-writer arguments are assertions, not independent verification. Read-only volume mounting and a no-network disposable container protect the production application during verification. Do not use the result as authorization to delete files; recheck state and fingerprints immediately before a separately approved cleanup. Integrity checks are not a complete application recovery test.

Ten local synthetic tests cover unchanged bytes, wrong pins/scopes, active-writer assertions, path traversal, overlapping retained/deleted names, sidecars, tampering, symlinks, missing keepers and inconsistent totals. VPS results are recorded separately under `/home/liqmintadmin/agentvire-cleanup-verifier-20261129/evidence.json` after execution. No secrets, recipient lists or database contents belong in that evidence.

The pinned proposal is `/home/liqmintadmin/agentvire-capacity-review-20261127/duplicate-manifest.json`, digest `aa5281db3b8752ec781432ebeaa9de09fdb81e52e3e2e710bab2427bbfdfc713`. It proposes 5,839 identical copies, retains all 13 distinct snapshots examined and excludes production volumes, current databases, journal-associated files, keys and every unexamined file. Existing production backup failure and exposed-signing-key rotation remain open. Affected mail remains disabled.
