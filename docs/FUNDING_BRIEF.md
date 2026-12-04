# Funding Brief: Coldcoffee

**A safe, predictable way to run work that AI agents plan.**

Prepared for senior management and funding review. Plain language, no
hype. Every claim marked "built" can be checked in the repository today;
everything else is clearly labelled as planned.

---

## 1. The one-paragraph summary

Companies are starting to let AI agents do real work: process orders,
clean data, move money, answer customers, run internal workflows. Today
the usual approach is to let the agent write code and then run that code.
That is powerful but unreliable and risky: the same request can produce
different code, mistakes are found only after work has already started,
debugging means reading long error messages, and the code can do
anything on the machine. Coldcoffee solves this by giving the agent a
**library of tested, approved building blocks** instead of a blank
coding page. The agent assembles a plan from those blocks. Coldcoffee
**checks the whole plan before running it**, points to the exact broken
step if something is wrong, and then runs it the **same way every time**.
The result is work that is safer, cheaper to fix, and easy to audit. The
core is already built and tested; the funding request is to turn a
working prototype into an industry-grade product.

---

## 2. The problem, in plain terms

### What companies are trying to do

They want AI to do multi-step work, not just chat. Examples:

- Read a batch of orders, check them, calculate totals, update a system.
- Pull data from three tools, clean it, and produce a report.
- Handle a support ticket end to end, including refunds or escalations.
- Run a back-office process that today needs a person clicking through
  screens.

### How it is usually done today

The AI agent is asked to **write code** (usually Python) for each task,
and that code is executed. This is the "give the robot a blank page"
approach.

### What goes wrong

| What happens | Why it hurts the business |
|---|---|
| The agent writes code that looks right but fails halfway | Work is partly done, data can be left in a bad state, and someone must clean up |
| The error is a long technical message (a "stack trace") | The agent (or engineer) spends several expensive turns guessing what went wrong |
| The same request produces different code each time | Results are hard to reproduce, test, or trust |
| The agent's code can do anything on the machine | Security and compliance teams cannot approve it |
| There is no clear record of what ran | Auditors and managers cannot see who did what, or why |
| Every step needs another model call | Costs add up quickly and unpredictably |

### The root cause

There is no reliable **"last mile"** between an AI agent's plan and safe
execution. The industry has focused on making models smarter, but has
not solved how to take a plan and run it **safely, predictably, and
auditably**.

### A simple analogy

Today it is like asking a new chef to invent a recipe from scratch every
night, then hoping the kitchen does not catch fire. What businesses
actually need is a **tested cookbook**: known ingredients, known steps,
a check before cooking, and the same dish every time.

---

## 3. Why now

Four things are happening at the same time:

1. **Agents are moving from demos to production.** Companies are past
   "cool demo" and into "this must not break."
2. **Governance is becoming mandatory.** Regulated industries need audit
   trails and controls before they can approve AI-driven work.
3. **A standard plug exists.** The Model Context Protocol (MCP) lets AI
   assistants such as Claude Code, Cursor, and OpenCode connect to tools
   without custom integration work. This is a free distribution channel.
4. **Model costs are under scrutiny.** Fewer retries and fewer wasted
   turns directly reduce spend.

The window is open now: the tools are standardising, but no clear
category leader exists for **safe, validated agent execution**.

---

## 4. The solution, in plain terms

Coldcoffee replaces "agent writes code" with **"agent assembles a
checked plan from approved blocks."**

### The four steps

1. **Discover.** The agent sees a catalogue of 66 tested building blocks
   (add numbers, filter a list, validate an email, look up a record,
   emit an event, and so on).
2. **Assemble.** The agent connects the blocks into a plan, like drawing
   a flowchart in data form.
3. **Check before running.** Coldcoffee validates the entire plan
   up front. If a step points to something that does not exist, or uses
   the wrong type of value, it stops and says exactly which step and how
   to fix it.
4. **Run deterministically.** A small engine executes the plan the same
   way every time and records every step.

