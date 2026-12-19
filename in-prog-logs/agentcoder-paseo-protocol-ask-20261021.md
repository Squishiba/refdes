# Paseo protocol request: stable ended-turn and event identity

Status: draft for the AgentCoder release gate; no external issue submitted.

## Required event fields

1. Give each `agent.turn_ended` event an immutable turn-execution identity that remains unique when a provider `turnId` repeats after session reopen. Include the timeline epoch and sequence position or range for that exact ended turn (and an ended timestamp for diagnostics). Emit the same execution identity or a documented join key on `agent_stream.turn_started` and `turn_completed`, so plugin code can bind text to the hook's own producer run without trusting the current timeline tail or arrival order.
2. Give each lifecycle event a stable per-event delivery token. A retry of one event must retain its token; a distinct later event, including one with the same agent ID and provider turnId, must receive a different token. This is the durable journal key and prevents later turns being silently deduplicated as old deliveries.
3. Document lifecycle hook ordering relative to SDK timeline subscriptions. If there is no guaranteed cross-channel order, state that explicitly; the execution identity above must make correct attribution independent of delivery order. Keep the existing subscription readiness, reconnect-gap, epoch replacement, and 30-second hook semantics explicit.

## Counterexamples that acceptance tests must cover

- Old turn X ends; its hook is delayed. A watch starts, then a new session reuses X and streams `NEW_MARKER` to completion. The old hook arrives. Current committed watermark code matches the only queued X end and attaches `NEW_MARKER` to the old event; probe: `.scratch/agentcoder-timeline-fix-20261021/.scratch/agentcoder-midwatch-oldhook-probe.mjs`.
- Two X turns stream to completion before either hook is delivered. Their same-ID hook payloads arrive in reverse order. The first hook consumes the oldest watermark end, so a newer hook receives older text; probe: `.scratch/agentcoder-timeline-fix-20261021/.scratch/agentcoder-watermark-order-probe.mjs`.
- Plugin restart or subscription gap before an end: refetch tail cannot prove which repeated-ID run the hook names. The matched-only branch correctly journals no text in this case, but exact event identity would allow safe recovery where the timeline range remains available.

Release acceptance: replay both same-ID hooks in both delivery orders, across session reopen and plugin restart, and prove each hook resolves only to its own timeline run or fails closed with a precise gap reason. Prove journal redelivery deduplicates the same token while preserving a distinct later token. The plugin remains held until these fields are present in the live daemon and the 30-second durable-hook path is completed and reviewed.
