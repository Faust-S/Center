# Agent 0.6.11 exact native candidate preparation
Candidate: a7cfe6d959048921ccc15749a76062128e632235
Tree: 6edb876c1fa34bb7be60405137b7e2bff444b393
Targeted regression: 47704012403 (107 passed, zero failures and skips).
Full qualification prerequisite: 47702764530; do not issue the native request until both full groups succeed for this exact candidate.
The original qualified 0.6.10 Windows packaging/install route is reused with exact current source inputs: Setup Core 029c43c203cb2198e5ede8d482a3ffcdd9256c33, T3 7933f74cbe4c268f77c81826a6f21cc50b258f69 (platform 0.4.1), original Atlas 6fa3389e1f3cac3fe23eaac851c25a0367aed7e3. All 28 Atlas calculator blob identities were matched against the public source tree. Existing U05 source selection is not the newer native Atlas calculator pin.
No delivery or artifact upload is enabled. No public installer, private source or logs. This is a preparatory branch, not a new release, package witness or upgrade acceptance. Installed Flint/3D GUI, update from 0.6.10 and independently accepted delivery remain separate requirements.
One-shot request path: .github/ci-requests/agent0611-native-candidate.json. Required JSON fields: agent, agentTree, fullRun=47702764530, publish=false, scope=AGENT0611_NATIVE_CANDIDATE_ONLY, prepared_sha=<exact parent commit>. No request has been created.
