# Golden set hand-check

For each question below, read the question, the answer and the document excerpt. Then change the
`Verdict:` line to one of:

- `keep`: the question is clear, the answer is right and complete, and it is answerable from the document
  (for info_not_found: the document really does not give the asked detail).
- `drop`: anything wrong (ambiguous question, wrong or incomplete answer, a fact that is not in the
  document, or the question gives the answer away). Add a few words after `drop:` saying why.

Leave the rest of the file as it is. Then tell Claude "review done".

## gld_001 (basic, jira)

**Question:** What is the maximum duration for Just-In-Time (JIT) sudo access recommended by InfoSec for a cross-team secondment involving privileged maintenance on a shared internal lab machine?

**Answer:** 8 hours

**Facts the judge checks:**
- The recommended maximum duration is 8 hours
- This applies to JIT access via PAM

**Supporting quote:** "Recommend JIT access via PAM with max 8 hours, renewal only with manager + security approval."

<details><summary>Document: Temporary elevated sudo for cross-team secondment and laptop ownership transfer — policy clarification (5,369 chars, first 8,000 shown)</summary>

```text
description:
Issue summary: HR requests guidance for a 10-working-day cross-team secondment where the engineer (temporary assignee) needs ephemeral elevated sudo on a shared internal lab machine and will physically take their primary laptop to a partner office for two weeks. We need clarity on: (1) allowed duration and approval path for temporary sudo; (2) the canonical owner of the laptop asset during a short-term location transfer (HR assigned vs receiving team); (3) required steps for KMS/credentials and service-account access while the device is offsite; (4) checklist items IT must perform before/after return to satisfy audit and asset tracking.

Impact: Policy ambiguity delaying secondment start (team is asking for green light). Potential risk to security posture if sudo is granted without timeboxed controls or if asset ownership/chain-of-custody is unclear for KMS/HSM access and corporate VPN requirements.

Background: The employee is a mid-level infra engineer on Platform (ID redacted). HR approved secondment to Partnerships team for knowledge transfer. Duration: two calendar weeks (10 working days). The employee will take their company-issued laptop offsite (partner office, EU region) and needs to run privileged maintenance on a lab host (internal-us-east shared GPU node) during the secondment window. Past tickets show ad-hoc short sudo grants have varied between 3 days and 2 weeks; security wants a more prescriptive flow.

Requested outcome: A concise, operational runbook we can follow for this case that answers approval path, minimum controls (MFA, Just-In-Time access, audit logging), device hand-off documentation, and any required key-rotation or service-account deactivation/rotation on return.

requested_actions:
Confirm approved duration for temporary sudo/JIT access for a cross-team secondment
Specify approvers (HR + receiving manager + InfoSec?) and required Jira/Syslog entries
Confirm whether laptop ownership for a short transfer remains with HR (asset custody) or with receiving team, and which ticketing flow to use for chain-of-custody
List mandatory pre-departure IT checklist (disk encryption, latest patches, VPN config, recorded serial/asset tag, KMS access policy review)
List mandatory return checklist (credential rotation, device health scan, asset receipt acknowledgement, re-enrollment timeline)
Provide recommended Just-In-Time (JIT) mechanisms: ephemeral sudo via bastion, RBAC expiry, MFA enforcement, session recording/tracing endpoints

comments:
2026-03-10 - Aisha Patel: Filing on behalf of HR (Rebecca L.) — we need to avoid delaying start date next Monday. Can SRE/InfoSec advise the minimal acceptable guardrails?
2026-03-10 - Marcus Chen (HR Ops): For short secondments we usually leave laptop ownership with HR but record receiving team in the asset ticket. Need confirmation if that remains policy-compliant for EU travel.
2026-03-11 - Lina Gomez (InfoSec): Do not grant open-ended sudo. Recommend JIT access via PAM with max 8 hours, renewal only with manager + security approval. Also require session recording for any root actions on prod-like hosts.
2026-03-11 - SRE Lead (Tom Reyes): The shared lab GPU node (internal-us-east) is in the 'non-prod' cluster but has access to KV-backed datasets. We can approve a scoped sudo for specific service accounts. Will need a PR to ops-config and an 'expiring' ACL in the gateway. Tom -> linking INT-365091 (prestage-onboarding script) for reference on automating ephemeral granting.
2026-03-12 - Aisha Patel: HR requests a one-page checklist we can attach to the employee offer/secondment letter. Also: what to do should the employee be unable to return on schedule?
2026-03-12 - Security (J. O'Neill): If the device will travel to EU, ensure full-disk encryption is verified and endpoint DLP agent is active. If the device will connect to partner networks, require split-tunnel restrictions and corporate VPN mandatory with device posture checks. Recommend rotating any service account creds touched within 48 hours of return.

investigation_notes:
Checked asset inventory: laptop serial 7C-XX-YY currently assigned to employee; last inventory confirmation 2025-11-04; warranty/MDM status OK
Reviewed past tickets for temporary sudo: patterns show 3-10 day grants with varying controls; no consistent JIT mechanism documented
Examined IAM policies: we have automated expiring keys for cloud roles but not for SSH sudo on internal lab hosts; ops-config PR template exists to add expiring ACLs
Checked legal/regulatory flag: travel to EU may trigger data transfer considerations depending on datasets accessed; partner office confirmed no sensitive datasets will be accessed, but confirm before granting KV access

resolution_notes:
Pending InfoSec final approval and an ops-config PR to create an expiring ACL and session recording config. HR needs a short checklist doc to attach to secondment email. Target: produce checklist + ephemeral-sudo runbook by 2026-03-15.

next_steps:
InfoSec to confirm maximum allowed JIT window and approver list (target 2026-03-13)
SRE to open ops-config PR to wire expiring ACL and session recording (target 2026-03-14)
IT to verify full-disk encryption and DLP status and update asset ticket with chain-of-custody steps (target 2026-03-13)
HR to prepare secondment attachment with checklist once runbook provided
```
</details>

Verdict: keep

## gld_002 (basic, linear)

**Question:** What is the namespace prefix used for the stable string error codes defined in the runtime validator changes?

**Answer:** RVD.

**Facts the judge checks:**
- The namespace prefix for stable string error codes is RVD.

**Supporting quote:** "define stable string codes with short namespace 'RVD.' (e.g., RVD.MISSING_FIELD, RVD.TYPE_MISMATCH, RVD.VALUE_OUT_OF_RANGE, RVD.PATTERN_MISMATCH)"

<details><summary>Document: Param validator fuzz harness and error metadata enrichment (6,947 chars, first 8,000 shown)</summary>

```text
description:
Design and implement an enriched JSON parameter validation system and a parallel fuzz-testing harness. The goal is to produce machine-actionable, developer-friendly error metadata for tool/function calls while preserving backward compatibility and minimizing runtime overhead. Deliverables: (1) schema extension for optional error-hint metadata, (2) runtime validator changes that surface structured error fields (error_code, span, severity, suggested_fix, example_fix), (3) a fuzz/coverage harness to exercise edge cases and surface mismatches between schema and runtime, (4) SDK mappings for human-friendly messages, and (5) telemetry codes and sampling rules for noisy errors.

acceptance_criteria:
Introduce a schema extension field (x-redwood-error-hints) that authors can optionally include in JSON parameter schemas without breaking legacy validators
Runtime validator returns, for any validation failure, a stable set of top-level string fields: error_code, user_message, machine_hint, field_path, span_start, span_end, severity
Validators preserve current error text for existing callers unless the caller opts-in to structured errors via an Accept header or an SDK flag
Fuzz harness discovers at least 95% of schema-required edge cases in the canonical test corpus and produces reproducible traces for failures
SDKs (JS and Python) expose a convenience mapping that converts structured errors into an IDE-friendly format with suggested_fix examples
End-to-end tests cover error telemetry ingestion and verify sampling thresholds (default: 1% for high-volume errors, 100% for P0 failures), and all telemetry uses stable numeric codes
Performance overhead for validation (median p50) is <5% for typical request payloads with the new metadata enabled, and <1% when disabled
Implementation includes feature-flagged rollout plan and a canary in a single customer org before wide release

technical_notes:
Schema extension design: use x-redwood-error-hints at the same level as properties in JSON Schema. Allowed keys: suggested_fix (string), examples (array of strings), severity_hint (string enum: low|medium|high), telemetry_code (string). This stays optional and ignored by older validators.
Runtime validator changes: modularize validation pipeline to return a canonical ValidationFailure record exposed as flat string fields in the API layer. Avoid nested JSON in surface contract to simplify SDK consumers.
Error codes: define stable string codes with short namespace 'RVD.' (e.g., RVD.MISSING_FIELD, RVD.TYPE_MISMATCH, RVD.VALUE_OUT_OF_RANGE, RVD.PATTERN_MISMATCH). Map legacy text messages to codes in a deterministic table.
Telemetry: attach telemetry_code from schema when present, else map to generated RVD.* code. Add sampling metadata and a severity mapping for ingestion pipeline.
Backcompat: maintain existing textual errors unless the client sends Accept: application/vnd.redwood+json;version=2 or toggles SDK structuredErrors flag. This preserves current behavior for all customers by default.
Fuzz harness: implement generative fuzzing that uses field shapes + constraints (minLength/maxLength/enum/format) to produce boundary cases; include corpus replay mode to recreate failing traces with deterministic seeds.
Security: redact sensitive values from suggested_fix and examples before storing or sending to telemetry. Default redact rules: token-like strings, email addresses, and long numeric sequences.
SDK ergonomics: JS SDK returns an ErrorWithMeta containing machine_hint and suggested_fix; Python SDK returns a StructuredValidationError with .to_human() helper.
Exposing spans: span_start/span_end are byte offsets into the raw request body. For streaming inputs we will fallback to field_path only; streaming byte offsets are not required in MVP.
Testing: add unit tests for mapping table, fuzz harness regression tests, and integration tests against a toy tool manifest repository.

implementation_plan:
Design review (2d): finalize x-redwood-error-hints spec and mapping table. Deliverable: confluence doc and spec JSON examples.
Runtime prototype (5d): add ValidationFailure canonical record and a feature flag to toggle structured errors at runtime. Do not change default error response yet.
Fuzz harness (6d parallel): implement generator and corpus replay. Integrate into CI with nightly runs and failure artifact storage.
SDK mappings (4d): JS + Python modifications to parse structured errors, expose helpers, and default to legacy text for older endpoints.
Telemetry plumbing (3d): attach telemetry_code and severity to validation spans; add sampling controls to ingestion config.
Canary rollout (3d): enable structured errors for internal test org and one small external customer under NDA. Collect perf/UX/telemetry signals.
Docs & examples (2d): update API docs with schema extension examples, migration notes, and troubleshooting guidance.
Full rollout (1d): flip default flag after signoff and monitor metrics for regressions.

qa_plan:
Unit tests for all error_code mappings and behavior toggles
Integration tests simulating legacy clients to ensure they still receive legacy text messages
Fuzz harness nightly runs with regression detection and deterministic replay artifacts stored in S3
Performance benchmark runs comparing baseline vs structured errors at P50/P95/P99 with representative payloads
Manual UX review of SDK error formatting in VSCode and PyCharm with sample developer workflows
Canary verification checklist: validation correctness metrics, error volume deltas, telemetry ingestion health, memory/CPU overhead, and privacy leak scan for example strings

risks:
Performance: extra metadata extraction and redaction could increase CPU and latency for large payloads. Mitigation: lazy-evaluate suggested_fix and examples only when structured mode enabled.
Privacy: suggested_fix or examples may inadvertently include PII. Mitigation: built-in redaction rules and a denylist; run privacy audit during canary.
Backcompat: clients may begin depending on new fields before GA. Mitigation: opt-in only via Accept header or SDK flag until stable API version released.
Noise: increased telemetry volume for low-severity errors. Mitigation: default sampling rules and allow project-specific overrides.
SDK fragmentation: different SDKs may format messages inconsistently. Mitigation: shared formatting helpers in a common repo and cross-SDK tests.

comments:
2026-03-10 Maya Chen: Created initial ticket and drafted acceptance criteria. Asked Alejandro to own runtime changes.
2026-03-11 Alejandro Ruiz: Completed first-pass spec for x-redwood-error-hints; added sample schema containing suggested_fix and examples. Uploaded to Confluence link above.
2026-03-12 Maya Chen: Scheduled design review for 2026-03-15. Noted that streaming inputs require special handling for spans — scoped to post-MVP.
2026-03-12 QA: Added requirement to include privacy/redaction audit during canary.
```
</details>

Verdict: keep

## gld_003 (basic, google_drive)

**Question:** For the FinSight POC pre-warm proposal, what is the blended hourly cost estimate if using A100-equivalent GPUs for both the pre-warm and dynamic pools, assuming an 8-minute burst within the hour?

**Answer:** The blended hourly cost is $11.05/hr.

**Facts the judge checks:**
- The scenario uses A100-equivalent GPUs for both pre-warm and dynamic pools.
- The burst duration is 8 minutes within an hour.
- The calculated blended hourly cost is $11.05/hr.

**Supporting quote:** "For an 8-minute burst inside an hour: blended hourly = ( (8/60)*35.84 + (52/60)*7.17 ) = $11.05/hr on average that hour."

<details><summary>Document: Pre-warm demand forecast pool proposal for customer-POC (8,303 chars, first 8,000 shown)</summary>

```text
Purpose:

Quick-working proposal for a hybrid pre-warm + predictive autoscaling pool for Customer-POC (internal alias: FinSight) — goal is to meet 99th%-tile latency SLOs during bursts while minimizing idle GPU costs for dedicated pools. This is a lightweight workshop artifact; not final architecture.

Background / customer constraints (from discovery):
- FinSight is testing generator-heavy features (assistant + summarization) with mixed traffic: daytime enterprise peaks and long-tail asynchronous bursts (scheduled nightly batches).
- Required SLO: p99 < 450ms for 256-token responses for interactive routes; background batch jobs can be slower.
- Expected concurrency profile for POC: baseline 150 req/min sustained, peak bursts up to 1200 req/min for <10 minute windows.
- Model mix: 60% LLM-v1 (quantized 4-bit), 30% LLM-v2 (fp16 distil), 10% reranker (small).
- KV-cache expected to improve cost on repeated prompts: assume 25% effective prefix cache hit in steady-state, drops to 5% during brand-new-burst traffic.
- Security: Dedicated pool required (no multi-tenant sharing for this customer).

Design goals / constraints:
- Make tradeoff between warm capacity (idle cost) and cold-start latency.
- Use predictive scaling to pre-warm GPUs when forecast shows imminent burst (based on 5–15 min horizon).
- Maintain graceful degradation: fallback to lower-cost model variant (LLM-v1-quantized) for non-critical traffic when under-provisioned.
- Keep ops complexity low: prefer components we already have in Redwood (autoscaler hooks + routing policies).

Proposal summary (high-level):
1) Hybrid pool split: pre-warm pool (small, always-on), dynamic autoscaling pool (reacts to live load), and a cold standby group (paused; can be spun up with burst policy).
   - Pre-warm pool: 2 x A100-80GB equivalent (or 6 x L4 depending on customer preference) to keep p99 for small sustained load and to serve immediate burst headroom.
   - Dynamic pool: minimum 0, scale up to N based on target throughput and predicted arrivals.
   - Cold standby: snapshot images ready to attach, warm boot target 2–4 minutes (acceptable for background jobs).

2) Predictive autoscaler algorithm: lightweight: EWMA on recent request rate + weekday/time-of-day multiplier + rapid detection of 2x jumps. If forecasted short-term demand (next 5 min) > current capacity * target_util, pre-warm additional GPUs.
   - target_util set to 65% of per-GPU token throughput to keep p99 headroom.
   - Use short-term forecast window (5 min) for pre-warm decisions, longer window (30 min) for scale-out to dynamic pool.

3) Warm-up strategy and routing: when pre-warming, route lower-SLA/low-cost variants to cold capacity and reserve pre-warm for interactive SLO-bound requests. Include automatic KV-cache priming by replaying a small sample of recent hot prefixes (privacy check: only synthetic or customer-approved samples).

4) Fallbacks: automated model-fallback route policy prioritizing availability over fidelity. If capacity constrained, switch 20–40% of traffic to quantized variant with instrumentation to track quality drop.

Assumptions for cost model (base numbers intentionally conservative):
- GPU hourly on-demand equivalent costs (Redwood internal pricing):
  - A100-80GB equiv: $3.20 / GPU / hr
  - H100 equiv: $5.90 / GPU / hr (higher perf; use only if required)
  - L4 equiv: $0.70 / GPU / hr (low cost, good for quantized models)
- System overhead (orchestration / storage / networking): 12% of GPU spend
- Average tokens produced per request: 160 tokens (response) + 20 input tokens = 180 total
- Tokens/sec per GPU (varies by model):
  - LLM-v1 quantized on L4: ~200 tokens/sec
  - LLM-v1 quantized on A100: ~720 tokens/sec (better batching/kernels)
  - LLM-v2 fp16 on A100: ~420 tokens/sec
- p99 safety factor: provision for 1.6x concurrency on top of average to protect latency SLOs

Quick scenario calc (sustained baseline + peak minutes):
Inputs: baseline 150 req/min, peak 1200 req/min for 8 minutes, mix as above, avg tokens 180.
1) Convert to tokens/sec:
   - baseline: 150 req/min * 180 tokens / 60 = 450 tokens/sec
   - peak: 1200 req/min * 180 / 60 = 3600 tokens/sec
2) Effective tokens/sec per GPU (weighted by model and cache): assume overall effective tok/s per A100 = 600 tok/s after accounting for model mix and cache drop during burst.
3) GPUs required (with p99 safety 1.6x):
   - baseline GPUs = ceil((450 / 600) * 1.6) = ceil(1.2) = 2 GPUs (matches pre-warm pool)
   - peak GPUs = ceil((3600 / 600) * 1.6) = ceil(9.6) = 10 GPUs total
   - Delta for dynamic scaling = 8 GPUs (10 - 2) to be scaled up during bursts.

Cost estimate (per-hour during patterns):
- If using A100 equiv for both pre-warm and dynamic:
  - Idle cost (pre-warm 2 GPUs): 2 * $3.20 = $6.40/hr + overhead => $7.17/hr
  - Peak cost (10 GPUs): 10 * $3.20 = $32.00/hr + overhead => $35.84/hr
  - For an 8-minute burst inside an hour: blended hourly = ( (8/60)*35.84 + (52/60)*7.17 ) = $11.05/hr on average that hour.
- If using L4 for pre-warm and A100 for dynamic:
  - Pre-warm 6 L4 equiv: 6 * $0.70 = $4.20/hr + overhead => $4.70/hr (gives similar p99 for small sustained loads)
  - Dynamic A100 usage only during burst: 8 GPUs * $3.20 = $25.60 + overhead => $28.67 for the 8-min window; blended similar calc => ~ $9.05/hr that hour.

Notes on cost tradeoffs: using many small L4 instances for pre-warm shifts cost to more network/packing overhead but saves A100 idle dollars. If the customer value curve favors low-cost idle (typical enterprise POC), L4 pre-warm + A100 dynamic is recommended. If model fidelity requires H100-class perf even for interactive SLOs, base numbers rise ~1.8x; we should only recommend H100 after perf benchmarking.

Operational runbook (sketch):
- Pre-warm autoscaler: maintain pre-warm target = 2 A100 (or 6 L4) always-on.
- Predictive autoscaler job (runs every 60s): compute EWMA forecast, if forecast > threshold, trigger pre-warm action: attach 2 GPUs (scale step) and start routing test traffic; continue until forecast satisfied or reach cap.
- Cold standby boot pipeline: keep images and kernel caches snapshot-ready; test boot periodically (weekly) to keep AMI warm.
- Observability: instrument per-model token/s, per-GPU util, cold-start latency histogram, cache-hit rates. Create alert: sustained util > 80% for 2 minutes => escalate to runbook to increase pre-warm target.

Quality / evaluation plan for POC:
- 1-week baseline: validate capacity math (measure effective tok/s per GPU under POC batch).
- Synthetic burst tests: 3x synthetic bursts (1200 req/min for 8–12 min) during business hours to validate scale-up time and p99 latency.
- Two canaries: model-fallback canary (10% traffic) to measure fidelity drop; pre-warm canary (route 5% of users to pre-warmed L4 path) to verify cache priming and hit rates.

Open questions / unknowns (action items):
- Exact token throughput per GPU for customer models — need perf runs with customer's model weights (ACTION: GH perf-job #42).
- Customer acceptance of quantized fallback for a portion of traffic (ACTION: Solutions AE to confirm with FinSight PM).
- Warm-boot time for cold standby on customer infra (ACTION: infra-eng to measure boot time on staging).
- Licensing/instance availability in customer-preferred region (ACTION: infra-supply check).

Immediate next steps to move POC forward:
- Schedule 2-hour workshop with customer + infra (owners: Aisha, Marcus).
- Spin up micro-benchmark with one A100 and one L4 using sample prompt set (owner: Diego).
- Draft SLA tradeoff one-pager for customer decision: cost vs p99 (owner: Sana).

Appendix: quick sensitivity notes
- If EV (expected burst frequency) increases (bursts > 3/hr), pre-warm more aggressively (3–4 A100 equiv) — cost grows linearly.
- If KV-cache can be primed to 40% effective hit on bursts, peak GPU need drops ~20% (re-run numbers).
- If customer prefers lower complexity: recommend simple min=2, max=12 reactive autoscale with 90s cooldown; will
```
</details>

Verdict: keep

## gld_015 (basic, jira)

