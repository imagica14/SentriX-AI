# SentriX-AI | Architecture and review guide

**28 December 2026 · Maintainer [@imagica14](https://github.com/imagica14)**

[Browser lab](https://imagica14.github.io/SentriX-AI/lab/) · [Guided exercise](https://imagica14.github.io/SentriX-AI/) · [Console setup](../README.md#run-the-demo) · [Evidence and roadmap](release-review.md)

## Three ways to investigate

|Surface|What happens|Data boundary|
|---|---|---|
|Guided exercise|Replay five observations, choose a response and save a text brief. All feedback is scripted.|A single static document. No model or API.|
|Browser lab|Choose a synthetic sign-in sample, run logistic regression, optionally generate an explanation and save a report.|Runs in the visitor’s tab. No login, uploads, incident service or shared database.|
|Local dashboard|Explore cases, inspect events, ask evidence questions, record reviews and export reports. The public installation uses temporary synthetic records and labeled template answers.|Loopback only. The owner's separate ONNX and Qwen installation additionally requires approved private assets.|

### Browser lab

```mermaid
flowchart LR
  Case[Selected synthetic case] --> X[Failures, timing, devices]
  X --> Score[Logistic inference]
  Score --> Review[Evidence panel]
  Review -->|Optional| Worker[Isolated browser worker]
  HF[Official model repository] -->|Fixed files and verified hashes| Worker
  Worker -->|Constrained cited text| Review
  Review --> Report[Local text download]
```

The classifier multiplies the three inputs by learned weights, adds the intercept and applies a sigmoid. A score over 50% indicates resemblance to automated retries under this simulator. It does not estimate the probability of a compromise. A successful login cannot identify the operator.

The optional worker verifies tokenizer and model SHA-256 values before inference. ONNX Runtime Web evaluates SmolLM2 in WebAssembly. Each step selects the highest scoring permitted token from a question-specific grammar. Event counts, intervals, model scores and citations come from the selected record. The model chooses phrasing within those limits. This is constrained generation with three question types. There is no open chat, external reasoning service or automatic response. Missing files or failed integrity checks prevent an answer.

**Privacy.** GitHub Pages serves static resources and receives ordinary web requests. Choosing AI also contacts Hugging Face and its delivery network for fixed files. These providers can see network metadata such as IP addresses. No selected case, score or question is sent in those requests. The model download is about 137 MB plus tokenizer and runtime files. One worker runs one request at a time with a token cap, timeout and cancel button. Closing the tab ends the session. Browser caches and downloaded reports can remain on disk. Use synthetic samples only.

### Local and private console

```mermaid
flowchart TD
  UI[Console] --> Guard[Mode, role and input checks]
  Guard --> Logs[Windows / Linux / Zeek / firewall / network]
  Logs --> Events[Normalized security events]
  Guard --> Flow[Validated numeric flow table]
  Flow --> Family[Private family model]
  Family --> Specialist[Eligible attack specialist]
  Specialist --> Decision[Confidence, ambiguity and review]
  Decision --> Cases[Incident grouping]
  Events --> Memory[Entity history]
  Memory --> View[Evidence view]
  Cases --> View
  Context[ATT&CK mapping and local intelligence] --> View
  View --> Risk[Priority and uncertainty]
  View --> Assistant[Read-only case assistant]
  Risk --> Analyst[Analyst review]
  Assistant --> Analyst
  Analyst --> History[(SQLite cases and review history)]
  History --> Export[PDF and JSON reports]
```

- **Input.** [Parsers](../backend/ingestion/parsers) normalize supported records. A log preview supplies evidence. The separate flow classifier requires its complete numeric schema. Never fill missing fields with guesses. See [formats](../README.md#file-formats).
- **Detection.** [Inference](../ai_engine/inference/predict.py) separates family classification from eligible DoS, DDoS and brute-force specialists. The private portable profile substitutes verified ONNX graphs for the family and DoS trees. Other specialists and encoders still require the approved inventory. [Inventory validation](../backend/portable.py) happens before deserialization. Trust only owner-approved artifacts. A hash cannot establish original provenance.
- **Investigation.** [Incident logic](../backend/services/incident_service.py) groups candidate records. [Event memory](../backend/services/event_memory.py) links time and entity observations. [Context](../backend/services/context.py) adds ATT&CK hypotheses, local intelligence and priority. Confidence describes model output. Risk incorporates context. Neither establishes attribution. Analyst review remains necessary.
- **Assistant.** The [private local adapter](../backend/local_copilot.py) can use Qwen2.5 1.5B via a verified loopback llama.cpp runtime. It restricts inputs and output and has no response tools. Missing evidence requires abstention. The public local replay uses a labeled deterministic fallback. Browser lab generation is a separate implementation.
- **Storage.** SQLite stores local cases and related records. Temporary replay state ends with the local process. Export before stopping. Private staging requires separately mounted state, accounts and model files. Review history is not an immutable audit ledger. Never put private records or model files on Pages.
- **Access.** [Middleware](../backend/access.py) separates local demo mode from authenticated staging. Viewer, analyst and administrator roles govern read, review and metrics functions. Roles do not establish multi-tenant separation. Do not host the local demo listener. A multi-user service requires separate data scopes, private transport, retention controls and documented abuse limits.
- **Operations.** [Model health](../backend/services/monitor.py) summarizes confidence, review and distribution changes. Drift is descriptive. Runtime readiness, monitoring and recovery require deployment-specific checks. [Backup](../ops/backup.py) and [recovery](../ops/recover.py) support SQLite integrity verification. Restore to a separate destination before switching over. Keep previous verified application and model versions paired.

## Threat model and development boundaries

Treat uploaded records, user questions and artifacts as untrusted. Isolate model loading from arbitrary uploads. Keep credentials and database files outside source control. Restrict reports to authorized reviewers. Reject oversized or malformed inputs, retain uncertainty and require human decisions. Review model errors across classes and dates before promotion. Test authorization and restore behavior after every infrastructure change.

The Linux workflow builds and scans the application with no credentials or mounted weights and no published service. Azure was a temporary private trial. No Azure tokens power either public page. A successful image scan cannot verify model behavior, service availability, legal redistribution rights or operational security.
