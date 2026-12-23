<!--
  Installs as: .agents/llm/claude.md  (plus a thin root CLAUDE.md stub — see INSTALL.md §6).
  De-template the double-brace placeholders at install. This adapter holds Claude-family
  specifics ONLY; the canonical, LLM-agnostic methodology is .agents/METHODOLOGY.md.
-->
# Claude adapter — {{PROJECT}}

> Specifics for the Claude family (Claude Code, Claude Desktop, direct API). The canonical methodology is `.agents/METHODOLOGY.md` — read it first. This file never duplicates methodology content; it only maps it to Claude's tools and quirks.

## 1. Native tools to prefer

When running as Claude Code:

- **TodoWrite / task tracking** for executions with more than ~4 steps. Each step of `{{project}}_wiki/work/plans/{ID}.md` §4.5 becomes a tracked item.
- **Read** to open files (never `cat`/`head`/`tail`).
- **Edit** for surgical changes (preferred over `Write` on existing files — see `mandatory_planning_rule.md` §3 "punctual edits").
- **Write** only for new files or a full rewrite.
- **Bash** for git, find, grep, and the project's build/test CLI.
- **Agent** with this project's roles (§3.1): `analyst` or `mechanic` for a search of more than about five reads where only the conclusion matters, `planner` for a plan of medium/high complexity. Prefer them to the built-in Explore and Plan agents: the role fixes the model and the output contract.

## 2. Parallel calls

Whenever tool calls are independent (multiple `Read`s, independent `Bash`es), emit them **in the same response** to parallelize. Only serialize when a later call depends on an earlier result.

## 3. Models — never switch mid-session

**The prompt cache is keyed by the model.** Running `/model` in the middle of a session discards the cached prefix: the next request re-reads the entire history with no cache hit, at full input price and full latency. The same applies to `opusplan` — which resolves to different models in plan vs. execution mode, so **every plan-mode toggle is a model switch that starts a fresh cache**. Convenient, and it keeps the whole cost.