**Question:** What was the observed 95th percentile latency for the triage-chat route in the HelixHealth US-East deployment after the adaptive prefetch threshold update caused the initial performance degradation?

**Answer:** The 95th percentile latency increased from approximately 420ms to approximately 2.4s.

**Facts the judge checks:**
- The 95th percentile latency increased to approximately 2.4s.
- The baseline 95th percentile latency was approximately 420ms.

**Supporting quote:** "95p latency increased from ~420ms to ~2.4s on two routes."

<details><summary>Document: Adaptive prefetch threshold caused latency spikes with per-route quant profile mismatch; need safe traffic-exit and rollback guidance (4,591 chars, first 8,000 shown)</summary>

```text
description:
Issue summary:
HelixHealth observed an abrupt 95th and 99th percentile latency increase following our runtime's adaptive prefetch threshold update combined with a per-route 8-bit quant profile. The customer is on Dedicated capacity in us-east and reported degraded production SLAs for critical inference routes (medical-summarization and triage-chat).

Impact:
- 95p latency increased from ~420ms to ~2.4s on two routes.
- 99p tail rose to ~4.1s.
- Small but steady 5xx spike from baseline 0.02% to 1.8% within a 30m window.
- Customer-facing errors and timeouts causing partial outage for automated triage flows.

Why this ticket: The customer suspects the adaptive prefetch threshold mechanic increased aggressive KV cache eviction when mixed with a new per-route quant profile, producing repeated cold-prefetches and amplification of tail latency. They need a safe, low-risk exit plan to return to stable latency while preserving tenant isolation and without a full model revert.

steps_to_reproduce:
1) Customer runs sustained mixed-length chat workload against route 'triage-chat' pinned to openllm-redwood-quant-8bit.
2) System warmup occurs then traffic pattern shifts to lots of short prompts followed by occasional long summaries.
3) After adaptive prefetch threshold update (flag enabled), observed periodic bursts of long latencies and 5xx.
4) Reproduce window captured between 2026-03-12T09:20-09:55 UTC in customer logs.

logs:
[2026-03-12T09:23:12Z] request_id=abc123 route=triage-chat model=openllm-redwood-quant-8bit result=timeout latency=4100ms
[2026-03-12T09:23:13Z] serving-runtime WARN kv-cache: evicted session_id=xyz due_to=prefetch_threshold
[2026-03-12T09:24:05Z] request_id=def456 route=medical-summarization model=gpt-neox-20b result=200 latency=2400ms
[2026-03-12T09:24:05Z] scheduler INFO batch_size=1 reason=cache-miss
[2026-03-12T09:25:00Z] prometheus metric:serve_5xx_rate{route="triage-chat"} 0.018

investigation_notes:
Hypothesis 1: Adaptive prefetch threshold lowered the retention window for small sessions causing frequent cold KV cache misses for mixed-length sessions.
Hypothesis 2: Per-route quant profile 'openllm-redwood-quant-8bit' has slightly different memory footprint, causing eviction heuristics to trigger earlier per-GPU leading to scheduling fallback to single-request batches.
Telemetry: tenant's per-GPU memory pressure spiked coincident with eviction logs. GPU memory pressure reported ~78% to ~96% in the 09:20-09:30 window.
Reproduction attempts on staging with identical load reproduced tail latency only when both adaptive prefetch flag and per-route quant profile were active. Disabling either flag removed spike in staging.
Risk assessment: Full model revert for dedicated tenant requires capacity coordination and ~45m of redistribution; customer wants lower-risk immediate mitigation.
Suggested immediate mitigations: 1) Temporarily increase prefetch retention threshold for this tenant to previous value. 2) Force route to use fallback quant profile (higher precision) for a rolling minute to observe impact. 3) If safe, move heavy long-form requests to a separate scaled pool (traffic-shed) while restoring baseline settings.

comments:
2026-03-12 10:05 - Ethan Cole (Support): Customer submitted heap and perf traces. They cannot tolerate >1s 95p latency on triage-chat; asking for a hotpath rollback option.
2026-03-12 10:22 - Maya Patel (SRE): I'm seeing eviction stamps in the runtime logs matching customer timestamps. Preparing an emergency config toggle that targets only this tenant route.
2026-03-12 11:03 - Eng on-call (R. Alvarez): Confirmed quant profile causes ~12% increase in token decode memory for 8-bit path under our kernel selection. Proposing traffic-split 90/10 to fallback model as an experiment before global revert.
2026-03-12 11:47 - Ethan Cole (Support): Customer agreed to a staged traffic-split and prefers we avoid full capacity redistribution during business hours. Approved 90/10 traffic-split to fallback model for 20 minutes as test.
2026-03-13 08:15 - Maya Patel (SRE): Executed tenant-scoped prefetch retention increase (rollback to baseline) at 2026-03-13T08:12 UTC. Initial telemetry shows 95p decreased to ~480ms within 6 minutes. Monitoring continues.

resolution:
Triage in progress. Temporary tenant-scoped prefetch retention increase applied as low-risk mitigation; follow-up steps include a controlled 90/10 traffic split to fallback quant profile and coordinated capacity rehydration if needed. Final resolution pending post-observability window and customer sign-off.
```
</details>

Verdict: drop: judge also checks the ~420ms baseline, which the question does not ask for

## gld_020 (basic, hubspot)

**Question:** For the mid-market SaaS customer evaluating a migration to Redwood Dedicated infrastructure, what was the specific p95 latency target established for the agent-assist chat function during their January discovery call?

**Answer:** The target was for chat token-latency p95 to be less than 120ms.

**Facts the judge checks:**
- The target was for chat token-latency p95 to be less than 120ms.

**Supporting quote:** "established targets: chat token-latency p95 <120ms"

<details><summary>Document: Retainly Labs (2,651 chars, first 8,000 shown)</summary>

```text
Account summary: Retainly Labs — mid-market SaaS (customer retention + churn-prevention). Evaluating Redwood Hosted → Dedicated migration to replace current LLM provider (LuminAI). Goals: reduce unit cost, improve p95 latency for agent-assist chat, preserve prompt parity for extraction pipelines.

Recent timeline (bullets):
- 2025-11-05: inbound signup, initial API keys used; quick smoke tests showed good quality on general prompts.
- 2026-01-10: discovery call (Maya + Leo) w/ CTO Emma Ruiz, ML Lead Javier Park; established targets: chat token-latency p95 <120ms, nightly embedding throughput ~1M docs/day, cost sensitivity — current spend ~$30k/mo.
- 2026-01-28: hosted POC started (3 weeks). POC design: mirror production prompts (PR-001 suite), evaluate latency, cost, and extraction F1 for 8 critical templates.
- 2026-02-12: POC mid-point: Redwood hosted shows ~20% lower p95 latency, token cost estimate -25% with batching & prefix cache. Two prompt families (invoice parsing, promo-code extraction) show regressions (15-25% F1 drop) vs LuminAI.
- 2026-02-15: deep dive w/ SE (Leo) — proposed compat layer: lightweight wrapper to normalize tokenization/stop sequences, fallback routing to specific Redwood model variants, logging hooks for regression detection. Agreed to run prompt tuning and eval harness.
- 2026-02-22: delivered POC report (see Drive). Action items: SE to run targeted prompt rewrites + eval; pricing team to model Dedicated reserved capacity + burst; infra to validate VPC peering feasibility; Legal to prepare DPA + SLA edits.

Notes from calls / quotes:
- CTO Emma: "Primary blocker is parity on extraction tasks — we cannot accept regressions for fraud detection signals."
- ML Lead Javier: "If Redwood can show consistent F1 after prompt-tuning, moving to Dedicated makes economic sense."

Technical notes / constraints:
- Need VPC peering + private endpoints for Dedicated. Must support KMS-managed keys and audit log retention >=12 months. Data residency: US-EAST primary.
- Integration plan: start with Redwood Hosted to finalize prompt parity, then migrate traffic to Dedicated using compat layer (toggle router) over 6-week migration window. Canary rollout strategy required.

Open questions:
- Will Redwood offer tokenization parity tools or a prebuilt compat shim?
- SLA metrics for model fallbacks (when variant downgraded).

Next steps (short):
- Leo to deliver tuned prompt pack and rerun eval by 2026-03-10.
- Pricing to provide Dedicated quote (reserved + burst) by 2026-03-15.
- Legal to send initial DPA redlines by 2026-03-20.

Attachments: POC deck, security FAQ, Fireflies transcripts (IDs above).
```
</details>

Verdict: keep

## gld_023 (semantic, confluence)

**Question:** During a production incident where model inference latency exceeds SLOs, if the issue persists for 15 minutes and initial containment fails, which specific team or role must the incident commander escalate to for deeper kernel-level investigation?

**Answer:** Platform SRE

**Facts the judge checks:**
- The escalation occurs after 15 minutes if the issue persists.
- The target of the escalation is the Platform SRE.

**Supporting quote:** "If unchanged after 15 minutes, escalate to Platform SRE for kernel-level investigation."

<details><summary>Document: Incident lifecycle orchestration and notification templates (11,097 chars, first 8,000 shown)</summary>

```text
Summary

This document defines the standardized incident lifecycle orchestration used by Redwood Inference SRE and Platform teams. It contains:
- a concise incident classification matrix and SLO thresholds,
- an ordered runbook for common service classes (serving runtime, model routing, cache failures, and networking),
- an escalation matrix with clear ownership,
- on-call rotation and game day playbook templates, and
- copy-ready status page and customer communication templates for each incident phase.

Scope

Applies to all production services that provide inference capabilities (hosted API, Dedicated, and Private control plane). Does not replace service-specific runbooks; instead this is the orchestration and communications layer that ties those runbooks together.

Owners and roles

- Incident Commander (IC): typically the first senior on-call for the owning service team. Responsible for overall triage and customer communications.
- Primary Responder: on-call engineer assigned to the affected service. Leads technical mitigation steps.
- Platform SRE: supports systemic failures (networking, infra, capacity).
- Communications Lead: product or support engineer who owns status page & customer messages.
- Postmortem Author: assigned after recovery; owns a blameless postmortem and follow-up tasks.

Severity classification (quick reference)

| Severity | Symptom examples | Availability impact | Typical initial action | Pager? | Escalation lead |
|---|---|---:|---|---:|---|
| Sev0 (Critical) | Global outage (hosting API down), control plane unreachable, major data loss | Total or near-total outage for >50% customers | Pager and immediate conference bridge | yes | IC + Eng Director |
| Sev1 (High) | Large regional outage, major API latency regression causing timeouts | Significant degradation affecting many customers | Pager, rapid mitigation, traffic steering | yes | IC + Platform SRE |
| Sev2 (Medium) | Single-region degraded performance, increased error rates for a subset of routes | Partial customer impact, workarounds available | Channel alert (Slack) | maybe | Primary Responder |
| Sev3 (Low) | Minor errors, performance under SLO in non-critical path | Informational | Ticket and monitor | no | Service owner |

SLOs and thresholds

- Platform availability SLO (global): 99.95% monthly for request success (2xx/3xx) across hosted API.
- Latency SLO: p95 generation latency < 350ms for short requests (<=128 tokens).
- Error budget policy: weekly burn above 2% of monthly error budget triggers immediate review and possible canary rollback.

Immediate containment checklist (first 10 minutes)

1. Acknowledge pager in on-call channel and start an incident thread.
2. IC creates an incident channel (#incident-<short-name>-<YYYYMMDD-HHMM>).
3. Triage: confirm scope (global/region/customer), affected models/routes, recent deploys, and capacity events.
4. Apply short-lived mitigation: scale up reserved capacity, enable fallback model variant, or toggle rate-limiter to shed non-critical traffic.
5. Post initial status to status.redwood.ai (see templates below).
6. If Sev0/Sev1, stand up a conference bridge and invite Platform SRE, Primary Responder, and Communications Lead.

Detailed runbooks (select service classes)

A. High latency / tail-latency spike (serving runtime)

1. Identify affected endpoints: `curl -s https://metrics.redwood.ai/query?service=serving&window=5m` (internal metrics endpoint).
2. Confirm p95 and p99 from Grafana dashboards: `Dashboard: Runtime > latencies > p95/p99` (link).
3. Check recent kernel/driver updates on GPU fleet: `fleetctl recent-updates --since 1h`
4. Inspect runtime logs for KV cache thrashing or OOMs: `kubectl -n serving logs -l app=runtime -c runtime --tail 200`
5. Mitigations (ordered):
   - Temporarily reduce batch size for the affected model in the route config: `redwoodctl route update --route <route> --batch-size <smaller>`
   - Enable model fallback to smaller quantized variant: `redwoodctl model override --route <route> --model <variant>`
   - Add ephemeral nodes to the pool (if autoscale lagging): `k8s-autoscaler scale --pool serving-pool --delta +4`
6. Confirm impact reduction and update status message. If unchanged after 15 minutes, escalate to Platform SRE for kernel-level investigation.

B. Cache/KV eviction causing regeneration storms

1. Check cache hit ratio: `redis-cli info stats` or dashboard.
2. If hit ratio < 10% and requests spike, enable prefix caching for hot prefixes: `redwoodctl cache configure --route <route> --prefix-caching true`
3. Increase KV-TTL as a temporary measure and add circuit-breaker to limit cold-start concurrency: `redwoodctl cache set-ttl --route <route> --ttl 600`
4. If root cause is capacity, spin up additional cache replicas and route small percentage of traffic to standby cache.

C. Model-serving OOMs or kernel crashes

1. Identify crashing pod: `kubectl -n serving get pods --selector=model=<model-name>`
2. Describe crash: `kubectl -n serving describe pod <pod>` and `kubectl -n serving logs <pod> --previous`
3. If reproducible on a specific model variant, remove that variant from rotation and redirect to a known-good variant.
4. Collect core dump and upload to /artifacts/incidents/<id>/ for research.

Escalation matrix and contact rules

- Primary Responder (first 10 min): attempt containment and basic mitigation.
- If issue persists 15 minutes (Sev1) escalate to Platform SRE.
- If lack of progress after 30 minutes or service impact widens (Sev0), involve Eng Director and Product TPM.
- For customer-impacting incidents (any customer SLA at risk) notify Customer Success within 20 minutes.

Escalation contact table:

| Role | Pager | Slack handle | Backup |
|---|---|---|---|
| Primary Responder | pager:svc-team | @svc-oncall | @svc-senior |
| Platform SRE | pager:sre | @platform-sre | @sre-lead |
| Eng Director | pager:dir | @eng-dir | @vp-eng |
| Customer Success | pager:cs | @customer-success | @cs-lead |

On-call rotation & handoff checklist

- Rotation cadence: 1 week for service primary on-call.
- Handoff process (10 min): outgoing must post a Handoff Note in #oncall-handoffs with:
  - current incidents and their status,
  - ongoing mitigations and TODOs,
  - saddest alarms and any scheduled changes in the next 24 hours.
- Shadowing: new oncallers shadow for first 48 hours with a senior oncall.
- On-call health: limit to 3 on-call weeks / quarter per engineer; opt-out and replacements handled by team lead.

Game day plan (quarterly)

Objective: validate orchestration and communications in a low-risk environment. Each game day tests a different failure mode (large-scale latency spike, cross-region partition, model rollback).

Standard game day flow:
1. Pre-game checklist (1 week out): pick scenario, notify participating teams, create test incident channel, and provision test tenants.
2. Execution (hour): trigger scenario via the agreed simulated fault injection harness (link to harness).
3. Observability: runbook author monitors dashboards and ensures metrics are captured.
4. Communications: practice status page updates and CS messaging.
5. Post-game: 48-hour retrospective with action items assigned.

Status page & customer communication templates

- Best practices for customer messages: be timely (within 20 minutes for major outages), factual, and set expectations for the next update. Use clear placeholders for impacted regions, estimated time to fix (ETTF), and mitigation steps.

Template: Initial status (post within 20 minutes)

