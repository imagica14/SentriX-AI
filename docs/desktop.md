# Install the full SentriX dashboard

The [desktop release](https://github.com/imagica14/SentriX-AI/releases/tag/desktop-2026.12.28) includes the original converted detector. The installer downloads it automatically and verifies the ZIP and [all 12 file hashes](../ops/desktop-hashes.json). The optional public replay and browser exercises are separate.

## First run on an Apple Silicon Mac

1. Confirm you have an M-series Mac with at least 4 GiB of available memory and 5 GB free disk. Install [Python 3.11](https://www.python.org/downloads/release/python-3119/) or a maintained 3.11 build and [Git](https://git-scm.com/downloads/mac). You also need the OpenMP runtime for XGBoost. If using Homebrew, run `brew install python@3.11 libomp git` for missing prerequisites. Open Terminal and check `python3.11 --version` and `git --version`.
2. Check that you have internet access for the first download. No private files, API keys or GitHub account are required.
3. Open a new Terminal. Paste this block once.

```sh
git clone https://github.com/imagica14/SentriX-AI.git
cd SentriX-AI
python3.11 run_desktop.py
```

4. Wait while Python creates a private environment and installs pinned wheels. The launcher checks every detector file and downloads the official [llama.cpp runtime](https://github.com/ggml-org/llama.cpp/releases/tag/b13743) and [Qwen2.5 1.5B](https://ollama.com/library/qwen2.5:1.5b) from their publishers. The model alone is about 986 MB. SHA-256 checks run before use. The Apache-2.0 model license is saved beside the model. No API key or subscription is needed.
5. Keep Terminal open. After startup the browser opens [Start here](http://127.0.0.1:8765/console#welcome). Use that address manually if your browser blocks opening. This address works on your own computer only. The single-user session uses a temporary database and requires no login.

## Try the actual workflow

- Start the guided case. Inspect the synthetic sign-in timeline and linked evidence. Ask Copilot “What should I check next?” Look for Qwen, a suggested question and evidence references. Qwen chooses a vetted observation and writes a follow-up. The application attaches evidence IDs. An evidence-only summary means generation did not run.
- Open **Ingest & replay**, click **Download synthetic flow**, then **Choose flow CSV** and select that file. This runs the real hierarchy on 78 features. The flow is separate from the sign-in case. A Benign prediction can produce no new incident. Compare the family confidence and review flags in **Model health**. One synthetic flow cannot establish accuracy.
- Review an incident, record a decision and export the PDF or JSON in **Reports** before stopping. Use **Help Academy** for formats and examples. Use only authorized, non-sensitive examples. No files are sent to a hosted AI service.
- Press Control+C in Terminal to stop. This clears the temporary session. In the same project folder start again with `python3.11 run_desktop.py`. The model download is reused.

## Troubleshooting and support

- Missing or altered detector file means the release cannot be verified. Check the folder level and obtain the correct authorized release. Never edit the manifest to make a file pass.
- Port in use? Keep your other session running. Use `SENTRIX_DESKTOP_PORT=8767 python3.11 run_desktop.py` and open port 8767.
- Failed downloads? Check internet and certificate setup and retry. If Qwen cannot start, add `--no-ai` for a deliberately reduced evidence-only session. This still requires the detector.
- Ubuntu x86-64 has a pinned runtime path but the complete install is unverified there. Windows native and Intel Mac are unsupported. A mobile viewport test checks layout only. Do not expose this local app over a network.

## Model card and reproducibility

Family and DoS use the original ONNX bytes. DDoS uses exported tree splits and leaf distributions. Brute Force uses a native XGBoost UBJ export. Four ordered column lists and four encoder vocabularies are JSON. The legacy spelling Infilteration is preserved. These files are data, with no Python pickle deserialization in the desktop loader. The owner migration tool accepts only the separately pinned legacy inventory. Never run it on arbitrary downloads.

On 4,096 generated numeric probes per migrated specialist, maximum absolute probability difference was zero with unchanged class IDs. This checks conversion, not detection quality. Benign and infiltration errors remain material. See the [evaluation limitations](../README.md#evidence-and-limits). Do not use this research application to automate security decisions.

### Attribution and custody

Sujal Chaturvedi (imagica14) confirms he trained the original four models and encoders using only CSE-CIC-IDS2018 and authorized distribution of these converted model files. This is an author declaration. The original training notebook and exact training split were unavailable for independent reconstruction. The data-only release contains no training CSVs or incident logs. No additional license for the application or weights is implied.

- Communications Security Establishment and Canadian Institute for Cybersecurity. [A Realistic Cyber Defense Dataset, CSE-CIC-IDS2018 on AWS](https://registry.opendata.aws/cse-cic-ids2018/). [Dataset documentation and redistribution terms, section 5](https://www.unb.ca/cic/datasets/ids-2018.html).
- Iman Sharafaldin, Arash Habibi Lashkari and Ali A. Ghorbani. [Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization](https://doi.org/10.5220/0006639801080116), ICISSP 2018, pp. 108–116. Related methodology.
- Detection archive SHA-256 is `21c56935945c8df32281b852a4c328a6ba3982ba87236d639f29682c17e04b89`. The installer checks this before opening the archive.

### Local acceptance check

On 28 December 2026 a clean checkout of 3b3f7d1 on Apple Silicon used a fresh Python 3.11 environment, a local authorized pack and cached files from a separate verified installer download. The browser test at widths 1366 and 390 ran a real Qwen follow-up with evidence, scored the built-in CSV as Benign, downloaded a PDF and opened Help without external browser requests. The test used a separate port with automatic opening suppressed. To repeat with Chrome and Playwright installed separately, start a disposable session and run `python -m scripts.desktop_check --port 8765` from that test environment. This is a local test, not independent cross-platform validation.