**Effort is different on recent models.** On Fable 5.1+, Opus 5.5+, Sonnet 5.5+ and Haiku 5.5, with a subscription or API key, changing the effort level keeps the cache by default; on older models it discards it. Exceptions (cloud providers, gateways, HIPAA): [Claude Code docs](https://code.claude.com/docs/en/prompt-caching), checked 2026-12-23. For a harder step on the same model, raise the effort before reaching for a sub-agent.

Choose the model **at the top of the session** and leave it there. When you need a stronger model mid-task, **dispatch a sub-agent** — it has its own context and its own cache, so the main thread's prefix is never reprocessed. That is the only way to use another model without paying the switch.

### 3.1. Roles live in `.claude/agents/`

One file per role, each declaring `model:` in its frontmatter. The kit ships templates in `core/agents/` (see `INSTALL.md`). Set, mapped to METHODOLOGY §4.2:

| Phase | Role | Runs in |
|---|---|---|
| §4.2 Task | `task-author` | sub-agent |
| §4.2.5 Analyses | `analyst` (N in parallel) | sub-agent |
| §4.2.5 Broad sweep | `mechanic` | sub-agent |
| §4.3 Plan | `planner` | sub-agent |
| **§4.4 Conducting the execution** (log, decisions, commits, gates) | — | **main thread** |
| §4.4 Closed code step | `implementer` | sub-agent |
| §4.4 Hard decision / mechanical step | `planner` / `mechanic` | sub-agent |
| §4.4.1 Agent review (clean context) | `reviewer` | sub-agent |
| §4.5 Wiki sync | `scribe` | sub-agent |

**The execution is not delegated wholesale.** Its log is live and its gates need human confirmation in the moment — an isolated sub-agent does neither. What you delegate are discrete steps, by the executor plan §4.5 gave each one.

**The plan gate also covers `implementer` and `mechanic`.** Project hooks run inside sub-agents ([hooks reference](https://code.claude.com/docs/en/hooks)), so `Edit`/`Write` stay blocked without an approved plan. The hook does not see files written through `Bash`, on the main thread or in a sub-agent.

**Pin tiers, never version names.** A tier alias resolves to the current generation, so the file does not rot when a new model ships — and it does not become the fixed role→model table that METHODOLOGY §4.2 warns against. The role's tier is a floor: the main thread can override it per invocation when the specific work calls for it.

**Effort per role is optional.** A role file also accepts `effort:` (`low` to `max`; levels depend on the model). Without it, a role on a different model from the session does not inherit the level picked there. The kit pins none: start from the model's default and set one only after comparing quality and cost on your own work.

> Any concrete line-up written down **ages**. As a rough heuristic *at time of writing*: a top-tier reasoning tier for planning and task framing, a balanced tier for analysis, review and wiki drafting, a small/fast tier for mechanical sweeps.

**The reviewer is a sub-agent for a reason beyond cost.** A fresh context is what keeps the author's reasoning out of the review, so never run the §4.4.1 review on the main thread, and pass it only the inputs the `reviewer` role lists. For a `high` tier change, Claude Code's built-in `/security-review` is a cheap extra pass worth adding.

### 3.2. Session length costs more than the model

Each request re-reads the whole session, so the biggest lever is a short one (METHODOLOGY §4.2, "One work per session"). Suggest `/clear` when a work closes and after a large plan is approved, before executing; only the human can run it. `/compact` is the fallback when the conversation holds something the files do not. Measure with `python3 .claude/skills/work-audit/sessions.py --since YYYY-MM-DD`.

## 4. Skills — native discovery

Claude Code discovers `.claude/skills/` **natively**; the catalog is readable at `.claude/skills/_index.md`. Skills do not replace METHODOLOGY or rules — they offload on-demand material.

- **Auto skills** load when their `description`/`paths` match.
- **Manual-only skills** (`disable-model-invocation: true`, e.g. `/wiki-sync`, `/wiki-lint`, `/commit`, and — if the cross-team module is installed — `/cross-team-handoff`) run **only** on explicit human request; they have side effects and depend on a human gate.

**Recipe belongs in a skill; the gate stays in the rule.** The body of a skill genuinely does not enter context until invoked — that is the one real lazy-loading lever Claude Code gives you. So when an `always_on` rule carries a long runbook, move the runbook to a skill and keep every obligation in the rule, each with enough context to stand without the recipe around it. Do **not** carry the gate markers into the skill: a marker there implies the obligation lives in a file that may never be invoked.

**When to create a skill vs. edit METHODOLOGY:** a repeatable operational workflow → skill; a large domain body relevant only to part of the repo → skill with `paths`/`user-invocable: false`; an always-true methodological principle → METHODOLOGY or a rule. Update `.claude/skills/_index.md` whenever you add/remove a skill. Do not duplicate wiki content into a `SKILL.md` — skills **point** at the wiki.

## 5. Gates and cautions

- Claude Code honors the methodology's gates **by instruction, not by lock** — unless you give it one. **Name the gate** to the human ("is the plan approved?") before advancing.
- **Optional: make the plan gate a real lock.** A `PreToolUse` hook on `Edit`/`Write`, scoped to the code directories, can read the current work's plan and refuse the edit unless it is `status: approved`. This mechanizes a rule that already exists rather than inventing one, and it means the gate stops depending on the agent remembering. Keep the scope tight (never block the wiki or the trio), resolve the work id from the ephemeral branch name with a local marker file as fallback, and document an escape hatch. **Known limit:** the hook keys on the branch name / marker file, so it cannot tell a legitimate branch from one made to get past it — an agent must never create or switch a branch, or write the marker, to clear a block; stop and ask. The branch-scope barrier and human review are the real enforcement. Note the hook cannot change the model — hooks gate tools, not model selection.
- Speed never justifies skipping a gate or a cycle step.
- When an `Agent` sub-agent generates wiki content, **validate every `file:line` citation on the main thread** before writing — the sub-agent does not share your context.

## 6. Persistent memory

Claude Code keeps a user-scoped memory (`.claude/projects/.../memory/`). Use it for **user preferences** (plan/wiki style) and **evolving methodological decisions**. Do **not** put wiki-owned content in memory — the wiki is versioned in the repo; memory is outside it.

## 7. Git workflow

> A git branching rule ships in **core** (`.agents/rules/git_branching_rule.md`, `trigger: always_on`: single-repo `main`/`dev` + plan-gated `<type>/<work_id>__<scope>` ephemerals). The **monorepo module** replaces it at the same path with the multi-app topology. The branch-creation gate below applies whenever that rule is installed (it is, by default); only a project that deliberately removed the core branching rule skips it.

- **Git via `Bash`** only. Do not invent non-standard flags.
- **Before creating a branch** (per the branching rule), validate the rule's sequence: (1) does `{{project}}_wiki/work/plans/{work_id}.md` exist? (2) is it `status: approved`? (3) does the name match the rule's syntax (kit default: `<type>/<work_id>__<scope>`)? If any fails: **stop and require the gate** — never invent a branch name.
- **Announce every git command** before running it; the human may interrupt.
- **Destructive ops need in-the-moment human confirmation** (`[y/n]`): `push --force` (even `--with-lease`) on a permanent branch; `branch -D`; `push --delete` on any permanent branch; renaming a permanent branch. Do not batch multiple destructive ops without an intermediate confirmation.
- **Never `git commit` on protected permanent branches** (e.g. `main`, `staging_*`) — those receive PRs only.
- **Host configuration** (branch protection, rulesets, required checks, merge settings, a bot's bypass): **never on your own initiative** — guide the human through the panel steps. With **explicit, per-task authorisation** you may use the API, and then the branching rule's §9.1 obligations apply: scoped to the named change, **recorded** in the execution log from-what-to-what, and **read back** instead of trusting the write's exit code. Prefer the panel whenever you would have to guess an identifier (actor id, app id) — the panel shows the real list.

### ⚠ No LLM co-authorship on commits (non-negotiable)

**Forbidden** to include `Co-Authored-By: Claude <…>` — or any trailer/footer identifying the assistant (any Claude/Anthropic model or product name, "Claude Code", context-window tags, etc.) — in commits produced via Claude Code.

Applies to: ordinary commits, merge commits (including conflict resolution), amendments, any trailer/footer (`git -c trailer.*` or heredoc), and PR descriptions created via CLI or suggested for a host UI.

**Why:** the author is the human. Commits made via Claude already carry the configured local `git user`; duplicating that via co-authorship is noise. If you generate a co-authored message by mistake, **fix it before committing**; if it is already committed, do **not** rebase to rewrite history without human approval — just avoid it next time. (An equivalent rule holds for every other agent's adapter.)

**Mechanism.** Text alone did not hold: one project found 16 violating commits on `main`, another 8 of 8 in one trio, both with the rule already written. The kit ships two layers sharing one pattern list (the kit's `INSTALL.md` §6): the `.githooks/commit-msg` hook (early feedback, only where `git config core.hooksPath .githooks` was run) and `scripts/ci/check_commit_trailers.py` in CI — the load-bearing layer, run on every PR and every push to a permanent branch, scoped to the commits being added (history already on a permanent branch is excluded).

**Remove the cause, too.** Claude Code adds its own co-author trailer and PR footer by default. The kit's `.claude/settings.json` (from `core/hooks/claude-settings.json`) sets `"attribution": false`, which stops it at the source. **It needs Claude Code ≥ 2.1.281** (the boolean form): an older client may reject the settings file, and the plan-gate hook registered in the same file is then silently gone — confirm with `/hooks` after install (INSTALL §7). Verified live: commits carry no trailer with the key and do carry one without it. A setting can be dropped by a merge or overridden in a user's local settings, so the hook and CI stay — they catch the result; the setting removes the cause.
