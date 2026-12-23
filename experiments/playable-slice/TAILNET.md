# Private Tailscale access

From the repository root, run `.\tools\start-tailnet-game.ps1` to start the game and its loopback gateway. The script refuses occupied local ports and existing Tailscale ports belonging to another service. The default HTTPS address is printed on startup. It uses Tailscale Serve and leaves other Serve and Funnel mappings unchanged.

The gateway accepts requests only from the Tailscale identity that owns the host. Connect from an untagged device signed in to that account. The game and gateway listen on loopback only. Logs are under `%LOCALAPPDATA%\MedicalDiagnosticsGame\service`.

## ChatGPT sign-in

Sign in on Marcus-Computer itself at `http://127.0.0.1:8787/` or `http://127.0.0.1:8787/models/`. The sign-in callback uses the host's loopback address. The resulting session is held in the running game process and is available through the private gateway. Sign in again after restarting the game. Other model providers can be configured independently.

## Operations

The launcher starts the game in the background. It does not configure automatic startup after a Windows restart. If you need to remove only the default Tailscale mapping, run `tailscale serve --https=8451 off`. This leaves the game and other Tailscale mappings running.

Gateway tests can be run with `node --test experiments/playable-slice/tailnet-gateway.test.mjs`.
