# FNB Mainframe Robot: Getting Started Guide

This project tests a **mocked IBM mainframe banking application**, the kind of "green screen" system that banks like FNB have used for decades. Since plugging into a real mainframe for testing isn't practical, this project builds two fake ones and runs automated Robot Framework tests against them.

It demonstrates how mainframe QA automation works: login, balance inquiry, funds transfer, transaction history, and edge-case handling, all without needing a real z/OS host.

---

## Two test tracks at a glance

| Track | Suites | Mock server | Needs `s3270`? | Runs on |
|-------|--------|-------------|----------------|---------|
| **ASCII** (simplified) | `tests/01` – `05` | `fnb_mock_server.py` port 3271 | No | Any OS |
| **TN3270** (realistic) | `tests/06` – `09` | `fnb_mock_tn3270.py` port 3270 | Yes | Linux / HyperExecute |

> **Quick rule:** If you're on macOS or Windows, the ASCII track (01–05) works out of the box. The TN3270 track (06–09) is designed to run on HyperExecute (Linux) where `s3270` installs cleanly.

---

## Prerequisites

- **Python 3.9+** (tested up to 3.13)
- **pip** available on your `PATH`
- For TN3270 suites only: `s3270` binary on `PATH`
  - Linux: `sudo apt-get install -y s3270`
  - macOS/Windows: no clean one-line install; use HyperExecute instead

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

# 4. Run all 9 suites
robot --outputdir results tests
```

---

## Run on LambdaTest HyperExecute (all 9 suites, parallel)

HyperExecute handles everything automatically: installs `s3270`, starts both mock servers, splits tests across 2 parallel VMs, and uploads results to the dashboard.

```bash
./hyperexecute.exe --config hyperexecute.yaml --user <your-email> --key <your-access-key>
```

Key settings in `hyperexecute.yaml`:

| Setting | Value | What it does |
|---------|-------|--------------|
| `runson` | `linux` | Ubuntu VM (needed for `s3270`) |
| `concurrency` | `2` | 2 parallel machines |
| `autosplit` | `true` | Auto-distributes test files across machines |
| `retryOnFailure` | `true` | Retries each suite once on failure |

Results appear on the HyperExecute dashboard under the `FNB_Reports` artifact.

---

## Project layout

```
mainframe-robot/
├── mock_server/
│   ├── fnb_mock_server.py       Fake FNB mainframe, simplified ASCII protocol (port 3271)
│   └── fnb_mock_tn3270.py       Fake VBank mainframe, real TN3270 protocol (port 3270)
│
├── libs/
│   └── fnb_client.py            Custom Robot Framework library (raw sockets, no telnetlib)
│
├── resources/
│   ├── variables.resource       ASCII track: host, port, credentials, timeouts
│   ├── common.resource          ASCII track: connect/send/logon keywords
│   ├── fnb_screens.resource     ASCII track: business-level keywords
│   ├── tn3270_variables.resource  TN3270 track: host, port, screen field coordinates
│   └── tn3270_common.resource   TN3270 track: connect/logon/navigation keywords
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
│   └── 09_tn3270_mini_statement.robot   TN3270 mini statement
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

### TN3270 track (`tests/06` – `09`)

Single login: `MOCKUSER` / `MOCKPASS` (configurable via env vars `MAINFRAME_USER` / `MAINFRAME_PASS`).

| Account | Owner | Balance |
|---------|-------|---------|
| 1001 | JOHN Q PUBLIC | $5,250.75 |
| 1002 | JANE A SMITH | $12,900.00 |
| 1003 | ACME CORP LLC | $847,213.42 |

---

## Troubleshooting

**`Connection refused` on port 3271 or 3270**
The mock server isn't running. Start it in a separate terminal before running tests.

**`s3270: command not found`**
Install `s3270` (`sudo apt-get install -y s3270` on Linux). On macOS/Windows, run the TN3270 suites via HyperExecute instead.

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

**TN3270 track:**
1. Add a new screen + state transition to `mock_server/fnb_mock_tn3270.py`
2. Note its field coordinates in `resources/tn3270_variables.resource`
3. Add a navigation keyword to `resources/tn3270_common.resource`
4. Write a new `tests/NN_tn3270_*.robot` file

HyperExecute's `testDiscovery` picks up new `tests/*.robot` files automatically, so no YAML change is needed.
