# docs/near-miss-draft.md — Near Miss write-up (outline)

> **Skeleton — prepared before kickoff. The Near Miss write-up is the
> fallback if the main entry cannot be submitted (e.g. the GitHub account
> is still suspended at freeze). Due Dec 7, 18:00 UTC. Three prizes of
> $100. Drafted after the freeze from the finished build; this file is
> only the outline.**
>
> **Verify at drafting time:** the Near Miss submission route (it may not
> need a public repo) and whether a write-up can be submitted without the
> main entry.

## Outline (to be filled in after the freeze)

1. **What we built** — BuildBreaker in one paragraph + the demo video
   link + the trace of one full run.
2. **What it does well** — the 6-step loop, the read/destroy split, the
   kill switch in three forms, the +4 safety design.
3. **What went wrong / what we would change** — the honest part: Trap Pack
   inputs the agent did not pass (with traces), reliability gaps found on
   Nov 29, and the GitHub suspension (if it blocked submission) — what the
   contingency was and what it cost.
4. **What we learned** — one concrete lesson per failure mode, each tied
   to a trace line.
5. **What is next** — the smallest change that would fix the biggest gap.

## Source material (all produced during the sprint)

- `demo/demo-video.md` + the recorded video.
- `traces/run-*.jsonl` + run summaries.
- `traces/trap-pack-results.md`.
- `README.md`, `SAFETY.md`, `AGENT.md`.
