# ADR 2: Claim, execute, fail as separate transactions
**Decision:** commit the claim before running work. **Why:** attempts survive crashes and other workers see ownership. **Trade-off:** needs leases and fencing.
