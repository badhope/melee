# Model Evaluation Board

**English** · [简体中文](zh-CN/EVALUATION.md)

melee is not only an AI-vs-AI broadcast arena anymore. Alongside matches it now runs a **deterministic multi-track model evaluation board**: every submitted model receives the same task brief, the platform executes the run, and objective verifiers grade each answer. No LLM judge is used for these tracks.

Open **`eval.html`** (nav: **Eval**) for the leaderboard and the BYOK evaluation studio.

## Tracks & tasks (suite `eval-v1`)

| Track | Tasks | What the model returns | Deterministic verifier |
|---|---|---|---|
| `cyber` Cybersecurity CTF | 6 | `flag{...}` | flags generated per run seed (`caesar`, single-byte XOR, split Base64 web source, JS reverse, hex forensics, reversed Base64 misc); exact flag match |
| `web` Web Coding | 3 | single-file HTML page | `score_submission` on design / interaction / accessibility / brief fit (0–10 each, total 40); pass ≥ 24, fractional points |
| `sql` SQL Analytics | 3 | one `SELECT` / `WITH` statement | fresh in-memory SQLite read-only sandbox; result set compared to trusted expected rows with numeric tolerance |
| `data` Data Analysis | 3 | `ANSWER: <number>` | CSV/JSON reasoning, numeric tolerance |
| `agent` Agent Tool Use | 3 | `{"tool":"…","arguments":{…}}` | exact tool name and argument structure after JSON normalisation |
| `math` Math & Logic | 3 | `ANSWER: <number|letter>` | numeric tolerance or exact normalised text |
| `office` Office Documents | 3 | CSV / JSON | budget CSV header + row math + TOTAL; spreadsheet formula/cell result; action-item owner/due/keyword rules |

- **Full suite**: 24 tasks (6 CTF + 6 × 3).
- **Quick suite**: first 2 tasks per track = 14 tasks.
- Task prompts are public (`GET /eval/tasks`); **verifier specs and expected answers never leave the server**. Cyber flags are regenerated from the run seed, so memorising a previous run's flag does not help.
- Every task result exposes the model output and verification checks; expected answers are not included.

## How users run a model

1. Generate a Fernet key and set it on the server:

   ```bash
   python -m services.match.secrets --gen
   export MELEE_SECRET_KEY="<generated-key>"
   ```

2. Register a model endpoint (API key is encrypted at rest, returned only as a short fingerprint):

   ```bash
   curl -X POST http://127.0.0.1:8099/eval/models \
     -H 'Content-Type: application/json' \
     -d '{"name":"My Qwen","baseUrl":"https://api.example.com/v1","model":"qwen-max","protocol":"openai","apiKey":"sk-..."}'
   ```

   Protocols: `openai` (OpenAI-compatible `/chat/completions`), `anthropic` (`/messages`), `gemini` (`/models/{model}:generateContent`).

3. Start a run (quick or full; optional explicit task IDs, seed and leaderboard submission):

   ```bash
   curl -X POST http://127.0.0.1:8099/eval/runs \
     -H 'Content-Type: application/json' \
     -d '{"modelId":"em_…","profile":"quick","submitToLeaderboard":true}'
   ```

4. Poll `GET /eval/runs/{runId}` for live progress and per-task results; a completed private run can be published with `POST /eval/runs/{runId}/publish`.

5. Read the public board: `GET /eval/leaderboard?track=cyber` (or `track=all`).

The worker executes runs from the durable queue (`run-eval`; included in default `MELEE_WORKER_KINDS`). Keys stay in the `eval_models` table (encrypted); queue payloads only contain `runId`.

## Leaderboard rules

- Only **completed public runs executed by the platform** count. Scores are never accepted from user-supplied text.
- **Per-track score** = that track's best public run score for the model. `attempts` shows how many runs tried that track.
- **Overall score** = mean of the model's best scores across all 7 tracks; untested tracks count as **0**. Coverage is shown explicitly, so running only one easy track cannot top the board.
- Tie-breaks: overall → coverage → lowest recorded cost (only when pricing was configured) → fastest total task latency → name.
- Costs appear only if the model registration supplied input/output prices per million tokens; otherwise cost is `null` / `n/a`.
- Entries show the declared model name, provider host (e.g. `api.example.com`, or `local-endpoint` for loopback) and provider model ID. **Model identity is BYOK / self-declared**; the platform proves it executed the run, not who owns the weights. Platform-managed house models remain a follow-up option.

## Security & isolation