### What makes it different

| Common approach | The gap | Coldcoffee's answer |
|---|---|---|
| Agent writes Python; a sandbox runs it | Errors appear at runtime; arbitrary code is a security risk | No agent-written code runs; only approved blocks |
| Workflow tools where engineers hard-code the graph | The agent cannot build or change workflows at runtime | The agent builds and reuses the graph itself |
| Raw tool calling, one model call per step | Slow and expensive; no whole-plan view | One plan, checked once, run in one pass |
| Low-code platforms | Built for humans clicking, not agents | Built for agents first, humans can read it too |

### The reuse feature (the compounding advantage)

A validated plan can be saved as a **reusable block**. Next time, the
agent calls it as a **single step**. In the demo, a 3-step regional
summary is used twice and adds only one line per use, not three steps.
Over time, a company builds a library of trusted workflows. Each new
automation gets cheaper to build than the last.

### It works with the tools companies already use

Coldcoffee connects through MCP. A team adds one configuration block and
its existing AI assistant can use it. No new programming language, no new
SDK, no rip-and-replace.

---

## 5. What is already built (proof, not promises)

| Capability | Status | Evidence |
|---|---|---|
| Plan format with versions | Built | `agent_minimiser/ir.py` |
| Pre-run checking with fix hints | Built | Static validator, error tests |
| Deterministic execution engine | Built | `agent_minimiser/engine.py` |
| 66 tested building blocks, 10 categories | Built | `agent_minimiser/primitives.py` |
| Reusable sub-workflows | Built | Components + `call` op, nested traces |
| MCP server for Claude Code / Cursor / OpenCode | Built | `agent_minimiser/mcp_server.py`, 13 tools |
| Repair loop (broken → fixed → run) | Built | `examples/repair_demo.py` |
| Realistic multi-step demo | Built | `examples/pipeline.json` |
| Side-by-side Python comparison | Built | `examples/pipeline_baseline.py` |
| Automated test suite | Built | 59 tests passing |
| Honest benchmark harness | Built | `python -m agent_minimiser.benchmark` |

This is a **working prototype**, not a slide deck. It runs end to end
today.

---

## 6. Where it creates value (use cases)

### By business function

| Area | Today | With Coldcoffee | Value |
|---|---|---|---|
| **Engineering / platform** | Agents write glue code; engineers debug it | Agents assemble validated plans | Less toil, fewer incidents |
| **Operations / back office** | Manual multi-system steps | One checked plan runs the steps | Faster turnaround, fewer errors |
| **Finance / compliance** | Cannot audit AI actions | Every step recorded with inputs and outputs | Audit-ready by default |
| **Customer support** | Agents take risky actions | Actions limited to approved blocks | Safer automation |
| **Data teams** | Fragile scripts | Reusable, tested data workflows | Reuse instead of rewrite |
| **Security** | Arbitrary code execution | No agent code runs; approved blocks only | Smaller attack surface |

### The management-level value

1. **Risk reduction.** No arbitrary agent code. Every run has a record.
   This is the difference between "interesting demo" and "approved for
   production."
2. **Cost control.** Fewer failed runs, fewer retries, fewer engineer
   hours spent reading error messages. Costs become predictable.
3. **Speed to value.** A new workflow is assembled, checked, and run in
   minutes. Reuse makes the next one faster.
4. **Vendor independence.** The approach is model-agnostic. A company is
   not locked into one AI provider.
5. **Compounding assets.** Every saved workflow becomes a reusable
   company asset, not one-off code.

---

## 7. The honest economics

Credibility matters more than a good story, so here is what the
benchmark actually shows.

### What we measured

| Demo | Plan size (approx. tokens) | Python size (approx. tokens) | Ratio |
|---|---|---|---|
| Order processing | 812 | 380 | 2.14× larger |
| Purchase pipeline | 1,045 | 447 | 2.34× larger |

**The plan format is larger than Python for small programs.** We do not
claim token savings on first drafts. Anyone who does without measuring
is selling something.

