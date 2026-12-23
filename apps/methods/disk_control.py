#this belongs in apps/methods/disk_control.py - Version: 1
# X-Seti - December 23 2026 - Morosa - Change floppy disks in a running machine from outside it.

"""
Morosa disk control - a booted machine listens on a socket in the user's runtime folder
($XDG_RUNTIME_DIR/morosa/machine-PID.sock, only the user can open it), so the file manager menu,
morosa-run and later the desktop widget can insert, eject and swap floppy disks while a game runs.

One JSON object per line each way:
  {"cmd": "status"}                          -> {"ok": true, "title": ..., "drives": [path or ""], "swapper": [...]}
  {"cmd": "insert", "path": P, "unit": 0}    puts the disk in DFn (it joins the swapper)
  {"cmd": "eject", "unit": 0}
  {"cmd": "swap", "unit": 0, "step": 1}      the next (step -1: previous) disk of the swapper in DFn
Every answer has "ok" and, when something changed, "note" (what the window shows).
"""

##Methods list -
# DiskServer
# DiskServer._apply
# DiskServer._handle
# DiskServer._insert_pending
# DiskServer.close
# DiskServer.status
# machines
# read_disk
# send
# sock_dir

import glob
import gzip
import json
import os
import socket

DISK_ENDINGS = (".adf", ".adz")


def sock_dir() -> str:  #vers 1
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/morosa-{os.getuid()}"
    d = os.path.join(base, "morosa")
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


def read_disk(path: str) -> bytes:  #vers 1
    """The disk image; .adz (gzip) is unpacked."""
    with open(path, "rb") as f:
        data = f.read()
    return gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def machines() -> list:  #vers 1
    """Sockets of running machines, newest first; leftovers of machines that are gone are removed."""
    out = []
    for p in glob.glob(os.path.join(sock_dir(), "machine-*.sock")):
        try:
            pid = int(os.path.basename(p)[8:-5])
        except ValueError:
            continue
        if not _alive(pid):
            try:
                os.remove(p)
            except OSError:
                pass
            continue
        out.append(p)
    return sorted(out, key=lambda p: os.path.getmtime(p), reverse=True)


def send(cmd: dict, sock: str = "", timeout: float = 5.0) -> dict:  #vers 1
    """Send one command to a running machine (the newest when sock is not given)."""
    if not sock:
        found = machines()
        if not found:
            return {"ok": False, "error": "No Amiga machine is running. Launch a disk first."}
        sock = found[0]
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(sock)
        s.sendall((json.dumps(cmd) + "\n").encode())
        buf = b""
        while not buf.endswith(b"\n"):
            part = s.recv(65536)
            if not part:
                break
            buf += part
    except OSError as e:
        return {"ok": False, "error": f"The machine did not answer ({e})."}
    finally:
        s.close()
    try:
        return json.loads(buf.decode() or "{}")
    except ValueError:
        return {"ok": False, "error": "The machine sent an answer that could not be read."}