Title: "[Incident] Service disruption affecting inference API — investigation underway"
Status: Investigating
Impact: Some customers in <region(s)> may experience elevated latency and errors when calling /v1/generate.
Scope: A subset of model routes; not all customers.
What we are doing: Our engineers have identified increased tail latency in the serving runtime and are performing mitigations including traffic steering and model fallbacks.
Next update:
```
</details>

Verdict: keep

## gld_024 (semantic, slack)

**Question:** For the Japanese and Chinese translation service version currently under onboard CI testing, what is the immediate operational mitigation strategy if the quantized model exhibits character dropping due to punctuation handling errors?

**Answer:** Route Japanese and Chinese traffic back to the float32 (fp32) version of the nadeshiko-v1 model and mark the quantized q5-int4 build as quarantined until the root cause is identified.

**Facts the judge checks:**
- Japanese and Chinese traffic should be routed to the nadeshiko-v1 fp32 model.
- The q5-int4 build must be marked as quarantined.

**Supporting quote:** "immediate mitigation: roll ja/zh traffic to nadeshiko-v1 fp32 for now, and mark q5-int4 build quarantined until bisect."

<details><summary>Document: eng-ml (2,492 chars, first 8,000 shown)</summary>

```text
emily: Quick heads-up — bringing up nadeshiko-v1 q5-int4 (onboard CI) and seeing weird punctuation attachment for ja/zh samples :thinking_face:
ken: can you paste a minimal repro?
emily: sure — float32 vs q5-int4 detok from ja->en test set:
'''
src: 今日は（きょう）はいい天気ですね。
float32: Today (kyou) is nice weather.
q5-int4: Today (kyou)is nice weather.
'''
mira: missing space after closing paren — tokenizer seems to attach ')' to previous token in quant decode path. happens for fullwidth punctuation too?
emily: also seen with Chinese quotes and corner brackets:
'''
src: 「明日は、【会議】があります。」
float32: "Tomorrow, [meeting] is scheduled."
q5-int4: "Tomorrow, [meeting]is scheduled."
'''
olga: interesting — token ids? maybe vocab remap got shifted in packed kernels.
emily: ran --dump-step-ids; float32 vs q5-int4 differ at boundary ids:
'''
float ids: [4001, 88, 220, 305, 12]
quant ids: [4001, 88, 220, 30512]
# last two merged into single id in quant path
'''
ken: that smells like an index overflow / concatenation bug in the quantized subword lookup. could also be a decoder table alignment issue when using fused ops.
bench-bot: bench summary 1795001235 1 q5-int4 gains ~4.6x throughput but ja->en chrF falls 3.1 points on punctuation-heavy subset.
mira: reproduce locally with the exact runtime image?
emily: replicated on CI image (same docker sha) and on a local machine with our q5-int4 runtime. tokenizer-only runs match float32, so it's inside the decode/runtime.
olga: immediate mitigation: roll ja/zh traffic to nadeshiko-v1 fp32 for now, and mark q5-int4 build quarantined until bisect. ops-bot can we schedule a routing change? :pray:
ops-bot: routing change drafted: ja/zh -> nadeshiko-v1-fp32 canary at 2026-03-23T08:00Z, 100% for 1 hour then 50% for 6 hours. alert if chrF delta > 1.0.
ken: next steps: 1) run git-bisect across quant kernel commits that touched fused_lookup / vocab_pack; 2) add punctuation-focused samples to our regression suite (ja/zh fullwidth parens, corner brackets, quotes); 3) add an instrumented decode path that emits token ids after each fused op for debugging.
emily: created a ticket and attached CI artifacts + failing samples. linking reviewers @ken @mira.
mira: i'll start the bisect, will ping infra if we need to repro on the exact HW.
olga: heads-up for CS: if customers report low-quality translations in jp/zh, we'll coordinate a short note and the fallback.
emily: thanks all. I'll update once bisect yields a suspect commit. :white_check_mark:
```
</details>

Verdict: keep

## gld_025 (semantic, confluence)

**Question:** For a standard internal hire where the proposed salary falls within the published compensation range, who is responsible for giving the final approval on the compensation, and how long is the service level agreement for that decision?

**Answer:** The People Partner is responsible for the final approval. There is no specific compensation decision SLA mentioned for within-band approvals, but the People Partner has a 24-hour SLA for the initial completeness check.

**Facts the judge checks:**
- The People Partner approves within-band base compensation.
- The Compensation Approver is not involved in within-band base compensation decisions.
- The People Partner has a 24-hour SLA for their initial completeness check.

**Supporting quote:** "People Partner initial completeness check: 24 hours."

<details><summary>Document: Offer Rationale Kit and Decision Traceability Protocol (8,251 chars, first 8,000 shown)</summary>

```text
Summary:\nThis document defines Redwood Inference’s standard for composing, approving, and storing offer rationales and the associated decision traceability artifacts. It ensures hires, internal promotions, and compensation exceptions are: auditable, defensible, and consistent with compensation bands, legal constraints, and diversity-equity goals.\n\nScope:\n- Applies to all full-time, part-time, contractor conversion offers, internal promotions with comp changes, and any off-band or sign-on exceptions.\n- Excludes routine offer renewals that are administrative (see HR payroll runbook).\n\nGoals:\n- Capture the evidence and approver trail for every offer.\n- Reduce time-to-offer without sacrificing compliance or manager accountability.\n- Provide a searchable decision log for audit, calibration, and future reference.\n\nWhen to use this kit:\n1) New hire offers (external candidates).\n2) Internal promotions or role changes that change pay, grade, or equity.\n3) Any requested deviation from published comp bands or standard sign-on practices.\n\nRoles & responsibilities:\n- Hiring Manager: Provide role context, candidate assessment, and initial compensation recommendation. Responsible for writing the offer rationale.\n- People Partner (Recruiter/HRBP): Validate market data, flag policy exceptions, submit to approval workflow, and ensure documentation is complete.\n- Compensation Approver (Finance/People ops): Final sign-off on off-band requests and any non-standard equity.\n- Legal (when applicable): Review clauses for regulated hires or international hires with special contract terms.\n- Hiring Committee (optional): For senior ICs, managers, and leadership hires; provides recorded consensus notes.\n\nProcess (step-by-step):\n1. Manager completes the Offer Rationale Template (section below) within the ATS or People Ops portal. Attachments: candidate resume, interview scorecards, reference check summary, market comp data (LinkedIn/levels.fyi/internal comp pulls).\n2. People Partner checks completeness and market alignment; if within band, marks for People Partner approval.\n3. If the request is off-band or includes sign-on/relocation/equity exceptions, route to Compensation Approver.\n4. Compensation Approver reviews within 48 hours (SLA). Approver either Approves, Requests more justification, or Rejects.\n5. Upon approval, People Partner issues the offer and saves the executed offer letter and signed acceptance to the candidate record.\n6. All artifacts are archived to the Offer Decision Log (see Documentation & storage).\n\nApproval matrix (roles vs authority):\n| Decision type                         | Hiring Manager | People Partner | Compensation Approver | Legal |\n|---------------------------------------|----------------|----------------|-----------------------|-------|\n| Within-band base comp                 | Recommend      | Approve        | N/A                   | N/A   |\n| Off-band base comp (+/- 10%)          | Recommend      | Recommend      | Approve               | N/A   |\n| Off-band base comp (> +/-10%)         | Recommend      | Recommend      | Approve (CFO signoff)| N/A   |\n| Sign-on bonus / relocation             | Recommend      | Recommend      | Approve               | N/A   |\n| Equity > standard grant               | Recommend      | Recommend      | Approve               | N/A   |\n| Non-standard clauses (NDAs/IP/custom) | Recommend      | Recommend      | Recommend             | Review|\n\nTime targets & SLAs:\n- People Partner initial completeness check: 24 hours.\n- Compensation Approver decision on off-band: 48 hours.\n- Total time-to-offer target (from verbal approval to written offer): 24 hours for within-band; 72 hours for off-band.\n\nOffer Rationale Template (required fields):\n- Role (title, team, location):\n- Reason for hire (replace headcount, new capability, critical business need):\n- Candidate summary (2–3 sentences):\n- Recommended base salary: $ value + currency\n- Market comp evidence: source links and median comp for role/level\n- Equity recommendation: RSU/option amount, vesting, and rationale\n- Sign-on or relocation: amount and justification\n- Off-band explanation (if applicable): why standard band does not apply; examples of market constraints or candidate unique skills\n- Interview score summary: list of interviewers and final scores (attach scorecards)\n- References summary (positive/concerns)\n- People Partner notes: market context and recommended approver route\n- Approvals: name, role, timestamp, decision (approve/deny/conditional)\n\nRequired attachments checklist:\n1. Resume/CV\n2. Interview scorecards (PDF)\n3. Reference check notes\n4. Market comp evidence (screenshots, reports)\n5. Draft offer letter\n\nDocumentation & storage:\n- All completed templates and attachments MUST be stored in the centralized Offer Decision Log (serviced by People Ops). Entry keys: candidate ID, role ID, hiring manager, date, approval chain.\n- Archive retention: 7 years for hires (legal/regulatory requirement for some locations).\n- Access: restricted to People Ops, Compensation, hiring manager, HRBP, and Legal (on request).\n\nAudit & reconciliation:\n- Quarterly audit: sampling of 10% of hires for compliance with template and approvals. Audit owner: Head of People Ops.\n- Monthly calibration: cross-team review of high-band and off-band approvals to surface systemic issues.\n- Metrics reported: average time-to-offer, % off-band offers, median approved deviation from band, diversity indicators for hires.\n\nDecision traceability fields (machine/searchable):\n- decision_id: unique UUID\n- created_by: user id\n- role_id, candidate_id, manager_id\n- approval_chain (ordered list of approver ids)\n- final_decision, decision_timestamp\n- attached_documents_ids (list)\n(These fields are implemented in the People Ops portal schema — use the portal form; do not try to replicate ad-hoc spreadsheets.)\n\nEscalation & exceptions:\n- If Compensation Approver does not respond in 48 hours, escalate to Head of People Ops.\n- For international hires with country-specific rules, Legal must be looped before offer issuance.\n- Emergency hires (market-critical within 7 calendar days): use the Emergency Approval route and document retrospective approvals within 5 business days.\n\nTraining & rollout:\n- People Ops runs a 30-minute training for hiring managers and recruiters covering the template and the approval workflow.\n- New manager checklist (must complete prior to first hire): Attend training, review 5 sample rationales, and shadow an offer review.\n\nAppendix: Example filled rationale (redacted)\n- Role: Senior Inference Engineer, Serving Runtime\n- Reason: Replace departed senior IC to maintain backlog velocity on kernel optimizations\n- Candidate summary: Ex-ML infra engineer with 7 years in inference systems, specialized in kernel fusion and quantization.\n- Recommended base: $180,000 USD (Level: IC4)\n- Market evidence: Internal median for IC4 is $170k; external offers indicate $175–185k in Bay Area; candidate has direct experience shipping open-source kernels.\n- Equity: 8,000 RSUs one-time grant (above standard 6,000) justified by rare skill set and retention risk.\n- Sign-on: $10,000 (relocation assistance).\n- Interview scores: 8/10 average across system design and coding; references positive.\n- Approvals: People Partner (Elena Gomez) — approved; Compensation Approver (Finance) — approved.\n\nAppendix: Quick checklist for hiring managers (pre-offer)\n1. Complete Offer Rationale Template in portal.\n2. Attach scorecards, references, market evidence.\n3. Confirm headcount and requisition is active.\n4. Notify People Partner to start approval route.\n5. Do not verbally commit off-band terms prior to Compensation Approver sign-off.\n\nRelated resources and links:\n- Offer letter templates (People Ops template library)\n- Compensation bands and leveling guide\n- Offer Decision Log (People Ops portal)\n\nOwnership & con
```
</details>

Verdict: drop: SLA part ambiguous; doc gives a 24h within-band time-to-offer target, answer says no SLA

## gld_032 (semantic, jira)

**Question:** When customers on the dedicated tier experience latency spikes because the router performs a synchronous check against the registry for every request containing a tool URL, what was the immediate workaround provided before the permanent code fix was deployed?

**Answer:** Customers could disable the dynamic negotiation by setting the router feature flag 'dynamic_tool_negotiation' to false, or they could include the tool_schema directly in the request payload to bypass the negotiation step.

**Facts the judge checks:**
- The workaround involves disabling the dynamic negotiation feature flag in the router.
- An alternative immediate relief method is to include the tool schema directly in the request payload.

**Supporting quote:** "Workaround: For immediate relief customers can disable dynamic negotiation via router feature flag 'dynamic_tool_negotiation=false' or include tool_schema in request payload to avoid negotiation."

<details><summary>Document: Dynamic tool discovery (capability negotiation) added per-request roundtrips causing end-to-end latency spikes and timeouts (6,068 chars, first 8,000 shown)</summary>

```text
description:
Issue summary: Customers observed intermittent end-to-end request latency spikes and occasional 120s request timeouts for calls that use external tool invocation. Root cause traced to the new dynamic tool discovery / capability negotiation flow which performs a synchronous per-request capability check against the tool registry when a tool URL is present in the request. Impact: Multiple customers on Dedicated tier (BeaconHealth first reported) experienced increased p95/p99 latencies for requests that include tool invocation metadata. This caused some long-running customer calls to hit application-level timeouts and surface as 504/timeout errors. Environment: Prod (us-east-1), dedicated cluster for BeaconHealth. Regression window began ~2026-03-09 04:30 UTC, correlated with a router rollout that enabled dynamic negotiation by default.

steps_to_reproduce:
1) Use customer account on dedicated cluster with a request that includes a tool invocation (tool_url header + tool_schema omitted).
2) Send 50 concurrent generation requests with short prompt (~40 tokens) that trigger tool capability negotiation path.
3) Observe per-request traces and latency; p95 often spikes >800ms and tail >1.2s. Some requests hit client-side 60s/120s timeouts depending on caller config.
4) Toggle router feature flag 'dynamic_tool_negotiation' to false and repeat: p95 returns to baseline (~120-150ms).

observed_behavior:
Service traces show synchronous RPC to tool-registry/service-discovery for capability negotiation on every request when a tool_url is present. Each negotiation adds 120-350ms depending on cache miss. Because negotiation is synchronous and blocking the request flow, overall request latency increases and tails spike. Customers reported 504/timeouts for long-running sessions and increased error rates on routes that combine short LLM generation with tool calls.

expected_behavior:
Capability negotiation should be cached or executed asynchronously so that per-request overhead is minimized. On cache hit the latency overhead should be negligible (<10ms); on cache miss negotiation should use async prefetch or background warm-up without blocking the generation path.

investigation_notes:
Initial triage: BeaconHealth reporting spikes 2026-03-09. Support ingested trace and found negotiation RPCs chained before generation start.
Distributed trace snippets show negotiation RPCs originate in router pre-handler and block the request path until capability resolution completes.
Perf profiling: cache hit latency ~8-12ms, cache miss latency 120-350ms due to remote schema fetch and TLS handshake to external tool endpoints.
Change correlation: router v2.14.0 rollout (PR https://github.com/redwood-inference/router/pull/112) enabled feature 'dynamic_tool_negotiation' by default on 2026-03-09 04:20 UTC.
Hypothesis: enabling negotiation by default exposed many requests with previously-unused tool_url header to synchronous negotiation path, dramatically increasing per-request hops and tail latency.
SRE confirmed increased 5xx/timeouts on dedicated clusters that had non-empty tool_url traffic patterns (coincides with BeaconHealth usage).
Customer provided sample request and agreed to run AB test toggling the flag; toggling off returned latencies to baseline within 5 minutes.
Related: SUP-99231 shows a similar symptom but was traced to preflight serialization—linked for follow-up harmonization of negotiation and preflight logic.

resolution_notes:
Workaround: For immediate relief customers can disable dynamic negotiation via router feature flag 'dynamic_tool_negotiation=false' or include tool_schema in request payload to avoid negotiation. Permanent fix: rolled out router v2.14.1 which adds an in-memory negotiation cache with TTL 10m and background prewarm on first tool discovery; also introduced a new header 'x-rw-tool-negotiation-mode' to opt into async-negotiation mode. Patch deployed 2026-03-12 09:40 UTC to affected dedicated clusters. Follow-ups: (1) extend cache to shared cache layer for multi-instance warm hits (INT-1124). (2) Add metrics for negotiation cache hit rate and per-request negotiation latency to Console dashboards (task created: ENG-ops backlog). Customer confirmed resolution on 2026-03-12.

comments:
2026-03-10 - Asha Patel (Support): Customer BeaconHealth reported p99 spikes and intermittent 120s timeouts on routes containing tool_url. Added traces and sample requests to ticket.
2026-03-10 - Miguel Torres (SRE): Reproduced locally against a repro cluster; saw negotiation RPC per-request. Workaround: disable 'dynamic_tool_negotiation' feature flag on router—latency returns to baseline.
2026-03-11 - Elena Park (Customer Success): BeaconHealth confirmed that disabling the flag reduced errors and improved response times for their workloads. They're OK with a temporary workaround but request a permanent fix.
2026-03-11 - Ravi Shah (Engineers - Serving): We isolated the router change; PR 112 introduced negotiation middleware. Plan: add short-lived in-memory negotiation cache and background prewarm on first tool discovery. Will ship patch to router and serving-runtime.
2026-03-12 - Miguel Torres (SRE): Rolled out router patch v2.14.1 with negotiation cache (TTL=10m) to affected dedicated clusters at 2026-03-12 09:40 UTC. Monitoring shows p95/p99 back to normal and no new timeouts. Marking resolved pending customer confirmation.
2026-03-12 - BeaconHealth (Customer): Confirmed on 2026-03-12 12:05 UTC that error rate returned to baseline and no further timeouts observed.

logs:
2026-03-09T04:31:12Z router[pid:4578] INFO negotiation: start lookup tool_url=https://tools.beaconhealth/api/health request_id=abc123
2026-03-09T04:31:12Z tool-registry[pid:113] DEBUG resolve: schema not found in local cache -> remote fetch (latency=210ms) request_id=abc123
2026-03-09T04:31:12Z serving-runtime[pid:221] WARN request-blocked: waiting for negotiation request_id=abc123 elapsed=210ms
2026-03-09T04:31:13Z router[pid:4578] ERROR request-timeout: client timeout after 120s request_id=def456
```
</details>

Verdict: keep

## gld_035 (semantic, google_drive)

**Question:** In the plan for measuring how much signal we lose when drastically reducing the volume of trace data we keep, what are the specific fractions of trace samples tested and the two main criteria that must be met for the experiment to be considered a success?

**Answer:** The specific fractions are 0.01, 0.05, 0.1, 0.25, and 0.5. The success criteria are that 95% of high-severity incidents have at least one trace at a sample rate of 0.1, and that query cost increases by less than 25% compared to the baseline.

**Facts the judge checks:**
- The sample rates swept are 0.01, 0.05, 0.1, 0.25, and 0.5.
- 95% of high-severity incidents must have at least one trace at a sample rate of 0.1.
- Query cost increases must be less than 25% versus the baseline.

**Supporting quote:** "Sweep sample_rate = [0.01, 0.05, 0.1, 0.25, 0.5]"

<details><summary>Document: Signal surface notation and sampling experiments (7,349 chars, first 8,000 shown)</summary>

```text
Purpose:\nA compact guide for a consistent signal surface notation (metrics + trace attributes) and a set of small, repeatable sampling experiments we can run to measure query-cost vs signal fidelity tradeoffs. This is an engineering-facing working doc — goal is to get consensus on naming, minimal attribute set, and a few experiments we can run during Q4 rollouts.\n\nScope / assumptions:\n- Applies to tokenized text inference paths (hosted + dedicated) and embedding pipelines.\n- Focus on operator-visible signals (what humans use during investigation) rather than heavy internal microbench metrics.\n- We deliberately prefer compact attribute sets to keep cardinality low for dashboards and traces (tenant, route, model.family, sequence_bucket).\n\nHigh-level requirements (operators):\n- Fast triage: can answer \"is this a capacity, model, or tenant problem\" in <5 min for high severity incidents.\n- Low-cost dashboards: per-minute panels should not blow query budget; prefer sampled traces and aggregated rollups for long tails.\n- Reproducible investigation: traces and metrics must contain anchor IDs to correlate a trace to the raw request/prompt record (hashed id).\n\nSignal surface notation proposal (naming + compact attributes):\n- Metric naming convention: <component>.<noun>.<stat> e.g. edge.request.count, runtime.decode.p99, kv.prefetch.hit_rate\n- Shortlist of required metric labels (tags): {tenant, route, model, family, seq_bucket} — these should be enumerated values where possible.\n- Recommended trace span naming: service:operation e.g. frontend:parse, router:route_lookup, runtime:token_generate\n- Trace attributes (minimal): span.trace_id, span.request_hash, tenant_id, route_id, model_name, seq_length, token_count, cold_kv (boolean), fallback_used (enum)\n- Metric units & types: counters (requests, tokens), gauges (pool_util, kv_warmth), histograms (latency_ms)\n\nExample metric schema (human-readable):\n- edge.request.count (counter) — description: number of incoming requests accepted at edge. labels: tenant, route, client_version\n- runtime.token.emitted (counter) — description: emitted tokens from the runtime. labels: tenant, model, family, seq_bucket\n- runtime.kv.warmth (gauge) — 0..1 fraction, per-model-per-tenant estimate of KV cache hit probability\n- runtime.generate.latency_ms (histogram) — per-request latency distribution, buckets: [0,5,10,25,50,100,250,500,1000,2500]\n\nTrace annotation rules (to maintain low-cardinality while preserving fidelity):\n- Only include high-cardinality values in traces (not metrics) but hashed: request_id_h = sha256(request_id)[:8] (trace attribute).\n- Use seq_bucket for quantizing sequence_length into low/med/high bins to avoid cardinality explosion. Bins: 0-64, 65-512, 513-2048, 2049+\n- For KV cache events: annotate spans that touch KV with kv.action=(read|prefetch|evict), kv.result=(hit|miss), kv.latency_ms.\n- For fallback paths: trace attribute fallback_path=(none|model_variant|region_failover|graceful_degradation) and include fallback_score (0..1) if computed.\n\nDashboard and operator view notes:\n- Two dashboard modes: Overview (1-2 panels per topic, ~30m granularity) and Investigator (multi-panel, per-tenant filters, 1m granularity, sample traces). Toggle should be visible and persist per-user.\n- Recommended minimum Overview panels:\n  - Global request rate (per-minute) + p50/p95 token generation latency\n  - Dedicated capacity utilization by family (stacked)\n  - KV warmth heatmap by model family and tenant weight tier\n  - Failure surface (5xx, fallback rate) with top routes\n- Investigator panels should include: top slow traces (sampled), request-level token counts, model variant rollouts mapped to latency and error slices, and a compact event timeline showing cache misses and fallbacks.\n- Query budget controls: default dashboard mode uses computed rollups for >1h windows; raw tag-level panels only for investigator mode.\n\nSampling experiments (design + measurement targets):\nWe need quick experiments to pick safe defaults for trace sampling and metric rollups. Proposed experiments are small, reproducible A/B runs.\nExperiment A: uniform trace sampling sweep\n  - Sweep sample_rate = [0.01, 0.05, 0.1, 0.25, 0.5]\n  - Collect: fraction of incidents for which a sampled trace existed during a 7-day window, median investigable-latency (time-to-first-useful-span) for ops, and downstream cost (storage + query).\n  - Success criteria: 95% of incidents (high-sev) have at least one trace at sample_rate 0.1, while query cost increases <25% vs baseline.\nExperiment B: adaptive sampling anchored to anomalies\n  - Implement cheap anomaly signal (edge.request.err_rate > baseline*3 OR runtime.generate.latency_ms.p99 > baseline*1.8) to flip sampling to 100% for affected route/tenant pair for 30m.\n  - Measure detection lag, fraction of true incidents captured, and flash cost.\nExperiment C: targeted tenant-weighted sampling\n  - Keep global sample=0.02 but sample tiered tenants higher (enterprise=0.5, standard=0.05, free=0.01).\n  - Measure: investigation completeness for enterprise incidents, cost per-incident, and fairness (are we missing regressions in free tier).\n\nInstrumentation checklist for an experiment rollout:\n- Add sample-rate flag behind feature flag (FF-obs-adaptive-sampling).\n- Instrument quick rollup counters that report the number of traces ingested and storage bytes used per day.\n- Ensure investigator dashboards can surface sampling rate per-tenant/route (label: observed_trace_sample_rate).\n\nOpen questions / tradeoffs:\n- How much of the request payload can we include in trace attributes (even hashed) before SRE/legal flags it? Need to coordinate with security/compliance.\n- Do we want to encode model quantization/precision in metric labels? Pros: debugging regressions across quantization profiles. Cons: cardinality explosion when combined with model_version tags. Proposal: include quant_profile at family-level only (e.g. quant:8-bit, quant:fp16) not per-version.\n- Retention tiers: which signals must be hot (30d), warm (90d), cold (365d)? Suggest: traces (30d), raw request logs (90d with redaction), per-tenant rollups (365d).\n\nImmediate next steps / action items:\n- Agree on final label set and seq buckets (owner: Miguel Ramos) — ticket RFC-OBS-1423 assigned.\n- Run Experiment A & C in a small pilot (owner: Claire Nguyen) — aim: start pilot by 2025-11-10, results by 2025-11-24.\n- Add sampling-rate visibility to investigator dashboard (owner: Benji Holt) — PR: telemetry#178\n- Security review on trace attribute hashing policy (owner: Asha Patel) — add to security sync 2025-11-06.\n\nNotes & references:\n- Keep metric name short; prefer dots over underscores to group in dashboards.\n- When in doubt, prefer a new label with enumerated values over freeform strings.\n- For dashboards: default to pre-aggregated views and only enable tag-level breakdowns in Investigator mode.\n\nAppendix: compact quick-reference (copyable):\nMetric examples:\n- edge.request.count | counter | labels: tenant, route, client_v | unit: count\n- runtime.generate.latency_ms | histogram | labels: tenant, model.family, seq_bucket | unit: ms\nTrace attributes (minimal):\n- request_hash, tenant_id, route_id, model_name, seq_bucket, cold_kv, fallback_used\n\nEnd of doc.\n
```
</details>

Verdict: keep

## gld_045 (intra_document_reasoning, slack)

**Question:** In the us-west-2 model-runner incident triggered by version v2.14.3, which specific configuration change was applied as a hotfix to address the uncontrolled KV cache growth, and what assignment was given to Tanya regarding the code fix?

**Answer:** The configuration change was setting the model-runner KV cache eviction policy to 'lru-strict'. Tanya was assigned to open a PR to revert the allocation change and write unit tests.

**Facts the judge checks:**
- The hotfix config change was setting model-runner.kv_cache.eviction to lru-strict
- Tanya was assigned to create a PR reverting the allocation change and adding unit tests

**Supporting quote:** "raj: applying config change now: ... $ confctl set model-runner.kv_cache.eviction lru-strict --region us-west-2"

<details><summary>Document: incidents (4,019 chars, first 8,000 shown)</summary>

```text
incident-bot: [ALERT] Elevated 5xx and timeouts from model-runtime (model-runner) in us-west-2. Pager triggered. https://status.redwood.internal/INC-2345

amanda: Paging oncall. seeing spike in 5xx from model-runner group – errors look like segfaults and OOMs. Totals: 5xx rate ~18% for the last 3 min.

raj: I'm on it. grabbing logs and core dumps from the nodes flagged by the gateway.

miguel: which models affected? any customer impact? that's high.

amanda: Initial trace: heavy traffic to gpt-small-quant and a few nvme nodes. Impacting hosted customers in us-west-2 and a subset of Dedicated pools. Support ticket #7421 pinged.

tanya: @amanda can we failover traffic to fallback model (gpt-small-1.1b) while debugging? need to reduce user-facing errors.

raj: yes, can route traffic via routing-policy 'fallback-on-error' — doing a canary shift now for 10% -> 50%. running:

'''
$ admin-cli route update --policy fallback-on-error --model gpt-small-1.1b --region us-west-2 --percent 50
'''

ops-bot: routing update accepted. active policy: fallback-on-error -> gpt-small-1.1b (50%) :gear: 

amanda: Good. Also increasing autoscale burst for model-runner group to absorb retries.

miguel: I'm seeing repeated `malloc` failure in logs before segfaults. attaching snippet:

'''
[2026-03-15T18:02:13Z] model-runner[pid:4287]: malloc: cannot allocate memory size=1024000
[2026-03-15T18:02:13Z] model-runner[pid:4287]: terminated with signal SIGSEGV
'''

raj: That matches core dumps. Looks like some nodes hit OOM then segfault during KV cache growth.

tanya: Mitigation options: 1) reduce KV cache size, 2) restart affected runner processes, 3) revert recent quantization patch if it's related.

