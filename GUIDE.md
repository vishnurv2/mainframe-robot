# FNB Mainframe Robot: Getting Started Guide

This project tests a **mocked IBM mainframe banking application**, the kind of "green screen" system that banks like FNB have used for decades. Since plugging into a real mainframe for testing isn't practical, this project builds two fake ones and runs automated Robot Framework tests against them.

It demonstrates how mainframe QA automation works: login, balance inquiry, funds transfer, transaction history, and edge-case handling, all without needing a real z/OS host.

---

## Three test tracks at a glance

| Track | Suites | Mock server | Emulator | Runs on |
|-------|--------|-------------|----------|---------|
| **ASCII** (simplified) | `tests/01` – `05` | `fnb_mock_server.py` port 3271 | none | Any OS |
| **TN3270** (realistic, headless) | `tests/06` – `09` | `fnb_mock_tn3270.py` port 3270 | `s3270` | Linux / HyperExecute |
| **TN3270 GUI** (realistic, visible) | `tests/10` | `fnb_mock_tnX3270.py` port 3272 | `x3270` | HyperExecute only |

> **Quick rule:** If you're on macOS or Windows, the ASCII track (01–05) works out of the box. The TN3270 tracks (06–10) are designed to run on HyperExecute (Linux), where `s3270`/`x3270` install cleanly. The GUI track (10) additionally needs an X display for `x3270` to render on — rather than standing up our own, it rides the display HyperExecute already provisions for `captureScreenRecordingForScenarios`, so it's written to run there rather than locally.

The GUI track talks to the exact same 3270 protocol implementation as the headless track (`fnb_mock_tnX3270.py` just imports `fnb_mock_tn3270.py` and binds a second port) — the only real difference is `visible=${True}` in `resources/tn3270_gui_common.resource`, which makes `robotframework-mainframe3270` launch the real `x3270` GUI binary instead of headless `s3270`, and take a screenshot after each transaction.

---

## Prerequisites

- **Python 3.9+** (tested up to 3.13)
- **pip** available on your `PATH`
- For the headless TN3270 suites: `s3270` binary on `PATH`
  - Linux: `sudo apt-get install -y s3270`
  - macOS/Windows: no clean one-line install; use HyperExecute instead
- For the GUI TN3270 suite (`tests/10`): `x3270` binary plus an X display for
  it to render on — this track is intended to run on HyperExecute only, which
  provides that display itself (see below)

---

## Run locally (ASCII track, works everywhere)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Start the ASCII mock server (keep this running in a separate terminal)
python mock_server/fnb_mock_server.py

# 3. Run the ASCII test suites
robot --outputdir results tests/01_login.robot \
                             tests/02_account_inquiry.robot \
                             tests/03_funds_transfer.robot \
                             tests/04_transaction_history.robot \
                             tests/05_negative_session.robot
```

### What to expect

All 5 suites should pass. You'll see output like:

```
==============================================================================
01 Login
==============================================================================
Valid User Can Log On                                                 | PASS |
Invalid Password Is Rejected                                          | PASS |
...
5 tests, 5 passed, 0 failed
```

Open `results/report.html` in a browser for a full visual report.

---

## Run locally (TN3270 track, Linux only)

```bash
# 1. Install s3270
sudo apt-get install -y s3270

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start both mock servers in separate terminals
python mock_server/fnb_mock_server.py    # port 3271
python mock_server/fnb_mock_tn3270.py   # port 3270

# 4. Run the ASCII + headless TN3270 suites (tests/01-09)
robot --outputdir results tests/01_login.robot tests/02_account_inquiry.robot \
                             tests/03_funds_transfer.robot tests/04_transaction_history.robot \
                             tests/05_negative_session.robot tests/06_tn3270_logon.robot \
                             tests/07_tn3270_account_inquiry.robot tests/08_tn3270_funds_transfer.robot \
                             tests/09_tn3270_mini_statement.robot
