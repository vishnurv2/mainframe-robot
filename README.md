# FNB Mainframe Mock — Robot Framework + HyperExecute

Robot Framework test suite that exercises a mocked First National Bank (FNB)
mainframe "green screen" application, designed to run locally or be
orchestrated in parallel by LambdaTest HyperExecute — no real z/OS host or
x3270/ws3270 binary required.

## How it works

- `mock_server/fnb_mock_server.py` is a small in-memory TCP server that speaks
  a simplified, Telnet-friendly text protocol standing in for a CICS-style
  3270 mainframe: connect, send a transaction code (`LOGON`, `INQUIRY`,
  `TRANSFER`, `HISTORY`, `PF7`, `PF8`, `PF3`, `CLEAR`), get back a "screen".
- The Robot Framework suites drive it through `libs/fnb_client.py`, a tiny
  custom library built on raw sockets. (Robot Framework ships a built-in
  `Telnet` library, but it depends on the standard-library `telnetlib` module,
  which was removed in Python 3.13/PEP 594 — so a self-contained socket client
  keeps this working on any current Python.) It synchronizes on a sentinel
  line (`@@SCREEN-END@@`) instead of fixed sleeps.
- Each TCP connection gets a fresh, independent copy of account/user data, so
  tests never leak state into each other even when run back-to-back against
  the same mock server process.

## Run locally

```bash
pip install -r requirements.txt
python mock_server/fnb_mock_server.py &     # starts on 127.0.0.1:3271
robot --outputdir results tests
```

Open `results/report.html` / `results/log.html` afterwards.

## Run on HyperExecute

```bash
./hyperexecute.exe --config hyperexecute.yaml --user <email> --key <access_key>
```

`hyperexecute.yaml`:
- `pre`: installs `robotframework` and starts the mock server in the
  background on each HyperExecute VM before tests run.
- `testDiscovery`: finds every `tests/*.robot` file.
- `autosplit` + `concurrency: 2`: distributes those files across parallel
  HyperExecute machines automatically.
- `testRunnerCommand`: runs each discovered file with `robot`, writing a
  uniquely named `output_*.xml`/`log_*.html` per file into `results/`.
- `uploadArtefacts` / `report` / `partialReports`: pulls the Robot Framework
  XML/HTML output back and renders it on the HyperExecute dashboard.

## Project layout

```
hyperexecute.yaml            Orchestrator config (see above)
requirements.txt             Python deps (robotframework only)
mock_server/
  fnb_mock_server.py         Mock FNB mainframe (LOGON/INQUIRY/TRANSFER/HISTORY)
libs/
  fnb_client.py              Custom RF library: raw-socket client (Telnet-free)
resources/
  variables.resource         Host/port/credentials/timeouts
  common.resource            Connect / send-transaction / logon keywords
  fnb_screens.resource       Business-level keywords (Go To Account Inquiry, ...)
tests/
  01_login.robot             Logon success/failure, lockout after 3 bad attempts
  02_account_inquiry.robot   Balance lookup, ownership enforcement
  03_funds_transfer.robot    Transfers, insufficient funds, limits, bad accounts
  04_transaction_history.robot  History listing + PF7/PF8 paging
  05_negative_session.robot  Unauthenticated access, timeout, bad PF key, logoff
results/                     Robot Framework output (gitignored)
```

## Test accounts (defined in `mock_server/fnb_mock_server.py`)

| Userid    | Password    | Accounts             | Notes                     |
|-----------|-------------|-----------------------|---------------------------|
| JSMITH01  | Passw0rd1   | 1001, 1002, 1003      | Primary test user         |
| MDOE0002  | Passw0rd2   | 2001                  | Used for ownership checks |
| LOCKED03  | Passw0rd3   | 3001                  | Pre-locked account        |

## Extending

- Add new screens/transactions to `fnb_mock_server.py`, add a matching
  keyword to `resources/fnb_screens.resource`, then write a new
  `tests/NN_*.robot` file — HyperExecute's `testDiscovery` picks it up
  automatically, no YAML change needed.
