# call-protocol

Two **models talking through a request** — the minimal proof of the orchestration protocol in
[`orchestration.md`](../../doc/notes/orchestration.md). The caller posts a frame; a separate pack
answers it; the caller resumes. No engine change: a shape and one controller.

```bash
lr serve examples/call-protocol
```

Add a `cli:Job` with `cli:x` and `cli:y` (leave the subject empty and type `a cli:Job`, then set
`cli:x` and `cli:y`). The caller posts `cli:Sum`; the **adder** pack (a different model) answers
it; the caller writes `cli:total`. The run can be interrupted between any two steps.

## What is where

| | |
|---|---|
| **`layers/requests`** (the protocol) | `req:RequestShape` (structure only, **open** — any SPO rides along) and `req:pendingFirst`, the naive fair driver: a pending request is served first |
| **the caller** (`model.ttl`) | `cli:ask` posts `[] a req:Request ; req:wants cli:Sum ; req:over ?job ; req:caller ?job ; lr:status lr:Pending`; `cli:adopt` resumes on the answered frame. It never names the callee's operation |
| **`layers/adder`** (a callee) | `cli:Sum req:servedBy adder:sum` (knowledge, so the driver sees it) and `adder:sum`, which reads the frame and the job's inputs and answers it |

## The shape the design asks for

- **The frame is the state** — `?job`'s continuation is the pending `req:Request`; the caller's
  next step keys on its `lr:status`.
- **Never delete the frame** — answering changes `lr:status` (`Pending → Done`), so the ask/answer
  is kept and the request is not re-posted.
- **The driver is soft** — it *scores* the answerer (5), so it can be outvoted; the net still
  chooses (Phase 2).
- **Isolation** — the caller names an interface (`cli:Sum`), the callee names the interface it
  serves; neither reads the other's operations.
