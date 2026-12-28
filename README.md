<div align="center">

# SENTRIX / AI

### From suspicious activity to an understandable security incident.

**Intelligent threat detection · Evidence-led investigation · Explainable ML · Analyst workflow**

[What it does](#what-it-does) · [How it works](#how-it-works) · [Try the demo](#try-the-demo) · [Evaluation](#evaluation) · [Roadmap](#roadmap)

</div>

> **Development preview:** SentriX-AI is an actively developed defensive security operations (SOC) capstone. This public repository is being prepared for a reviewed source release. The local application is working; the complete source, setup instructions, screenshots and model manifests will follow. Cloud staging and independent production validation are not yet complete.

## What it does

Security alerts can be overwhelming. SentriX-AI turns network traffic and security logs into a structured investigation: what happened, what evidence supports it, how certain we are, and what a human analyst should check next.

| Capability | What it means in everyday language |
|---|---|
| **Intelligent detection** | Learns patterns in network traffic and flags activity that may be malicious. |
| **Incident correlation** | Groups related events so the analyst sees a story instead of disconnected alerts. |
| **Event replay & evidence** | Reconstructs the order of observed events and lets the analyst explore linked records. |
| **Explainability & uncertainty** | Shows what influenced a prediction, distinguishes confidence from risk, and makes uncertainty visible. |
| **Model health** | Compares model performance and looks for changes in incoming traffic or prediction behavior. |
| **Analyst review & reporting** | Records human review decisions and creates evidence-backed incident reports. |
| **Security copilot** | Provides contextual, cited offline evidence summaries; local generative inference is under evaluation. |

## How it works

```text
 NETWORK FLOWS + SECURITY LOGS
              │
              ▼
    01  VALIDATE & NORMALIZE
              │
              ▼
    02  ML THREAT DETECTION ──► MODEL HEALTH
              │                      │
              ▼                      │
    03  CORRELATE EVENTS             │
              │                      │
              ▼                      │
    04  EVIDENCE & RISK              │
              │                      │
              ▼                      ▼
    05  HUMAN INVESTIGATION & REVIEW
              │
              ▼
          INCIDENT REPORT
```

The detection architecture evaluates tree-based classifiers and a hierarchical pipeline with specialist models. Sequence and anomaly models are benchmarked separately. An alert is a hypothesis, not proof of an attack; human review remains part of the workflow.

## Try the demo

The current local development version includes synthetic educational cases. In the existing project checkout on macOS:

```bash
cd SentriX-AI
./Start\ SentriX\ ONNX.command
```

Open **http://127.0.0.1:8765/console**, choose the guided case, and follow the investigation from detection to report. Local synthetic replay does not require a login. This launcher requires the installed local environment and reviewed model artifacts; it is not available from this README-only preview yet.

The private staging configuration requires authenticated access and role-based permissions. No public staging login, default password or production endpoint is provided.

### A first investigation

1. Open a synthetic case or import compatible security data.
2. Read the alert summary: what was detected and why it needs attention.
3. Replay the timeline and inspect the linked evidence.
4. Compare confidence, risk and alternative explanations. Record a review decision.
5. Export an incident report with the evidence and unresolved questions.

## Evaluation

The local engineering checkpoint includes **66 passing automated tests** and desktop/mobile workflow checks. These describe verified local software tests, not detection accuracy.

A corrected CICIDS2017 research dataset with approximately **2.1 million flows** was validated for sequence experiments. The LSTM did not outperform simpler temporal baselines on the evaluated holdout and remains offline. A converted ONNX inference candidate matched classifications on **2,962 recorded retest rows**; the isolated candidate dependency scan found no reported vulnerabilities at that checkpoint.

Independent incident ground truth, broader cross-dataset generalization, model explanation validation and a Linux image scan remain open. Results will be published with methodology, splits, metrics and known limitations rather than a single headline accuracy claim.

## Technology

Python · FastAPI · scikit-learn · XGBoost · LightGBM (research baseline) · ONNX Runtime (isolated release candidate) · HTML/CSS/JavaScript · SQLite · Docker (staging planned)

## Roadmap

- [x] Hierarchical model audit and comparison
- [x] Incident correlation, evidence timeline, analyst feedback and reports
- [x] Local ONNX inference candidate and model integrity checks
- [x] Initial guided UI and desktop/mobile verification
- [ ] Refined multi-page product experience, Help Academy and local generative copilot
- [ ] Independent incident and sequence validation
- [ ] Private cloud build, vulnerability scanning, monitoring and deployment
- [ ] Sanitized, reproducible public source release and screenshots

## Responsible use

SentriX-AI is designed for authorized defensive monitoring and research only. Testing uses synthetic or permitted datasets and controlled environments. The project does not autonomously attack systems, and a prediction must not be treated as proof of compromise. Raw security logs, private datasets, credentials and restricted model artifacts are excluded from public releases.

---

<div align="center">

**Detect intelligently. Investigate clearly. Decide with evidence.**

</div>