### Where the money is actually saved

- **Repair cost.** A broken plan is caught **before any step runs**, with
  the exact step and a fix hint. The demo repairs and runs in **3
  structured calls**. The Python equivalent fails at runtime with a
  generic error and no hint.
- **Engineering time.** Engineers stop debugging agent-written glue code.
- **Risk and compliance.** Audit trails and no arbitrary code reduce the
  cost of getting approval.
- **Reuse.** A workflow built once is called as one step forever.

### What still needs to be proven

- Cost to **modify** a working workflow (not just create one).
- Time-to-working under real agent runs, not toy examples.
- The point at which larger programs make the plan format cheaper than
  Python.
- Willingness to pay and the right commercial model.

We have built the instrument to measure these. The funding request is
partly to run those measurements with real customers.

---

## 8. The funding case

### Stage

Working prototype, open-source core, no revenue yet. The technical risk
is largely retired; the remaining risk is productisation, security, and
distribution.

### What the money is for

| Workstream | Share (suggested) | Why it matters |
|---|---|---|
| Core engineering and connectors | 40% | Turn prototype into a reliable product |
| Security, compliance, and audit | 20% | Required to sell to enterprises |
| Developer relations and open source | 15% | Adoption and credibility |
| Design partners and pilots | 15% | Prove value with real workflows |
| Operations and runway | 10% | Keep the team focused |

> Replace the percentages and amounts with your actual plan. The point is
> the shape: most of the money goes to product and trust, not marketing.

### 12-month milestones

| Quarter | Milestone | How we know it worked |
|---|---|---|
| Q1 | Hardened core, persistent storage, versioning, HTTP API | A workflow survives a restart and can be rolled back |
| Q2 | Security model, roles, audit log, 3 connectors | A pilot customer passes its security review |
| Q3 | Hosted beta, monitoring dashboard, 3 design partners | Real workflows running weekly |
| Q4 | General availability, case studies, pricing | Paying customers and published results |

### Key performance indicators

- Time to first working workflow: **under 5 minutes**
- Repairs needed to reach a working workflow: **2 or fewer**
- Plans caught before execution: **100%**
- Deterministic repeat runs: **100%**
- Cost per completed workflow vs Python baseline: **measured, reported**
- Design partners live: **3+**
- Security issues open at release: **0 critical**

### Risks and how we handle them

| Risk | Mitigation |
|---|---|
| Large vendors add similar checking | Move fast, stay open, go deeper on reuse and audit |
| Model providers build their own orchestration | Stay model-agnostic and deployable on-premise |
| Too complex for non-technical users | Templates, visual explorer, guided setup |
| A security incident damages trust | No arbitrary code, capability limits, independent review |
| Economics do not hold at scale | Benchmark harness and paid pilots before big spend |
| Slow enterprise adoption | Start with open source and MCP; land small, expand |

### The ask

- **Funding requested:** `$[amount]` for `[duration]` months.
- **Use of funds:** as above.
- **What it buys:** a production-ready product with paying design
  partners and measured proof of value.
- **What success unlocks:** a repeatable commercial model in a new
  category (safe agent execution) with recurring revenue.

---

## 9. What else to build to become an industry product

The prototype proves the idea. An industry product needs the following.
Items are ordered by what unlocks revenue soonest.

### A. Trust and security (must-have first)

1. **Capability controls.** Each building block declares what it is
   allowed to touch (files, network, database). Nothing else is possible.
2. **Secrets management.** Credentials are never in the plan; they are
   injected securely at run time.
3. **Audit log.** Who ran what, when, with which inputs and outputs,
   immutable and exportable.
4. **Policy engine.** Rules such as "refunds above $500 need approval."
5. **Independent security review and penetration test.**

### B. Enterprise readiness

6. **Persistent storage and versioning.** Workflows survive restarts and
   can be rolled back.
