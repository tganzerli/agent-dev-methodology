---
name: work-cycle
description: Drive the task → plan → execution → wiki-sync cycle in this repository. Use when the human asks to start new work, create a task, generate a plan, execute an approved plan, or record an execution. Includes pre-plan analysis triage (parallel agents), an executor for each plan step, and the clean-context agent review before the human gate. Applies the methodology in .agents/METHODOLOGY.md.
---

# Work Cycle

Encapsulates the 5-step work cycle described in `.agents/METHODOLOGY.md` §4. **Read that file if it is not already in context.**

## Principle

Every piece of work in this repo produces a trio bound by **work_id** (`YYYY-MM-DD_slug`):

- `{{project}}_wiki/work/tasks/{ID}.md` — human request
- `{{project}}_wiki/work/plans/{ID}.md` — generated plan (human gate)
- `{{project}}_wiki/work/executions/{ID}.md` — live log (kept during execution)

> **Language:** the trio content (task/plan/execution) and any wiki page are authored in **{{KNOWLEDGE_LANG}}**. Code and identifiers stay English. If the knowledge language was not set at install (the value above is still a template placeholder), ask the human before writing content.

## When to apply

- Human describes a new problem/feature → create a **task** (if none exists).
- Before the plan → run the **pre-plan analysis triage** (§1.5); if warranted, dispatch agents in parallel and synthesize.
- Human asks for a plan → follow `.agents/rules/mandatory_planning_rule.md` and generate a **plan** (with the `Pre-plan analyses` section).
- Human approves the plan → start the **execution log** and execute.
- Human asks to close → mark the execution `done` and offer to run `/wiki-sync`.

## Step-by-step flow

### 0. Context pre-flight (optional)

If the session is cold (you did not resume recent work) or other agents/machines may have updated the repo, **suggest** `/sync-context` before starting — it makes sure the LLM reads the latest state of code and wiki. Do not fire the skill automatically; only propose it when the context matches. See `.claude/skills/sync-context/SKILL.md`.

### 1. Task

If there is no task yet, ask the human. If the human described the problem in the conversation, offer to materialize it as a task before proceeding.

Minimal template for `{{project}}_wiki/work/tasks/{ID}.md` (use the installed `{{project}}_wiki/work/tasks/_template.md`):

```markdown
---
title: {Human slug}
type: task
work_id: {YYYY-MM-DD_slug}
scope:
  area: []          # single-repo: modules/areas touched
  # apps: []        # monorepo module only
  # packages: []    # monorepo module only
status: open
updated: {YYYY-MM-DD}
summary: One sentence — what the work delivers.
topic: []
related: []
---

# {Title}

## Context

{What the human wants and why}

## Acceptance criteria

- [ ] {Criterion 1}
- [ ] {Criterion 2}

## Related sources

- {Links to external sources, contracts, etc.}
```

#### Models come from the roles

Do not ask the human to pick a model per phase, and do not switch the session's model. Dispatch the role (METHODOLOGY §4.2): each one already pins a tier. The tier is a floor, so override it for one dispatch when the work calls for it (a `high` risk review, a deep trade-off analysis) and say why in one line. The human may override any choice.

### 1.5. Triage and pre-plan analyses

Before writing the plan, run a **triage session**: decide whether **prior analyses** would materially improve the plan (the *what*) or how to conduct it (the *how*).

**When analyses are worthwhile** (at least one trigger):

- Current behavior/architecture of the code is uncertain and changes the shape of the plan.
- More than one viable approach exists and the choice depends on investigation.
- Cross-boundary or external-contract impact (in a monorepo, cross-package/cross-app).
- Risky/irreversible change, or an area unknown to the agent.

**When to skip** — record `analyses: not needed` + one justification line and go straight to §2:

- Small, mechanical, or already well-understood task.

**If analyses are needed:**

1. **Decompose into discrete, independent analysis questions** — each self-contained and answerable in isolation. Independence is what enables parallelism; only chain (sequential) when one analysis genuinely depends on another's result.
2. **Dispatch in parallel** — one question per agent, **all `Agent` calls in the same response** (see `.agents/llm/*`). Use `mechanic` for sweeps and `analyst` for questions that need interpretation; raise the tier for a deep trade-off analysis.
3. **Each agent returns findings with `file:line` citations.**
4. **Synthesize on the main thread and validate the citations** — sub-agents do not share your context. A finding without a verifiable citation → `⚠ unverified`.

**Only after analyses close** → write the plan (§2). The synthesis enters the plan as a dedicated **`Pre-plan analyses`** section, right after the frontmatter and before §4.1 (see §2). The human gate remains the plan approval — triage/analysis does **not** waive or pre-empt that gate.

