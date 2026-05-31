# Goya TRISA Specialization v0.0.1

## What this is

This document records the active design for how a Goya HL-1000 card runs
as a TRISA-class member of the fleet. It supersedes the original
single-purpose `trisa-service` deployment, which used only the 8 TPCs
and left the MME and on-card memory/DMA system idle.

A Goya is a complete tensor processor: 8 TPCs, 1 MME, 8 GB on-card
memory + DMA + PCIe Gen3 x16. A specialization that programs all three
levels gets multiples more work out of the same silicon.

## The three levels per card

1. **TPC** — 8 programmable VLIW SIMD cores. Custom kernels in TPC-C.
   This is where the unique math lives (the TRISA scorer, signal
   chord, delta extraction, anything purpose-built that doesn't map to
   a stock matmul).

2. **MME** — single matrix engine (~16 K MACs, int8/fp16 GEMM). This is
   where heavy linear algebra runs (projections, classifier heads,
   correlation, whitening).

3. **Memory + DMA** — 8 GB on-card + on-card DMA + PCIe Gen3 x16. Data
   flows between the TPC and MME without round-tripping to host. The
   on-card buffer also holds per-card state (references, signatures,
   indexes) so a streaming workload doesn't pay PCIe latency for
   stateful behavior.

Combined, those three give a self-contained tensor pipeline per card.
A TRISA-class card programs all three, not just the TPCs.

## Active deployment — TRISA-Signature (the OG plus add-ons)

This is the version we run today. The TPC layer is the existing TRISA
IS/ISN'T scorer; the MME and DMA layers are the add-ons.

| Level  | Workload                                                   |
|--------|------------------------------------------------------------|
| TPC    | TRISA IS/ISN'T scoring (existing kernel)                   |
| MME    | Project the score features into a small fixed signature    |
|        | (target 32-dim) via a fixed projection matrix              |
| DMA    | Stream chunks in, signature out; pinned ring buffer reused |
|        | across all requests                                         |

What this gives the system in one pass:

- The original IS/ISN'T decision (the input gate)
- A downstream-usable fixed-shape signature for indexing, dedup,
  similarity, lineage — without a second pass

Why this version is the active one:

- Lowest risk. The TPC kernel exists and is proven on real hardware in
  `trisa-service`. The MME projection is a single fixed matrix, no
  graph compile every request. The DMA buffer is a one-time
  allocation. Nothing here is research — every step has a known shape.
- Highest leverage. Anywhere TRISA already runs, the system gains a
  signature for free. Downstream consumers (memory, dedup, search,
  delta detection in software) get a fingerprint they didn't have to
  compute.
- Stable boot. Card runner loads one graph at startup and runs that
  graph forever. No hot-swap, no warm-up, no graph compile during a
  hot request. The most stable card in the fleet.

## Future considerations — kept on file, not active

These are TRISA-class because they share the streaming-byte-oriented,
fixed-output-shape, no-model-load shape. They differ in what the MME
does and what state DMA maintains on-card. Worth recording so the
options are visible when we come back to this; not built today.

### TRISA-Delta

Change detection on a stream.

| Level | Workload                                                       |
|-------|----------------------------------------------------------------|
| TPC   | Chunk-level delta detector — does this chunk differ from the   |
|       | reference, and how much?                                       |
| MME   | When TPC says yes, compute the actual delta tensor between     |
|       | chunk and reference                                            |
| DMA   | Hold a sliding window of recent reference chunks on-card so    |
|       | deltas compute without round-tripping to host                  |

When this becomes the right card: anomaly streaming, drift detection,
the original NTS-class math at full card density. The single-card
spec ship is the sliding-reference window — that's what makes the
delta stage cheap.

### TRISA-Classify

Multi-way decision, not binary.

| Level | Workload                                                       |
|-------|----------------------------------------------------------------|
| TPC   | Feature extractor — multiple TRISA-style kernels run in        |
|       | parallel across the 8 TPCs                                     |
| MME   | Small classifier head — fixed weight matrix, multi-class       |
|       | softmax                                                        |
| DMA   | Stream in, class label + confidence out                        |

When this becomes the right card: byte-stream classification
(protocol type, content type, anomaly category) where IS/ISN'T isn't
enough. The single-card spec ship is the classifier weights resident
on the card, no per-request load.

## What changes when more than one Goya is in the fleet

Each card runner advertises its specialization to the fleet registry
on boot. With a single card up, that card is whatever's configured —
default `trisa-signature`. With two or three cards up, the natural
split is:

- One card on `trisa-signature` (always)
- Other cards take inference specializations (`attention`, `general`,
  `moe-expert`) — those are out of scope for this document

If demand for `trisa-signature` exceeds one card's throughput, a
second card running the same specialization is fine — the fleet
registry happily holds duplicates and the dispatcher round-robins.

## Honest unknowns

- The MME programming path on Goya HL-1000: SynapseAI exposes graph
  ops that drop into MME, but that path hasn't been proven on a
  recovered card with the current driver stack. Possible the MME path
  needs a separate driver call than what `trisa-service` does today.
- The DMA memory-bank addressing for keeping references on-card across
  requests: same caveat. Working on a recovered card, but the exact
  API is unproven.

Both are testable software-side once the card-runner stub is built;
confirmed against real hardware when the cards are up.

## Why this lives in trisa-service

`trisa-service` is the existing single-card, single-purpose proof.
This document specifies the next deployment pattern: same card, same
service, all three levels in use. The card-runner pattern that
generalizes this across the whole fleet (other specializations,
templated systemd, fleet registration) is documented separately when
that lands.