amanda: any recent deploys? deploy-bot shows `model-runner:v2.14.3` rolled out 02:40 UTC.

raj: Confirmed. I'm rolling back v2.14.3 on the 3 offending instances now.

'''
$ deploy rollback model-runner --version v2.14.2 --instances i-0a1b2c3d
'''

incident-bot: rollback initiated by raj. ETA ~3m per instance.

miguel: In parallel I'm scaling affected pool to +20% capacity and disabling prefetch to reduce mem pressure.

amanda: Support: notifying top-10 affected customers about degraded responses and fallback model. Draft message ready — cc: @customer-success.

tanya: Also collect `pmap` and `gdb` backtraces for the cores before we rotate nodes.

raj: collected backtrace for pid 4287 and uploaded to /var/tmp/incident-2105009876/coredumps/trace-4287.txt

miguel: Observing that memory use rises linearly with request sequence length — KV cache growth unchecked on large seqs. Looking into cache eviction bug.

amanda: Can we enable eviction policy `lru-strict` as a hotfix?

raj: applying config change now:

'''
$ confctl set model-runner.kv_cache.eviction lru-strict --region us-west-2
'''

ops-bot: config applied to 12 nodes. :white_check_mark:

amanda: 5xx rate dropped from 18% -> 4% in last 5m after rollback + routing-fallback + eviction. Still seeing occasional timeouts.

tanya: We've got reproducible steps: long sequences + concurrent batch + new allocation path -> leak. I'll open PR reverting the allocation change in v2.14.3.

raj: For now, rolling restart completed on 3 nodes. No new segfaults in the last 4 minutes on those nodes.

miguel: Recommend follow-up: kernel freepage tuning, add OOM kill thresholds, and run a memstress test against staging using large-prefix workloads.

amanda: Action items:
- raj: monitor and keep rollback until PR merged (assigned)
- tanya: PR to revert allocation change and unit tests (assigned)
- miguel: run stress tests + postmortem data collection (assigned)
- customer-success: send status update to affected customers (assigned)

incident-bot: incident status -> mitigated (partial). Severity: Sev2. Next update in 30m or on major change.

amanda: Thanks team. If error rate creeps back up, escalate to oncall-sre. Closing handoff to eng-oncall for the next watch.

eng-oncall: acknowledged handoff. monitoring alert channels and will reopen if needed.
```
</details>

Verdict: keep

## gld_054 (intra_document_reasoning, fireflies)

**Question:** In the Scaler AI customer podcast interview, what was the reported month-over-month savings on inference unit costs after tuning batching and prefix caching, and what specific improvement in click-through metrics was cited as a non-sensitive aggregated metric?

**Answer:** The team reported about 28% savings month over month on inference unit costs, and a 3.2% lift in click-throughs on suggested content.

**Facts the judge checks:**
- The reported month-over-month savings on inference unit costs was about 28%.
- The cited non-sensitive aggregated metric for click-through improvement was a 3.2% lift.

**Supporting quote:** "We saw about 28% savings month over month after we tuned batching and enabled prefix caching."

<details><summary>Document: Scaler AI: Customer Podcast Interview with Redwood (8,866 chars, first 8,000 shown)</summary>

```text
header:
Date: 2025-03-18
Start: 16:00 UTC
Duration: 38 minutes
Attendees: Jordan Kim (Redwood AE), Priya Patel (Redwood Content), Samir Rao (Redwood SE), Maya Chen (Head of ML, Scaler AI), Diego Alvarez (CTO, Scaler AI), Rina Park (Marketing Lead, Scaler AI)
Recording: Fireflies.ai auto transcript
Notes: This was recorded as a marketing podcast / customer testimonial. Some transcription artifacts expected.

summary:
Short customer marketing interview focusing on Scaler AI's journey moving inference to Redwood Inference: topics include latency improvements, cost reduction, deployment modes (dedicated vs hosted), ease of rollout, and a few customer soundbites we'll use in a case study. Customer agreed to provide assets and sign a release waiver.

transcript:
[00:00] Jordan Kim: All right welcome everyone, thanks for joining. This is the Redwood x Scaler AI customer interview recording. We're keeping it casual, we'll pull soundbites and a case study. Maya, want to kick us off with a quick intro to Scaler?
[00:23] Maya Chen: Sure yeah hi everyone, I'm Maya head of ML at Scaler AI. We do real-time personalization for long form content, and about a year ago we started hitting cost and latency problems as usage scaled.
[00:37] Diego Alvarez: And I'm Diego, CTO, we were evaluating a bunch of options open source, hosted APIs, tried batching on our own cluster, there was a lot of ops overhead.
[00:49] Jordan Kim: Great, cool. So how did you first hear about Redwood?
[00:55] Maya Chen: We saw the benchmarks and the open model catalog, and then uh Jordan's team reached out with a quick POC offer. The POC turned into a two month pilot.
[01:10] Priya Patel: Can you recall the first impression — like immediate benefits you noticed?
[01:17] Maya Chen: Yeah the first thing was latency consistency. Our p95 drops from about 1.2s to sub 600ms for the recommended model variant. So users notice snappier suggestions which matters for conversion.
[01:33] Samir Rao: Was that hosted or Dedicated?
[01:35] Diego Alvarez: We started on Hosted for dev then moved to Dedicated reserved pools. The predictability with dedicated GPUs was the key, predictability and cost per token.
[01:46] Rina Park: From a marketing perspective, the reduced latency made product demos easier for customer success — fewer excuses in demo. [laughs]
[01:56] Maya Chen: Also the Redwood console made rollout simpler — canary deploys, automatic fallback to lighter quantized variants when we had bursty traffic. That prevented a lot of 500s which we used to see.
[02:10] Jordan Kim: Nice. Any surprises in terms of total cost?
[02:14] Diego Alvarez: We saw about 28% savings month over month after we tuned batching and enabled prefix caching. Worth noting the initial committed costs looked higher but the unit economics improved.
[02:27] Maya Chen: Yeah total TCO went down once we accounted for reduced engineering time too; less time babysitting infra.
[02:36] Jordan Kim: Questions on security or compliance? We often get asked about SOC 2, private VPCs, KMS, etc.
[02:42] Maya Chen: Security was critical for us. We asked for SOC 2 type II evidence, KMS integration, and an option for private control plane with VPC. Redwood provided the SOC report and we ran a quick audit; that was fine.
[02:58] Diego Alvarez: We also pushed for retention controls — we wanted request logs short lived. Redwood's retention config and audit logs were acceptable.
[03:08] Samir Rao: We had a follow-up technical session where we walked through p50/p95 numbers and the KV cache behavior; any part of that stood out?
[03:17] Maya Chen: The automatic KV cache for repeated prefixes gave a big lift for our use case, a lot of identical prompt prefixes. But the transcript may say KV cash in places [laughs].
[03:29] Rina Park: [interrupting] Can I ask a quick marketing-y question — would you be comfortable with a short quote for the case study saying the percent improvement?
[03:36] Maya Chen: Yes, I'm okay with something like: "Redwood reduced our p95 latency by over 50% and lowered inference unit costs by nearly 30% while making rollouts much safer."
[03:48] Diego Alvarez: You can also mention we moved from a brittle in-house serving stack to Redwood's unified runtime.
[03:54] Jordan Kim: Great soundbites — Priya we'll capture those. Anything you want us to avoid mentioning?
[04:01] Maya Chen: Please don't publish internal SLA numbers beyond high level percentages, and don't include customer names in the background dataset example we discussed.
[04:10] Priya Patel: Noted, we'll send a release waiver.
[04:14] Jordan Kim: Switching gears — what about developer experience? How'd your engineers take to the SDK and API?
[04:20] Maya Chen: The SDK was very straightforward. The docs saved us a bunch of time; Samir's session with your SE team helped us optimize batch sizes and quantization profiles.
[04:31] Samir Rao: There was that one surprise where the tokenizer behavior differed slightly for a third-party model — we recommended tokenization checks.
[04:39] Diego Alvarez: Right, we had to change a couple pre-processing steps. Not a big deal but worth flagging.
[04:46] Jordan Kim: For the recording we'll cut out the technical deep dive but Samir can provide a short appendix for the case study.
[04:54] Maya Chen: Works for us.
[04:57] [05:00] Jordan Kim: Okay let's do a couple anecdotal bits — any wipes or stories about switching?
[05:07] Maya Chen: One funny thing: our SRE tried to battle the KV cache and accidentally disabled it in one test env, and we saw a mini meltdown — that proved how much the cache was helping.
[05:18] Rina Park: [laughs] That's going straight into the newsletter.
[05:22] Jordan Kim: Do you have a preferred quote length? One liner vs paragraph?
[05:27] Maya Chen: One liner for the header and a short paragraph for the case study body. Keep it punchy.
[05:33] Priya Patel: We'll draft two options and you can pick.
[05:36] Jordan Kim: Anything about onboarding timeline, keys, or legal red tape worth noting for other customers?
[05:42] Diego Alvarez: The onboarding was surprisingly fast. From POC to Dedicated move took about 6 weeks. Legal reviewed SOC2 and data processing addendum, which added another two weeks. So total six-eight weeks end-to-end depending on procurement.
[05:58] Jordan Kim: Helpful. Any metrics you want us to include in the case study aside from p95/p50 and cost reduction?
[06:04] Maya Chen: Maybe conversion bump on the product side — we measured a 3.2% lift in click-throughs on suggested content after improving latency. You can treat that as non-sensitive aggregated metric.
[06:17] Jordan Kim: Great. We'll ask Samir to attach the performance spreadsheet link in follow-up.
[06:23] Maya Chen: Another thing — the support from Redwood during the initial surge window was critical. Your on-call SEs were helpful.
[06:31] Jordan Kim: Thanks — I’ll pass that to the team. Do you mind if we pull Diego's CTO quote into the case study about moving away from in-house infra?
[06:39] Diego Alvarez: Fine with attribution.
[06:41] [06:45] Rina Park: Any assets format preference? Headshots, 1500px PNG or vector logos?
[06:50] Priya Patel: PNG or SVG for logos, headshot high res jpeg is fine. Also short bio (1-2 sentences).
[06:58] Maya Chen: We'll send those.
[07:02] Jordan Kim: Okay quick recap of next steps: Priya to draft release and quotes, Jordan will send the waiver, Samir will share perf spreadsheet, customer sends assets. Anything else?
[07:13] Maya Chen: We'll also confirm preferred quote language by Friday.
[07:17] Priya Patel: Cool. Any final off-script notes?
[07:20] Diego Alvarez: Just thanks, it's been a smooth collab.
[07:23] Jordan Kim: Awesome. We'll end recording here. Thanks everyone.
[07:28] [END RECORDING]

Note: timestamps above are approximate and the transcript contains occasional mis-attributions and small transcription errors (e.g., "KV cash" for KV cache, "V-P-C" for VPC).

Shared artifacts referenced duri
```
</details>

Verdict: keep

## gld_055 (intra_document_reasoning, confluence)

**Question:** In the context of the Redwood tenant-aware feature switch rollout, what are the specific latency and SLO burn thresholds that trigger an automatic rollback, and which Slack channel should operators use to notify stakeholders during the rollback orchestration process?

**Answer:** Automatic rollback is triggered if p95 latency increases by >30% for >= 5% of requests over a 20-minute window AND absolute SLO burn is >5% in 15m; operators must notify stakeholders via the Slack channel #platform-rollouts.

**Facts the judge checks:**
- Automatic rollback triggers if p95 latency increases by more than 30% for at least 5% of requests over a 20-minute window.
- Automatic rollback also requires absolute SLO burn to be greater than 5% in a 15-minute window.
- Stakeholders must be notified via the Slack channel named #platform-rollouts.

**Supporting quote:** "If p95 latency increases by >30% for >= 5% of requests over a 20-minute window AND absolute SLO burn > 5% in 15m, then: trigger auto_rollback."

<details><summary>Document: Tenant-aware feature switch integration cookbook (10,963 chars, first 8,000 shown)</summary>

```text
Overview

Purpose: This cookbook documents recommended integration patterns for tenant-scoped feature switches across Redwood's platform. It combines design patterns, schema examples, telemetry and dashboard recipes, runbook steps for safe rollouts, automated rollback criteria, and a short retrospective template for post-rollout review. This is intended for platform engineers, operator teams, and product owners coordinating multi-tenant rollouts.

When to use this guide
- New features that may impact latency, token cost, or model quality per tenant.
- Behavioural changes (prompt templates, reranking heuristics) that must be gated by tenant.
- Experiments requiring controlled exposure, KPI gating, or immediate rollback capability.

Key goals
- Minimize blast radius per-tenant.
- Provide clear observability and automated safety gates.
- Make rollouts repeatable and auditable.

Design patterns and tradeoffs
1) Scope choices
   - Global switch (global): Fast and simple, but high blast radius. Use only for non-risky UX flags.
   - Tenant-scoped switch (tenant): Defaults to off. Stores per-tenant metadata and rollout percent. Good for production experiments.
   - Cohort-based switch (cohort): Group tenants by risk profile (e.g., dev, low-volume, enterprise) and apply policies.

2) Rollout strategies
   - Fixed-percent progressive rollout: Increase percent of tenant traffic in steps (1%, 5%, 20%, 100%) with evaluation windows.
   - Tenant whitelist: Start with specific tenant IDs (customer X, internal staging) before percent ramp.
   - Metric-gated rollout (KPI gating): Only advance when SLOs/quality metrics meet thresholds.

3) Safety primitives (must-haves)
   - Kill switch: Immediate global-off with a single API call.
   - Tenant-level emergency off: Operators can flip off a single tenant.
   - Automatic rollback: Triggered by guardrail alerts (see telemetry section).
   - Audit log + change id: All changes include author, change_id, and reason.

Feature switch schema (recommended canonical fields)
- The service storing switches should use the following JSON schema (example):

JSON schema example:
{
  "id": "string (unique)",
  "name": "human-readable string",
  "scope": "global | tenant | cohort",
  "default": "on | off",
  "tenant_overrides": [{"tenant_id": "string", "state": "on | off", "note": "string"}],
  "rollout": {"strategy": "percent | whitelist | gradual", "percent": "0-100", "whitelist": ["tenant_id"], "step_seconds": 3600},
  "metrics": ["list of telemetry keys to evaluate"],
  "auto_rollback": {"enabled": true, "conditions": ["expression strings"]},
  "owner": "team/email",
  "created_by": "user",
  "change_id": "uuid",
  "last_modified": "ISO8601"
}

Integration examples
1) API (control plane)\- Endpoint: POST /api/v1/feature-switches/{id}/apply
   - Example curl to enable for tenant t-123:
     curl -X POST https://feature-switch.redwood.internal/api/v1/feature-switches/llm-prefetch/apply \
       -H 'Authorization: Bearer $OP_TOKEN' \
       -d '{"tenant_id":"t-123","state":"on","note":"canary for tenant t-123"}'

2) SDK snippet (Node.js)
   - Purpose: Local evaluation to short-circuit expensive controls at request time.
   const flags = await flagsClient.getForTenant(tenantId, ['llm-prefetch']);
   if (flags['llm-prefetch'] === 'on') {
     // call new path
   }

3) Gate at the routing layer (example architecture)
   - Client -> Edge -> Router -> Inference-runtime
   - Router performs a lightweight feature-check (cache first, then control-plane fallback) and attaches X-Feature-Flags header for downstream deterministic behavior.

Caching and TTLs
- Cache tenant flags at edge with a short TTL (default 30s).
- Control-plane changes propagate via event bus (kafka) for near realtime invalidation.
- Use ETag/Version headers in responses from the flags service.

Telemetry and dashboards (concrete recipes)
- Emit these per-tenant metrics from the serving runtime and router: 
  - platform.feature_flags.active{feature="llm-prefetch", tenant_id="t-123"} = 1/0
  - platform.requests.count{tenant_id="t-123", route="chat"}
  - platform.latency.p50_ms{tenant_id="t-123"}
  - platform.latency.p95_ms{tenant_id="t-123"}
  - platform.cost.per_token{tenant_id="t-123"}
  - llm.quality.eval_score{tenant_id="t-123", eval_set="smoke"}

Dashboard panels to create (Prometheus + Grafana)
- Per-feature overview: total tenants with feature on, rollouts in progress, last change_id, owner.
- Risk heatmap: top 20 tenants by request volume with feature on + delta in p95 latency vs baseline.
- KPI gate panels: SLO burn rate, error rate, and quality delta for the last 30m/1h windows.

Alert recipes (Prometheus alert expressions)
- Urgent: Feature-induced latency SLO breach (10m window)
  - alert: FeatureRolloutLatencyBurn
    expr: increase(platform.slo_burn[10m]) > 0.05 and sum by (feature) (increase(platform.requests[10m])) > 100
    for: 5m
    labels: {severity: "critical", team: "platform"}
    annotations: {runbook: "/confluence/eng-platform/runbooks/emergency-model-swap-and-token-surge-mitigation-2026"}

- Quality regression: Eval score drop greater than 5% for the feature cohort versus baseline
  - alert: FeatureQualityRegression
    expr: (avg(llm.quality.eval_score{feature_on="true", window="1h"}) / avg(llm.quality.eval_score{feature_on="false", window="1h"})) < 0.95
    for: 30m
    labels: {severity: "high"}

Automatic rollback criteria (policy examples)
- If p95 latency increases by >30% for >= 5% of requests over a 20-minute window AND absolute SLO burn > 5% in 15m, then: trigger auto_rollback.
- If eval_score drops > 7% on the smoke eval set for >= 2 consecutive evaluation runs, trigger auto_rollback.

Rollback orchestration (operator-safe sequence)
1) Detection: Alert fires or metric threshold crossed.
2) Pause rollout: Feature control-plane action: set rollout.percent = current_percent and freeze.
3) Notify stakeholders via slack channel #platform-rollouts and create incident with change_id.
4) Execute tenant-level rollback for impacted tenants (script example below).

Rollback script (example CLI)
- A: Global kill (fastest):
  curl -X POST https://feature-switch.redwood.internal/api/v1/feature-switches/llm-prefetch/kill \
    -H 'Authorization: Bearer $OP_TOKEN' \
    -d '{"reason":"auto rollback triggered - latency burn"}'

- B: Per-tenant rollback (selective):
  curl -X POST https://feature-switch.redwood.internal/api/v1/feature-switches/llm-prefetch/apply \
    -H 'Authorization: Bearer $OP_TOKEN' \
    -d '{"tenant_id":"t-123","state":"off","note":"rollback: latency spike"}'

Runbook: Operator steps (short version)
1) Triage: Check dashboards — feature panels, heatmap, and per-tenant p95 deltas.
2) Scope: Run the SQL to list top impacted tenants:
   SELECT tenant_id, count(*) as requests, percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) as p95_ms
   FROM request_events
   WHERE timestamp >= now() - interval '20 minutes' AND feature_flags->>'llm-prefetch' = 'on'
   GROUP BY tenant_id
   ORDER BY requests DESC
   LIMIT 50;
3) If >= 3 high-volume tenants show p95 delta > 30%: pause rollout and issue global kill.
4) For single-tenant regressions: flip per-tenant flag to off and monitor for 30 minutes.
5) After rollback: tag change_id with incident id and complete postmortem template.

Post-rollout retrospective checklist (to be completed within 72h)
- Summary: owner, change_id, start/end times, tenant list impacted.
- Metrics: aggregate p95 delta, SLO burn percent, cost delta.
- Root cause hypothesis: configuration error / runtime regression / model variant mismatch / infra degradation.
- Action items: short-term (fix/rollback), medium-term (add telemetry or gate), long-term (automation).
- Acceptance criteria for re-rollout: explicit KPI gates and a re-run of smoke evals.

