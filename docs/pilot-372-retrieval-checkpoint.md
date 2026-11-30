# Pilot 372 — retrieval and checkpointing

Owner approved draft review before execution. Shadow mode only; no production changes.

## Implementation prerequisites
- Inspect upstream Gleann (tevfik/gleann) and GrayMatter (angelnicolasc/graymatter), record immutable revisions, licenses, supported installation commands and local interfaces. Do not assume APIs.
- Inspect existing workflow and storage contracts before adding a manually dispatched, bounded GitHub Actions job with read-only repository permissions and no new paid services.
- Verify an existing Notion source revision and ordered raw SHA-256 using authorized access. Keep raw text and credentials out of logs and artifacts.

## Acceptance
1. Install both pinned systems in isolated execution.
2. Index the verified source locally and retrieve passages with source identity.
3. Persist a source-bound checkpoint using GrayMatter in authorized private storage.
4. Restart in a separate runner, recover the checkpoint and verify retrieval.
5. Replay without duplicate ingestion; record sanitized evidence, runtime, cost and limitations.

No Cortex or Notion mutation, scheduler change, or audit promotion. Derived retention follows acceptance. Missing access or storage blocks the affected step. This document is a scope record, not an executable workflow or evidence of installation.
