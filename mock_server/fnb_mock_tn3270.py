#!/usr/bin/env python3
"""
Mock IBM z/OS mainframe host that speaks the *real* TN3270 protocol.

Why this exists
---------------
A genuine 3270 terminal emulator (``s3270`` / ``x3270``) does not talk plain
ASCII. It negotiates the TN3270 Telnet options (TERMINAL-TYPE, BINARY, EOR) and
then exchanges the 3270 data stream: EBCDIC text wrapped in 3270 orders
(Set-Buffer-Address, Start-Field, Insert-Cursor, ...). This server implements
just enough of that protocol for ``x3270``/``s3270`` to render a set of
realistic retail banking green-screens and to send the operator's keystrokes
back to us, so the real ``robotframework-mainframe3270`` library can drive it.

It is intentionally dependency-free (standard library only) so it can start in
milliseconds inside a HyperExecute container -- no Hercules image to download,
no z/OS to boot.

Screens implemented (a small "First National Bank" application):
    LOGON      -> MAIN MENU
    MAIN MENU  -> 1) Balance Inquiry  2) Funds Transfer  3) Mini Statement  X) Logoff

Funds transfer moves money between the in-memory account balances and rejects
the transfer if it would overdraw the source account. Each connection gets
its own fresh copy of the account data, so this stays deterministic across
parallel HyperExecute tasks.
"""

import logging
import os
import socket
import sys
import threading
import time