### 2. Plan

Always follow `.agents/rules/mandatory_planning_rule.md` (§4.1 through §4.7), written in **{{KNOWLEDGE_LANG}}**.

The plan must open with a **`Pre-plan analyses`** section (right after the frontmatter, before §4.1 Summary and understanding) containing the synthesis of §1.5 with its `file:line` citations — or the note `analyses: not needed` when triage waived them. §4.1 through §4.7 must reflect what the analyses found.

**Gate:** do not execute any code before the human explicitly approves.

Add frontmatter to the plan:

```yaml
---
title: {Human slug}
type: plan
work_id: {YYYY-MM-DD_slug}
scope: { area: [] }   # or apps/packages in a monorepo
status: draft         # draft → approved → executed (or cancelled | aborted)
risk: medium          # low | medium | high — METHODOLOGY §4.4.1
updated: {YYYY-MM-DD}
related: []           # wikilinks to the knowledge pages the plan touches
---
```

**Give every §4.5 step an executor** (`[main]`, `[implementer]`, `[mechanic]`, `[planner]`), with files and a done-when command for each delegated step that changes files. If every step came out `[main]`, check once whether that is true or a habit.

Plan §4.4 must state the **risk tier**, the **verification** command and **how to revert**. Propose the tier from what the change touches (read `REVIEW.md` "Always high risk"), never from who writes it; the human confirms it with the approval.

### 2.5. Create branch (after plan approved, before executing)

Applies whenever `.agents/rules/git_branching_rule.md` is installed — the core ships a single-repo variant by default, and the monorepo module replaces it at the same path. Only a project that deliberately removed the branching rule skips this step and goes straight to §3.

With `plans/{ID}.md` at `status: approved`, create the physical branch **before** starting the execution. Canonical rule: `.agents/rules/git_branching_rule.md`. **If a tool already created a branch or worktree for the session, do not create a second one** — check its base and rename it in place with `git branch -m` (core rule §4.7; monorepo: §4.5 and `git-runbook` §3.1); the validations below still apply.

**Mandatory validations before `git checkout -b`:**

1. `{{project}}_wiki/work/plans/{work_id}.md` exists.
2. The plan frontmatter has `status: approved`.
3. The name follows the installed rule's syntax. Kit default: `<type>/<work_id>__<scope>`, with one scope (in a monorepo, a single app or a single package, never two).

See `.agents/rules/git_branching_rule.md` for the exact branch types and canonical commands; do not hardcode them here.

**Anti-patterns:**

- ❌ Creating a branch before the plan is `approved` (violates the gate).
- ❌ Committing directly on a permanent branch.
- ❌ Double scope in one branch, where the rule uses scopes — split the work instead.

### 3. Execution

When you start executing, create `{{project}}_wiki/work/executions/{ID}.md` from the template in `{{project}}_wiki/work/executions/_template.md`. Keep it **live**: update after each completed step, record divergences from the plan with justification.

Status: `in_progress` → `done` or `aborted`.

**Fresh session first, after a large plan is approved.** Before the first step, suggest `/clear` and resuming with the `work_id`: the task, the plan and the log are on disk. Write there first anything that only the conversation holds.

**Run each step on its executor.** For `[implementer]` and `[mechanic]` steps:

1. **Brief** the role with the step, its files, the plan §4.3 excerpt, the done-when command, the working directory and the constraints. For a `[mechanic]` transform that needs a script, say so and name the approved plan. It sees nothing else.
2. Steps that touch **different files** and do not depend on each other may run in parallel, in the same response, **only if neither done-when command can see the other's half-finished edit** (a whole-project build or test does). When in doubt, run them one at a time.
3. **Verify before ticking:** read the `git diff` of the step and check the done-when output. Run the command again when the output is missing or doubtful.
4. If it returns a doubt or fails twice, decide on the main thread or send it up to `planner`. Do not re-dispatch the same brief.
5. The main thread writes the log and makes the commits.

**Reading during the execution:** a search expected to take more than about five reads, where only the conclusion matters, goes to `analyst` or `mechanic`.

**Validations carry evidence.** For each one, record the command and the tail of its output (a few lines — the summary line of a test run, the exit code). "Passed" with no output is `⚠ unverified`. Run the plan's §4.4 verification command too.

### 3.5. Agent review (clean context)

After the last step and its validations, before flagging the human. Skip only for tier `low`, writing `skipped — low` in the execution's "Agent review" section.

