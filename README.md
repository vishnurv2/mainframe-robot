# FNB Mainframe Mock — Robot Framework + HyperExecute

Robot Framework test suite that exercises a mocked First National Bank (FNB)
mainframe "green screen" application, designed to run locally or be
orchestrated in parallel by LambdaTest HyperExecute. The base suite
(`tests/01`-`05`) needs no real z/OS host or 3270 emulator binary at all; the
`tests/06`-`09` TN3270 suite is a second, separate mock that talks the real
TN3270 protocol and does need the `s3270` emulator binary (installed
automatically in `hyperexecute.yaml`'s `pre` step).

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
- `mock_server/fnb_mock_tn3270.py` is a second, separate mock: a real TN3270
  host (actual Telnet option negotiation + 3270 data stream — EBCDIC, SBA/SF/IC
  orders, the works), simulating a small "VBank" retail banking app (LOGON →
  MAIN MENU → Balance Inquiry / Funds Transfer / Mini Statement). It's driven
  by the standard `robotframework-mainframe3270` library instead of a custom
  client, so the suites in `tests/06_tn3270_*.robot` onward use the same
  keywords (`Open Connection`, `Write Bare In Position`, `Send Enter`,
  `Page Should Contain String`, ...) a real mainframe QA team would use against
  an actual z/OS host. It requires the `x3270`/`s3270` emulator binary on
  `PATH` (see "Run on HyperExecute" below) — headless (`visible=${False}`), so
  no X server is needed.

## Run locally

```bash
pip install -r requirements.txt
python mock_server/fnb_mock_server.py &     # starts on 127.0.0.1:3271
robot --outputdir results tests
```

Open `results/report.html` / `results/log.html` afterwards.

The `tests/06_tn3270_*.robot` suites additionally need a 3270 emulator binary
(`x3270`/`s3270`/`ws3270`) installed and on `PATH`, plus
`mock_server/fnb_mock_tn3270.py` running on `127.0.0.1:3270`. This repo's
`hyperexecute.yaml` installs that binary automatically on HyperExecute's Linux
VMs (`apt-get install -y s3270` — note this is a *separate* Debian/Ubuntu
package from `x3270`, not bundled inside it, and it's the one that actually
matters here since `visible=${False}` runs headless); on Windows there is no
equivalent one-line install, so those four suites are written and intended to
be verified via HyperExecute rather than on a local Windows machine.

## Run on HyperExecute

```bash
./hyperexecute.exe --config hyperexecute.yaml --user <email> --key <access_key>
```

`hyperexecute.yaml`:
- `env`: `MAINFRAME_HOST`/`MAINFRAME_PORT`/`MAINFRAME_USER`/`MAINFRAME_PASS`
  configure both the TN3270 mock's bind port/credentials and what the RF suites
  connect with; `DEBIAN_FRONTEND=noninteractive` keeps `apt-get install` from
  blocking on a prompt.
- `pre`: installs `s3270` (the headless 3270 emulator binary
  `robotframework-mainframe3270` needs — a separate package from `x3270`,
  which is GUI-only and would be useless on a display-less CI VM anyway),
  installs the Python requirements, and starts *both* mock servers in the
  background on each HyperExecute VM before tests run.
- `testDiscovery`: finds every `tests/*.robot` file (both the plain-socket
  suites and the TN3270 ones).
- `autosplit` + `concurrency: 2`: distributes those files across parallel
  HyperExecute machines automatically.
- `testRunnerCommand`: runs each discovered file with `robot`, writing a
  uniquely named `output_*.xml`/`log_*.html` per file into `results/`.
- `uploadArtefacts` / `report` / `partialReports`: pulls the Robot Framework
  XML/HTML output back and renders it on the HyperExecute dashboard.

## Project layout

```
hyperexecute.yaml            Orchestrator config (see above)
requirements.txt             Python deps (robotframework, robotframework-mainframe3270)
mock_server/
  fnb_mock_server.py         Mock FNB mainframe (LOGON/INQUIRY/TRANSFER/HISTORY) - simplified ASCII protocol
  fnb_mock_tn3270.py         Mock VBank mainframe - real TN3270 protocol (Telnet negotiation + 3270 data stream)
libs/
  fnb_client.py              Custom RF library for fnb_mock_server.py: raw-socket client (Telnet-free)
resources/
  variables.resource         fnb_mock_server.py: host/port/credentials/timeouts
  common.resource            fnb_mock_server.py: connect / send-transaction / logon keywords
  fnb_screens.resource       fnb_mock_server.py: business-level keywords (Go To Account Inquiry, ...)
  tn3270_variables.resource  fnb_mock_tn3270.py: host/port/credentials + screen field coordinates
  tn3270_common.resource     fnb_mock_tn3270.py: connect/logon/navigation keywords (Mainframe3270Library)
tests/
  01_login.robot             fnb_mock_server.py: logon success/failure, lockout after 3 bad attempts
  02_account_inquiry.robot   fnb_mock_server.py: balance lookup, ownership enforcement
  03_funds_transfer.robot    fnb_mock_server.py: transfers, insufficient funds, limits, bad accounts
  04_transaction_history.robot  fnb_mock_server.py: history listing + PF7/PF8 paging
  05_negative_session.robot  fnb_mock_server.py: unauthenticated access, timeout, bad PF key, logoff
  06_tn3270_logon.robot      fnb_mock_tn3270.py: real TN3270 LOGON screen
  07_tn3270_account_inquiry.robot  fnb_mock_tn3270.py: balance inquiry
  08_tn3270_funds_transfer.robot   fnb_mock_tn3270.py: transfers + insufficient-funds check
  09_tn3270_mini_statement.robot   fnb_mock_tn3270.py: mini statement
results/                     Robot Framework output (gitignored)
```

## Test accounts

`mock_server/fnb_mock_server.py` (ASCII protocol, `tests/01`-`05`):

| Userid    | Password    | Accounts             | Notes                     |
|-----------|-------------|-----------------------|---------------------------|
| JSMITH01  | Passw0rd1   | 1001, 1002, 1003      | Primary test user         |
| MDOE0002  | Passw0rd2   | 2001                  | Used for ownership checks |
| LOCKED03  | Passw0rd3   | 3001                  | Pre-locked account        |

`mock_server/fnb_mock_tn3270.py` (real TN3270, `tests/06`-`09`) — single global
login, taken from `MAINFRAME_USER`/`MAINFRAME_PASS` (default `MOCKUSER`/`MOCKPASS`):

| Account | Owner          | Balance      | Statement history |
|---------|----------------|--------------|--------------------|
| 1001    | JOHN Q PUBLIC  | 5,250.75     | 5 transactions     |
| 1002    | JANE A SMITH   | 12,900.00    | none               |
| 1003    | ACME CORP LLC  | 847,213.42   | none               |

## Extending

- For `fnb_mock_server.py`: add new screens/transactions to the mock, add a
  matching keyword to `resources/fnb_screens.resource`, then write a new
  `tests/NN_*.robot` file.
- For `fnb_mock_tn3270.py`: add a new screen function + state transition to the
  mock, note its field coordinates in `resources/tn3270_variables.resource`,
  add a navigation keyword to `resources/tn3270_common.resource`, then write a
  new `tests/NN_tn3270_*.robot` file.
- Either way, HyperExecute's `testDiscovery` picks up new `tests/*.robot` files
  automatically — no YAML change needed.