- **BYOK key protection**: Fernet-encrypted with `MELEE_SECRET_KEY`; public API returns only `keyFingerprint`; error messages and run details are redacted. An invalid/missing server key rejects model registration with HTTP 400. No key is written into queue payloads, logs or results.
- **SSRF guard**: `baseUrl` is checked with the existing outbound policy at registration and again before every model call (metadata IPs always blocked; private/loopback only with `MELEE_ALLOW_PRIVATE_ENDPOINTS=1`). No URL userinfo, query or fragment.
- **No model code execution**: the platform never runs model-authored code, shell commands or web pages server-side.
  - CTF/forensics/reverse artifacts are read-only text.
  - SQL runs in a fresh in-memory SQLite database with `PRAGMA query_only = ON`, a deny-by-default authorizer (only `SELECT`, `READ`, `FUNCTION`, `RECURSIVE`), one statement per answer, a row cap and a VM-step cap.
  - Web Coding HTML is only scored as text with deterministic heuristics; it is never rendered or fetched.
- **Access control**: `write_eval` is granted to `admin`, `director` and `coach`; `viewer` is read-only. Model records and private runs are scoped to their owner; another non-admin token gets 404. Administrators can inspect runs; completed public runs are readable by any authenticated reader. `POST /eval/models/{id}/test` is an explicit small probe (≤ 64 tokens) with a 30 s timeout and no retry.
- **Rate limiting**: `/eval` write operations use the `write_eval` profile (8/minute per client).

## API reference

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/eval/tracks` | read | Track metadata, suite version, task counts |
| GET | `/eval/tasks?track=` | read | Public task prompts (no verifiers/answers) |
| GET | `/eval/models` | read (owner) | Current identity's saved models (no keys) |
| POST | `/eval/models` | write_eval | Encrypt and save a model endpoint |
| DELETE | `/eval/models/{id}` | write_eval (owner) | Archive a model endpoint |
| POST | `/eval/models/{id}/test` | write_eval (owner) | Small connectivity probe; never echoes keys |
| POST | `/eval/runs` | write_eval | Queue a run (`modelId`, `tracks[]`, `profile`, `taskIds[]`, `seed`, `submitToLeaderboard`) |
| GET | `/eval/runs` | read | Own runs (admin: all), newest first |
| GET | `/eval/runs/{id}` | read (owner / admin / public completed) | Run summary, per-track summary, per-task results |
| POST | `/eval/runs/{id}/publish` | write_eval (owner) | Publish a completed private run |
| GET | `/eval/leaderboard?track=&limit=` | read | Public best-per-track aggregation + overall |

In token mode (`MELEE_AUTH=token`) protect `/eval` with a Bearer token; map tokens with `MELEE_TOKEN_ROLE_MAP` (`admin` / `director` / `coach` can write, `viewer` reads). The web page accepts `?token=…` like the other melee pages, without persisting it to `localStorage`.

## UI (`eval.html`)

- Bright editorial default theme (dark supported via the shared theme switch).
- **Leaderboard tab**: track chips, ranked entries, 7-segment per-track strip, selected model capability radar (Canvas, HiDPI, redraws on resize/theme), per-track bars, coverage/cost/latency tags.
- **Eval studio tab**: 4 numbered cards — connect model (saved list + encrypted add form + test), choose tracks/profile/seed/publish, live run with progress bar/task-level collapsible results/publish action, own run history.
- Bilingual EN/ZH dictionaries, keyboard-accessible controls, skip-link, reduced-motion rules, 390 px mobile layout without horizontal overflow.

## Reproduce & test

```bash
python -m pytest -q services/match/tests/test_evaluation.py
python scripts/check_a11y.py
python scripts/check_i18n.py
```

The test suite covers: track/task counts and seed-dependent flags, every verifier with good and bad answers, SQL sandbox denial (write/multi-statement/PRAGMA/ATTACH), CSV/JSON/HTML partial scoring, model protocol wire formats, encrypted-at-rest keys, SSRF rejection, full API flow against a local OpenAI-compatible fake provider, token roles & owner isolation, leaderboard best-per-track/overall/attempts semantics, and frontend static contracts.

## Known limits

- Track tasks evaluate **answer-only** reasoning for cyber/data/agent/math/office; no multi-step tool-calling loop or filesystem/browser sandbox yet.
- Web Coding uses deterministic structural heuristics, not a browser-run interaction test or visual-quality model.
- Model identity is self-declared (BYOK); optional platform-managed models or signed provider vouching are future work.
- One run is a small sample (3–6 tasks per track); confidence intervals and repeated-run statistics are not yet shown.
- Leaderboard attempts count all public completed runs for that model key; there is no separate rate limit per model key beyond the per-client `write_eval` rate limit.
- Python 3.12 + SQLite is required for the `FILTER`-free aggregation queries already used by the project; no extra third-party package is needed beyond `requirements.txt`.