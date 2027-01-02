# SentriX-AI

## [Install the full dashboard](docs/desktop.md)

Run the 78-feature network detector, investigate a sign-in case, ask local Qwen for a cited follow-up and export a PDF. No cloud account, paid API or separate model folder. First install **Git and Python 3.11**. See [platform prerequisites](docs/desktop.md) for OpenMP and Visual C++.

**Windows x64 · PowerShell**

```powershell
git clone https://github.com/imagica14/SentriX-AI.git
cd SentriX-AI
py -3.11 run_desktop.py
```

**Apple Silicon macOS or Ubuntu x86-64 · Terminal**

```sh
git clone https://github.com/imagica14/SentriX-AI.git
cd SentriX-AI
python3.11 run_desktop.py
```

Allow several minutes for the first download. Keep the terminal open. The dashboard opens automatically at [127.0.0.1:8765](http://127.0.0.1:8765/console#welcome). If needed, open that link manually on the same computer. To restart, run just the last command from inside SentriX-AI.

**Share the [full desktop installation guide](https://github.com/imagica14/SentriX-AI/blob/main/docs/desktop.md)** so friends can run the same application on their own computers. Cloning gets the current tested public code. Restarting does not update it or fetch private development work.

**Update an existing installation** from a clean checkout on `main`. Export your reports, stop SentriX with Ctrl+C, open a terminal inside SentriX-AI and run `git pull --ff-only origin main`. Then run `py -3.11 run_desktop.py` on Windows or `python3.11 run_desktop.py` on macOS or Ubuntu. If Git refuses, keep your changes and use a fresh clone in a separate folder.

**Check your data** — Select [Require all 78 measurements](docs/desktop.md#check-a-csv-before-scoring) in Ingest & replay to stop incomplete batches before any predictions or incidents are created.

**First investigation** — Start the guided case and open **Copilot**. Ask “What should I check next?” Then try **Ingest & replay → Download synthetic flow → Choose flow CSV** to run a separate real prediction. Export a PDF in **Reports** before closing the app. This research tool can make mistakes.

[Latest release](https://github.com/imagica14/SentriX-AI/releases/latest) · [Install guide and model card](docs/desktop.md) · [Help](docs/screenshots/academy/help.png) · [Copilot](docs/screenshots/academy/copilot.png) · [Reports](docs/screenshots/academy/reports.png)

![SentriX dashboard](docs/screenshots/academy/welcome.png)

[Verified platform results](docs/desktop.md#verified-desktop-release--29-december-2026) · [R7 Windows and Ubuntu checks](https://github.com/imagica14/SentriX-AI/actions/runs/52815262120)

## Release status and deployment roadmap

**Available now — [Desktop R7](https://github.com/imagica14/SentriX-AI/releases/tag/desktop-2026.12.31-r7).** Install it locally without an account. R7 separates the guided sign-in case from trained network detection on the welcome screen. It keeps R6’s models, upload limits and retry protections. Desktop testing covered Apple Silicon macOS, Windows x64 and Ubuntu x64. R6 passed 98 local regression tests. R7 adds keyboard and reduced-motion checks at desktop and mobile widths. These checks cover software behavior. Detector accuracy on independent traffic remains unverified.

**Desktop preview.** Chrome tests covered keyboard navigation from the Needs review queue to the evidence timeline, pausing the globe, reduced motion at mobile width and PDF downloads. A separate local Qwen test checked a follow-up against cited case evidence.

**Installer checks.** On Apple Silicon, the candidate verified the installed package versions and dashboard, detector and Copilot files. A clean source archive caught changes to each dashboard asset and a duplicate manifest entry. The next release still requires runtime privacy checks and fresh installs with trained detection and browser launch on macOS, Windows and Ubuntu.

**Linux component check (synthetic case).** A separate local API test produced a Qwen follow-up with an evidence citation and exported a PDF. Full application acceptance still requires offline privacy verification, browser tests and trained batch scoring.

**Larger desktop uploads.** R7 still accepts up to 8 MiB and 2,000 rows. In the private preview, Chrome completed 10,000 synthetic CSV rows (9,361,070 bytes) in batches of up to 128 at mobile width. Smaller files exercised validation, cancellation and retry. A test scorer supplied the results. Trained batch performance remains unverified.

**Hosted prototype · no hosted release.** Local desktop and mobile browser checks covered the dashboard with synthetic cases. Tests exercised separate PostgreSQL workspaces, evidence review, saved findings and PDFs.

**Sign-in checks.** With disposable certificates and a simulated identity provider, the gateway accepted one mapped identity and rejected six invalid identities, including incorrect tenant and issuer. Replayed callbacks failed. A registered Microsoft Entra sign-in and browser-trusted HTTPS callback remain unverified.

**Large CSV test.** The hosted prototype completed a 32 MiB upload with all 10,000 rows using a synthetic scorer. Scheduled cleanup removed expired batch results and kept the findings an analyst explicitly saved. This checks the import workflow only. Trained-model accuracy and throughput remain unverified. R7’s desktop limits still apply.

**Linux container checks.** After a packaging fix, the hosted application image passed CI as a non-root user with network isolation, a read-only filesystem and resource limits. Synthetic checks covered the console, input schema, health responses and PDF export. CI generated a software bill of materials. Trivy reported no vulnerabilities or secrets at scan time. The run excluded native detector initialization and model weights. Desktop R7 remains the latest release.

**Local reliability checks · R7 unchanged.** In synthetic tests, signing out stopped a pending sign-in from reopening a session. After removing the source database, we restored an older backup twice and used a separate test record to reapply deletions and access revocations. This keeps restored records out of service. It does not erase historical backup copies. Readiness checks also caught three database access or configuration failures and recovered when each change was reversed.

**Required before hosted release**
- Repeat image checks with final release assets. Verify detector privacy, trained scoring and independent detection quality.
- Test a registered identity provider and workspace isolation in restricted staging.
- Verify scheduled retention, independent recovery records, alert delivery and rollback in staging.

**Optional for initial release** · Larger hosted imports can stay disabled until trained batch processing passes acceptance. The [account-free desktop app](docs/desktop.md) remains available today.

**Local deployment checks.** Disposable PostgreSQL 16.16 tests verified tenant isolation, rollback after a failed cleanup and safe repeat cleanup with synthetic records. Offline configuration tests rejected 12 unsafe changes. The private container still needs an image scan and live resource-limit verification before staging.

**When can I use a hosted version?** There is no launch date yet. The next deployment would be restricted staging. A public beta depends on completing these checks.

- [ ] Build and scan the Linux container and verify enforced CPU, memory and process limits.
- [ ] Verify sign-in, logout and workspace isolation with a real identity provider.
- [ ] Run a restricted staging trial with synthetic cases. Verify monitoring, data retention and deletion, restore and rollback.
- [ ] Evaluate the frozen detector on independently labeled flows with matching measurement definitions. Publish false alerts and missed detections.
- [ ] Review the staging results, privacy safeguards and known limitations before opening a public hosted beta.

[Input warnings, sign-in evidence and validation roadmap](docs/incident-quality.md)

## Try a case

1. **Start guided case** opens synthetic case 3. Move the timeline slider or press Replay timeline. Select a graph node to see its event reference. A shared host is a clue, not a verified identity.
2. **Evidence & ATT&CK** connects observations to possible behavior. Four failures followed by a success could indicate a forgotten password. A technique mapping alone cannot prove an intrusion.
3. **Copilot** works on the selected case. Ask “Could this be a mistake?” or “What should I check next?” Compare the answer with the evidence IDs and the unknowns. If nothing is linked, collect evidence first. The desktop app labels evidence-only summaries separately from Qwen follow-ups.
4. **Incidents** lets you record an observation, alternative explanation or follow-up in Analyst notebook. Use a false-positive decision only after checking the evidence. This records a review without retraining the detector.
5. **Reports** gives you a short PDF or detailed JSON history. Keep exports private. **Overview** shows saved cases. **Model health** explains historical tests and any available batch trends. A change in the predicted mix does not establish an attack.
6. Open **Help Academy** from the sidebar or the mobile menu. Search for a format or an error. Expand Instructions and example, then download a synthetic sample.

[R7 welcome in optional replay mode](docs/screenshots/r7/welcome.png) · [Earlier mobile layout](docs/screenshots/academy/mobile.png) · [Overview](docs/screenshots/academy/home.png) · [Copilot](docs/screenshots/academy/copilot.png) · [Reports](docs/screenshots/academy/reports.png)

![Investigation workspace](docs/screenshots/academy/evidence.png)

## File formats

Start with a synthetic example from [Help Academy](http://127.0.0.1:8765/console#help). Select an incident, open **Ingest & replay → Link evidence**, choose the matching format and press **Inspect events**. Check the normalized fields and select **Save and link selected event** only for the record you intend to store. Reopen the timeline to inspect the change. Use UTC and year 2026 for the sample Linux log. Ambiguous timestamps may be excluded from ordering.

Use UTF-8, at most 2,000,000 bytes and up to 500 normalized events. Text preview accepts at most 1,000 newline characters. Only submit authorized, redacted records.

| Format | Example contract |
|---|---|
| SecurityEvent JSON | Array of objects with `event_id`, `source_type`, `log_source`. Include an ISO timestamp with offset for ordering. See [schema](backend/schemas/security_event.py). |
| Linux auth | `Jan 10 09:00:00 lab sshd[42]: Failed password for demo from 192.0.2.17 port 2200 ssh2` |
| Windows text | Pipe-separated timestamp, hostname, event ID, username, source IP, message. Export text first. Binary EVTX is unsupported. |
| Firewall | Pipe-separated timestamp, hostname, action, protocol, source IP, source port, destination IP, destination port, message. |
| Network CSV | `Timestamp,Source IP,Destination IP,Source Port,Destination Port,Protocol` for contextual records. |
| Zeek | Tab-separated `#fields` header and data with ts, uid, id.orig_h, id.orig_p, id.resp_h, id.resp_p. HTTP adds method, host and status_code. DNS uses query and rcode_name. Connections use proto, service, duration, orig_bytes, resp_bytes and conn_state. |

**Classifier input is a separate path.** Download the [exact synthetic flow template](http://127.0.0.1:8765/console/flow-template.csv) from the running app. In the full desktop installation, choose **Ingest & replay → Choose flow CSV**. Use the template's 78 headers with numeric values and one conversation per row. The example tests the format and has no true attack label. HTTP logs cannot replace these measurements.

The desktop classifier accepts UTF-8 .csv files with unique nonempty column names, at most 2,000 rows and 256 columns. Keep the complete request below 8 MiB. Every row needs a finite value in a recognized column. Missing features become zero. Invalid values use the batch median then zero. Extra columns and Timestamp are excluded from numeric prediction. Incomplete data can make the result misleading. See the [validator](backend/routers/prediction.py) and [preprocessing](ai_engine/preprocessing/preprocess.py).

A **family** is a broad category. A **prediction** names a more specific possibility. **Confidence** measures the model's preference. **Risk** is a review priority based on evidence and policy. **Unknown** means the observation cannot resolve the question. Check raw evidence before acting.

## Architecture

```mermaid
flowchart TD
  A[Authorized flow CSV] --> B[Desktop classifier and specialists]
  B --> C[Incident]
  D[Log preview] --> E[Selected normalized event]
  E --> F[Evidence timeline and graph]
  C --> F
  G[Synthetic replay] --> C
  F --> H[Case questions and uncertainty]
  H --> I[Analyst review]
  I --> J[PDF or JSON report]
```

## Evidence and limits

- The native and ONNX profiles matched 13 decision fields on 2,962 retest flows. Family macro F1 was 0.94616 and attack macro F1 was 0.84471. Binary review counted 67 false positives among 499 benign flows and 91 misses among 2,463 attack flows. Training overlap is unknown. These results measure compatibility on a retest, with no independent generalization claim.
- [Controlled experiments](ai_engine/evaluation/controlled.py) include offline RF, XGBoost, LightGBM and anomaly evaluation. The sequence experiment did not establish an advantage over simpler baselines. Event order does not supply independent incident truth.
- The full desktop launcher can use a verified Qwen 2.5 1.5B model through loopback llama.cpp. The model chooses a vetted explanation and generates a verification question. Evidence IDs and uncertainty are supplied by the server. Four synthetic questions took 0.68–0.75 seconds each after loading on one Mac. These checks are small and do not prove general reliability. The installer downloads the verified detector and local language model. No private logs are included. See [runtime](backend/local_copilot.py) and [synthetic test](scripts/copilot_smoke.py).
- [Model health](docs/screenshots/academy/models.png) displays separate experiments. Different test splits are not directly comparable. Independent incident labels, explanation stability and independent source validation remain open.

## Troubleshooting and access

- If the browser cannot connect, check that the terminal is still running and that port 8765 is available. Refresh the page after restarting.
- The public replay cannot score new flows. Use its log samples and case workflow instead. The research and private staging scripts require additional authorized inputs and are excluded from the public smoke test.
- Private staging requires assigned accounts. Viewers read reports, analysts can ask questions and change cases, and administrators can inspect metrics. A 401 response requires authentication. For 403 check role and origin. For 413 split the file. For 422 check field names, encoding, format and numeric values.
- Never expose the demo listener publicly. Use synthetic or authorized defensive data only. No automatic remediation is performed. No redistribution license has been selected for this source. Third-party packages retain their own licenses.

<details>
<summary>Optional teaching exercises only · separate from the full desktop app</summary>

**[Try the browser ML + AI lab →](https://imagica14.github.io/SentriX-AI/lab/)**

Choose a synthetic case, run the sign-in classifier, ask a guided question and download a cited report. No installation or account. Optional AI downloads about 155 MB and runs locally. The lab uses its own teaching model and constrained language generation. Private flow detection and open-ended investigation are outside this page.

[Architecture](docs/architecture.md) · [Teacher guide, test evidence and roadmap](docs/release-review.md) · [Full local dashboard setup](docs/desktop.md)

**[Play the 30-second case in your browser →](https://imagica14.github.io/SentriX-AI/)**

Four failed sign-ins, then a success. Did the owner sign in? Choose **Replay events**, decide what to verify and download a brief. This scripted exercise needs no account or installation. [Download an offline copy](https://github.com/imagica14/SentriX-AI/raw/refs/heads/main/docs/SentriX-Walkthrough.html).

**Want the replay without detector weights?** [Install it once](#run-the-demo). Then run `python -m scripts.public_demo --open` in the activated environment. Your browser opens when the console is ready.

[Run the demo](#run-the-demo) · [Try a case](#try-a-case) · [File formats](#file-formats) · [Evidence and limits](#evidence-and-limits)

![The guided welcome screen](docs/screenshots/academy/welcome.png)

## Run the demo

The public replay runs on your computer with temporary synthetic data. You can try the timeline, graph, log import, case questions, reviews and PDF or JSON exports without a cloud account, API key, private weights or login. The screenshots show the local ONNX installation. The public build labels its classifier as disabled.

Use Python 3.11 in a new environment. From a macOS or Linux terminal run

```sh
git clone https://github.com/imagica14/SentriX-AI.git
cd SentriX-AI
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r ops/demo-requirements.txt
python -m scripts.public_smoke
python -m scripts.public_demo --open
```

On Windows, run in PowerShell without changing the execution policy.

```powershell
git clone https://github.com/imagica14/SentriX-AI.git
cd SentriX-AI
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r ops/demo-requirements.txt
.\.venv\Scripts\python.exe -m scripts.public_smoke
.\.venv\Scripts\python.exe -m scripts.public_demo --open
```

**Keep the terminal open.** Select **Start guided case** in your browser. Export any notes before Ctrl+C clears this temporary database.

- **No browser tab?** Wait for the startup message, then open http://127.0.0.1:8766/console#welcome on that computer. A headless machine may have no desktop browser. Setting `SENTRIX_NO_BROWSER=1` disables automatic opening.
- **Address already in use?** If your earlier SentriX window is running, use that tab or export your work and stop it with Ctrl+C in its own terminal. Leave unrelated processes alone.
- **Module missing?** Run the commands inside the cloned folder using the same virtual environment for installation and startup. For later sessions skip cloning and reinstalling, activate the environment and run the last command.

</details>
