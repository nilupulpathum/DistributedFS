# Shared contract changes

If a member cannot express a required exchange, pause that dependency. Put a proposal in the member's PROGRESS.md using [the form](TEMPLATE.md). Include a failing example, for instance a valid receipt whose current shape cannot distinguish the responding storage peer. Verify the gap against the actual models first.

1. The steward assigns the next unused CR number, records the proposal as `docs/contract-changes/CR-001.md` or the next available ID on a shared review branch, and requests review by every affected owner.
2. Record explicit decisions and compatibility testing. No response counts as pending. Team approval is required for changes to architecture, scope or dependencies. While pending, continue only independent work authorized in a separate loop.
3. After approval M1 coordinates one reviewed change covering types, examples and contract tests on `shared/<topic>`. Keep member implementation changes on their numbered branches. Announce the integration order, including any compatibility window.
4. Merge into dev after checks and peer approval. Link the merge revision in the change record or PR. Owners synchronize and test their consumers. Close only after verified integration.

Routine private implementation details do not require a CR.