7. **Roles and permissions.** Viewer, editor, approver, admin.
8. **Single sign-on and team management.**
9. **Multi-tenancy and data isolation.**
10. **Compliance path:** SOC 2, then ISO 27001 if required.

### C. Connectivity (what makes it useful)

11. **Database connector** (Postgres, MySQL).
12. **SaaS connectors** (Slack, Jira, Salesforce, HubSpot, Stripe).
13. **HTTP and webhook blocks.**
14. **File and object storage blocks.**
15. **Scheduling and triggers** (run every hour, on an event, on a webhook).

### D. Scale and reliability

16. **Durable execution.** A run resumes after a crash instead of
    starting over.
17. **Retries and timeouts** with clear rules.
18. **Concurrency.** Independent steps run in parallel.
19. **Quotas and rate limits** per customer and per workflow.
20. **Performance work**, including a faster core only if measurements
    justify it.

### E. Developer and user experience

21. **Visual explorer.** See the plan, the run, each step, and the data.
22. **Templates gallery.** Common workflows ready to use.
23. **Test harness.** Run a workflow against sample data before
    deploying.
24. **CI integration.** Validate workflows automatically on change.
25. **Natural-language to plan.** Let a user describe a workflow and get
    a draft plan to review.

### F. Ecosystem and commercial model

26. **Workflow marketplace.** Share and sell reusable components.
27. **Partner integrations** with AI assistant vendors.
28. **Hosted cloud offering** plus self-hosted option.
29. **Usage-based or seat-based pricing**, validated with pilots.
30. **Case studies and benchmarks** published openly.

### G. Validation and credibility

31. **Paid design partners** in two or three industries.
32. **Measured cost and reliability studies** against Python baselines.
33. **Academic or analyst review** of the approach.
34. **Open specification** so others can build compatible tools.

### A simple priority rule

Do **A** and **B** before selling to enterprises. Do **C** to make it
useful. Do **D** and **E** to make it pleasant. Do **F** and **G** to
make it a business. Doing them in the wrong order wastes money.

---

## 10. What "industry product" looks like

We can call it an industry product when all of these are true:

- A new customer connects their AI assistant and runs a real workflow in
  under five minutes.
- A failed workflow is fixed by the agent without human help in most
  cases.
- Security and compliance teams approve it for production use.
- Workflows are reusable, versioned, and auditable.
- Costs per completed workflow are measured and better than the
  alternative for the target use cases.
- At least three paying customers run it weekly.
- The core is open, documented, and has an active community.

---

## 11. Glossary (plain English)

| Term | Plain meaning |
|---|---|
| **Agent** | An AI system that can take actions, not just chat |
| **Plan / workflow / graph** | The ordered steps the agent wants to run |
| **Building block / primitive** | A small, tested action such as "add" or "filter a list" |
| **Validation** | Checking the whole plan before running it |
| **Deterministic** | Same input and plan produce the same result every time |
| **Repair hint** | A short, specific message saying what to fix |
| **Component** | A saved workflow that can be reused as one step |
| **MCP** | A standard way for AI assistants to connect to tools |
| **Audit trail** | A record of what ran, when, and with what data |
| **Capability** | An explicit permission, such as "may read files" |

---

## 12. Appendix: current facts

- Version: 0.2.0
- Building blocks: 66 across 10 categories
- MCP tools: 13
- Automated tests: 59, all passing
- Demos: order processing, purchase pipeline, broken-plan repair,
  Python failure comparison
- Benchmark: plan format is 2.14× and 2.34× larger than Python for the
  two small demos; wins are in validation, repair, tracing, and reuse
- License: MIT (open source core)

Run it yourself:

```bash
python -m pytest tests -q
python -m agent_minimiser.cli pipeline
python examples/repair_demo.py
python -m agent_minimiser.benchmark
```

---

*This document is written to be read by non-technical decision makers.
Technical detail lives in `docs/ARCHITECTURE.md`, `docs/IR_SPEC.md`, and
`docs/BENCHMARK.md`.*