class DiskServer:
    """Listens for disk commands for one machine. Runs in the Qt main thread, like the machine itself."""

    def __init__(self, machine, swapper: list = None, writable: list = None, title: str = "",
                 on_note=None, parent=None):  #vers 1
        from PyQt6.QtCore import QTimer
        from PyQt6.QtNetwork import QLocalServer
        self.m = machine
        self.swapper = [os.path.abspath(p) for p in (swapper or [])]
        self.writable = list(writable or [False] * 4)
        self.title = title
        self.on_note = on_note
        self._pending = {}                                   # unit -> path waiting to go in after an eject
        self._timer = QTimer
        self.path = os.path.join(sock_dir(), f"machine-{os.getpid()}.sock")
        QLocalServer.removeServer(self.path)
        self.server = QLocalServer(parent)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not self.server.listen(self.path):
            raise OSError(self.server.errorString())
        self.server.newConnection.connect(self._accept)

    def close(self) -> None:  #vers 1
        self.server.close()
        try:
            os.remove(self.path)
        except OSError:
            pass

    def _accept(self) -> None:  #vers 1
        while self.server.hasPendingConnections():
            c = self.server.nextPendingConnection()
            c.readyRead.connect(lambda c=c: self._read(c))
            c.disconnected.connect(c.deleteLater)

    def _read(self, c) -> None:  #vers 1
        while c.canReadLine():
            line = bytes(c.readLine()).decode(errors="replace").strip()
            if not line:
                continue
            try:
                reply = self._handle(json.loads(line))
            except Exception as e:                           # a bad command must never stop the game
                reply = {"ok": False, "error": str(e)}
            c.write((json.dumps(reply) + "\n").encode())
            c.flush()

    def status(self) -> dict:  #vers 2
        drives = []
        for n, d in enumerate(self.m.drives):
            drives.append(self._pending.get(n) or getattr(d, "path", "") or ("(disk)" if d.image is not None else ""))
        return {"ok": True, "title": self.title, "drives": drives, "swapper": self.swapper, "pid": os.getpid()}

    def _handle(self, cmd: dict) -> dict:  #vers 2
        what = cmd.get("cmd", "")
        unit = int(cmd.get("unit", 0))
        if what == "status":
            return self.status()
        if not 0 <= unit < len(self.m.drives):
            return {"ok": False, "error": f"There is no DF{unit}:."}
        if what == "insert":
            path = os.path.abspath(cmd.get("path", ""))
            if not os.path.isfile(path):
                return {"ok": False, "error": f"{path}: no such file."}
            read_disk(path)                                   # check it can be read before anything is ejected
            if path not in self.swapper:
                self.swapper.append(path)
            return self._apply(unit, path)
        if what == "eject":
            d = self.m.drives[unit]
            if self._pending.pop(unit, None):                 # a disk still waiting to go in stays out
                return self._note(f"DF{unit}: ejected")
            if d.image is None:
                return {"ok": True, "note": f"DF{unit}: is already empty"}
            d.flush()
            d.eject()
            d.path = ""
            return self._note(f"DF{unit}: ejected")
        if what == "swap":
            if not self.swapper:
                return {"ok": False, "error": "The swapper has no disks."}
            cur = self._pending.get(unit) or getattr(self.m.drives[unit], "path", "")
            step = -1 if int(cmd.get("step", 1)) < 0 else 1
            i = self.swapper.index(cur) + step if cur in self.swapper else 0
            return self._apply(unit, self.swapper[i % len(self.swapper)])
        return {"ok": False, "error": f"Unknown command '{what}'."}

    def _apply(self, unit: int, path: str) -> dict:  #vers 2
        """Put path in DFn. A disk already in the drive comes out first and the new one goes in half a
        second later, so the Amiga sees the drive empty for a moment, as with a real disk change."""
        d = self.m.drives[unit]
        data = read_disk(path)
        protected = not self.writable[unit] or path.lower().endswith(".adz")
        if unit in self._pending:                             # changed again before the last one went in
            self._pending[unit] = path
            self._timer.singleShot(500, lambda: self._insert_pending(unit, path, data, protected))
            return self._note(f"DF{unit}: {os.path.basename(path)}")
        if d.image is None:
            self.m.insert_disk(data, unit, protected, path)
            return self._note(f"DF{unit}: {os.path.basename(path)}")
        d.flush()
        d.eject()
        d.path = ""
        self._pending[unit] = path
        self._timer.singleShot(500, lambda: self._insert_pending(unit, path, data, protected))
        return self._note(f"DF{unit}: {os.path.basename(path)}")

    def _insert_pending(self, unit: int, path: str, data: bytes, protected: bool) -> None:  #vers 1
        if self._pending.get(unit) == path:                   # still wanted (not ejected or changed since)
            del self._pending[unit]
            self.m.insert_disk(data, unit, protected, path)

    def _note(self, text: str) -> dict:
        if self.on_note:
            self.on_note(text)
        return {"ok": True, "note": text}