```

`tests/10_x3270_gui_banking.robot` (the GUI track) isn't included here — `x3270` needs an X display to render on, which this local flow doesn't set up. Run it via HyperExecute instead (below).

---

## Run on LambdaTest HyperExecute (all 10 suites, parallel)

HyperExecute handles everything automatically: installs `s3270`/`x3270`, starts all three mock servers, splits tests across parallel VMs, and uploads results to the dashboard.

```bash
./hyperexecute.exe --config hyperexecute.yaml --user <your-email> --key <your-access-key>
```

Key settings in `hyperexecute.yaml`:

| Setting | Value | What it does |
|---------|-------|--------------|
| `runson` | `linux` | Ubuntu VM (needed for `s3270`/`x3270`) |
| `concurrency` | `5` | Parallel machines |
| `autosplit` | `true` | Auto-distributes test files across machines |
| `retryOnFailure` | `true` | Retries each suite once on failure |
| `captureScreenRecordingForScenarios` | `true` | Records a native video per scenario **and** gives the VM the display `x3270` renders on for the GUI track — no separate Xvfb needed |

`pre` installs the X core-font packages `x3270` needs (it uses old-style X11 bitmap fonts, and the recorded display's default font path omits them), and `testRunnerCommand` runs `xset +fp`/`xset fp rehash` before each suite to register them — otherwise `x3270` exits immediately instead of rendering.

Results appear on the HyperExecute dashboard under the `FNB_Reports` artifact.

---

## Project layout

```
mainframe-robot/
├── mock_server/
│   ├── fnb_mock_server.py       Fake FNB mainframe, simplified ASCII protocol (port 3271)
│   ├── fnb_mock_tn3270.py       Fake VBank mainframe, real TN3270 protocol (port 3270, headless)
│   └── fnb_mock_tnX3270.py      Same protocol as above, port 3272, for the GUI x3270 track
│
├── libs/
│   └── fnb_client.py            Custom Robot Framework library (raw sockets, no telnetlib)
│
├── resources/
│   ├── variables.resource       ASCII track: host, port, credentials, timeouts
│   ├── common.resource          ASCII track: connect/send/logon keywords
│   ├── fnb_screens.resource     ASCII track: business-level keywords
│   ├── tn3270_variables.resource  TN3270 track: host, port, screen field coordinates
│   ├── tn3270_common.resource   TN3270 track: connect/logon/navigation keywords (headless)
│   ├── tn3270_gui_variables.resource  TN3270 GUI track: adds the GUI port
│   └── tn3270_gui_common.resource     TN3270 GUI track: connect/logon/navigation + screenshots
│
├── tests/
│   ├── 01_login.robot                   Logon success/failure, lockout after 3 bad attempts
│   ├── 02_account_inquiry.robot         Balance lookup, ownership enforcement
│   ├── 03_funds_transfer.robot          Transfers, insufficient funds, limits, invalid accounts
│   ├── 04_transaction_history.robot     History listing + PF7/PF8 paging
│   ├── 05_negative_session.robot        Unauthenticated access, timeout, bad commands
│   ├── 06_tn3270_logon.robot            TN3270 logon screen
│   ├── 07_tn3270_account_inquiry.robot  TN3270 balance inquiry
│   ├── 08_tn3270_funds_transfer.robot   TN3270 transfers + insufficient-funds check
│   ├── 09_tn3270_mini_statement.robot   TN3270 mini statement
│   └── 10_x3270_gui_banking.robot       Full banking flow via real x3270 GUI, with screenshots
│
├── hyperexecute.yaml            LambdaTest HyperExecute CI config
├── requirements.txt             Python dependencies
├── README.md                    Technical reference
└── results/                     Robot Framework output (gitignored)
```

---

## Test accounts

### ASCII track (`tests/01` – `05`)

| User ID | Password | Accounts | Notes |
|---------|----------|----------|-------|
| `JSMITH01` | `Passw0rd1` | 1001, 1002, 1003 | Primary test user |
| `MDOE0002` | `Passw0rd2` | 2001 | Used for ownership checks |
| `LOCKED03` | `Passw0rd3` | 3001 | Pre-locked account |

### TN3270 tracks (`tests/06` – `10`)

Single login: `MOCKUSER` / `MOCKPASS` (configurable via env vars `MAINFRAME_USER` / `MAINFRAME_PASS`). Same accounts for both the headless (`06`-`09`) and GUI (`10`) tracks, since they're the same mock protocol on two different ports.

| Account | Owner | Balance |
|---------|-------|---------|
| 1001 | JOHN Q PUBLIC | $5,250.75 |
| 1002 | JANE A SMITH | $12,900.00 |
| 1003 | ACME CORP LLC | $847,213.42 |

---

## Troubleshooting

**`Connection refused` on port 3271 or 3270**
The mock server isn't running. Start it in a separate terminal before running tests.

**`s3270: command not found` / `x3270: command not found`**
Install `s3270` (`sudo apt-get install -y s3270` on Linux) for the headless track, or `x3270` for the GUI track. On macOS/Windows, run these suites via HyperExecute instead.

**x3270 GUI track exits immediately / video comes back blank**
Almost always a missing X core font or missing display, not a test bug. On HyperExecute, check `emulator_diag.log`-style output for a font-load error — `hyperexecute.yaml`'s `pre` installs `xfonts-base`/`xfonts-100dpi`/`xfonts-75dpi`/`fonts-dejavu-core` and `testRunnerCommand` registers them with `xset +fp` before every suite. Don't add a separate Xvfb: HyperExecute's own recorded display (from `captureScreenRecordingForScenarios`) is what the video is captured from, so a second display would just make x3270 invisible to the recorder.

**Port already in use**
Another process is on port 3270 or 3271. Find and stop it:
```bash
lsof -i :3271   # or :3270
kill <PID>
```

**ASCII tests pass but TN3270 tests fail locally**
Expected on macOS/Windows. TN3270 suites need `s3270` which only installs cleanly on Linux. Use HyperExecute instead.

**`No tests matched` or empty results**
Make sure you're running `robot` from the repo root, not from inside `tests/`.

---

## Adding new tests

**ASCII track:**
1. Add a new screen/transaction handler to `mock_server/fnb_mock_server.py`
2. Add a matching keyword to `resources/fnb_screens.resource`
3. Write a new `tests/NN_*.robot` file

**TN3270 track (headless):**
1. Add a new screen + state transition to `mock_server/fnb_mock_tn3270.py`
2. Note its field coordinates in `resources/tn3270_variables.resource`
3. Add a navigation keyword to `resources/tn3270_common.resource`
4. Write a new `tests/NN_tn3270_*.robot` file

**TN3270 GUI track:**
New screens/transactions go in `fnb_mock_tn3270.py` and `tn3270_variables.resource` as above (`fnb_mock_tnX3270.py` reuses that logic on its own port). Add the corresponding keyword to `resources/tn3270_gui_common.resource` (with a `Take Screenshot` call) and write the test against `tests/10_x3270_gui_banking.robot` or a new `tests/NN_x3270_*.robot` file.

HyperExecute's `testDiscovery` picks up new `tests/*.robot` files automatically, so no YAML change is needed.
