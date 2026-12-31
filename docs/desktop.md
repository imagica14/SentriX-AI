# Install the full SentriX dashboard

This runs the original 78-feature classifier, incident workspace, local Qwen Copilot, Help Academy and reports on your computer. Use a 64-bit system, Git, Python **3.11**, a current browser, at least 4 GiB of available memory and 5 GB of free disk. Allow several minutes for downloads on first use. No account, API key or cloud subscription is required.

## Windows x64

Install [Git for Windows](https://git-scm.com/download/win), [Python 3.11 x64](https://www.python.org/downloads/release/python-3119/) with the Python launcher and [Microsoft Visual C++ x64 Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe). Open a new PowerShell window in a writable folder with a short path.

```powershell
py -3.11 --version
git clone https://github.com/imagica14/SentriX-AI.git
cd SentriX-AI
py -3.11 run_desktop.py
```

## macOS on Apple Silicon

With [Homebrew](https://brew.sh/) installed, run the following in Terminal. Skip the first command if these tools are already installed.

```sh
brew install python@3.11 libomp git
git clone https://github.com/imagica14/SentriX-AI.git
cd SentriX-AI
python3.11 run_desktop.py
```

## Ubuntu x86-64

Install Git, libgomp1 and a full Python 3.11 interpreter with venv support. Ubuntu's default Python may be a different version. If needed, install [uv](https://docs.astral.sh/uv/getting-started/installation/) and use `uv python install 3.11` and `uv python update-shell`, then reopen Terminal. Check the version before starting.

```sh
python3.11 --version
git clone https://github.com/imagica14/SentriX-AI.git
cd SentriX-AI
python3.11 run_desktop.py
```

## Start and stop

1. The installer creates an isolated Python environment. It downloads the [detector ZIP](https://github.com/imagica14/SentriX-AI/releases/tag/desktop-2026.12.28) and checks its SHA-256 and [all 12 file hashes](../ops/desktop-hashes.json). It also checks the official [llama.cpp runtime](https://github.com/ggml-org/llama.cpp/releases/tag/b13743), [Qwen2.5 1.5B](https://ollama.com/library/qwen2.5:1.5b) and Apache license. The model alone is 986 MB.
2. Leave the terminal open. After startup the browser should open [Start here](http://127.0.0.1:8765/console#welcome). Use that address manually if needed. The dashboard is local to this computer and has no login.
3. Export reports before pressing Ctrl+C. The temporary session is cleared when the app stops.
4. To restart, open a terminal in the cloned SentriX-AI folder. Run only `py -3.11 run_desktop.py` on Windows or `python3.11 run_desktop.py` on Mac or Ubuntu. The installer reuses verified downloads. To update an unchanged checkout, stop the app and run `git pull --ff-only` before restarting.

## Try the actual workflow

- Start the guided case. Inspect the synthetic sign-in timeline and linked evidence. Ask Copilot “What should I check next?” Look for Qwen, a suggested question and evidence references. Qwen chooses a vetted observation and writes a follow-up. The application attaches evidence IDs. An evidence-only summary means generation did not run.
- Open **Ingest & replay**, click **Download synthetic flow**, then **Choose flow CSV** and select that file. This runs the real hierarchy on 78 features. The flow is separate from the sign-in case. A Benign prediction can produce no new incident. Compare the family confidence and review flags in **Model health**. One synthetic flow cannot establish accuracy.
- Review an incident, record a decision and export the PDF or JSON in **Reports** before stopping. Use **Help Academy** for formats and examples. Use only authorized, non-sensitive examples. No files are sent to a hosted AI service.


[Ingest screenshot](screenshots/academy/ingest.png) · [Cases](screenshots/academy/cases.png) · [Copilot](screenshots/academy/copilot.png) · [Reports](screenshots/academy/reports.png)

## Understand your result

On **Start here**, choose **Try the network detector** to score a CSV. Download the synthetic example and upload it unchanged to exercise the real model. The example has no verified attack label. **Start guided case** opens a separate simulated investigation.

After scoring, look under **Latest upload**. For batches, choose a record to see its predicted family, confidence, risk and any input or review warnings. Benign can still come with a review warning. Confidence describes which category the model favors. It cannot tell you whether a device is safe.

If an incident is linked, choose **Investigate** to open that case. Otherwise the case already open, its Copilot answers and its PDF are separate from the flow. The result panel is temporary and clears on a new upload or page reload.

## Check a CSV before scoring

In **Ingest & replay**, turn on **Require all 78 measurements** before choosing the CSV. If a required column or numeric measurement is missing, the whole batch stops before scoring or creating incidents. Correct the original export using the named fields and record number (counting from 1 after the header), then upload it again. A rejected upload has no prediction. Never fill a gap with a guessed value just to pass this check.

To try it safely, save the following two lines as a UTF-8 CSV. With the option on, the dashboard should identify 77 missing columns. Then upload **Download synthetic flow** unchanged to score a complete example.

```csv
Dst Port
443
```

The equivalent API request is a multipart file sent to `POST /predict?require_complete=true`. The default still warns and fills gaps with a batch median or zero when possible. Both modes reject rows without usable measurements, finite values beyond the float32 range, negative duration, invalid forward or backward packet counts, and fractional or out-of-range ports or protocols. This check only validates representation and coverage. It cannot verify units, accuracy or safety.

### What the local retest means

The unchanged family classifier reproduced macro F1 0.9462 and balanced accuracy 0.9462 on 2,962 previously used labeled flows. It flagged 67 of 499 benign flows and missed 91 of 2,463 attacks, all 91 in the infiltration family. Two rows contained nonfinite rates and 245 repeated a processed feature vector. Training overlap is unknown. This is a diagnostic on reused data, with no evidence of independent generalization or statistically validated confidence threshold. The complete-data option does not retrain the model.

## Troubleshooting and support

- A checksum error means the download or local files do not match the release. Stop the dashboard, rename the checkout's hidden `.sentrix-onnx` folder to a backup and rerun to download clean files. Never edit hashes to bypass verification.
- Port 8765 already in use? On Mac or Linux run `SENTRIX_DESKTOP_PORT=8767 python3.11 run_desktop.py`. In PowerShell run `$env:SENTRIX_DESKTOP_PORT="8767"` and then `py -3.11 run_desktop.py`. Open port 8767.
- A blocked download or missing shared library can prevent local AI startup. Check network access to GitHub and the Ollama registry and verify platform prerequisites. The optional `--no-ai` switch runs evidence summaries only.
- Intel Mac, Windows ARM and Linux ARM are unverified. A phone-width browser check verifies layout only. Never expose this desktop session to a network.

## Model card and reproducibility

Family and DoS use the original ONNX bytes. DDoS uses exported tree splits and leaf distributions. Brute Force uses a native XGBoost UBJ export. Four ordered column lists and four encoder vocabularies are JSON. The legacy spelling Infilteration is preserved. These files are data, with no Python pickle deserialization in the desktop loader. The owner migration tool accepts only the separately pinned legacy inventory. Never run it on arbitrary downloads.

On 4,096 generated numeric probes per migrated specialist, maximum absolute probability difference was zero with unchanged class IDs. This checks conversion, not detection quality. Benign and infiltration errors remain material. See the [evaluation limitations](../README.md#evidence-and-limits). Do not use this research application to automate security decisions.

### Attribution and custody

Sujal Chaturvedi (imagica14) confirms he trained the original four models and encoders using only CSE-CIC-IDS2018 and authorized distribution of these converted model files. This is an author declaration. The original training notebook and exact training split were unavailable for independent reconstruction. The data-only release contains no training CSVs or incident logs. No additional license for the application or weights is implied.

- Communications Security Establishment and Canadian Institute for Cybersecurity. [A Realistic Cyber Defense Dataset, CSE-CIC-IDS2018 on AWS](https://registry.opendata.aws/cse-cic-ids2018/). [Dataset documentation and redistribution terms, section 5](https://www.unb.ca/cic/datasets/ids-2018.html).
- Iman Sharafaldin, Arash Habibi Lashkari and Ali A. Ghorbani. [Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization](https://doi.org/10.5220/0006639801080116), ICISSP 2018, pp. 108–116. Related methodology.
- Detection archive SHA-256 is `21c56935945c8df32281b852a4c328a6ba3982ba87236d639f29682c17e04b89`. The installer checks this before opening the archive.


### Verified desktop release · 29 December 2026

The quality revision adds incomplete-flow warnings and corroborated sign-in links. The Apple Silicon desktop check and [Ubuntu and Windows checks](https://github.com/imagica14/SentriX-AI/actions/runs/52489363836) passed on application revision `2c6135d`. In [16 synthetic scenarios](incident-quality.md), false links fell from three to one while five of seven suspicious cases were linked. The same fixtures informed the change. This is regression evidence only.

A new clone gets public main. For future tested changes, stop the app and run `git pull --ff-only origin main` from a clean main checkout, then restart using the command above. Private work in progress is excluded.

#### Earlier desktop baseline

| Platform | Installation evidence |
| --- | --- |
| Apple Silicon macOS | A fresh GitHub clone at c375289 downloaded and verified the public detector, runtime, license and Qwen. The full browser test passed. After a fast-forward to ad735e6, the same checkout reused these verified files and passed again on a separate loopback port. |
| Windows x64 | [Windows Server 2025 hosted runner](https://github.com/imagica14/SentriX-AI/actions/runs/52486067437/job/162372261855) installed from public sources with native CPython 3.11 and Windows llama.cpp. |
| Ubuntu x86-64 | [Ubuntu 24.04 hosted runner](https://github.com/imagica14/SentriX-AI/actions/runs/52486067437/job/162372262241) installed from public sources with CPython 3.11 and Linux llama.cpp. |

All three ran the same application revision ad735e6. Chrome at 1366 and 390 pixels verified Qwen generation with evidence, the built-in flow classified as Benign, a PDF download and Help. The browser test detected no external page requests. Installation separately contacts public software and model repositories.

The first Mac run enabled normal browser opening. The automated check mocked the operating system opener to verify launch after readiness and the manual URL on failure. Hosted tests used headless Chrome. Desktop window focus, every end-user Windows build and physical phone support were not tested. The previous Ubuntu timeout no longer reproduced after bounded CPU inference and evidence-question validation changes.

To repeat on a disposable running session, install Playwright and Chrome in a separate test environment and run `python -m scripts.desktop_check --port 8765` from the repository. This creates synthetic activity. The launch-dispatch check is `python -m scripts.check_desktop_launch 8765` using the desktop Python environment.

### Check a result before acting

Search **Help Academy** for **trust a prediction**. If measurements are missing, compare the upload with the flow template and re-export the original data. In **Model health**, expand **How reliable is this score?** for the limits of research testing. In an incident, open **How do I verify this alert?** and corroborate the device and time with a separate record. Keep unresolved cases under review. These checks leave scoring and the model pack unchanged.

### Saving notes and keeping workspaces separate

If Save loses its reply, leave the note and case unchanged and click Save again. The page reuses a request ID and the same committed note is returned. After reloading or editing, check case history before submitting again. This protection covers notebook saves only. Check the result before repeating an upload or a status change.

Each desktop launch has its own temporary database. Tabs on one port share data, and any local user with access to that port can use it. Export reports before stopping. For two disposable workspaces, start the usual command in two terminals, setting SENTRIX_DESKTOP_PORT to a different unused loopback port in each. This is process separation for one trusted computer. It does not provide separate user accounts.

Desktop admits four simultaneous write requests per process. A fifth receives HTTP 429. Wait at least two seconds before retrying. Incomplete request bodies have a 15-second receive budget. A disconnect while uploading releases capacity. Once processing starts, a client timeout may still leave a committed change. Model execution has no new hard deadline.

**Local verification.** On two disposable Apple Silicon launches (one with --no-ai), python -m scripts.workspace_check 18841 18842 exercised 12 same-key requests with four workers, one entry, conflicting changes rejected, separate case and database histories, a legacy save, four unfinished uploads, fifth-write rejection, reads, disconnect and timeout recovery. Use only fresh disposable instances for this test. Browser checks at 1366 and 390 pixels simulated a lost response after commit and verified one note after retry. This bounded check does not establish sustained throughput.

### Desktop R7 interface changes

The welcome screen now identifies the synthetic case up front. Choose **Start guided case** to investigate simulated sign-ins or **Try the network detector** to score a flow. The revised console adds stronger keyboard focus, larger mobile welcome buttons and short page transitions that respect reduced motion. The Academy screenshots show the earlier layout. The trained models, file limits and local workspace behavior are unchanged.


[Windows and Ubuntu acceptance checks](https://github.com/imagica14/SentriX-AI/actions/runs/52815262120) passed for `809d6f8`. They exercised the full installer and tested keyboard focus and reduced motion in Chrome at 1366 and 390 pixels. The Mac welcome screen was checked with Qwen disabled for this run.

[See the R7 styling in the optional replay](screenshots/r7/welcome.png). This capture uses synthetic records and hides the detector button. Use the full installer above to access trained inference. If Chrome restores an older welcome page, save your work and reload the tab. Look for **Guided investigation · Synthetic case**.
