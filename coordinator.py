"""Κεντρικός κόμβος: δέχεται heartbeats και δείχνει την κατάσταση κάθε μοτέρ."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TIMEOUT = 10  # δευτερόλεπτα χωρίς heartbeat = DOWN
motors = {}
lock = threading.Lock()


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
        time.sleep(5)
        print("-" * 50)
        with lock:
            for name, m in sorted(motors.items()):
                if time.time() - m["seen"] > TIMEOUT:
                    print(f"{name}: DOWN (δεν στέλνει)")
                elif m["ok"]:
                    print(f"{name}: OK")
                else:
                    print(f"{name}: ΠΡΟΒΛΗΜΑ -> {', '.join(m['problems'])}")


threading.Thread(target=monitor, daemon=True).start()
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
