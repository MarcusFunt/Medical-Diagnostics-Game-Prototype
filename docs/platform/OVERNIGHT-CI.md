# Overnight branch CI coverage

The existing Engineering regression and Platform contracts workflows ran only on main or other named branches, or pull requests. A read-only GitHub query found no CI runs on `pip/overnight-20261224` despite the local verified development checkpoints. The repository is public.

Add that exact branch as an additional push trigger to both existing workflows and allow manual dispatch. The existing main and other branch/PR triggers, read-only permissions, hosted Linux environment, pinned tool setup, test jobs and timeouts are unchanged. No new secrets, services, publishing or deployment are required. The change runs the existing non-native Python/JavaScript/model-contract and build checks on future pushes to this branch; it does not claim that Windows native Pulse/PME or the complete local Chromium suite ran on GitHub.

Verify the exact pushed commit's two workflow runs on GitHub and retain the independent local Windows evidence. Do not equate an untriggered workflow with a passing check. Do not merge this branch into main without an explicit request.

## First hosted verification on the overnight branch

Both existing workflows ran and completed successfully on exact commit ae99eb64b19b7c05fdc9a31708c735e9e3ad5c56: [Engineering regression](https://github.com/MarcusFunt/Medical-Diagnostics-Game-Prototype/actions/runs/51639912567) and [Platform contracts and shell spike](https://github.com/MarcusFunt/Medical-Diagnostics-Game-Prototype/actions/runs/51639912464). Verified via GitHub at 19:08 CET on 24 December 2026. These demonstrate the hosted non-native build/contract checks, not independent clinical validation or the local Windows native/browser suite. Future pushes must be checked against their own exact commit.