1. **Commit the work on the ephemeral branch** (the execution already records its commits), so the reviewed range is a real `base..head` — `base` is the commit the branch started from. Fix rounds add commits; before the PR, fold them into the work's logical commits (one commit = one reversible unit, no "WIP"/fix-up commits left — clean up with a local interactive rebase). Never commit on a permanent branch to get a range: without an ephemeral branch, review `git diff <base>` of the working tree and record the reviewed state as `working tree @ <date>`.
2. **Dispatch the `reviewer` role** with only: the round number and range; plan §4.1 and §4.4; the task's acceptance criteria; the path to `REVIEW.md`; from round 2, the findings already reported. **Do not** pass the execution's activity log or summarize how the code was written — that is the contamination the clean context exists to avoid. Tier `high`: ask for **deep** mode (explore callers and non-local effects); a higher model tier is allowed for that pass.
3. **Validate each finding on the main thread** — open its `file:line`; a finding whose evidence does not hold is `wrong`.
4. **Answer every finding** in the "Findings and outcome" table: `fixed`, `wrong`, `intentional` or `nit-ignored`. For a named class, fix every instance in one commit.
5. **New round only if an `Important` finding was fixed.** The next round reviews only `last-reviewed-head..new-head`. Nits are fixed in passing, never re-reviewed on their own.
6. **Cap: 3 rounds.** If round 3 still reports `Important` findings, do not fix-and-review again: record a divergence and bring the human the open findings and the choice — accept the fixes under their review, or rethink the approach (amend the plan).
7. **Promote before closing** (METHODOLOGY §5.6): `/work-find` each `Important` finding's subject; if it already appeared in earlier work, fix it at the source (check, test, instruction line, rule clause with provenance). A `wrong`/`intentional` pattern becomes a `REVIEW.md` "Do not flag" line. Record it in the "Promoted to" column.

The reviewer's verdict **never** substitutes the human gate below.

### 4. Human review

When the execution closes, flag it and wait for review before touching the wiki. Tell the human what the tier asks of them (METHODOLOGY §4.4.1):

- **`low`** — read the execution log: validations and divergences.
- **`medium`** — the log plus the reviewer's findings and outcomes; open the diff where a finding points.
- **`high`** — the full diff.

If the execution drifted into a riskier path than planned, say so: the tier only goes up.

### 5. Wiki sync

After human approval, invoke `/wiki-sync {ID}` — propagates the changes to the knowledge pages (`{{project}}_wiki/<knowledge dirs>/`, `cross-cutting/`, etc.). See the `wiki-sync` skill.

When the work is closed and the human brings another one, **suggest a fresh session** (`/clear`) before starting it (METHODOLOGY §4.2, "One work per session").

### 6. Promote knowledge — *(monorepo module only)*

If the **monorepo module** is installed and the current branch is a per-app dev branch, invoke `/promote-knowledge {ID}` after `/wiki-sync` to bring the touched knowledge layer to the canonical branch. See `.agents/rules/knowledge_source_of_truth_rule.md` and the `promote-knowledge` skill (both installed by the monorepo module). **Single-repo projects have no second branch to promote to — skip.**

## Anti-patterns

- ❌ Skipping the plan-approval gate.
- ❌ Writing directly into knowledge pages without going through `/wiki-sync`.
- ❌ Adding `{{project}}_wiki/work/` pages to `{{project}}_wiki/_meta/index.md` (use `{{project}}_wiki/work/_index.md`).
- ❌ Rewriting the whole plan when the human asks for a punctual adjustment (use surgical edits — `mandatory_planning_rule.md` §3).
- ❌ Mixing two pieces of work in one ID. One piece of work = one ID = one trio.
- ❌ Writing the plan before the pre-plan analyses (§1.5) close.
- ❌ Dispatching analyses for a trivial/mechanical task (overhead with no return), or creating analysis questions that depend on each other (kills the parallelism).
- ❌ Treating triage/analysis as if it replaced the plan-approval gate — the human gate stays at §2.
- ❌ Switching the session's model to match a phase. Dispatch the role instead.
- ❌ Doing a step marked `[implementer]` or `[mechanic]` on the main thread without recording why.
- ❌ Delegating a small edit or an open decision (the briefing costs more than the work, or the sub-agent guesses).
- ❌ Starting the next work in a session still full of the previous one without suggesting `/clear`.
- ❌ Reviewing the diff on the main thread that wrote it, or giving the reviewer the execution's reasoning.
- ❌ A fourth review round, or a round opened only to chase nits.
- ❌ Lowering the risk tier during execution, or letting the reviewer's verdict stand in for the human gate.

## work_id naming

Format: `YYYY-MM-DD_short-slug-in-kebab-case`.

- Date = the task's creation date.
- Slug = 2-5 words, no stopwords (e.g. `diary-schedule-service`, not `the-new-diary-service`).
- Lowercase, hyphens. No underscore, space, or accents.