Access control and governance
- Only platform ops + product owners may set global-level kill switches.
- Tenant-level overrides allowed for SRE and assigned customer success
```
</details>

Verdict: keep

## gld_056 (intra_document_reasoning, linear)

**Question:** The automated routing policy shifted from f16-default to quant-8x-burst starting at 03:18 UTC on 2026-02-10 due to capacity signals, but when exactly did the router begin observing variant incompatibility and amplifying reroutes, and who owns the engineering ticket to implement a validation handshake before routing decisions to prevent this stale cache issue?

**Answer:** Routers began observing variant incompatibility at 03:21 UTC, and Lina Fischer owns the ticket (ENG-100213) to implement the validation handshake before routing decisions.

**Facts the judge checks:**
- Routers observed variant incompatibility on handshake at 03:21 UTC.
- Lina Fischer is the owner of the action item to make the variant-compatibility cache strongly consistent for handoff lookups.

**Supporting quote:** "Lina Fischer, est: 5) - due 2026-03-21"

<details><summary>Document: Reduce policy flip sensitivity and harden stale variant handoff (4,115 chars, first 8,000 shown)</summary>

```text
description:
Summary: During a capacity pressure event on 2026-02-10 we observed a period of cross-region reroutes and a ~45m window where a subset of requests were routed to an incompatible model variant (quantized-8x vs fp16) causing repeated fallback attempts, token churn, and elevated tail latency. Investigation showed the policy election subsystem was flipping route weights faster than the variant compatibility cache could propagate, and stale handoff entries caused routers to retry to a previously-evicted variant. This ticket tracks follow-ups to reduce policy flip sensitivity and harden variant handoff correctness.

timeline:
2026-02-10 03:12 UTC - first customer SLO alerts for elevated 99th latency in eu-west1
2026-02-10 03:18 UTC - automated routing policy started shifting weight from f16-default to quant-8x-burst due to capacity constraint signals
2026-02-10 03:21 UTC - routers observed variant incompatibility on handshake; requests retried to alternative region; reroute amplification begins
2026-02-10 03:30 UTC - mitigation: emergency throttle added to policy recalculation frequency (manual change), reduced flip window from 30s->5m
2026-02-10 04:00 UTC - traffic stabilizes but some clients continued to see degraded throughput until 03:57 UTC
2026-02-12 - initial RCA draft completed and shared with Incidents channel
2026-02-14 - this ticket created to track hardening and action items

root_cause:
Two contributing faults: (1) policy election used a low hysteresis config which allowed frequent weight flips during transient capacity signals; (2) the variant compatibility mapping cache had an asynchronous invalidation window (TTL=45s) and race conditions in the handoff path could return stale entries, causing routers to attempt handoffs to incompatible variants leading to retries and cross-region fanout.

steps_taken:
Applied emergency config: increased policy election hysteresis from 10s to 5m to reduce rapid flips (hotfix) - reverted to safer defaults after stabilization
Disabled auto-promote of quantized variants for regions with <80% capacity utilization as a temporary control
Added a one-off migration to clear variant-compatibility cache entries in affected regions
Post-incident note: updated SLO dashboard to include variant-mismatch rate and fallback amplification metric

action_items:
ENG-100212: Implement policy flip damping - change: add bounded exponential backoff on weight changes with configurable max frequency (owner: Diego Morales, est: 3) - due 2026-03-07
ENG-100213: Make variant-compatibility cache strongly consistent for handoff lookups - change: use validation handshake (version + checksum) before routing decision (owner: Lina Fischer, est: 5) - due 2026-03-21
ENG-100214: Telemetry: emit 'variant_handoff_stale' and 'fallback_amplification' metrics and add dashboard/alert at 0.1% (owner: SRE team - Priya Kumar, est: 2) - due 2026-02-28
ENG-100215: Add integration test that simulates rapid policy flips under capacity signals and asserts no cross-region retriable fanout (owner: Test Infra - Omar Valdez, est: 3) - due 2026-03-14
Update runbook: add step to pause policy recalculation and TTL-clear procedure (owner: Oncall RTE - Diego Morales, est: 1) - due 2026-02-28

postmortem_notes:
Decisions: we will accept slightly slower policy reaction (increase hysteresis) to prevent oscillation cascades. Long-term we must decouple policy weight decisions from variant-compatibility propagation; the compatibility layer needs a strong validation API so routers can verify candidate variants before retrying. We also prioritize better telemetry and automated safeguards to prevent cascading retries.

notes_for_reviewers:
Focus review on: (a) does the proposed compatibility handshake add unacceptable latency to tail requests? (b) are the new telemetry thresholds actionable? (c) do the integration tests adequately simulate region churn and TTL races?

customer_communication:
Brief sent to affected customers on 2026-02-11 summarizing impact and mitigations; follow-up communication planned once hardening PRs are merged (owner: Samir Patel)
```
</details>

Verdict: keep

## gld_058 (intra_document_reasoning, github)

**Question:** For the Redwood Private installer's Runtime LTS pinning, what is the specific error behavior if a release manifest is missing when the LTS channel is selected without the override flag, and what specific command capability must be provided to support SOC2/ISO audit evidence?

**Answer:** A missing manifest causes a hard error unless the --allow-unverified flag is set, and the installer must surface a single command to print the current pinned version and digests for audit.

**Facts the judge checks:**
- A missing manifest is treated as a hard error when the LTS channel is selected, unless the --allow-unverified flag is used.
- The installer must provide a single command to print the current pinned version and digests to support audit evidence requests.

**Supporting quote:** "Installer MUST surface a single command to print the current pinned version + digests for audit (used in SOC2/ISO evidence requests)."

<details><summary>Document: Private installer: pinning requirements for Runtime LTS artifacts (checksums, digests, rollback) (7,231 chars, first 8,000 shown)</summary>

```text
description:
Context: This PR is primarily a requirements/alignment thread captured in the PR description + review comments to unblock implementation of Runtime LTS pinning in the Redwood Private installer. Dedicated/Private enterprise customers want: (1) the ability to pin a specific runtime patch (e.g., 1.18.1-lts) for 6–12+ months, (2) verifiable artifacts (checksums/signatures/provenance) that can be audited, and (3) a predictable rollback path when a patch introduces regressions. This PR documents and finalizes the installer-facing requirements so Release Eng can publish the right metadata and Runtime can keep semantics stable across the LTS line.

Requirements agreed in this thread:
- Pin semantics (must be explicit):
  - Installer MUST support pinning to an exact LTS patch version string (e.g., runtime=1.18.1-lts) and MUST NOT silently upgrade within the LTS line.
  - Installer SHOULD optionally support pinning by immutable image digest (sha256:...) to satisfy strict change control.
  - If both version and digest are provided, digest wins and the installer records both for audit.
- Artifact verification (enterprise default):
  - Installer MUST download a release manifest for the selected patch containing: image tag, image digest, per-arch digests, sha256 checksums for auxiliary tarballs, provenance pointer, and release notes URL.
  - Installer MUST verify sha256 checksums of downloaded tarballs (air-gapped flow) and MUST verify the runtime image digest matches the manifest when pulling from registry.
  - Signature verification: in this phase we capture requirement + interface; implementation may be gated behind availability of signing keys/verification tooling (tracked in ENG-4832). The installer will accept a --verify-signatures flag (default on when signatures exist; fallback to checksum-only with a loud warning).
- Rollback (operator safe):
  - Installer MUST support rollback to the previously installed runtime patch (one-step rollback) and MUST preserve the previous runtime image reference (tag + digest) and manifest in state.
  - Rollback MUST be supported for both online registry pulls and air-gapped artifact bundles.
  - Rollback MUST not require re-running full cluster bootstrap; it should be a targeted runtime component rollback.
- Observability + audit:
  - Installer MUST write an install record capturing: selected channel, requested version, resolved version, resolved digests, manifest checksum, and timestamps.
  - Installer MUST surface a single command to print the current pinned version + digests for audit (used in SOC2/ISO evidence requests).
- UX + defaults:
  - Default behavior for Private is unchanged (track recommended stable), but when customers opt into LTS they should see an explicit prompt/flag path that makes the “no auto-upgrades” property clear.
  - For regulated customers, we expect most to use exact version pinning, with digest pinning as a stricter option.

Non-requirements explicitly called out:
- Not promising that Private installer can automatically select “the newest patch in the LTS line” (that conflicts with change control expectations).
- Not implementing full signature verification unless Release Eng artifacts are signed consistently; however, we are locking the installer interface now.

Implementation notes included here to keep scope tight:
- New config knobs will be added under runtime: channel (stable|lts), version, digest, verify_checksums, verify_signatures.
- Installer will fetch a small JSON manifest published alongside LTS releases (owned by Release Eng). For air-gapped, customers can supply the manifest file path.
- We record state in the existing installer state directory and store the previous runtime reference for rollback.

Why a PR for requirements: This was the fastest way to converge across Release Eng, Security, and Private packaging while we already had PR-663 open for the pinning feature work. The conversation below is the canonical alignment and is referenced in the follow-up implementation commits.

conversation:
Thread: clarifying requirements for Private installer pinning, checksums, and rollback for LTS artifacts

[2025-02-24] Bruno Silva (author): Pulling the requirements conversation into this PR so we can lock semantics before I land more code. The key question: do we pin by tag (1.18.1-lts) or digest, and what verification is mandatory for regulated Private?

[2025-02-24] Vivek Kulkarni: For regulated Private, tag pinning is necessary but not sufficient. Procurement wants a change ticket that points to immutable artifacts. We should support digest pinning (optional) but must at least record resolved digest even when user pins by tag. Also: no “auto-latest patch” behavior; customers explicitly approve upgrades.

[2025-02-24] Connor O'Brien: +1. Release Eng will publish an LTS manifest per patch. Proposal: installer takes runtime_version=1.18.1-lts, resolves to a manifest that includes runtime image digest(s) and checksums. If digest is supplied, skip resolution and just verify digest matches manifest when available. We’ll wire the manifest format into the LTS release pipeline.

[2025-02-25] Sahana Iyer: From CI/build standpoint, checksum verification is the minimum bar. Signature verification depends on getting key management + verification tooling into the installer runtime. Let’s add the flags now and make verify-signatures a no-op with a warning until artifacts are signed end-to-end.

[2025-02-25] Dr. Aisha Rahman: Please make the failure modes explicit: (1) missing manifest should be a hard error when channel=lts unless --allow-unverified is set; (2) checksum mismatch must hard fail; (3) signature missing should warn (for now) but be designed to become a hard fail later. We need an audit record for compliance.

[2025-02-26] Sean Gallagher: Rollback is critical. We need a one-step rollback that Support can walk customers through at 2am. Keep it targeted to runtime components and don’t touch unrelated services. Also include a “print current pinned version+digest” command so SRE can quickly confirm what’s running.

[2025-02-26] Bruno Silva: Updated the plan accordingly: explicit version pin, optional digest pin, always record resolved digest, manifest required for LTS, checksum verification hard fail. Added design for rollback to previous runtime ref.

[2025-02-27] Connor O'Brien: Confirmed: manifest will include release notes URL and SBOM pointer (if present). For first LTS patches we may have SBOM stub; that’s OK as long as we’re explicit.

[2025-02-28] Vivek Kulkarni: One more requirement: the installer should not change the pinned version on reruns unless the operator explicitly changes config. No surprise drift.

[2025-03-01] Bruno Silva: Implemented. State file stores requested + resolved refs; rerun compares and is a no-op unless config changes.

[2025-03-03] Dr. Aisha Rahman: Approved with comment: please ensure the audit record includes manifest checksum and timestamp; that’s needed for audit trails.

[2025-03-03] Connor O'Brien: Approved. We’ll align the manifest format with ENG-4832 and update Release Eng docs accordingly.

[2025-03-03] Vivek Kulkarni: Approved. This matches customer expectations from SUP-18506.
```
</details>

Verdict: keep

## gld_069 (constrained, github)

**Question:** In the stream-proxy 72-hour canary test conducted across us-west1 and eu-west1, what was the observed reduction in auth calls under synthetic bursts, and how did the system handle scenarios where the proxy was unavailable during this rollout?

**Answer:** The canary test observed a ~65% reduction in auth calls under synthetic bursts. The system handled unavailability by implementing an automatic fallback to previous per-language behavior, utilizing a detection mechanism and a conservative retry/jitter profile to ensure stability.

**Facts the judge checks:**
- The canary test showed a ~65% reduction in auth calls under synthetic bursts.
- The system uses automatic fallback to previous per-language behavior when the proxy is unavailable.
- A conservative retry/jitter profile is applied during fallback to maintain stability.

**Supporting quote:** "auth calls reduced by ~65% under synthetic bursts"

<details><summary>Document: Introduce stream-proxy: preflight cred-priming, heartbeat publishers, and tri-SDK version bumps (4,022 chars, first 8,000 shown)</summary>

```text
description:
Problem: multiple SDKs independently were doing cred pre-warm, heartbeat, and streamed telemetry which caused duplicated requests, token churn, and mismatched heartbeat intervals across languages. This led to spiky auth calls under bursty workloads and noisy telemetry. Goal: provide a single lightweight in-repo "stream-proxy" primitive that centralizes preflight credential priming, lightweight heartbeat publishers for long-lived streams, and a compact telemetry envelope for streamed metrics. The change harmonizes behavior across Python/TypeScript/Go SDKs, reduces auth thundering, and enables a safer default for session lifetime handling. Summary of changes: - Add a small in-repo stream-proxy component (lib/stream_proxy/) that exposes an opinionated REST-compatible boundary used by SDK adapters. The proxy supports: cred-priming (pre-warm token and short-lived lease), heartbeat publisher (periodic keepalive events with exponential backoff on failure), and streamed_metrics envelope (compact binary/JSON variant selectable by SDK). - SDK adapters: python/ts/go subpackages updated to call the proxy during session open, to subscribe/unsubscribe heartbeat publishers when streams start/stop, and to emit streamed_metrics via the proxy rather than directly to the telemetry backend. - Ergonomics: simplified client API surface for streaming to a single method on the sdk client: start_stream(options) with opt-in advanced hooks for custom heartbeat intervals and preflight scope. This reduces ceremony for the common case. - Backwards compatibility: when the proxy is not available (older deployments), SDKs fall back to previous per-language behavior; we added a detection and a conservative retry/jitter profile so behavior remains stable. - Version bumps: synchronized minor bumps for SDK packages to make the new ergonomics available: python 0.12.4 -> 0.12.5, typescript 1.6.0 -> 1.6.1, go 1.8.2 -> 1.8.3; changelogs included. Migration notes: - Existing consumers need not change immediately. To opt in to the proxy behavior, set client.start_stream({enable_proxy: true}) or set REDWOOD_STREAM_PROXY=1 in environment. - If you manage a Private deployment, see deployments/stream_proxy/README.md for install/compat notes; the proxy is optional but recommended for high-throughput stream workloads. Testing and verification: unit tests for proxy logic, adapter integration tests for Py/TS/Go, and a lightweight throughput canary in perf-canary/stream-proxy-test. We ran canary traffic for 72h across regions (us-west1/eu-west1) with telemetry validated and auth calls reduced by ~65% under synthetic bursts. Rollout: staged rollout on hosted API with feature-flag gate; automatic fallback on proxy error conditions. Why this is different: rather than adding per-SDK heuristics we provide a thin, deployable coordinator that keeps language ergonomics simple while centralizing auth/heartbeat behavior.

review_conversation:
Diego: could we avoid a sync call on warm path? Author: switched to async preflight with best-effort fallback and adjusted tests. Priya: telemetry envelope needs version marker to support future schema changes. Author: added 'v' field and document. Liam: minor nit on CLI installation docs; addressed. Diego approved after async preflight change, Priya approved after envelope version, Liam approved. Final :tada: merge by squash.

release_notes:
- Added optional in-repo stream-proxy to centralize credential priming and heartbeat publishing across SDKs; opt-in via enable_proxy or env var. - SDKs (Python/TS/Go) updated with lightweight stream adapter and simplified start_stream API. - Reduced auth churn and duplicated telemetry under bursty workloads. - Minor SDK version bumps: py->0.12.5, ts->1.6.1, go->1.8.3.

notes:
This PR coordinates code across SDKs and the deployable proxy. Operations should coordinate a staged rollout if you host the private control plane. If deploying the proxy in private clusters, ensure KMS keys are configured for the token-lease path.
```
</details>

Verdict: keep

## gld_071 (constrained, gmail)

**Question:** For the Sprintly pilot deal (RINF-2027-1104) involving a request for a 250,000-token credit and 14-day extension in late June 2027, what were the specific financial and procedural conditions set by the Head of Commercial Sales and Finance Operations before the credits could be posted?

**Answer:** The conditions included a not-to-exceed financial cap of $6,000, the use of accounting code TRL-4107 (routed under promotional budget line 410-TRIAL-2027), a requirement that a one-page MSS addendum be signed via DocuSign before credits were applied, and a restriction that tokens be used for pilot environments only (not general production).

**Facts the judge checks:**
- A not-to-exceed financial cap of $6,000 was established.
- The accounting code specified was TRL-4107.
- The cost was to be routed under promotional budget line 410-TRIAL-2027 as a trial credit.
- A one-page MSS addendum had to be signed via DocuSign before credits were posted.
- The tokens were restricted to pilot environments only and could not be used for general production.

**Supporting quote:** "Not-to-exceed financial cap: $6,000."

<details><summary>Document: Sprintly pilot — request for short-term credit boost and trial extension (6,873 chars, first 8,000 shown)</summary>

```text
['From: Alex Chen <alex.chen@sprintly.ai>\nTo: Vivek Kulkarni <vivek_kulkarni@redwood.ai>\nCc: procurement@sprintly.ai\nDate: Fri, 25 Jun 2027 09:12:00 -0700\nSubject: Sprintly pilot — running out of tokens, possible short top-up?\n\nHi Vivek,\n\nQuick note from our pilot team — we’ve ramped faster than expected and are ~85% through our monthly token allocation with a hard cut scheduled for 2027-07-01. The product team believes an extra ~250k tokens (inference tokens) and a two-week trial extension would let us finish the last set of integrations and produce a final evaluation for our execs.\n\nNumbers: current monthly spend ~ $2.8k; we estimate the top-off would be roughly $4.5k in gross run rate for the additional tokens. Use case is in-production ingestion + chat summarization for 50k events.\n\nIs there any short-term credit you can provide to avoid an abrupt stop? We can sign an addendum / PO if required — procurement is cc’d.\n\nAppreciate any help,\n\n— Alex\nAlex Chen\nVP Product, Sprintly\nalex.chen@sprintly.ai\n(415) 555-0192\n\n---\nAttachment: Sprintly_usage_report.csv (csv summary, 2 pages)', "From: Vivek Kulkarni <vivek_kulkarni@redwood.ai>\nTo: Alex Chen <alex.chen@sprintly.ai>\nCc: marissa_cole@redwood.ai, procurement@sprintly.ai\nDate: Fri, 25 Jun 2027 10:05:00 -07:00\nSubject: Re: Sprintly pilot — running out of tokens, possible short top-up?\n\nAlex — thanks for the context and the usage file. Glad the pilot is moving fast.\n\nHigh level: I can propose a one-time 250k token credit + a 14-day extension on the pilot to ensure you finish the integration. I'll need internal approval for credit size and a short addendum signed (standard one-page MSS addendum). If procurement can confirm the billing contact and PO cadence, we’ll expedite.\n\nQuick ask for you: confirm the single billing email and whether Sprintly is comfortable with a cap of $6k not-to-exceed for this extension (we typically require a cap so finance can track). Also confirm that the tokens will only be used for the pilot environments rather than general production.\n\nIf you’re ok, I’ll route for manager & finance approval now and send the DocuSign link for the addendum.\n\nBest,\nVivek\nSenior Account Executive | Redwood Inference\nvivek_kulkarni@redwood.ai\n\n---\nAttachment: Sprintly_usage_report.csv (referenced)", 'From: Vivek Kulkarni <vivek_kulkarni@redwood.ai>\nTo: Marissa Cole <marissa_cole@redwood.ai>, Ben Carter <ben_carter@redwood.ai>\nCc: stephanie_nguyen@redwood.ai\nDate: Sat, 26 Jun 2027 08:53:00 -07:00\nSubject: Fwd: Sprintly pilot — request for short-term credit boost (approval request)\n\nMarissa / Ben — forwarding Sprintly’s ask. Summary: they need ~250k tokens + 14-day extension to finish a pilot that has strong exec momentum. Estimated not-to-exceed cost for the boost ~ $4.5k; I proposed $6k cap to be conservative. They are willing to sign the one-page addendum and provide a PO.\n\nWhy I’m asking: this is a high-propensity expansion — product team is already lining up an internal exec demo for early July. If we kill the pilot on 7/1 we lose momentum and the opportunity likely cools.\n\nRequested approvals:\n- Marissa: manager approval for one-time credit up to 250k tokens (deal RINF-2027-1104)\n- Ben / Finance: confirm whether we need an explicit SOW/addendum template tweak and routing for DocuSign\n\nI’ve attached their usage report.\n\nThanks — Vivek\n\n---\nAttachment: Sprintly_usage_report.csv', 'From: Marissa Cole <marissa_cole@redwood.ai>\nTo: Vivek Kulkarni <vivek_kulkarni@redwood.ai>, Ben Carter <ben_carter@redwood.ai>\nCc: stephanie_nguyen@redwood.ai\nDate: Sun, 27 Jun 2027 11:16:00 -07:00\nSubject: Re: Fwd: Sprintly pilot — request for short-term credit boost (approval request)\n\nThanks for the context, Vivek. I’m ok to approve a one-time credit for up to 250k tokens with the following conditions:\n- Not-to-exceed financial cap: $6,000.\n- Addendum added to the existing pilot order, signed via DocuSign before credits are applied.\n- Procurement must provide billing contact and PO or confirm payment terms for the future contract.\n\nBen / Finance team — please confirm the accounting code to charge this to (we prefer trial/marketing credits path for now). I’m cc’ing Stephanie to validate. If finance signs off, we can approve this immediately.\n\nMarissa Cole\nHead of Commercial Sales | Redwood Inference\nmarissa_cole@redwood.ai\n\n---\nAttachment: none', 'From: Stephanie Nguyen <stephanie_nguyen@redwood.ai>\nTo: Ben Carter <ben_carter@redwood.ai>, Marissa Cole <marissa_cole@redwood.ai>, Vivek Kulkarni <vivek_kulkarni@redwood.ai>\nDate: Mon, 28 Jun 2027 09:34:00 -07:00\nSubject: Re: Sprintly pilot credit — finance confirmation\n\nConfirming finance can route this as a trial credit under promotional budget line 410-TRIAL-2027. Please use accounting code TRL-4107 and cap at $6,000 as requested. We’ll require the signed addendum prior to applying the credit and a quick internal ticket to record the adjustment.\n\nI’ve attached the formal approval note. Once DocuSign is prepared, send to finance@redwood.ai and we’ll expedite posting.\n\nThanks,\nStephanie Nguyen\nDirector, Finance Operations | Redwood Inference\nstephanie_nguyen@redwood.ai\n\n---\nAttachment: budget_approval.pdf', 'From: Vivek Kulkarni <vivek_kulkarni@redwood.ai>\nTo: Alex Chen <alex.chen@sprintly.ai>, procurement@sprintly.ai\nCc: Marissa Cole <marissa_cole@redwood.ai>, Ben Carter <ben_carter@redwood.ai>, Stephanie Nguyen <stephanie_nguyen@redwood.ai>\nDate: Tue, 29 Jun 2027 16:42:00 -07:00\nSubject: Approved: 250k pilot credit + 14-day extension (RINF-2027-1104)\n\nAlex — good news. Leadership and finance have approved a one-time 250,000 token credit and a 14-calendar-day extension for the Sprintly pilot under the following conditions:\n- Credit size: 250,000 inference tokens (applied as a promotional credit).\n- Financial cap: not-to-exceed $6,000 (accounting code TRL-4107).\n- Addendum: One-page MSS addendum must be signed via DocuSign before credits are posted.\n- Use limitation: Tokens allocated to pilot environments only (not for production).\n\nAction items:\n1) Procurement — please confirm billing contact and PO or payment terms in reply.\n2) Alex — confirm you accept the not-to-exceed cap and I’ll send the DocuSign link (single signature).\n3) Once signed, finance will post the credit within 24 business hours and I’ll update the HubSpot deal.\n\nDocuSign: https://www.docusign.net/Member/PowerFormSigning.aspx?PowerFormId=abcdef-12345\nHubSpot deal: https://app.hubspot.com/contacts/1234567/deal/6789012\n\nHappy to jump on a short call if you want to walk through the terms. Fingers crossed this gets you to the exec demo intact.\n\nCheers,\nVivek Kulkarni\nSenior Account Executive | Redwood Inference\nvivek_kulkarni@redwood.ai\n\n---\nAttachments: mss_addendum_v2.pdf']
```
</details>

Verdict: drop: pilot-only use limit came from the account exec, not from the two approvers the question names

## gld_074 (constrained, google_drive)

**Question:** During the INC-5173 incident involving the gen-service on the night of 2026-03-15, what specific micro-deployment was rolled back to resolve the latency spikes and restarts, and what was the suspected root cause related to the attention cache logic?

**Answer:** The team rolled back the micro-deploy tagged release/2026-03-15-22:40. The suspected root cause was a faulty hot-path change to the attention cache logic that introduced a narrower KV-cache lifecycle, causing cache churn, memory bumps, and OOM restarts for gen-service pods under high-concurrency patterns.

**Facts the judge checks:**
- The rolled-back deployment was tagged release/2026-03-15-22:40.
- The root cause involved a faulty hot-path change to attention cache logic.
- The change introduced a narrower KV-cache lifecycle.
- This led to cache churn and memory bumps.
- The memory issues caused OOM restarts for gen-service pods.

**Supporting quote:** "rolled back micro-deploy (git tag: release/2026-03-15-22:40) which contained a faulty hot-path change to attention cache logic."

<details><summary>Document: Handoff scribbles — night SRE shift (Erin) (5,472 chars, first 8,000 shown)</summary>

```text
Quick handoff notes from the night shift. Mostly a scratchpad — leave comments in Slack or update the runbook directly.

