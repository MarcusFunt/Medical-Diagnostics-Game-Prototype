# Stage 3 — Native Pulse / PME engineering integration

Date: 2026-11-24. Approved Stage 2 decisions and acceptance: 10-gate-a-pulse-stage2-2026-11-24.md. Stage 2 base: 1a86646065cd31521589cabde7b0dc8f137f51bb.

## Implementation and provenance

- Pulse repaired pin a1b46e061e400209cc5782068709153c7d487fbf; Gate A owns clinical time and checkpoint transactions.
- PME 1.0.0-rc.5 pin aa79eb072654b4e0db2a38939a933803729e373d, local checkout D:\pulse-stage1-20261124\pme-pinned. Node 24.15.0, corepack pnpm 9.15.9. Frozen lockfile install and renderer build succeeded.
- Dist patient-monitor.iife.js SHA256 4899f6454a770362b3db426ab10cfa73e18f5b03a33b315b864d31429af287f4. Upstream LICENSE, NOTICES.md and LICENSES retained. PhysioNet and other derived assets require rights review before distribution.
- Launcher selects isolated Python, native Pulse and verified local PME artifact. Server serves named bundle only after integrity verification; no CDN.
- CSP retains existing restrictions with one exact style attribute hash for upstream opacity:.8. Main-thread rendering avoids blob workers. Audio off.
- Four committed Pulse outputs, with units and source times; HR, SBP, DBP, RR only. Synthetic sinus and respiration illustration is not actual recorded ECG or clinical evidence. No fabricated cuff, SpO2, CO2, invasive pressure or temperature readings.
- Manual pause; targets accepted on next tick. Small committed advances step the renderer in bounded chunks. Reload and long gaps use disposable 250-tick previews, not clinical history. Stale and invalid packets rejected. Source readings remain available if renderer fails.
- Existing authored A/T/C tests remain separate. No Pulse observations in Luna, treatment actions, or idle clock.

## Verification

Stage 2: 39 Gate A, 3 backend, 14 original Node, 9 native integration, 1 crash-boundary test = 66/66. Earlier native harness cleanup errors fixed by closing Windows SQLite connections; no tolerance changed.

Stage 3: final Node 17/17, Chrome headless 9/9. Checks: local asset/CSP, real initial renderer plus four source values and matching device text alternative, actual next-tick acceptance, idle freeze, +1s = 50 ticks and T release at 9s, reload/switch, 430px viewport, bundle failure preserves committed values, zero CSP violations. Initial browser style violation fixed using exact hash; test race corrected. Visual review found incomplete measurement events overwrote text alternative; accumulated measurements now match device tiles. Expected missing-map/favicon and injected load error only.

Evidence under D:\pulse-stage1-20261124: gate-pulse-native-tests-r2.log, gate-pulse-crash-tests.log, gate-pulse-existing-{gate,backend,node}.log, pme-install.log, pme-build.log, pme-node-tests-final.exit.txt, pme-browser-test-r3\{results.json,exit.txt,initial.png,nine-seconds.png,narrow.png}. Earlier iterations retained. Isolated test databases.

## Outstanding

Full Stage 4 checks (actual 200% browser zoom, keyboard/screen reader end-to-end, browser command-response loss/retry, trusted inspector interface, extended device/UI stress), live Luna consent, pathology mappings, clinical validation and distribution rights review. Engineering prototype only; not production release. No main merge or push.
