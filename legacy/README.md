# Retired player UI prototype

The Python HTTP UI at experiments/gate-a/player-ui-prototype was a separate
engineering harness. It is not a supported player entry point: it exposes
fixture authority controls and could expose an answer-bearing interpretation.
Its complete source, walkthrough and readiness records remain reachable at
commit 7957a1e11e86445ee0b5f8713da49b931fcb1df3 (also in the merged history).

The canonical UI is experiments/playable-slice. Recover individual interaction
patterns from the historical UI only through the current player API, with
regression coverage. Do not revive the old server or reuse its database as the
active application database.
