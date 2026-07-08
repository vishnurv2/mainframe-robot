"""
FNB Mock Mainframe Server
--------------------------
Simulates a CICS-style 3270 "green screen" banking application (First National
Bank) over a plain-text Telnet-like TCP protocol. It exists purely so the
Robot Framework suites in tests/ have something deterministic to talk to in
CI/HyperExecute, without requiring a real z/OS host or an x3270/ws3270 binary.

Wire protocol
-------------
- Client connects over TCP/Telnet; server immediately sends the LOGON screen.
- Client sends one command per line (transaction code + args), e.g.:
      LOGON JSMITH01 Passw0rd1
      INQUIRY 1001
      TRANSFER 1001 1002 250.00
      HISTORY 1001
      PF7 / PF8 / PF3 / CLEAR
- Every screen the server sends ends with the sentinel line SCREEN_MARKER so
  a Robot Framework `Read Until Regexp` can reliably detect "screen painted"
  instead of guessing at sleep/timeout values.

Each TCP connection gets its own fresh copy of the account/user data (as if
it were a brand new mainframe session/terminal), so independent Robot
Framework tests never see balances or lockouts left behind by earlier tests
even when they run against the same long-lived server process.
"""

import copy
import socketserver
import datetime
import logging
import sys

logging.basicConfig(
    stream=sys.stdout,
    level=logging.INFO,
    format="%(asctime)s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("fnb")

HOST = "0.0.0.0"
PORT = 3271
SCREEN_MARKER = "@@SCREEN-END@@"
HISTORY_PAGE_SIZE = 3
MAX_LOGIN_ATTEMPTS = 3
TRANSFER_LIMIT = 10000.00

USERS_TEMPLATE = {
    "JSMITH01": {"password": "Passw0rd1", "accounts": ["1001", "1002", "1003"], "locked": False, "failed_attempts": 0},
    "MDOE0002": {"password": "Passw0rd2", "accounts": ["2001"], "locked": False, "failed_attempts": 0},
    "LOCKED03": {"password": "Passw0rd3", "accounts": ["3001"], "locked": True, "failed_attempts": 0},
}

ACCOUNTS_TEMPLATE = {
    "1001": {"owner": "JSMITH01", "balance": 5000.00, "history": [
        {"date": "2026-06-28", "desc": "PAYROLL DEPOSIT", "amount": 2500.00},
        {"date": "2026-06-29", "desc": "GROCERY STORE POS", "amount": -84.32},
        {"date": "2026-06-30", "desc": "ATM WITHDRAWAL", "amount": -100.00},
        {"date": "2026-07-01", "desc": "ONLINE TRANSFER OUT", "amount": -250.00},
    ]},
    "1002": {"owner": "JSMITH01", "balance": 250.75, "history": [
        {"date": "2026-06-30", "desc": "INTEREST CREDIT", "amount": 0.75},
    ]},
    "1003": {"owner": "JSMITH01", "balance": 0.00, "history": []},
    "2001": {"owner": "MDOE0002", "balance": 12000.00, "history": []},
    "3001": {"owner": "LOCKED03", "balance": 0.00, "history": []},
}


def screen(title, lines, footer="ENTER=SUBMIT  PF3=BACK/LOGOFF  PF7=PREV  PF8=NEXT  CLEAR=REFRESH"):
    body = ["=" * 78, f"FNB01  FIRST NATIONAL BANK MAINFRAME (MOCK)  {title:<30}", "=" * 78]
    body.extend(lines)
    body.append("-" * 78)
    body.append(footer)
    body.append(SCREEN_MARKER)
    return "\r\n".join(body) + "\r\n"


class Session:
    def __init__(self):
        self.user = None
        self.history_account = None
        self.history_offset = 0


class FNBHandler(socketserver.StreamRequestHandler):

    def setup(self):
        super().setup()
        self.session = Session()
        self.users = copy.deepcopy(USERS_TEMPLATE)
        self.accounts = copy.deepcopy(ACCOUNTS_TEMPLATE)
        self._client = f"{self.client_address[0]}:{self.client_address[1]}"

    def handle(self):
        log.info("[ CONNECT ] %s", self._client)
        self._send_screen("LOGON SCREEN", [
            "",
            "PLEASE ENTER TRANSACTION:  LOGON <userid> <password>",
            "",
        ])
        while True:
            try:
                raw = self.rfile.readline()
            except (ConnectionResetError, OSError):
                break
            if not raw:
                break
            line = raw.decode("utf-8", errors="replace").strip()
            if not line:
                continue
            log.info("[ RECV    ] %-20s  << %s", self._client, line)
            try:
                self._dispatch(line)
            except BrokenPipeError:
                break
        log.info("[ DISCONN ] %s  (user=%s)", self._client, self.session.user or "-")

    def _send(self, text):
        self.wfile.write(text.encode("utf-8"))
        self.wfile.flush()

    def _send_screen(self, title, lines, footer="ENTER=SUBMIT  PF3=BACK/LOGOFF  PF7=PREV  PF8=NEXT  CLEAR=REFRESH"):
        log.info("[ SEND    ] %-20s  >> %-30s", self._client, title)
        self._send(screen(title, lines, footer))

    def _dispatch(self, line):
        parts = line.split()
        cmd = parts[0].upper()
        args = parts[1:]

        if cmd == "CLEAR":
            self._redraw()
            return

        if cmd == "PF3":
            self.session.user = None
            self.session.history_account = None
            self._send_screen("LOGON SCREEN", ["", "SESSION ENDED - PLEASE LOGON", ""])
            return

        if cmd == "SIMULATE-TIMEOUT":
            self.session.user = None
            self._send_screen("SESSION EXPIRED", [
                "", "TRANSACTION FNB01 ABENDED - SESSION EXPIRED",
                "PLEASE RE-LOGON", "",
            ])
            return

        if cmd == "LOGON":
            self._logon(args)
            return

        if self.session.user is None:
            self._send_screen("LOGON SCREEN", [
                "", "PLEASE LOGON FIRST: LOGON <userid> <password>", "",
            ])
            return

        if cmd == "MENU":
            self._menu()
        elif cmd == "INQUIRY":
            self._inquiry(args)
        elif cmd == "TRANSFER":
            self._transfer(args)
        elif cmd == "HISTORY":
            self._history(args)
        elif cmd == "PF8":
            self._history_page(+1)
        elif cmd == "PF7":
            self._history_page(-1)
        else:
            self._send_screen("INVALID TRANSACTION", [
                "", f"INVALID PF KEY / TRANSACTION CODE: {cmd}", "",
            ])

    def _redraw(self):
        if self.session.user is None:
            self._send_screen("LOGON SCREEN", ["", "LOGON <userid> <password>", ""])
        else:
            self._menu()

    def _logon(self, args):
        if len(args) != 2:
            self._send_screen("LOGON SCREEN", ["", "USAGE: LOGON <userid> <password>", ""])
            return
        userid, password = args[0].upper(), args[1]
        user = self.users.get(userid)
        if user is None:
            self._send_screen("LOGON SCREEN", ["", "USERID NOT FOUND - RE-ENTER", ""])
            return
        if user["locked"]:
            self._send_screen("LOGON SCREEN", ["", "USERID LOCKED - CONTACT SUPPORT", ""])
            return
        if user["password"] != password:
            user["failed_attempts"] += 1
            if user["failed_attempts"] >= MAX_LOGIN_ATTEMPTS:
                user["locked"] = True
                self._send_screen("LOGON SCREEN", ["", "USERID LOCKED - TOO MANY ATTEMPTS", ""])
            else:
                remaining = MAX_LOGIN_ATTEMPTS - user["failed_attempts"]
                self._send_screen("LOGON SCREEN", ["", f"INVALID PASSWORD - {remaining} ATTEMPT(S) REMAINING", ""])
            return
        user["failed_attempts"] = 0
        self.session.user = userid
        self._menu()

    def _menu(self):
        self._send_screen("MAIN MENU", [
            "",
            f"WELCOME  {self.session.user}",
            "",
            "  1  ->  INQUIRY <account>            ACCOUNT INQUIRY",
            "  2  ->  TRANSFER <from> <to> <amt>    FUNDS TRANSFER",
            "  3  ->  HISTORY <account>             TRANSACTION HISTORY",
            "",
        ])

    def _owned_account(self, acct):
        user = self.users[self.session.user]
        if acct not in user["accounts"]:
            return None
        return self.accounts.get(acct)

    def _inquiry(self, args):
        if len(args) != 1:
            self._send_screen("ACCOUNT INQUIRY", ["", "USAGE: INQUIRY <account>", ""])
            return
        acct = args[0]
        record = self._owned_account(acct)
        if record is None:
            self._send_screen("ACCOUNT INQUIRY", ["", f"ACCOUNT {acct} NOT FOUND", ""])
            return
        self._send_screen("ACCOUNT INQUIRY", [
            "",
            f"ACCOUNT NUMBER   : {acct}",
            f"ACCOUNT OWNER    : {record['owner']}",
            f"LEDGER BALANCE   : {record['balance']:.2f}",
            f"AVAILABLE BALANCE: {record['balance']:.2f}",
            "",
        ])

    def _transfer(self, args):
        if len(args) != 3:
            self._send_screen("FUNDS TRANSFER", ["", "USAGE: TRANSFER <from> <to> <amount>", ""])
            return
        from_acct, to_acct, amount_raw = args
        try:
            amount = round(float(amount_raw), 2)
        except ValueError:
            self._send_screen("FUNDS TRANSFER", ["", "INVALID AMOUNT FORMAT", ""])
            return

        source = self._owned_account(from_acct)
        if source is None:
            self._send_screen("FUNDS TRANSFER", ["", f"INVALID SOURCE ACCOUNT {from_acct}", ""])
            return
        target = self.accounts.get(to_acct)
        if target is None:
            self._send_screen("FUNDS TRANSFER", ["", f"INVALID TARGET ACCOUNT {to_acct}", ""])
            return
        if amount <= 0:
            self._send_screen("FUNDS TRANSFER", ["", "TRANSFER AMOUNT MUST BE POSITIVE", ""])
            return
        if amount > TRANSFER_LIMIT:
            self._send_screen("FUNDS TRANSFER", ["", f"TRANSFER LIMIT EXCEEDED - MAX {TRANSFER_LIMIT:.2f}", ""])
            return
        if amount > source["balance"]:
            self._send_screen("FUNDS TRANSFER", ["", "INSUFFICIENT FUNDS", ""])
            return

        source["balance"] = round(source["balance"] - amount, 2)
        target["balance"] = round(target["balance"] + amount, 2)
        today = datetime.date.today().isoformat()
        source["history"].append({"date": today, "desc": f"TRANSFER TO {to_acct}", "amount": -amount})
        target["history"].append({"date": today, "desc": f"TRANSFER FROM {from_acct}", "amount": amount})
        confirmation = f"CNF{abs(hash((from_acct, to_acct, amount, today))) % 1000000:06d}"

        self._send_screen("FUNDS TRANSFER", [
            "",
            "TRANSFER COMPLETE",
            f"CONFIRMATION NUMBER : {confirmation}",
            f"FROM ACCOUNT {from_acct} NEW BALANCE: {source['balance']:.2f}",
            "",
        ])

    def _history(self, args):
        if len(args) != 1:
            self._send_screen("TRANSACTION HISTORY", ["", "USAGE: HISTORY <account>", ""])
            return
        acct = args[0]
        record = self._owned_account(acct)
        if record is None:
            self._send_screen("TRANSACTION HISTORY", ["", f"ACCOUNT {acct} NOT FOUND", ""])
            return
        self.session.history_account = acct
        self.session.history_offset = 0
        self._render_history_page()

    def _history_page(self, direction):
        if self.session.history_account is None:
            self._send_screen("TRANSACTION HISTORY", ["", "NO ACTIVE HISTORY VIEW - RUN HISTORY <account> FIRST", ""])
            return
        self.session.history_offset = max(0, self.session.history_offset + direction * HISTORY_PAGE_SIZE)
        self._render_history_page()

    def _render_history_page(self):
        acct = self.session.history_account
        record = self.accounts[acct]
        entries = record["history"]
        if not entries:
            self._send_screen("TRANSACTION HISTORY", ["", f"NO TRANSACTIONS FOUND FOR ACCOUNT {acct}", ""])
            return
        offset = min(self.session.history_offset, max(0, len(entries) - 1))
        page = entries[offset:offset + HISTORY_PAGE_SIZE]
        lines = ["", f"ACCOUNT {acct} - TRANSACTIONS {offset + 1}-{offset + len(page)} OF {len(entries)}", ""]
        for entry in page:
            lines.append(f"{entry['date']}  {entry['desc']:<24}  {entry['amount']:>10.2f}")
        lines.append("")
        self._send_screen("TRANSACTION HISTORY", lines)


class ThreadingTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    import os
    port = int(os.environ.get("FNB_MOCK_PORT", PORT))
    server = ThreadingTCPServer((HOST, port), FNBHandler)
    log.info("FNB mock mainframe server listening on %s:%s", HOST, port)
    server.serve_forever()


if __name__ == "__main__":
    main()