Shift summary:
- Window: 2026-03-15 22:00 -> 2026-03-16 06:00 (PST).
- Pager volume: higher than baseline for DB read/replica lag alerts and api-generator latency spikes between 23:10-00:05.
- Primary incidents: INC-5173 (API generation latency spikes, cascading autoscaler thrash).
- No data exfil or PII exposure. All customer-facing degradations were transient; some timed-out user requests (5xx) for ~20m.

INC-5173 — timeline & actions (short):
- 23:05: first page: multiple pod restarts observed in gen-service (k8s restarts 5xx).
- 23:10: alerted on elevated p50/p95 token latency for hosted API route /v1/generate.
- 23:12: manually scaled gen-service from HPA recommended 6 -> 10 replicas (kubectl scale deploy/gen-service --replicas=10).
- 23:18: observed improvement in tail latency but repeat restarts persisted for 2 pods.
- 23:25: rolled back micro-deploy (git tag: release/2026-03-15-22:40) which contained a faulty hot-path change to attention cache logic. Rollback completed 23:29.
- 23:35: CORE: tail latency returned to baseline; no new restarts. Post-incident: left pods at 8 replicas pending autoscaler tune.

Hypothesis / root cause (working):
- Recent micro-release introduced narrower KV-cache lifecycle that allowed cache churn under high-concurrency patterns -> memory bump + OOM restarts for gen-service on certain sequence-length distributions.
- HPA thresholds combined with aggressive scale-down caused thrash during the spike.
- Secondary: we saw a small uptick in prefix-cache-miss rate on redis proxy (see graphs) which amplified token generation latencies.

Immediate mitigations taken (and why):
- rollback release/2026-03-15-22:40 -> safe fast path. (stops buggy code path).
- manual scale up to dampen autoscaler oscillation while we assess.
- temporarily increased alert thresholds for gen-service cpu OOMs to avoid noisy pages (not ideal long-term).

Follow-ups & TODOs (assign/notes):
- [ ] SRE-204: Add test case to staging for high-concurrency + mixed sequence-length workload to reproduce cache churn (owner: Samir Rao) — target: 2026-03-22.
- [ ] Update gen-service runbook: add rollback checklist, include quick kubectl diff commands, and add sample query to check prefix-cache-hit-rate (owner: Erin) — due 2026-03-18.
- [ ] Tune HPA scaleDown stabilizationPeriod and targetUtilization to reduce oscillation for gen-service (owner: infra-team; ticket: INFRA-799) — discuss Monday ops sync.
- [ ] Add a synthetic smoke test that runs 50 parallel generate requests with varied seq lengths every 15m in canary region (owner: Lena Chen) — PR w/ sched job pending.
- [ ] Investigate redis proxy metrics around 22:50-23:30 (owner: observability) — link graphs to SRE-204.

Runbook quick edits (notes to self):
- Insert command snippets: 
  - kubectl -n prod rollout undo deploy/gen-service --to-revision=2026-03-14-12
  - kubectl get pods -n prod -o wide --selector=app=gen-service | grep CrashLoop
  - redis-cli -h redis-proxy-01 info keyspace | grep prefix_cache
- Add 'when to roll back vs patch' section — decision tree: severity >15% error rate for >10m -> rollback; else try patch.

Paging behavior observations:
- Alerts that page during this incident:
  - A) api.v1.generate.p95_latency > 3000ms for >3m
  - B) k8s.pod.crashloop_count >=2 within 5m
  - C) redis.proxy.prefix_cache_miss > 0.2 sustained for 5m
- A and B together should escalate to primary oncall + infra pager. C alone is SRE list (slack only).
- Note: we had an alert combo that matched A+B then flapped; need to re-evaluate escalation policy to avoid duplicate pages.

Useful commands & quick queries used tonight (copyable):
- kubectl -n prod get hpa gen-service -o yaml | yq '.spec'
- kubectl -n prod get events --sort-by=.metadata.creationTimestamp | tail -n 60
- prometheus query (for tail latency): sum(rate(http_request_duration_seconds_bucket{route="/v1/generate",le=+Inf}[5m])) by (le)
- grafana link: https://grafana.redwood.internal/d/ops/gen-service?from=1640995200000&to=1672531199000 (replace time params)

Notes for next oncall (what I'd do first):
- Check gen-service pods for CrashLoopBackOff. If yes, check /var/log/gen-service/current.log for OOM traces.
- If OOM -> rollback and scale up to 8 while we patch.
- If no crashloops but high latency -> confirm redis prefix cache miss rates then try manual scale up before touching code.
- Remember to leave short note in #oncall-night when you start and when you hand off.

Open tickets created tonight:
- INC-5173 (incident doc) — initial writeup, timeline, graph snapshots attached.
- SRE-204 (postmortem + remediation tasks) — links to PRs for runbook and tests.

Loose thoughts / rough ideas (brain dump):
- Could we add an adaptive stabilization period to HPA specifically for gen-service type workloads that are bursty? (algorithm idea: increase scaleDown delay proportional to recent restart count).
- Consider prefix-cache warmers during high-traffic windows to reduce cold-miss amplification.
- Is there room for more graceful degradation: short-circuit non-critical features during tail-latency spikes (e.g., lower top-k sampling).

Final: leaving system in steady state, autoscaler left at replicas=8 for 2 hrs then reverted to HPA. Logged rollback and actions in INC-5173. Ping me if you need context.

Erin

(rough — will tidy into SRE-204 PM notes tomorrow)
```
</details>

Verdict: keep

## gld_075 (constrained, confluence)

**Question:** In a Redwood SDK integration using the prefetch/encoder-first pattern where embeddings are computed and stashed in a local cache, an engineer notices an overnight cost spike despite unchanged user traffic. The telemetry shows a high `embedding_call_count` and high cache miss rate for identical inputs. What is the likely root cause described in the canonical fixbook, and what are the specific client-side and server-side fixes recommended to resolve it?

**Answer:** The likely cause is embedding calls being executed per keystroke or per-character due to an unguarded client loop. The recommended fixes are to add client-side debounce to embedding requests (250–500ms), enable a local LRU cache with a TTL of 5m, and add a server-side quota alert rule that pages on-call when the rate of embedding calls exceeds a threshold.

**Facts the judge checks:**
- The root cause is embedding calls executed per keystroke or per-character due to an unguarded client loop.
- A client-side debounce of 250–500ms should be added to embedding requests.
- A local LRU cache with a TTL of 5m should be enabled.
- A server-side quota alert rule should be added to page on-call when the embedding call rate exceeds a threshold.

**Supporting quote:** "Likely cause: embedding calls executed per keystroke or per-character due to unguarded client loop."

<details><summary>Document: SDK call-patterns resolver and canonical fixbook (10,357 chars, first 8,000 shown)</summary>

```text
Summary

This playbook explains common SDK call patterns we see in customer and internal integrations, how those patterns interact with the Redwood inference runtime, the important telemetry signals to monitor, and a compact set of canonical fixes for top support issues. The goal is to provide engineers and support to quickly resolve integration issues and optimize for cost/latency without deep runtime knowledge.

Intent and scope

- Audience: SDK authors, integration engineers, Developer Experience (DX) on-call, Customer Support L2/L3.
- Scope: client-side call shapes (single-request, streaming, batched, prefetch/pipeline), retry/idempotency strategies, local cache/encoder patterns, telemetry queries to triage root cause, and step-by-step canonical fixes.
- Not covered: server-side kernel tuning, GPU allocation internals (see eng-serving-runtime docs).

When to use this doc

- You are debugging a customer report that "responses are truncated on streaming" or "cost spiked overnight".
- You are designing an SDK integration and want a validated default for retries, batching windows, and telemetry events.
- You need a short runbook for on-call to triage request-level issues and suggest immediate mitigations.

High-level call patterns and recommended defaults

1) Single-shot generation (synchronous)
- Pattern: client sends prompt -> wait for final completion token -> parse JSON/text output.
- SDK defaults we recommend: timeout=30s, max_tokens=512, retries=1 (idempotent false), content-type=application/json.
- SLO impact: p95 latency depends on model/seq length; aim to keep client timeout >= runtime p95 + 50% cushion.

2) Streaming generation (incremental tokens)
- Pattern: client opens persistent stream, receives chunked tokens/events.
- SDK defaults: heartbeat/ping interval 45s, reconnect backoff jittered 500ms-3s, client-side buffer flush every 120ms.
- Important flags: resume_id (for resuming incomplete streams), allow_partial=true for degraded UX fallback.

3) Bundled/batched requests (multi-prompt or multi-user multiplex)
- Pattern: client aggregates small requests into a single RPC to reduce per-token overhead.
- SDK defaults: bundling window = 15ms (latency-sensitive) or 250ms (throughput-optimized), max batch tokens = 32k, max batch items = 32.
- Observability: track batch_size_histogram and batch_wait_ms. High batch_wait_ms indicates client-side backlog or misconfigured window.

4) Prefetch/encoder-first (embeddings + generation)
- Pattern: compute embeddings or encoded prefixes, stash in cache, then call generation with cached KV.
- SDK defaults: cache_ttl=5m for session-based use; cache eviction by LRU.
- Cost note: redundant embedding calls are a common source of cost spikes — prefer cached embeddings where user flows repeat.

Telemetry signals to collect (client + platform)

Essential events we expect SDKs to emit by default:
- request.start, request.end, request.error (with error_code), stream.ping, stream.resume_attempt, batch.emit_size, auth.token_refresh.

Minimal PromQL examples (Redwood telemetry/Prometheus):
- p95 request latency by model: histogram_quantile(0.95, sum(rate(request_duration_seconds_bucket{job="runtime", model=~".*"}[5m])) by (le, model))
- batch wait > 200ms rate: sum(rate(batch_wait_ms_bucket{job="runtime"}[5m])) by (le)
- token cost trend (per hour): increase(token_cost_total[1h])

Trace-level triage checklist (ordered)

1) Reproduce the problem locally with customer inputs (if available) or similar seed prompts.
2) Identify call pattern: single-shot, streaming, batch, prefetch.
3) Pull request-level trace from dx-telemetry or request-id. Typical CLI:

'''
redwood dx trace get --id=<request-id> --since=2h
'''

4) Inspect the fields: client_sdk_version, user_agent, batch_size, batch_wait_ms, model_variant, kernel_hint, auth_principal.

5) If streaming: check stream.ping and stream.resume_attempt events and server-side stream timeout (default 60s).

Canonical issues, triage notes, and fixes

A) Symptom: Streaming disconnects after ~60s of silence
- Likely cause: intermediary load balancer or client-side idle timeout.
- Evidence: trace shows no stream.ping events, server sent keepalive but client-side closed socket.
- Fix (fast): enable SDK heartbeat/ping at 30–45s and increase server keepalive grace to 90s for affected tenant.
- Fix (permanent): update SDK default to heartbeat=45s and add documentation snippet for proxies (NGINX/Envoy) to set proxy_read_timeout >= 120s.

B) Symptom: Overnight cost spike with many small embedding calls
- Likely cause: embedding calls executed per keystroke or per-character due to unguarded client loop.
- Evidence: token_cost_total and embedding_call_count spiked; many identical inputs; cache miss rate high.
- Fix: add client-side debounce to embedding requests (250–500ms), enable local LRU cache with TTL 5m, and add server-side quota alert rule: rate(embedding_call_count[5m]) > threshold triggers paging to on-call.

C) Symptom: High p50 but normal p95 latency
- Likely cause: batching window too aggressive — some requests wait for window to fill, others go through fast.
- Evidence: batch_wait_ms histogram shows bimodal distribution; batch_size variance high.
- Fix: decrease bundling window for latency-sensitive routes (from 250ms to 20ms) or split critical route to dedicated route with direct non-bundled path.

D) Symptom: Deterministic JSON parse error from model output
- Likely cause: model occasionally emits trailing tokens that break strict JSON parsing.
- Evidence: request response bodies contain JSON + stray characters on retries.
- Fixes: (1) apply tolerant parser on client that strips trailing non-JSON characters; (2) use the model function-calling schema (structured output) when strict structured output required; (3) enable server-side output normalization hook for pinned model versions.

E) Symptom: Frequent 429s after SDK upgrade
- Likely cause: SDK changed retry/backoff or concurrent connection defaults.
- Evidence: spike in client concurrent_connections, rate of retries increased.
- Fix: rollback SDK to previous version or change SDK config: set retries=2, backoff_base=300ms, max_concurrency=10. Communicate recommended config in release notes.

F) Symptom: Duplicate completions (same request returned twice)
- Likely cause: misapplied idempotency key or client-side race where retry occurs after partial success.
- Evidence: two request IDs with identical payload and different timestamps; server logs show first request succeeded but client retried.
- Fix: adopt per-request idempotency_key and server-side dedupe window (60s). Update SDK to surface idempotency_key generation helpers.

Runbook: Immediate mitigations for customer-impacting incidents

1) If customer is blocked (broken UX): temporarily flip to a known-good route/model via the routing API:

'''
redwood routes set --tenant=<tenant> --route=/chat --model=gptx-lite-v1 --mode=direct
'''

2) If cost runaway: pause non-critical tenants or disable embeddings pipeline for tenant:

'''
redwood tenant suspend-ops --id=<tenant> --ops=embeddings
'''

3) If latency outlier: enable temporary dedicated burst pool for tenant (5 GPUs) and increase priority:

'''
redwood capacity allocate --tenant=<tenant> --pool=burst --gpus=5 --priority=high
'''

4) Communicate: post incident-specific status and a minimal repro to #dx-oncall Slack and to the customer within 30 minutes with the mitigation and ETA for a fix.

SDK code examples and recommended config snippets

- Example robust streaming client (pseudo-JS):

'''
const client = new RedwoodSDK({heartbeatMs: 45000, resume: true, retries: 2, backoffBaseMs: 500});
const stream = await client.stream.create({model: 'redwood-gen-v1', prompt: userPrompt});
stream.on('token', t => render(t));
stream.on('ping', () => stream.send({type: 'keepalive'}));
stream.on('closed', async meta => { if(meta.resumeable) await client.stream.resume(meta.resume_id); });
'''

- Example bundling config (YAML):

