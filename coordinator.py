"""Κεντρικός κόμβος: δέχεται heartbeats και δείχνει την κατάσταση κάθε μοτέρ."""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TIMEOUT = 10  # δευτερόλεπτα χωρίς heartbeat = DOWN
motors = {}
lock = threading.Lock()

# Ένα καινούργιο αρχείο για κάθε τρέξιμο
os.makedirs("results", exist_ok=True)
LOG = os.path.join("results", time.strftime("run_%Y-%m-%d_%H-%M-%S.txt"))


def report(line):
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with lock:
            motor = motors.setdefault(data["id"], {"problems": []})
            motor["seen"] = time.time()
            motor["ok"] = data["ok"]
            if "problems" in data:
                motor["problems"] = data["problems"]
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


def monitor():
    while True:
        time.sleep(float(os.getenv("REPORT_EVERY", "0.1")))
        report(time.strftime("----- %H:%M:%S " + "-" * 35))
        with lock:
            for name, m in sorted(motors.items()):
                if time.time() - m["seen"] > TIMEOUT:
                    report(f"{name}: DOWN (δεν στέλνει)")
                elif m["ok"]:
                    report(f"{name}: OK")
                else:
                    report(f"{name}: ΠΡΟΒΛΗΜΑ -> {', '.join(m['problems'])}")


threading.Thread(target=monitor, daemon=True).start()
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
