# Sign-in evidence and input quality · 29 December 2026

## Read the warning

A shared username can refer to different local accounts. SentriX now links a later success to a failure sequence only when the username matches and at least three prior failures share the success's host or source address in the 15-minute window. A broader group of unrelated failures on a shared gateway cannot erase a corroborated account sequence. Repeated failures remain visible even without a supported success link. Check the time zone, device, source address and account owner's explanation before escalation. A shared gateway can serve multiple people. No link is not an all-clear.

The optional [complete-data check](desktop.md#check-a-csv-before-scoring) rejects incomplete uploads. In default mode the flow upload warning counts missing columns and invalid cells before imputation. A zero is a measurement. A blank or infinity is not. The model can still return a high score after filling missing values. Check the original export and rerun with the complete flow. This warning does not change classifier scores, routing or incident policy. Entirely unusable rows still return 422.

## Synthetic regression evidence

Each of 16 hand-labeled scenarios starts with an empty temporary database and one pre-existing incident. The benchmark stores normalized events, links the final supplied reference, then tests whether the incident report connects that reference to a subsequent successful login. It measures this one correlation decision. It does not measure detection of new incidents, attribution, compromise or generalization. The same scenarios informed the change. They are not a held-out benchmark.

| Rule | Correct links | False links | Misses | Correct negatives | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|
| Earlier | 5 | 3 | 2 | 6 | 62.5% | 71.4% |
| Corroborated | 5 | 1 | 2 | 8 | 83.3% | 71.4% |

The mixed-account sequence is now linked. Two benign username-only matches were removed. A distributed sequence without a shared host or address is now missed. Missing time still prevents ordering. A benign typing correction has deliberately identical observations to one suspicious sequence and still raises a link. Only independent context can distinguish them. The fixtures also cover duplicates, replay order, tied times, old activity, shared gateways and failures without success.

After desktop setup run `.sentrix-onnx/desktop-env/bin/python -m scripts.incident_benchmark` from the repository. On Windows use `.sentrix-onnx\\desktop-env\\Scripts\\python.exe -m scripts.incident_benchmark`. Compare [scenario outcomes](incident-fixtures.json) with [the fixture source](../scripts/incident_benchmark.py). To reproduce earlier behavior use that same fixture script with the previous desktop tag in a separate checkout. No raw incident records are used.

## Validation roadmap

1. Obtain authorized analyst-adjudicated incidents with unrelated and benign lookalikes. Freeze predictions and rules before evaluating unseen sites and later dates. Label evidence links separately from suspicious intent. Keep unresolved cases visible. Report case-level precision, recall, coverage and misses by entity availability, with uncertainty grouped by independent incident.
2. Require documented extraction semantics, units, all 78 features and training exclusion for external detector testing. All five corrected [CICIDS2017](https://intrusion-detection.distrinet-research.be/CNS2022/Dataset_Download.html) CSV headers had 91 fields and only 30 exact name matches. No validated conversion exists here. CIC-IDS2018 dates with matching columns still lack verified exclusion from original training. No independent accuracy is claimed.
3. Evaluate incomplete-input abstention and confidence calibration on validation data before a new held-out test. Test shared-device and distributed activity on larger authorized samples.
4. Only after reliability review and separate approval, consider a hosted option with opt-in accounts, persistent PostgreSQL incident and report storage, per-user and workspace authorization, secure password hashing and revocable sessions, login and security audit records, published retention and deletion policies, and aggregate admin usage reports. No implementation, remote telemetry, hosting or spending is enabled by this plan. Local desktop use remains free, private and account-free.