'''
```
</details>

Verdict: keep

## gld_080 (constrained, gmail)

**Question:** Regarding the NOVA Systems implementation plan finalized in December 2026, what specific date was agreed upon for the IdP metadata exchange with the NOVA security team, and what risk mitigation measures did Redwood commit to providing to support this step?

**Answer:** The IdP metadata exchange is scheduled for December 22. To mitigate risk, Redwood committed to providing a checklist and a test IdP endpoint.

**Facts the judge checks:**
- The IdP metadata exchange is scheduled for December 22.
- Redwood committed to providing a checklist as a risk mitigation measure.
- Redwood committed to providing a test IdP endpoint as a risk mitigation measure.

**Supporting quote:** "Dec 22: IdP metadata exchange — NOVA security + Redwood (risk mitigation: Redwood will provide a checklist and test IdP endpoint)"

<details><summary>Document: Alignment: Implementation commitments & risk mitigation plan (6,921 chars, first 8,000 shown)</summary>

```text
["From: Olga Petrov <olga_petrov@redwood.ai>\nTo: Priyom Das <priyom_das@redwood.ai>, Ben Carter <ben_carter@redwood.ai>\nCc: Samantha Lee <samantha.lee@novasys.com>, Tom Ortiz <tom.ortiz@novasys.com>\nDate: Thu, 10 Dec 2026 09:12:00 -0800\nSubject: Alignment: Implementation commitments & risk mitigation plan\n\nHi team,\n\nThanks for the kickoff yesterday. To keep momentum with NOVA Systems I've pulled together an initial mutual action plan (MAP) with milestones, owners, and hard dates attached (NOVA_MAP_v1.xlsx).\n\nHigh-level asks:\n- Priyom: confirm who will own the data ingestion milestones (schema handoff + test dataset) and whether we need an additional SE.\n- Ben: confirm training session cadence and acceptance criteria for feature parity (demo checklist in the attachment).\n- NOVA (Samantha/Tom): review the milestones and call out any constraints (SSO, firewall windows, procurement cutover).\n\nKey risks I flagged in the file:\n1) SSO integration timeline (IdP config and cert exchange) — potential 2-week blocker.\n2) Test data availability — NOVA needs to provide a sanitized sample by Dec 17 to hit baseline dates.\n\nProposed near-term milestone summary (from the attachment):\n- Dec 20: discovery sign-off (owner: NOVA)\n- Jan 6: test dataset delivered (owner: NOVA)\n- Jan 14: staging deployment & smoke tests (owner: Redwood)\n- Jan 21: training session 1 (owner: Redwood)\n\nPlease reply with any schedule conflicts by EOD Friday so I can publish MAP v2.\n\nThanks,\n\nOlga Petrov\nCustomer Success Manager\nRedwood Inference\nAttachment: NOVA_MAP_v1.xlsx (spreadsheet, 120KB)", "From: Priyom Das <priyom_das@redwood.ai>\nTo: Olga Petrov <olga_petrov@redwood.ai>, Ben Carter <ben_carter@redwood.ai>\nCc: Samantha Lee <samantha.lee@novasys.com>\nDate: Thu, 10 Dec 2026 11:03:12 -0800\nSubject: Re: Alignment: Implementation commitments & risk mitigation plan\n\nThanks Olga — reviewed NOVA_MAP_v1.xlsx.\n\nQuick clarifications:\n- I can own the ingestion milestones but will need SE time during Jan 10–17 for schema review; can Ben help cover SE during training weeks?\n- Proposed change: move the staging deployment to Jan 12 (two days earlier) to allow an extra round of integration tests before training.\n\nI've attached a short owners list (implementation_owners.csv) with tentative names and time commitments.\n\nOn Thu, Dec 10, 2026 at 09:12 AM Olga Petrov <olga_petrov@redwood.ai> wrote:\n> Thanks for the kickoff yesterday. To keep momentum with NOVA Systems I've pulled together an initial mutual action plan (MAP)...\n\nPriyom\n\nPriyom Das\nSr. Implementation Manager\nRedwood Inference\nAttachment: implementation_owners.csv (CSV, 2KB)", "From: Samantha Lee <samantha.lee@novasys.com>\nTo: Olga Petrov <olga_petrov@redwood.ai>, Priyom Das <priyom_das@redwood.ai>\nCc: Tom Ortiz <tom.ortiz@novasys.com>, Ben Carter <ben_carter@redwood.ai>\nDate: Fri, 11 Dec 2026 08:22:45 -0800\nSubject: Re: Alignment: Implementation commitments & risk mitigation plan\n\nThanks Olga — the MAP looks good and appreciate the clear risks call-out.\n\nA couple notes from NOVA:\n- We can commit to providing a sanitized test dataset by Jan 6, but can you confirm data extract format? Our data team prefers a nightly CSV export; is that acceptable?\n- SSO: we need a pre-config window with our security team. Can we plan IdP metadata exchange by Dec 22? If not, SSO could block staging until late Jan.\n- Training: we'd prefer the first training the week of Jan 18 instead of Jan 14 — several product owners are on leave that week.\n\nIf you (Redwood) can shift staging to Jan 15 and training to Jan 19, that would be ideal from our side.\n\nOn Thu, Dec 10, 2026 at 09:12 AM Olga Petrov <olga_petrov@redwood.ai> wrote:\n> Thanks for the kickoff yesterday. To keep momentum with NOVA Systems I've pulled together an initial mutual action plan (MAP)...\n\nBest,\nSamantha\n\nSamantha Lee\nHead of Platform Integration\nNOVA Systems\n", "From: Ben Carter <ben_carter@redwood.ai>\nTo: Olga Petrov <olga_petrov@redwood.ai>, Priyom Das <priyom_das@redwood.ai>\nCc: Samantha Lee <samantha.lee@novasys.com>\nDate: Mon, 13 Dec 2026 10:05:00 -0800\nSubject: Re: Alignment: Implementation commitments & risk mitigation plan\n\nThanks all — updated timeline proposals below after factoring in NOVA's availability and Priyom's SE window.\n\nUpdated milestones (will include in MAP_v2):\n- Dec 22: IdP metadata exchange (owner: NOVA + Redwood security)\n- Jan 6: sanitized test dataset delivered (owner: NOVA)\n- Jan 12: staging deployment (owner: Redwood) — adjusted earlier per Priyom\n- Jan 19: training session 1 (owner: Redwood) — moved to match NOVA availability\n- Jan 26: UAT complete & acceptance (owner: NOVA)\n\nI'll take point on the training materials and run a dry-run on Jan 17. Ben will allocate SE coverage Jan 10–17 for schema and integration support.\n\nAttachment: MAP_v2.xlsx (spreadsheet, 150KB)\n\nOn Fri, Dec 11, 2026 at 08:22 AM Samantha Lee <samantha.lee@novasys.com> wrote:\n> Thanks Olga — the MAP looks good and appreciate the clear risks call-out.\n\nBen\n\nBen Carter\nTechnical Program Manager, Customer Success\nRedwood Inference\n", "From: Olga Petrov <olga_petrov@redwood.ai>\nTo: Samantha Lee <samantha.lee@novasys.com>, Tom Ortiz <tom.ortiz@novasys.com>\nCc: Priyom Das <priyom_das@redwood.ai>, Ben Carter <ben_carter@redwood.ai>, Marissa Cole <marissa_cole@redwood.ai>\nDate: Tue, 15 Dec 2026 16:48:00 -0800\nSubject: Re: Alignment: Implementation commitments & risk mitigation plan\n\nSamantha / Tom — thank you. Per the thread above we've consolidated decisions and published MAP_v2 to the shared drive (link below). Key confirmed items:\n\nConfirmed plan summary (high-level):\n- Dec 22: IdP metadata exchange — NOVA security + Redwood (risk mitigation: Redwood will provide a checklist and test IdP endpoint)\n- Jan 6: test dataset delivered (NOVA)\n- Jan 12: staging deployment (Redwood)\n- Jan 17: dry-run training (Redwood)\n- Jan 19: training session 1 (All)\n- Jan 26: UAT complete & acceptance (NOVA)\n\nOwners: Priyom (ingestion/validation), Ben (training & SE dry-run), Marissa (post-go-live adoption plan). Acceptance criteria and rollback plan are in MAP_v2 under the 'Acceptance & Rollback' tab.\n\nNext steps (this week):\n1) NOVA: send sample extract spec and confirm the CSV format by Dec 18.\n2) Redwood: circulate the IdP checklist (Ben) by Dec 18 and schedule a 60-min security sync for Dec 22.\n3) I'll publish a calendar invite for the dry-run on Jan 17.\n\nShared links & assets:\n- MAP v2: https://drive.google.com/open?id=1a2B3cMAPv2\n- Owners list: internal file (implementation_owners.csv)\n- Acceptance checklist: setup_checklist.pdf\n\nIf everyone confirms by EOD Thursday we'll treat MAP_v2 as the working plan and lock dates.\n\nThanks,\n\nOlga Petrov\nCustomer Success Manager\nRedwood Inference\nAttachment: setup_checklist.pdf (PDF, 85KB)"]
```
</details>

Verdict: keep

## gld_085 (info_not_found, confluence)

**Question:** What is the specific value for the 'kv_cache_eviction_timeout_ms' setting that must be configured in the Terraform reserved_gpu_pool module to comply with the Platinum SLA class, and who maintains the default registry for this parameter?

**Answer:** The document specifies various metrics such as kv_cache_hit_rate for monitoring and defines SLA classes like Platinum, but it does not mention a 'kv_cache_eviction_timeout_ms' setting or provide a specific value for it in the Terraform module configuration.

**Facts the judge checks:**
- The answer must state at some point that the query is not fully answerable from available documents or caveat the provided information with why it does not fully address the query. The answer may present relevant and related information to be helpful to the user however it must clearly also mention that at least some aspects are not found or answered. The answer may also simply state that the query is not answerable from the documents, this is perfectly acceptable.

**Supporting quote:** "Prometheus metrics: gpu_utilization, kv_cache_hit_rate, serve_latency_p99."

**Invented detail (found in 0 of 511,962 documents):** kv_cache_eviction_timeout_ms

<details><summary>Document: GPU Fleet Provisioning Contracts and SLA Alignment Playbook (11,642 chars, first 8,000 shown)</summary>

```text
Overview:

This playbook describes the operational and infrastructure patterns we use to translate commercial provisioning commitments (Reserved/Dedicated capacity contracts, burst credits, enterprise SLAs) into concrete GPU fleet actions: IaC provisioning, network/account boundaries, SLO mapping, CI/CD promotion gates, and runbooked incident responses. Intended audience: infra engineers, SRE, platform product managers, and account engineering.

Goals:
- Ensure contractual capacity commitments are backed by provable infrastructure and alerting.
- Make Terraform/IaC modules and CI/CD flows the single source of truth for provisioning and deprovisioning.
- Define SLO translation (e.g., 99.9% p99 < 120ms token latency) to provisioning, warm pools, and routing fallbacks.
- Minimize noisy-neighbor and egress cost exposure via tenant fencing and cross-account policies.

Scope and non-goals:
- Scope: Hosted and Dedicated GPU capacity, multi-account VPC patterns, Terraform modules for reserved pools, CI/CD gating for promotions, and incident runbooks for capacity/SLA breaches.
- Non-goal: This is not a financial contract template or legal terms-of-service wording. Contract wording remains with Finance & Legal.

Key terms (quick reference):
- Reserved Capacity (RC): Customer-committed GPU pool with guaranteed throughput and billing commit.
- Burst Credits: Time-limited capacity available above RC for elastic load.
- Warm Pool: Pre-initialized model-serving GPUs kept in idle (non-evictable) state to meet latency SLOs.
- Tenant Fence: Network+compute isolation pattern that keeps tenant traffic and egress isolated.

1) SLA classes and operational implications

We define three SLA classes (mapping used across sales/ops):
- Platinum: 99.95% uptime, p99 token latency target enforced by dedicated warm pools and cross-region replicas.
- Gold: 99.9% uptime, soft warm pool with burst-credit-backed capacity for short spikes.
- Bronze: best-effort, scalable on spot/ephemeral pools with fallback routing to lower-cost model variant.

For each class we define minimum infra guarantees that must be represented in IaC and observable in dashboards. Example mapping:
- Platinum -> dedicated reserved pool (N GPUs), 2-region replication, warm_pool_size >= 20% expected steady QPS, network egress SLA of 99.99%.
- Gold -> reserved baseline (smaller), burst credit policy with 15-minute hold window, warm_pool_size >= 5% steady QPS.
- Bronze -> no warm pool requirement, tolerate preemption and higher latency fallbacks.

2) Sizing methodology (how many GPUs: deterministic + buffer)

Inputs:
- Expected steady QPS and peak QPS (per-customer) from sales forecast
- Model per-token compute estimate (tokens/sec per GPU) from perf profile
- Latency SLO target and acceptable queueing/packing latency
- Preemption and spot loss risk multiplier (for non-dedicated pools)

Sizing steps (high level):
1. Convert peak QPS -> peak token/sec by multiplying average tokens generated per request.
2. Divide by efficient tokens/sec per GPU (choose baseline kernel/quantization profile).
3. Add headroom: +20% for warm-pool buffer for Platinum; +10% for Gold; +0% for Bronze with burst credits.
4. For cloud preemptible/spot usage, multiply by 1.25 to preserve availability under typical preemption patterns.

Quick example:
- Peak 2,000 requests/min, avg 40 tokens per request => 1,333 tokens/sec.
- Model_profile: 8,000 tokens/sec per A100-simulated unit (quantized path) => base GPUs = ceil(1333/8000) = 1.
- Add Platinum headroom 20% -> 1.2 -> round up to 2 GPUs reserved, plus warm pool parity of 1 GPU pre-warmed.

3) IaC and Terraform module patterns (practical guidelines)

Standard modules we require for all reserved pools:
- reserved_gpu_pool (module): exposes inputs: pool_name, region, gpu_type, gpu_count, warm_pool_size, owner_tag, burst_credit_policy_id, network_attachment.
- tenant_fence (module): builds cross-account IAM roles, VPC peering/privatelink, egress NAT gateway cells, and egress-shaper tag bindings.
- reserved_autoscaler (module): configures autoscale policy with cooldowns, preempt-aware sizing, and cost-annotation export.

Best-practices and guardrails:
- Module interface must avoid implicit defaults for critical fields (gpu_count, region, egress_vpc). All must be explicit in per-tenant tfvars.
- Use policy-as-code OPA gate in CI to reject PRs that reduce warm_pool_size for Platinum tiers or that remove tenant_fence references.
- Keep module outputs minimal and stable: pool_id, prometheus_labels (map), network_attachment_id.

Example snippet (include in repo README):
'''hcl
module "reserved_pool_acme" {
  source            = "git::ssh://git@repo/infra-modules.git//reserved_gpu_pool?ref=v1.4.2"
  pool_name         = "acme-prod-platinum-pool"
  region            = "us-west-2"
  gpu_type          = "a100-80gb"
  gpu_count         = 8
  warm_pool_size    = 2
  owner_tag         = "platform-acme"
  burst_credit_policy_id = "bp-acme-2025"
  network_attachment = module.tenant_fence_acme.network_attachment_id
}
'''

4) Account and networking patterns (cross-account, VPC, egress)

Design principles:
- Every reserved pool lives in a customer-owned AWS account if requested (private offering). For hosted/dedicated, pools live in Redwood accounts with per-tenant AWS IAM roles & VPC namespaces.
- Tenant fences must include: egress NAT pools, egress shaper, and per-tenant IP prefix tag.
- Use transit gateways or privatelink for cross-account model artifact pulls; avoid relying on public S3 endpoints for production inference.

Network checklist per pool:
- VPC with explicit ingress/egress security groups (deny-by-default).
- Egress NAT gateway cluster with cost-tagging annotation.
- Prometheus pushgateway endpoint and per-pool log sink (structured logs).
- Flow logs enabled and sampled at 100% for Platinum pools for first 30 days after provisioning.

5) CI/CD and image lifecycle (promotion gates)

CI/CD assumptions:
- All IaC changes flow via GitOps: feature -> PR -> OPA policy checks -> plan + apply via pipeline (self-service vsops-approved pipeline).
- GPU image artifacts follow a signed promotion: build -> canary image in dev pools -> bake tests -> promote to reserved pools.

Promotion gates for high-SLA pools:
- Performance gate: p50/p95/p99 inference latencies measured on canary traffic must meet thresholds within 7 days.
- Stability gate: memory OOMs == 0, kernel crashes == 0 for canary period.
- Cost gate: per-token cost delta < 10% unless approved.

6) Provisioning runbook: creating a new Reserved Capacity (RC) pool

Runbook steps (operators):
1. Confirm contract with Finance & Sales and verify SKU (region, gpu_type, term length, burst credits).
2. Create per-tenant tfvars file from template (see repo/infrastructure/rc-templates).
3. Open IaC PR with module invocation; include required labels: rc-provision, owner-team, sla-tier.
4. OPA checks must pass; if they fail, address policy violations (most common: missing warm_pool_size, missing network_attachment).
5. Run terraform plan in CI, review plan for unexpected destroy actions.
6. Apply in staging region and run validation tests (end-to-end perf smoke, network egress verification, artifact pull test).
7. Apply in primary production region.
8. Post-provision validation: check warm pool health, export metrics to Grafana dashboards, enable flow log retention and alerting.

Validation checklist (post-provision):
- Prometheus metrics: gpu_utilization, kv_cache_hit_rate, serve_latency_p99.
- Dashboards: Reserved Pool Overview with cost annotation and tenant labels.
- Alerts: p99 latency breach, serve_errors > 0.5% sustained for 5m, egress_rate spike > 2x baseline.

7) SLA breach triage runbook (short form)

When the Customer-facing SLA alert triggers (p99 latency breach or pad outage):
1. Pager duty triage owner (on-call) acknowledges within 5 minutes.
2. Check pool health and warm pool count: kubectl/infra-tooling -> pool/{pool_id}/nodes.
3. Verify network pa
```
</details>

Verdict: keep

## gld_088 (info_not_found, google_drive)

**Question:** What is the specific hex value for the `proxy_flush_timer_bg` theme variable used to highlight the sync agent state in the offline SDK dashboard?

**Answer:** The documents state that the offline SDK includes an observability UI with an offline sync status indicator and logs, but they do not define or list any specific theme variables or hex color codes like `proxy_flush_timer_bg`.

**Facts the judge checks:**
- The answer must state at some point that the query is not fully answerable from available documents or caveat the provided information with why it does not fully address the query. The answer may present relevant and related information to be helpful to the user however it must clearly also mention that at least some aspects are not found or answered. The answer may also simply state that the query is not answerable from the documents, this is perfectly acceptable.

**Supporting quote:** "UI: offline sync status indicator (+ logs)."

**Invented detail (found in 0 of 511,962 documents):** proxy_flush_timer_bg

<details><summary>Document: Offline-first SDK: partial-sync quickstart and proxy pattern (draft) (6,689 chars, first 8,000 shown)</summary>

```text
Purpose:
This doc is a working quickstart and design sketch for an "offline-first" SDK workflow that lets apps (mobile, low-connectivity web, intermittent edge devices) operate with local inference stubs and partial-sync to Redwood. Focus: minimal integration friction, predictable token usage accounting, and smooth recovery when connectivity resumes.

Context / why this exists:
- We keep getting requests from engaged customers building field/edge apps where connectivity is spotty (logistics, rural clinics, in-vehicle systems).
- Existing SDK quickstarts assume always-on connectivity and a single-authoritative endpoint which makes UX bad when disconnected.
- Goal is a lightweight pattern that can be adopted in the hosted API, Dedicated, and Private modes with small SDK surface changes.

Non-goals (for initial iteration):
- Full CRDT-based document merge engine (too big).
- On-device heavy model execution. We'll assume small local stubs and server inference for heavy ops.

High-level pattern (sketch):
1) Local store: small on-device KV (SQLite / RocksDB) holds: pending-ops queue, last-known-model-version, cached responses (prefix cache), and sync metadata (op ids, vector clock/simple timestamps).
2) Proxy sync agent: a tiny background worker that attempts to sync pending ops to Redwood endpoints when network available. It implements backoff and capability detection (can we reach dedicated pool or must go to hosted?).
3) Partial-sync model: we represent user interactions as append-only ops (typed messages: prompt, edit, feedback). Server applies ops in order; on reconnect, the client streams missing responses and reconciles.
4) Telemetry and accounting: every local op has a provisional token estimate; final token usage only recorded after server ack — SDK reports both local-estimate and server-validated counts to app and billing telemetry.

Quickstart: developer-facing steps (minimal integration)
Prereqs:
- Redwood API key with offline-sync feature flagged (dev/test keys will auto-enable).
- Mobile app with persistent storage (SQLite recommended).
- Networking hook to allow background sync tasks (iOS background fetch / Android WorkManager).

Step 0 — install:
- npm: "@redwood/sdk-offline" (experimental)
- or pip: redwood_sdk_offline (py)

Step 1 — initialize store and proxy (pseudocode):
- redwood.offline.init({storage: "sqlite", dbPath: "app://redwood.db", apiKey: process.env.REDWOOD_KEY})
- redwood.offline.startSyncAgent({intervalSec: 30, maxBackoff: 300})

Step 2 — send a user request (local-first):
- const opId = redwood.offline.enqueue({type: 'generate', model: 'redwood-1', prompt: 'Summarize receipt', meta: {estimated_tokens: 120}})
- UI shows a provisional state ("pending — will complete when online") using cached policy.

Step 3 — server ack and reconcile:
- When syncAgent gets a successful upload it receives: ack {opId, model_version, tokens_used, response}
- SDK writes ack into store, replaces provisional UI entry, and emits events to app (onResponse, onCostChange).

Step 4 — conflict / duplicate handling:
- If server returns a different response for same opId (rare), app receives onDivergence(opId, serverResponse, localDraft). Default: show server response and stash local draft in "edits" bucket for user review.

Implementation notes and heuristics (dev/eng):
- Op model: keep it tiny. {id, type, payload, ts, estimated_tokens, client_signature}
- Auth: use short-lived provisioning tokens for devices. SDK should support key rotation and device reproof without manual re-issue.
- Cost accounting: apps must surface both "estimated" and "final" costs; billing is based on final usage. SDK will allow showing provisional credits consumption.
- Privacy: allow an opt-out that never sends full prompts (only embeddings or meta), only used for features where PII is disallowed.
- Model selection: default to a smaller/cheaper model when offline (server may accept and then upgrade on sync).

Local proxy details (practical):
- Proxy endpoints: /v1/offline/sync (batch up to N ops per request) and /v1/offline/ping (capability check).
- Contract: server returns per-op ack with definitive token counts and the final output payload.
- Batching: group small ops to reduce TLS overhead; aggressive batching when on WiFi and device on power.

Developer API examples (conceptual):
- redwood.offline.enqueueGenerate(prompt, opts) -> returns local id + event emitter
- redwood.offline.on('response', (opId, resp) => {})
- redwood.offline.getProvisionalCost(opId)

Testing checklist (manual + automated):
- [ ] Simulate immediate-online: enqueue -> immediate ack path
- [ ] Simulate delayed-online: enqueue while airplane mode -> re-enable network -> validate sync and ack
- [ ] Network flaps: ensure idempotent uploads and de-dup by opId
- [ ] Partial-batch failure: some ops in batch fail; verify retries/backoff per-op
- [ ] Billing telemetry: provisional vs final matches sample app expectations

Edge cases / open questions (TODOs):
- How to handle long-running streaming responses when device is offline? (Option: local stub + server attaches full stream on reconnection).
- Should SDK implement CRDT/text-merge for edit-heavy workflows? (trade-off: complexity vs UX)
- Data retention policy for offline caches (policy needed for Private deployments).
- Telemetry privacy controls: opt-in vs opt-out per region (GDPR/CCPA implications).

Observability / debug tooling (for developer-support):
- UI: offline sync status indicator (+ logs).
- SDK: expose debug dump of local DB (encrypted) for support upload.
- Server: provide reconciliation endpoint to replay ops and show divergence.

MVP scope (proposal): 6 weeks to first internal beta
- Week 1–2: prototype local store + enqueue/ack flow, basic syncAgent
- Week 3: server-side minimal /v1/offline/sync endpoint + token accounting
- Week 4: integrate token reconciliation and basic telemetry
- Week 5: mobile sample app, test matrix for connectivity patterns
- Week 6: beta release + docs + quickstart + support runbook

Notes to self / next steps:
- Pair with infra to stub an internal test end-to-end environment (low effort variant for dev keys). (Ravi)
- Wire up telemetry to cost dashboard so provisional vs final is visible in Console (Maya)
- Draft a small sample app for Android + iOS demonstrating a receipts summarizer with offline queue (Eli)

References / links:
- GH PR prototype: https://github.com/redwood-inference/sdk/pull/678
- Related Confluence page: CONFLUENCE-Page-12345
- Tracking ticket: JIRA-ENG-904

Unresolved: rollout plan for Dedicated/Private customers who require strict data-at-rest retention. Need legal + security input.

-- end of draft --
```
</details>

Verdict: keep

## gld_091 (info_not_found, google_drive)

**Question:** What is the specific `SLA_credit_multiplier` value defined in the internal compensation policy for automatically issuing credits when SKU-B requests exceed the 250-600ms tail latency SLO, and where is that policy stored?

**Answer:** The document does not define an `SLA_credit_multiplier` or describe an internal compensation policy for automatic credit issuance; it only outlines latency targets (e.g., 250-600ms tail for SKU-B) and focuses on cost optimization and routing.

**Facts the judge checks:**
- The answer must state at some point that the query is not fully answerable from available documents or caveat the provided information with why it does not fully address the query. The answer may present relevant and related information to be helpful to the user however it must clearly also mention that at least some aspects are not found or answered. The answer may also simply state that the query is not answerable from the documents, this is perfectly acceptable.

**Supporting quote:** "SKU-B (balanced): targets 250-600ms tail; small tiling window (50ms) to permit micro-batches and prefix cache."

**Invented detail (found in 0 of 511,962 documents):** SLA_credit_multiplier

<details><summary>Document: Dynamic SKU Tiling and PPK Variance Exploration (7,014 chars, first 8,000 shown)</summary>

```text
Purpose: exploratory workbook + narrative for a tiling-based SKU strategy that reduces per-request PPK (price-per-thousand-tokens) while preserving latency SLOs. This is a working spreadsheet style doc: mix of clear formulas, scenario notes, and TODOs. Not final; intended for review by product + infra + finance.

High-level thesis:
- Instead of one-size-per-model pricing and capacity, use dynamic SKU tiling: group requests by latency tolerance and sequence-length distribution into discrete SKU buckets.
- Combine tiling with cache-first fallbacks and opportunistic quantized model variants to reduce marginal COGS for long-tail usage.
- Simulate PPK and margin impact across regions given representative request shape samples.

Key spreadsheet tabs (quick guide):
1) Summary: top-level charts and recommended actions (see action items).
2) Raw assumptions: cost inputs, GPU/hour, amortization, regional power, network, storage.
3) Per-model-region grid: matrix of model family x region x quantization level with derived per-token marginal COGS.
4) Sim scenarios: Monte Carlo-ish scenarios for peak/steady/long-tail traffic and slot utilization assumptions.
5) Recommended tiling: SKU definitions, latency buckets, tile sizing, expected PPK, forecasted margin uplift.

Raw assumptions (excerpts):
- GPU amortized blended cost (us-west): $1.20 / GPU-hour for A100 reserved mix (includes hw capex + infra ops amortization).
- GPU amortized blended cost (eu-west): $1.40 / GPU-hour.
- Tokens per GPU-hour (baseline small-chat model, 8k context, no KV cache): 120M tokens/hr.
- Avg tokens per request (hosted API): 40 input + 80 output = 120 tokens.
- Network + infra overhead per token: $0.0000008.
- Storage/amortized model weights per token (hot): $0.00000015.
- Effective quantized speedup multipliers: int8 -> 1.55x tokens/hr, int4 -> 2.8x tokens/hr (model dependent).
- Prefix/KV cache hit saves 60% of per-request compute tokens (approx) when applicable.

Representative formula examples (to appear in sheet cells):
- tokens_per_gpu_hour_adj = base_tokens_per_gpu_hour * quant_mult * batching_efficiency
- gpu_compute_cogs_per_token = (gpu_hour_cost / tokens_per_gpu_hour_adj)
- total_cogs_per_token = gpu_compute_cogs_per_token + network_overhead + storage_per_token + infra_margin_buffer
- ppk = total_cogs_per_token * 1000
- expected_margin = retail_price_ppk - ppk

Per-model-region grid (illustrative rows):
- model: small-chat-v1 | region: us-west | quant: fp16 | tokens/hr: 120M | gpu_cogs/token: $0.00001 | total_cogs/token: $0.000012 | ppk: $0.012 | retail_ppk (current): $0.015 | margin_ppk: $0.003 (20%)
- model: small-chat-v1 | region: us-west | quant: int4 | tokens/hr: 336M | gpu_cogs/token: $0.0000043 | total_cogs/token: $0.0000074 | ppk: $0.0074 | retail_ppk: $0.015 | margin_ppk: $0.0076 (51%)
- model: long-form-v2 | region: eu-west | quant: fp16 | tokens/hr: 45M | gpu_cogs/token: $0.000031 | total_cogs/token: $0.000034 | ppk: $0.034 | retail_ppk: $0.06 | margin_ppk: $0.026 (43%)

Notes on batching and tiling multipliers:
- batching_efficiency modeled as 1 + 0.12 * log10(avg_batch_size) capped at 2.2 (empirical from runtime traces).
- tiling_effectiveness: small tiles (latency-sensitive) get lower batch sizes -> lower efficiency, but ticketed into premium SKU. Larger tiles (async/low-latency-tolerance) have high batch and cache reuse.

SKU tiling proposal (recommended config):
- SKU-A (latency gold): targets <=150ms tail; FIFO slots, no tiling. Expected retail_ppk: +30% markup vs base. Use fp16 or int8 for parity.
- SKU-B (balanced): targets 250-600ms tail; small tiling window (50ms) to permit micro-batches and prefix cache. Default for most PLG traffic.
- SKU-C (economy): targets >600ms acceptable; batch window 200ms, allow int4 quantized variants and model fallback to cheaper family when cold.

Fallback matrix (example): request arrives for model X in region Y -> policy: if backend slot wait > 120ms and request in SKU-B, route to SKU-C variant (quantized) unless request contains "must_preserve_formatting" metadata. Track quality delta via evaluation set (auto-regress check).

Sim scenarios & results summary (selected runs):
- Baseline (no tiling): blended PPK = $0.022; blended margin = 28%
- Tiling + cache (balanced adoption: 45% of requests go to SKU-B, 20% eligible for SKU-C): blended PPK = $0.0128; blended margin = 46%
- Aggressive quantization + tiling (60% SKU-C adoption): blended PPK = $0.0096; blended margin = 56% but quality risk increased for certain prompts (see risk matrix tab).

Quality & risk guardrails:
- Always run continuous eval set per model-family/quantization pair. Raise auto-rollout block if average rouge/semantic-sim drops > 2% vs baseline on coaching prompts.
- Implement sampling of SKU-C responses for human review (1:1000 ratio rolling) for first 4 weeks after changes.

Actionable recommendations (owner + priority):
- A1: Add telemetry events to capture per-request "latency-tolerance" hint and sequence-length bucket (owner: Miguel Rivera, ETA: 2025-03-10, priority: high).
- A2: Build small experiment routing rule for one low-risk customer segment to trial SKU-B tiling (owner: Asha Patel, ETA: 2025-03-20, priority: high).
- A3: Update pricing page + SKU naming draft for marketing review (owner: Laura Chen, ETA: 2025-03-25, priority: medium).
- A4: Quantization rollout plan for int4 variants with per-model quality gates and canary (owner: Samir Desai, ETA: 2025-04-05, priority: high).

Open questions / items to validate:
- Real-world batching distribution: our logs show heavy skew to single-request batches for conversational endpoints — how much can we increase batch sizes without violating tail SLOs? (tracing: infra/trace-logs-2025-02).
- Regional power price sensitivity: eu-west energy spike scenario increases blended PPK by ~18% — should we bias routing for long batch windows away from EU during peaks?
- Customer acceptance: do enterprise customers accept slower SKU-C for cost savings, or do they prefer reserved capacity? Survey suggested mixed appetite.

Appendix (spreadsheet formulas and naming conventions):
- Column names in Per-model-region grid: model_family | region | quant | tokens_per_gpu_hr | gpu_hour_cost | gpu_cogs_per_token | net_overhead_per_token | total_cogs_per_token | retail_ppk | margin_ppk | recommended_sku
- Example cell formula: =IF(B2="us-west",gpu_us_west_hourly/(tokens_base*quant_mult*batch_eff),gpu_eu_hourly/(tokens_base*quant_mult*batch_eff))

Revision history:
- 2025-02-12 Laura Chen created draft with base assumptions and initial grid.
- 2025-02-20 Miguel Rivera added batch efficiency model and telemetry notes.
- 2025-03-01 Samir Desai appended quantization rollout steps and updated sim results.

Quick ask for reviewers: please check the per-token overhead assumptions and the recommended tiling latency thresholds. If you have raw request-shape samples for 2024-Q4 (by region), attach them to linked artifacts so we can re-run sims with live distributions.
```
</details>

Verdict: keep

## gld_097 (info_not_found, slack)

**Question:** For the multi-year PTO split exception requested by Nina Wang due to medical leave, what is the specific wellness hour conversion rate that applies to the 16 hours being pushed into 2028?

**Answer:** The document confirms that converting hours to wellness is policy-compliant and that Nina offered to accept this if the split wasn't possible, but it does not specify a numerical conversion rate for wellness hours; the team proceeded with the multi-year split instead.

**Facts the judge checks:**
- The answer must state at some point that the query is not fully answerable from available documents or caveat the provided information with why it does not fully address the query. The answer may present relevant and related information to be helpful to the user however it must clearly also mention that at least some aspects are not found or answered. The answer may also simply state that the query is not answerable from the documents, this is perfectly acceptable.

**Supporting quote:** "Nina Wang: I have the medical documentation and can upload it to the HR portal today. Also happy to accept the 16h converted to wellness hours if a split isn't possible."

**Invented detail (found in 0 of 511,962 documents):** wellness hour conversion rate

<details><summary>Document: people-ops (3,149 chars, first 8,000 shown)</summary>

```text
Renee (People Ops): Quick question for the group — Nina is coming back from an extended medical leave and is asking to split her unused PTO carryover across the next two calendar years due to payroll system constraints. Has anyone handled a multi-year split before?
Nina Wang: Hi all 30 returning 2026-12-20 and I have ~48 hours that would normally exceed the 40h carryover cap. Id prefer to keep 32h (carry to 2027) and push 16h into 2028 if needed so I can plan caregiving in early 2028. Payroll told me their automated carryover only supports 1 calendar rollover.
Manager O'Neill: I can confirm the team would be OK with the split. Weve scoped releases to avoid crunches in Jan 2027 so granting the split is reasonable. Manager approves. +1
Carlos M.: Two operational things: 1) our policy allows exceptions for documented medical leave up to 16h beyond cap (requires People Ops + payroll approval), 2) system-level multi-year splits require manual journal entries and a benefits-side identifier so accruals remain traceable.
Renee (People Ops): Policy snippet for reference: `Medical exceptions: Up to 16 hours beyond carryover cap may be approved for documented medical leave; exceptions must be submitted before payroll cutoff and recorded in the exceptions registry.` Link: https://redwood.com/hr/pto-policy
Nina Wang: I have the medical documentation and can upload it to the HR portal today. Also happy to accept the 16h converted to wellness hours if a split isn't possible.
BenefitsAdmin: Note: converting hours to wellness is policy-compliant but changes tax treatment in some regions. If you're an international employee, please confirm country.
Nina Wang: I'm based in Ireland. Prefer carryover split if possible.
Carlos M.: OK Ireland adds a payroll nuance. Payroll requires a manual ledger tag: `EXC_MED_2YR` plus a text note on Nina's file. PayrollOps also needs manager approval + docs + People Ops sign-off before cutoff.
Renee (People Ops): Timeline: payroll cutoff for year-end automated moves is 2026-12-01. Because Nina returns after that, we'll need a manual override. Steps I'll take: 1) collect docs, 2) get manager + benefits approval, 3) open manual payroll ticket with ledger tag request, 4) confirm entries and log in exceptions registry.
Manager O'Neill: +1 for approval and happy to add comment in casefile.
Nina Wang: Uploaded medical docs to portal and replied to the email thread.
Renee (People Ops): Creating exception request HR-5109: Request multi-year split of 48h => 32h carry to 2027, 16h carry to 2028. Reason: prolonged medical leave with payroll automation limitation. Manager approved; docs attached; international payroll flag (Ireland).
PayrollBot: HR-5109 created and assigned to Payroll Ops. Manual entry ETA: 5 business days. Required tag: EXC_MED_2YR. Note: cross-border tax team notified.
BenefitsAdmin: I'll flag tax/treatment with Global Benefits and confirm whether the 16h split requires local approvals.
Renee (People Ops): Final note: this is an exception and will be logged but not change standard carryover guidance. Nina, we'll update you when Payroll confirms entries. :white_check_mark:
```
</details>

Verdict: keep

## gld_100 (info_not_found, fireflies)

**Question:** What is the specific max_gpu_clock_ghz threshold that triggers the automated canary rollback policy for EngageFlow's production model rollouts in the Redwood VPC configuration?

**Answer:** The meeting discusses canary rollbacks and model version pinning, stating that Redwood does automated fallback to compatible variants if a GPU pool is constrained, but it does not specify any GPU clock speed threshold for triggering these rollbacks.

**Facts the judge checks:**
- The answer must state at some point that the query is not fully answerable from available documents or caveat the provided information with why it does not fully address the query. The answer may present relevant and related information to be helpful to the user however it must clearly also mention that at least some aspects are not found or answered. The answer may also simply state that the query is not answerable from the documents, this is perfectly acceptable.

**Supporting quote:** "You can pin versions in the deployment config and set rollback policies; we also do automated fallback to compatible variants if a GPU pool is constrained."

**Invented detail (found in 0 of 511,962 documents):** max_gpu_clock_ghz threshold

<details><summary>Document: EngageFlow success standup & initial ops intake (9,374 chars, first 8,000 shown)</summary>

```text
Meeting header:
Date: 2026-07-06
Start: 16:00 UTC
Duration: 48 minutes
Attendees: Sofia (Redwood AE), Marco (Redwood SE), Ava (CSM), Lena (EngageFlow Head of ML), Daniel (VP Eng), Priya (Sr DevOps), Omar (Security), Maya (PM)

Summary (auto):
Quick kickoff for onboarding EngageFlow onto Redwood Dedicated/Private options. Covered initial network topology, SSO/KMS requirements, pilot scope (30k daily requests), success metrics (p95 latency < 300ms, error rate < 0.5%), and immediate next steps (runbook, sample payloads, bench).

Topics:
- Network/VPC peering and egress
- Data residency & KMS
- Pilot sizing and SLA expectations
- Integration touchpoints (SDK, webhooks, tracing)

Action items (brief):
See action_items metadata above.

Transcript body:
[00:00] Sofia Patel: Hi everyone, thanks for carving out time. Really appreciate it. Quick intros and we'll go into the runbook.
[00:15] Daniel Park: Hey all, Daniel here, VP Eng at EngageFlow. We're excited, we've got a bunch of use cases we want to move to production this quarter.
[00:22] Lena Wu: Hi, Lena — Head of ML. I'll be the day-to-day for model quality and evals.
[00:28] Priya Nair: Priya, DevOps. I'll handle networking and infra stuff.
[00:33] Sofia Patel: Great. Marco, do you want to kick off the technical bits?
[00:36] Marco Ruiz: Sure, thanks. So high-level, today's goals — agree pilot scope, network connectivity plan, and list blockers. We'll also review auth and encryption. I might go a bit deep on perf, hope that's okay.
[00:50] Maya Fleming: That's perfect. We need clear gating criteria.
[00:54] Marco Ruiz: Ok. First — ask: are you leaning hosted API, dedicated reserved capacity, or private VPC?
[01:04] Daniel Park: We're leaning Private (VPC) or Dedicated depending on latency. We have data residency constraints for EU customers, so VPC sounds better.
[01:12] Omar Hassan: From security: must have KMS for key management, audit logs forwarded to our SIEM, and SSO via SAML. SOC 2 paperwork would be good to review.
[01:24] Sofia Patel: All doable — we'll share SOC2 attestation and our audit log guide. For KMS we support customer-managed keys via most major KMS providers, noted.
[01:36] Priya Nair: On networking — is there an option for private peering or do we need to open outbound egress?
[01:44] Marco Ruiz: For Private deployment we support VPC peering and transit gateway patterns; for Dedicated we can also do private connectivity. We'll send the network checklist but briefly: need CIDR ranges, any IP allowlist for your proxies, and if you use NAT or egress proxies.
[02:02] Priya Nair: Okay, we'll get CIDRs. Also curious about TLS — do you terminate on your side or do we manage certs?
[02:10] Marco Ruiz: We support mutual TLS for private links and can have customer certs in TLS termination. KMS ties into that as well.
[02:20] Lena Wu: On the model side — we want to pin a model version and have canaries for rollouts. How does Redwood handle model variant fallbacks?
[02:29] Marco Ruiz: You can pin versions in the deployment config and set rollback policies; we also do automated fallback to compatible variants if a GPU pool is constrained. Note: we'll need a small compatibility matrix from your side — e.g., sequence lengths and preferred quantization — but we can advise.
[02:46] Lena Wu: Got it. We'll send sequence length distribution.
[02:50] Daniel Park: Real quick on cost — what's the unit of billing for Dedicated vs Private? We want predictable monthly commit vs pay-as-you-go.
[02:59] Sofia Patel: Good Q. Dedicated is reserved capacity with monthly commit; Private has license plus support for on-prem. We'll follow up with pricing sheet. For pilot we'll propose a short reserved window to get baseline.
[03:15] Maya Fleming: Success metrics: we want p95 latency under 300ms for 512-token average, error rate <0.5%, and token cost under X (we'll define).
[03:27] Marco Ruiz: Ok we'll attempt benching on your payloads. Can you share sample request shapes and typical tokenization? Small aside, sometimes request bodies have lots of preambles — prefix caching can help, we'll note that.
[03:40] Priya Nair: We'll provide sample payloads and a rate profile — bursts up to 600 r/s for short windows.
[03:47] Marco Ruiz: That helps a lot. For bursts we recommend autoscale + short-lived burst slots on Dedicated, or a hybrid routing policy if you want to offload to hosted for overflow. There's a tradeoff: latency vs cost.
[04:01] Daniel Park: Right, cost matters. We want low unit cost but not at expense of jitter.
[04:06] Marco Ruiz: Totally. Also, we've got continuous batching and KV cache tricks; depending on conversational vs single-shot calls, caching helps a ton. Quick note — sometimes transcripts say K-V case, sorry, our transcriber.
[04:19] (laughter)
[04:23] Ava Thompson: From CS side, we'll set up a weekly 30-minute sync for the next month.
[04:28] Sofia Patel: Sounds good. Next: timeline — pilot start target?
[04:32] Maya Fleming: We want pilot live in 3 weeks — so tentatively 2026-07-27 for an internal pilot.
[04:38] Sofia Patel: Ok we'll work backwards on network & benching. Two blockers to unblock before pilot: network peering and KMS/SSO config.
[04:48] Omar Hassan: We'll need a security deep dive — specifically around audit logs retention and key rotation policies. Also, data in tokens — does Redwood store request/response and for how long?
[04:59] Sofia Patel: By default we store request/response for 30 days for debugging; for Private we can set retention as you desire and offer no storage mode for regulated workloads. We'll include details in the security brief.
[05:12] Omar Hassan: Good. Also HIPAA-ish requirements for some EU customers, may need BAAs?
[05:18] Sofia Patel: We'll flag to legal; provide your compliance questionnaire and we can route it.
[05:24] Lena Wu: On instrumentation — do you expose opentelemetry traces or metrics endpoints? We want trace IDs correlated to our APM.
[05:33] Marco Ruiz: Yes, we support OpenTelemetry and you can inject trace IDs. We'll share sample agent configs. For token-level cost breakdown we can push to your metric sink.
[05:45] Priya Nair: About authentication — SAML for SSO and then token exchange for API calls?
[05:51] Sofia Patel: SAML/SCIM for RBAC and API keys for service-to-service. For Private we can also do mTLS and short-lived tokens signed by your KMS.
[06:02] Daniel Park: Any gotchas on install if we go on-prem? Disk, GPU drivers, container runtime?
[06:09] Marco Ruiz: For on-prem we need Nvidia drivers (if GPU), CUDA compat matrix we'll share. Also recommended container runtime and kernel tweaks for performance; the on-prem package includes a preflight checklist.
[06:22] Priya Nair: Can you share that preflight checklist?
[06:25] Marco Ruiz: Yes — action: I'll attach preflight + sample deployment YAML.
[06:30] Maya Fleming: On governance — who will be the internal stakeholders from EngageFlow?
[06:34] Daniel Park: I'll own exec sign-off, Lena will own model quality, Priya infra, Omar security, Maya PM for timelines.
[06:42] Sofia Patel: Perfect. Quick risk callouts: if pilot latency overshoots we can temporarily route to hosted for critical traffic; if token costs run high we can recommend quantized variants.
[06:53] Lena Wu: About quality regressions — we need eval harness to catch hallucination or regression. Does Redwood support eval hooks?
[07:01] Marco Ruiz: We integrate with evaluation pipelines; you can push test prompts and we'll alert on regressions tied to prompt sets. We'll show the Optimize tooling in the next session.
[07:12] Priya Nair: Ok let's talk schedule: what do you need from us this week?
[07:16] Sofia Patel: Immediate asks: sample payloads & rate profiles (Priya), CIDR and egress plan (Priya), KMS requirements and SAML metadata (Omar), and a compliance questionnaire (Omar). We'll send SOC2 and security brief by tomorrow. Marco will schedule the performance bench session for week of 7/13.
[07:36] Daniel Park: That sound
```
</details>

Verdict: keep
