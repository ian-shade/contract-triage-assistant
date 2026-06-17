# Write-up: how I approached this

## The problem, as I read it

The brief isn't "build a contract AI" — it's that a small legal team spends real
time on contracts that are mostly the same: standard mutual NDAs and order forms,
~80% boilerplate, with a recurring set of edits they've made many times before.
The expensive thing isn't drafting; it's the **attention** spent re-reading
familiar paper to find the few positions that actually deviate.

So I built for that specific shape of work. The goal of the assistant is to make
the boilerplate disappear and put a human's eyes only where they're needed — and
to do it in the team's own voice, using edits they've made before. The unit of
value is a **one-page reviewer brief**: risk rating, a prioritised worklist of
what to look at, and a paste-ready redline for each, sourced from precedent.

Two product decisions follow directly:

1. **Human-in-the-loop, always.** The assistant triages and proposes; it never
   approves. On low-stakes standard paper that's the right risk posture, and it's
   what makes the tool adoptable by a cautious legal team.
2. **Optimise for not missing things, not for being clever.** A missed bad clause
   is a real cost; a redundant flag costs a few seconds. That asymmetry shapes the
   whole design and the eval (below).

## Where AI earns its place — and where it doesn't

I was deliberate about *not* putting a model in the path of decisions that should
be deterministic. The model does the genuinely hard, fuzzy part — reading messy
contract prose and pulling out normalised positions (governing law, term,
liability cap, payment terms…). Everything after that — "is this position
acceptable?" — is a **pure, deterministic playbook engine**.

That split matters:

- The **judgement is auditable and stable.** "Why was this flagged red?" has a
  one-line, reproducible answer from config, not a model's mood that day.
- The **playbook is data** (`config/playbook.yaml`). The legal team can retune
  "what's acceptable" without touching code, and changes are reviewable in a diff.
- It's **cheap and fast.** The model is only invoked for classify + extract (a
  cheap/fast tier is enough); the rest is local computation.

This is the "agentic opportunity, used judiciously" reading of the brief: the
leverage is in a clear pipeline with one real model-shaped step, not a free-roaming
agent. An agent that re-decides the playbook on every run would be less accurate,
less explainable, and more expensive — strictly worse here. The architecture
leaves room to add agentic behaviour where it would actually pay (see Next steps),
behind the same ports.

## "Edits we've seen before" → retrieval over precedent

The redline suggestions aren't generated from scratch. The team's past edits live
in `data/redline_history/` and are retrieved per flagged position (filtered by
field, ranked by similarity). So the output is the team's institutional memory
surfaced at the right moment, which is both safer and more useful than a model
inventing wording. I used **TF-IDF retrieval** rather than an embedding store on
purpose: at the scale of a redline library (tens to low-hundreds of entries) it's
accurate, instant, dependency-light, and fully offline. Embeddings + a vector
store (e.g. Chroma) is the documented upgrade once the corpus grows or needs fuzzy
semantic matching — and because retrieval sits behind a port, that's a one-line
swap at the composition root.

## Why it runs with no API key

The LLM is a *detail* behind two ports (`ContractClassifier`, `TermExtractor`).
I implemented those ports twice: a live Anthropic adapter, and a deterministic
offline **stub** (regex/keyword) that lets the whole pipeline, demo, tests, and
eval run on a clean clone with no key and no network. The real adapter is swapped
in automatically when `ANTHROPIC_API_KEY` is set — the application and domain
layers never change. Beyond convenience, this makes the eval **reproducible**:
results reflect the decision engine, not model variance on a given day.

## Evaluation — and being honest about what it shows

The role stresses measuring whether the thing actually helps, so the eval is a
first-class part of the repo, not an afterthought.

**What I measure and why.** RED is the positive class, and I report **recall on
RED separately** as the headline number, because the costly failure is a false
negative — a genuinely bad clause waved through. I also report classification
accuracy, overall flag accuracy, and a full confusion matrix. Ground-truth labels
are **declared by hand** in the sample generator (the assessment a lawyer would
give), explicitly *not* produced by running the engine, so the eval isn't grading
its own homework.

**The honest result.** On the current synthetic corpus (12 contracts, 66 graded
positions) the engine scores 1.0 across the board. I want to be straight about what
that does and doesn't mean:

- It *does* show the playbook rules correctly encode the intended positions and
  catch every planted deviation, with no false negatives — the engine logic is
  sound and the harness works end-to-end.
- It does *not* mean "solved". The numbers are high because (a) the corpus is
  synthetic and (b) the eval currently isolates the deterministic engine using the
  stub extractor. The synthetic corpus exists so the eval is reproducible and the
  decision logic is provable; it is not a stand-in for real paper.

**The real risk lives in extraction**, and that's the eval I'd build next: the
model turning messy, adversarially-worded clauses into the right normalised value.
That's a separate component eval needing a human-labelled set of real (or
realistic) clauses, scored per field — precision/recall on extraction, with
particular attention to silent/ambiguous clauses (where the safe default is to
flag for a human, never to assume green). I designed the layering so that eval can
target the extractor in isolation without touching the engine.

## What I'd do next (in priority order)

1. **Extraction eval on realistic clauses** — the component that actually carries
   production risk. Label a set of awkward real-world clauses; measure per-field
   precision/recall against the live model; tune prompts/schema from the misses.
2. **Confidence + abstention** — have extraction return calibrated confidence and
   force low-confidence positions to amber ("human, check this") rather than
   guessing. Make "I'm not sure" a first-class, safe output.
3. **Clause-level citations** — point each flag at the exact span it came from, so
   the reviewer verifies in seconds. (The model already sees the text; this is
   surfacing, not new capability.)
4. **Close the loop on redlines** — capture which suggested edits the team accepts
   or rewrites, and feed accepted edits back into the redline history so the tool
   gets more "in-house" over time.
5. **Scale retrieval to embeddings/Chroma** once the redline corpus justifies it.
6. **Broaden coverage** beyond NDAs/order forms, one playbook at a time — the
   engine and pipeline don't change, only config.

## Trade-offs I made deliberately

- **Raw SDK + Pydantic over a framework (LangChain etc.).** For a system this size,
  a thin, legible pipeline I fully control beats framework indirection. Validated
  Pydantic models at the boundary mean the model's output never enters the engine
  unchecked.
- **Synthetic data over scraped real contracts.** Reproducible, shareable, and
  lets me plant a known spread of issues to measure against — at the cost of
  realism, which I've named as the next thing to fix.
- **TF-IDF over embeddings** — right-sized for now (justified above).
- **A superset `ExtractedTerms` model** rather than per-type schemas — simpler, and
  each playbook just ignores fields it doesn't reference; I'd revisit if contract
  types multiplied.

## Map of the repo

`domain/playbook.py` is the core (pure rule evaluation). `application/pipeline.py`
is the use case wiring the steps via injected ports. `infrastructure/llm/stub.py`
vs `anthropic_client.py` shows the swappable model boundary. `evals/` is the
measurement story. `config/playbook.yaml` is the team's positions as data. If you
read four files, read those.
