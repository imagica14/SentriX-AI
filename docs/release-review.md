# Review record · 28 December 2026

Maintained by [@imagica14](https://github.com/imagica14). [Architecture](architecture.md) · [Live lab](https://imagica14.github.io/SentriX-AI/lab/)

## A two-minute review

1. Choose the first case and **Run classifier**. Read the 85.66% automation score alongside the observed failures, gap and device count.
2. Select **What happened?** and choose **Load AI and answer** if your connection allows about 155 MB. Check the cited event facts against the panel. Download the report.
3. Select **Slow retry**, rerun the model and compare the 0.91% result. A score cannot identify the account owner. Ask what independent record you would check before closing the case.
4. For the broader dashboard use [local setup](../README.md#run-the-demo). Its public mode disables private flow inference. No private weights or real investigation records are included.

## Reproduction and boundaries

|Check|Observed evidence|Interpretation|
|---|---|---|
|[Pages build](https://github.com/imagica14/SentriX-AI/actions/runs/52345125147)|[Static revision dcbfae9](https://github.com/imagica14/SentriX-AI/tree/dcbfae935b0e33250af1572da4f0ea63e35bbe5c/lab), [asset checksums](lab-assets.sha256)|Standalone browser experience.|
|[Independent Linux Chrome run](https://github.com/imagica14/SentriX-AI/actions/runs/52345464838)|Three scores of 85.66%, 0.91% and 99.97%. Generated 25, 42 and 32 tokens with citations. Downloaded all three reports. A second context started clean and a blocked download returned unavailable.|Keyboard activation and narrow layout checked. No physical phone, screen-reader certification or measured concurrent backend usage.|
|[Training script](../scripts/train_retry.py)|NumPy 2.4.6 and scikit-learn 1.6.1. Seeds 295 and 296. Training 4,000 and test 1,000 generated rows. TN 440, FP 70, FN 66, TP 424. Macro F1 0.864.|Random draws from the same simulator can repeat feature triples. This is a software exercise. No real incident accuracy follows.|
|[Full application scan](https://github.com/imagica14/SentriX-AI/actions/runs/52345231256)|[Source d41e428](https://github.com/imagica14/SentriX-AI/tree/d41e428bff016ca21a6fca991c45a1119725d501). Image ID sha256:2cf714bd482cb961054fad43def2ee2b0b8ff4a618aa2f0d439c3839cb89afcc. Trivy 0.77.0 found zero reported vulnerabilities and zero secret matches across the Wolfi and Python targets. Missing model inventory was rejected.|Model files are external. The Linux image has not run with the private mount. The scan is a point-in-time result. Production remains blocked.|

To reproduce the browser checks run `npm ci --ignore-scripts` in `checks` with Chrome installed, then `node reviewer.mjs`. The test uses the hosted page. To reproduce the simulator run `python -m scripts.train_retry` in a separate environment with the versions above. Compare the new retry.json with the pinned lab file. The script refuses to overwrite an existing output.

### Why change the image?

The earlier [Debian scan](https://github.com/imagica14/SentriX-AI/actions/runs/52297899604) had 240 entries. Its 53 high entries mapped to 16 distinct advisories, including 36 binary package entries across four util-linux advisories. The [tracker review](debian-high.tsv) records the Trixie status from Debian for each ID on 28 December. Check each at https://security-tracker.debian.org/tracker/ followed by the CVE number. Tracker versions can differ from scan versions. The old image remains blocked.

The [candidate](../ops/Dockerfile.wolfi) uses pinned amd64 build and runtime bases, hash-checked wheels, a glibc runtime and a [package inventory](../ops/wolfi-packages.txt). The final application omits optional HTTP acceleration, hot reload, WebSocket and environment-file libraries. [CI](../.github/workflows/runtime.yml) rejects dependency drift and requires OS and Python scan coverage. No severity exclusions or advisory exceptions were added. This is a repeatable recipe with verified inputs. Image IDs can change between builds. CI does not publish an image or expose the service.

## Priorities before broader use

1. **Private acceptance.** Mount authorized artifacts on a controlled Linux runner. Verify model parity, authentication, role isolation, reports, telemetry, memory limits, backup restoration and rollback. Review legacy serialized model compatibility. Obtain explicit hosting and data-boundary approval before any shared backend.
2. **Independent evaluation.** Obtain independently adjudicated incident groups including benign lookalikes. Evaluate false merges and splits by unseen entity and capture period. Require independent transition labels before making progression claims. The retrospective CICIDS2017 pilot reused all 14 Friday sources. Frozen LSTM macro F1 ranged from 0.472 to 0.685 when removing one source at a time. Keep it experimental.
3. **Uncertainty.** Calibrate thresholds only on validation data. Measure reliability, abstention, rare-class recall and explanation stability on a separate untouched set. Preserve false-positive and false-negative examples for review.
4. **Analyst usability.** Observe first-time reviewers, evaluate keyboard and screen-reader paths, test actual low-memory phones and measure time to a supported decision. Keep AI failure visible.
5. **Operations.** Exercise alert delivery, restore timing and model rollback. Review corrections with a second analyst before any training use. Prohibit automatic retraining from unverified feedback.

## Authorship and third-party notices

Original SentriX-AI work is attributed to the maintainer and contributors through the public commit history. No blanket redistribution license has been selected. Public visibility permits inspection and cannot prevent copying. Keep attribution and check applicable platform and third-party terms. No ownership claim is made over external research, libraries or model weights.

The [lab notices](https://imagica14.github.io/SentriX-AI/lab/notices.txt) identify Microsoft ONNX Runtime Web 1.31.1 (MIT), Hugging Face tokenizers 0.3.0 (Apache-2.0) and the [SmolLM2 model revision](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct/tree/12fd25f77366fa6b3b4b768ec3050bf629380bac) (Apache-2.0). The provider serves the unchanged quantized model on demand. Browser code verifies its SHA-256 before use. The project does not redistribute private datasets, trained detection weights or credentials.

Research reference: Liu, Engelen, Lynar, Essam and Joosen, *Error Prevalence in NIDS datasets*, IEEE CNS 2022, [corrected CICIDS2017 data and labeling guidance](https://intrusion-detection.distrinet-research.be/CNS2022/Dataset_Download.html).