logging.basicConfig(
    stream=sys.stdout,
    level=logging.INFO,
    format="%(asctime)s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("vbank")

# --------------------------------------------------------------------------- #
# Telnet protocol constants (RFC 854 / RFC 1576 TN3270)                        #
# --------------------------------------------------------------------------- #
IAC = 0xFF
DONT, DO, WONT, WILL = 0xFE, 0xFD, 0xFC, 0xFB
SB, SE = 0xFA, 0xF0
EOR = 0xEF  # End Of Record (marks the end of one 3270 data stream)

OPT_BINARY = 0x00  # TRANSMIT-BINARY
OPT_EOR = 0x19     # END-OF-RECORD
OPT_TTYPE = 0x18   # TERMINAL-TYPE
OPT_TN3270E = 0x28
TTYPE_IS, TTYPE_SEND = 0x00, 0x01


def _opt_name(opt):
    return {
        OPT_BINARY: "BINARY", OPT_EOR: "EOR", OPT_TTYPE: "TERMINAL-TYPE",
        OPT_TN3270E: "TN3270E",
    }.get(opt, f"OPT-{opt}")

# --------------------------------------------------------------------------- #
# 3270 data-stream constants                                                  #
# --------------------------------------------------------------------------- #
# Write commands (host -> terminal)
CMD_W = 0xF1   # Write
CMD_EW = 0xF5  # Erase / Write (clears the screen first)

# Write Control Character: reset + restore keyboard + reset MDT.
# x3270 masks: 0x40=reset, 0x02=keyboard-restore, 0x01=reset-MDT.
WCC = 0xC3

# Orders
ORDER_SBA = 0x11  # Set Buffer Address (+2 address bytes)
ORDER_SF = 0x1D   # Start Field (+1 attribute byte)
ORDER_IC = 0x13   # Insert Cursor
# Any order byte terminates a run of field data when we parse inbound records.
ORDER_BYTES = {0x11, 0x1D, 0x13, 0x3C, 0x05, 0x12, 0x28, 0x29, 0x2C, 0x08}

# Field attribute bytes. 0xC0 makes the attribute a "printable" byte; the low
# bits are what x3270 actually interprets (0x20=protected, 0x10=numeric,
# 0x0C=non-display, 0x08=intensified).
FA = 0xC0
ATTR_PROT = FA | 0x20            # protected, normal intensity (labels)
ATTR_PROT_BRIGHT = FA | 0x20 | 0x08  # protected, intensified (headings)
ATTR_UNPROT = FA | 0x00          # unprotected input, normal
ATTR_UNPROT_BRIGHT = FA | 0x08   # unprotected input, intensified
ATTR_HIDDEN = FA | 0x0C          # unprotected, non-display (password)

# Attention Identifier keys (terminal -> host, first byte of an inbound record)
AID_ENTER = 0x7D
AID_CLEAR = 0x6D
AID_PF3 = 0xF3

# 12-bit buffer-address code table (maps a 6-bit value to a printable byte).
ADDR_CODE = [
    0x40, 0xC1, 0xC2, 0xC3, 0xC4, 0xC5, 0xC6, 0xC7, 0xC8, 0xC9, 0x4A, 0x4B, 0x4C, 0x4D, 0x4E, 0x4F,
    0x50, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8, 0xD9, 0x5A, 0x5B, 0x5C, 0x5D, 0x5E, 0x5F,
    0x60, 0x61, 0xE2, 0xE3, 0xE4, 0xE5, 0xE6, 0xE7, 0xE8, 0xE9, 0x6A, 0x6B, 0x6C, 0x6D, 0x6E, 0x6F,
    0xF0, 0xF1, 0xF2, 0xF3, 0xF4, 0xF5, 0xF6, 0xF7, 0xF8, 0xF9, 0x7A, 0x7B, 0x7C, 0x7D, 0x7E, 0x7F,
]
ADDR_DECODE = {b: i for i, b in enumerate(ADDR_CODE)}

ROWS, COLS = 24, 80

# --------------------------------------------------------------------------- #
# Credentials + demo bank data                                                #
# --------------------------------------------------------------------------- #
VALID_USER = os.environ.get("MAINFRAME_USER", "MOCKUSER").upper()
VALID_PASS = os.environ.get("MAINFRAME_PASS", "MOCKPASS").upper()

ACCOUNTS_TEMPLATE = {
    "1001": {"name": "JOHN Q PUBLIC", "balance": 5250.75},
    "1002": {"name": "JANE A SMITH", "balance": 12900.00},
    "1003": {"name": "ACME CORP LLC", "balance": 847213.42},
}

STATEMENT = {
    "1001": [
        ("2026-06-28", "PAYROLL DEPOSIT", "+3200.00"),
        ("2026-06-29", "ATM WITHDRAWAL", "-200.00"),
        ("2026-06-30", "POS GROCERY MART", "-84.25"),
        ("2026-07-01", "ONLINE TRANSFER", "-500.00"),
        ("2026-07-02", "INTEREST CREDIT", "+35.00"),
    ],
}


def ebcdic(text):
    """Encode ASCII text to IBM EBCDIC (code page 037)."""
    return text.encode("cp037")


def decode_ebcdic(data):
    """Decode EBCDIC, dropping NULs, and trim trailing blanks."""
    return bytes(b for b in data if b != 0x00).decode("cp037", "replace").rstrip()


def encode_addr(addr):
    """Encode a 0-based buffer address as two 12-bit code-table bytes."""
    return bytes([ADDR_CODE[(addr >> 6) & 0x3F], ADDR_CODE[addr & 0x3F]])


def decode_addr(b1, b2):
    """Decode a 2-byte inbound buffer address (12-bit or 14-bit form)."""
    if (b1 & 0xC0) == 0x00:  # 14-bit addressing
        return ((b1 & 0x3F) << 8) | b2
    return (ADDR_DECODE.get(b1, 0) << 6) | ADDR_DECODE.get(b2, 0)


# --------------------------------------------------------------------------- #
# Screen builder                                                              #
# --------------------------------------------------------------------------- #
class Screen:
    """Accumulates 3270 orders for one screen and tracks its input fields."""

    def __init__(self):
        self._orders = bytearray()
        self.inputs = {}      # data-start address -> logical field name
        self._cursor = None

    def label(self, row, col, text, attr=ATTR_PROT):
        """Protected text. The attribute sits at (row,col); text starts at +1."""
        addr = row * COLS + col
        self._orders += bytes([ORDER_SBA]) + encode_addr(addr)
        self._orders += bytes([ORDER_SF, attr]) + ebcdic(text)
        return self

    def field(self, name, row, col, length, attr=ATTR_UNPROT, value=""):
        """An unprotected input field of ``length`` chars, bounded by a trailing SF."""
        addr = row * COLS + col
        self._orders += bytes([ORDER_SBA]) + encode_addr(addr)
        self._orders += bytes([ORDER_SF, attr]) + ebcdic(value)
        # Close the field so typing cannot overflow into the next region.
        end = addr + 1 + length
        self._orders += bytes([ORDER_SBA]) + encode_addr(end) + bytes([ORDER_SF, ATTR_PROT])
        data_addr = addr + 1
        self.inputs[data_addr] = name
        if self._cursor is None:
            self._cursor = data_addr
        return self

    def build(self, erase=True):
        cmd = CMD_EW if erase else CMD_W
        rec = bytes([cmd, WCC]) + bytes(self._orders)
        if self._cursor is not None:
            rec += bytes([ORDER_SBA]) + encode_addr(self._cursor) + bytes([ORDER_IC])
        return rec


# --------------------------------------------------------------------------- #
# Screen definitions                                                          #
# --------------------------------------------------------------------------- #
def logon_screen(error=""):
    s = Screen()
    s.label(0, 24, "FIRST NATIONAL BANK", ATTR_PROT_BRIGHT)
    s.label(1, 22, "MAINFRAME BANKING SYSTEM (VBANK)", ATTR_PROT)
    s.label(3, 4, "TSO/ISPF LOGON  -  APPLID: VBANKP01", ATTR_PROT)
    s.label(7, 10, "USERID   ===>", ATTR_PROT)
    s.field("userid", 7, 24, 8, ATTR_UNPROT_BRIGHT)
    s.label(9, 10, "PASSWORD ===>", ATTR_PROT)
    s.field("password", 9, 24, 8, ATTR_HIDDEN)
    s.label(12, 10, "Enter your credentials and press ENTER to sign on.", ATTR_PROT)
    if error:
        s.label(20, 10, "*** " + error + " ***", ATTR_PROT_BRIGHT)
    return s


def menu_screen(error=""):
    s = Screen()
    s.label(0, 30, "VBANK MAIN MENU", ATTR_PROT_BRIGHT)
    s.label(2, 6, "Select an option and press ENTER:", ATTR_PROT)
    s.label(5, 12, "1.  ACCOUNT BALANCE INQUIRY", ATTR_PROT)
    s.label(6, 12, "2.  FUNDS TRANSFER", ATTR_PROT)
    s.label(7, 12, "3.  MINI STATEMENT", ATTR_PROT)
    s.label(8, 12, "X.  LOGOFF", ATTR_PROT)
    s.label(11, 6, "OPTION ===>", ATTR_PROT)
    s.field("option", 11, 19, 1, ATTR_UNPROT_BRIGHT)
    if error:
        s.label(20, 6, "*** " + error + " ***", ATTR_PROT_BRIGHT)
    return s


def inquiry_screen(result_lines=None, error=""):
    s = Screen()
    s.label(0, 28, "ACCOUNT BALANCE INQUIRY", ATTR_PROT_BRIGHT)
    s.label(3, 6, "ACCOUNT NUMBER ===>", ATTR_PROT)
    s.field("account", 3, 26, 4, ATTR_UNPROT_BRIGHT)
    row = 7
    for line in (result_lines or []):
        s.label(row, 6, line, ATTR_PROT_BRIGHT)
        row += 1
    if error:
        s.label(20, 6, "*** " + error + " ***", ATTR_PROT_BRIGHT)
    s.label(23, 6, "ENTER=Inquire   PF3=Main Menu", ATTR_PROT)
    return s


def transfer_screen(result_lines=None, error=""):
    s = Screen()
    s.label(0, 32, "FUNDS TRANSFER", ATTR_PROT_BRIGHT)
    s.label(3, 6, "FROM ACCOUNT ===>", ATTR_PROT)
    s.field("from", 3, 24, 4, ATTR_UNPROT_BRIGHT)
    s.label(5, 6, "TO ACCOUNT   ===>", ATTR_PROT)
    s.field("to", 5, 24, 4, ATTR_UNPROT_BRIGHT)
    s.label(7, 6, "AMOUNT (USD) ===>", ATTR_PROT)
    s.field("amount", 7, 24, 10, ATTR_UNPROT_BRIGHT)
    row = 11
    for line in (result_lines or []):
        s.label(row, 6, line, ATTR_PROT_BRIGHT)
        row += 1
    if error:
        s.label(20, 6, "*** " + error + " ***", ATTR_PROT_BRIGHT)
    s.label(23, 6, "ENTER=Transfer   PF3=Main Menu", ATTR_PROT)
    return s


def statement_screen(result_lines=None, error=""):
    s = Screen()
    s.label(0, 32, "MINI STATEMENT", ATTR_PROT_BRIGHT)
    s.label(3, 6, "ACCOUNT NUMBER ===>", ATTR_PROT)
    s.field("account", 3, 26, 4, ATTR_UNPROT_BRIGHT)
    row = 6
    for line in (result_lines or []):
        s.label(row, 6, line, ATTR_PROT)
        row += 1
    if error:
        s.label(20, 6, "*** " + error + " ***", ATTR_PROT_BRIGHT)
    s.label(23, 6, "ENTER=Retrieve   PF3=Main Menu", ATTR_PROT)
    return s


def goodbye_screen():
    s = Screen()
    s.label(10, 20, "SESSION ENDED - THANK YOU FOR USING VBANK", ATTR_PROT_BRIGHT)
    return s


# --------------------------------------------------------------------------- #
# Telnet stream reader                                                        #
# --------------------------------------------------------------------------- #
class TelnetReader:
    """Incrementally parses the inbound byte stream into protocol events."""

    def __init__(self):
        self._data = bytearray()   # 3270 record bytes accumulated so far
        self._buf = bytearray()    # pending bytes mid-IAC-sequence

    def feed(self, chunk):
        """Yield ('do'|'dont'|'will'|'wont', opt), ('sb', opt, payload) or
        ('record', bytes) events."""
        events = []
        i = 0
        data = self._buf + chunk
        self._buf = bytearray()
        n = len(data)
        while i < n:
            b = data[i]
            if b == IAC:
                if i + 1 >= n:
                    self._buf = bytearray(data[i:]); break
                cmd = data[i + 1]
                if cmd == IAC:               # escaped 0xFF -> literal data byte
                    self._data.append(IAC); i += 2; continue
                if cmd in (DO, DONT, WILL, WONT):
                    if i + 2 >= n:
                        self._buf = bytearray(data[i:]); break
                    name = {DO: "do", DONT: "dont", WILL: "will", WONT: "wont"}[cmd]
                    events.append((name, data[i + 2])); i += 3; continue
                if cmd == EOR:               # end of a 3270 record
                    events.append(("record", bytes(self._data)))
                    self._data = bytearray(); i += 2; continue
                if cmd == SB:                # sub-negotiation until IAC SE
                    j = i + 2
                    payload = bytearray()
                    while j < n:
                        if data[j] == IAC and j + 1 < n and data[j + 1] == SE:
                            break
                        payload.append(data[j]); j += 1
                    if j >= n:
                        self._buf = bytearray(data[i:]); break
                    if payload:
                        events.append(("sb", payload[0], bytes(payload[1:])))
                    i = j + 2; continue
                i += 2; continue             # ignore other 2-byte IAC commands
            self._data.append(b); i += 1
        return events


def send_record(sock, record):
    """Escape IAC bytes and terminate the 3270 record with IAC EOR."""
    escaped = record.replace(b"\xff", b"\xff\xff")
    sock.sendall(escaped + bytes([IAC, EOR]))


# --------------------------------------------------------------------------- #
# Per-connection session state machine                                        #
# --------------------------------------------------------------------------- #
class Session:
    def __init__(self, sock, addr):
        self.sock = sock
        self.addr = addr
        self.reader = TelnetReader()
        self.state = "LOGON"
        self.term_ok = False
        self.can_send = False   # client agreed to receive BINARY from us
        self.started = False
        self.inputs = {}        # current screen's data-addr -> field name
        # Each connection is its own mainframe session: fresh account data,
        # so parallel HyperExecute tasks (and back-to-back local runs) never
        # see balances mutated by another test.
        self.accounts = {acct: dict(info) for acct, info in ACCOUNTS_TEMPLATE.items()}

    def _info(self, tag, msg):
        log.info("[ %-8s] %-22s  %s", tag, f"{self.addr[0]}:{self.addr[1]}", msg)

    def _debug(self, msg):
        log.debug("[ PROTO   ] %-22s  %s", f"{self.addr[0]}:{self.addr[1]}", msg)

    def log(self, msg):
        """Legacy calls from negotiation helpers — demoted to DEBUG."""
        self._debug(msg)

    # -- negotiation -------------------------------------------------------- #
    def _iac(self, *bytes_):
        self.sock.sendall(bytes(bytes_))

    def start_negotiation(self):
        self._iac(IAC, DO, OPT_TTYPE)
        self._iac(IAC, DO, OPT_EOR)
        self._iac(IAC, DO, OPT_BINARY)
        self._iac(IAC, WILL, OPT_EOR)
        self._iac(IAC, WILL, OPT_BINARY)

    def handle_negotiation(self, ev):
        kind = ev[0]
        if kind == "will":
            opt = ev[1]
            self.log(f"<- WILL {_opt_name(opt)}")
            if opt == OPT_TTYPE:
                self._iac(IAC, SB, OPT_TTYPE, TTYPE_SEND, IAC, SE)
            elif opt in (OPT_BINARY, OPT_EOR):
                pass  # we already asked for these with DO
            else:
                self._iac(IAC, DONT, opt)  # refuse anything else politely
        elif kind == "do":
            opt = ev[1]
            self.log(f"<- DO {_opt_name(opt)}")
            if opt == OPT_BINARY:
                self.can_send = True
            elif opt not in (OPT_EOR,):
                self._iac(IAC, WONT, opt)
        elif kind in ("wont", "dont"):
            self.log(f"<- {kind.upper()} {_opt_name(ev[1])}")
        elif kind == "sb":
            if ev[1] == OPT_TTYPE and ev[2][:1] == bytes([TTYPE_IS]):
                self.term_ok = True
                # Terminal-type is ASCII per RFC 1091, not EBCDIC.
                self.log(f"<- SB TERMINAL-TYPE IS {ev[2][1:].decode('ascii', 'replace')}")

    # -- screen transmission ----------------------------------------------- #
    def send(self, builder):
        """``builder`` is a zero-arg callable returning a Screen. We remember the
        screen's input-field map so the next inbound record can be decoded."""
        name = getattr(builder, "__name__", "").replace("_screen", "").replace("_", " ").upper()
        if not name or name == "<LAMBDA>":
            name = f"{self.state} (error)"
        self._info("SEND", f">> {name}")
        screen = builder()
        self.inputs = screen.inputs
        send_record(self.sock, screen.build())

    # -- inbound record processing ----------------------------------------- #
    def parse_record(self, record):
        """Return (aid, {field_name: value})."""
        if not record:
            return None, {}
        aid = record[0]
        fields = {}
        i = 3  # skip AID + 2-byte cursor address
        while i < len(record):
            b = record[i]
            if b == ORDER_SBA and i + 2 < len(record):
                addr = decode_addr(record[i + 1], record[i + 2])
                i += 3
                run = bytearray()
                while i < len(record) and record[i] not in ORDER_BYTES:
                    run.append(record[i]); i += 1
                name = self.inputs.get(addr)
                if name:
                    fields[name] = decode_ebcdic(run)
            else:
                i += 1
        return aid, fields

    def process(self, record):
        aid, fields = self.parse_record(record)
        aid_name = {AID_ENTER: "ENTER", AID_CLEAR: "CLEAR", AID_PF3: "PF3"}.get(aid, f"AID-{aid:02X}")
        field_str = "  ".join(f"{k}={v!r}" for k, v in fields.items()) if fields else "-"
        self._info("RECV", f"<< {aid_name}  state={self.state}  {field_str}")

        if self.state == "LOGON":
            user = fields.get("userid", "").upper()
            pw = fields.get("password", "").upper()
            if user == VALID_USER and pw == VALID_PASS:
                self.state = "MENU"
                self.send(menu_screen)
            else:
                self.send(lambda: logon_screen("INVALID USERID OR PASSWORD - IKJ56420I"))

        elif self.state == "MENU":
            opt = fields.get("option", "").strip().upper()
            if opt == "1":
                self.state = "INQUIRY"; self.send(inquiry_screen)
            elif opt == "2":
                self.state = "TRANSFER"; self.send(transfer_screen)
            elif opt == "3":
                self.state = "STATEMENT"; self.send(statement_screen)
            elif opt == "X":
                send_record(self.sock, goodbye_screen().build()); self.inputs = {}
                time.sleep(0.3); raise ConnectionAbortedError("logoff")
            else:
                self.send(lambda: menu_screen("INVALID OPTION SELECTED"))

        elif self.state == "INQUIRY":
            if aid == AID_PF3:
                self.state = "MENU"; self.send(menu_screen); return
            acct = fields.get("account", "").strip()
            info = self.accounts.get(acct)
            if info:
                lines = [
                    f"ACCOUNT  : {acct}",
                    f"NAME     : {info['name']}",
                    f"BALANCE  : USD {info['balance']:>12,.2f}",
                    "STATUS   : ACTIVE",
                ]
                self.send(lambda: inquiry_screen(lines))
            else:
                self.send(lambda: inquiry_screen(error=f"ACCOUNT {acct} NOT FOUND"))

        elif self.state == "TRANSFER":
            if aid == AID_PF3:
                self.state = "MENU"; self.send(menu_screen); return
            frm = fields.get("from", "").strip()
            to = fields.get("to", "").strip()
            amt_raw = fields.get("amount", "").strip()
            try:
                amt = float(amt_raw)
            except ValueError:
                self.send(lambda: transfer_screen(error="AMOUNT MUST BE NUMERIC")); return
            if frm not in self.accounts or to not in self.accounts:
                self.send(lambda: transfer_screen(error="INVALID FROM/TO ACCOUNT")); return
            if amt <= 0:
                self.send(lambda: transfer_screen(error="AMOUNT MUST BE POSITIVE")); return
            if amt > self.accounts[frm]["balance"]:
                self.send(lambda: transfer_screen(error="INSUFFICIENT FUNDS")); return
            self.accounts[frm]["balance"] -= amt
            self.accounts[to]["balance"] += amt
            ref = f"TRF{int(time.time()) % 1000000:06d}"
            lines = [
                "TRANSFER COMPLETED",
                f"FROM     : {frm}",
                f"TO       : {to}",
                f"AMOUNT   : USD {amt:>12,.2f}",
                f"REFERENCE: {ref}",
            ]
            self.send(lambda: transfer_screen(lines))

        elif self.state == "STATEMENT":
            if aid == AID_PF3:
                self.state = "MENU"; self.send(menu_screen); return
            acct = fields.get("account", "").strip()
            txns = STATEMENT.get(acct)
            if txns:
                lines = [f"LAST {len(txns)} TRANSACTIONS FOR ACCOUNT {acct}", ""]
                lines += [f"{d}   {desc:<20} {amt:>12}" for d, desc, amt in txns]
                self.send(lambda: statement_screen(lines))
            else:
                self.send(lambda: statement_screen(error=f"NO ACTIVITY FOR ACCOUNT {acct}"))

    # -- main loop ---------------------------------------------------------- #
    def run(self):
        self._info("CONNECT", "new connection")
        self.sock.settimeout(60)
        self.start_negotiation()
        try:
            while True:
                chunk = self.sock.recv(4096)
                if not chunk:
                    break
                for ev in self.reader.feed(chunk):
                    if ev[0] == "record":
                        self.process(ev[1])
                    else:
                        self.handle_negotiation(ev)
                if not self.started and self.term_ok and self.can_send:
                    self.started = True
                    self._debug("negotiation complete, sending logon screen")
                    self.send(logon_screen)
        except (ConnectionError, socket.timeout, OSError) as exc:
            self._debug(f"socket closed: {exc}")
        finally:
            self._info("DISCONN", f"state={self.state}")
            try:
                self.sock.close()
            except OSError:
                pass


def run_mock_server(host=None, port=None):
    """Bind and serve forever. ``host``/``port`` default to the
    ``MAINFRAME_BIND``/``MAINFRAME_PORT`` env vars so this doubles as the entry
    point for fnb_mock_tnX3270.py, which passes its own GUI-track port instead
    (same protocol, separate socket, so a real x3270 window and the headless
    s3270 suite can both be connected at once)."""
    host = host or os.environ.get("MAINFRAME_BIND", "0.0.0.0")
    port = port or int(os.environ.get("MAINFRAME_PORT", "3270"))
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((host, port))
    server.listen(8)
    log.info("VBANK mock TN3270 host listening on %s:%s  (user=%s)", host, port, VALID_USER)
    while True:
        client, addr = server.accept()
        client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        threading.Thread(target=Session(client, addr).run, daemon=True).start()


if __name__ == "__main__":
    run_mock_server()
