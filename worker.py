"""Εικονικό μοτέρ: παράγει κραδασμούς, τους αναλύει με FFT, στέλνει heartbeat."""
import json
import math
import os
import time
import urllib.request

import numpy as np

NAME = os.getenv("MOTOR_ID", "motor")
RPM = float(os.getenv("RPM", "1500"))
FAULT = os.getenv("FAULT", "none")  # none | outer | inner | unbalance
N_ROLLERS = int(os.getenv("N_ROLLERS", "9"))
ROLLER_D = float(os.getenv("ROLLER_D", "7.94"))  # διάμετρος σφαιριδίου, mm
PITCH_D = float(os.getenv("PITCH_D", "39.04"))  # διάμετρος τροχιάς, mm
URL = os.getenv("COORDINATOR", "http://coordinator:8000")

FS, N = 4096, 8192  # δειγματοληψία Hz, πλήθος δειγμάτων


def frequencies():
    """Χαρακτηριστικές συχνότητες (γωνία επαφής 0)."""
    fr = RPM / 60
    ratio = ROLLER_D / PITCH_D
    return {
        "1x": fr,
        "2x": 2 * fr,
        "BPFO (εξωτερικός δακτύλιος)": N_ROLLERS / 2 * fr * (1 - ratio),
        "BPFI (εσωτερικός δακτύλιος)": N_ROLLERS / 2 * fr * (1 + ratio),
        "BSF (σφαιρίδια)": PITCH_D / (2 * ROLLER_D) * fr * (1 - ratio**2),
        "FTF (κλωβός)": fr / 2 * (1 - ratio),
    }


def signal(freqs):
    """Απλοποιημένη προσομοίωση: καθαροί τόνοι και θόρυβος."""
    t = np.arange(N) / FS

    def tone(f, a):
        return a * np.sin(2 * math.pi * f * t)

    x = tone(freqs["1x"], 2.5 if FAULT == "unbalance" else 1.0)
    x += tone(freqs["2x"], 0.2)
    if FAULT == "outer":
        x += tone(freqs["BPFO (εξωτερικός δακτύλιος)"], 0.6)
    if FAULT == "inner":
        x += tone(freqs["BPFI (εσωτερικός δακτύλιος)"], 0.6)
    return x + np.random.normal(0, 0.1, N)


def analyse(x, freqs):
    """Εξηγεί κάθε κορυφή του φάσματος. Ό,τι δεν είναι φυσιολογικό, μένει."""
    window = np.hanning(N)
    amp = np.abs(np.fft.rfft(x * window)) * 2 / window.sum()
    problems = []
    for i in range(1, len(amp) - 1):
        if amp[i] < 0.15 or amp[i] < amp[i - 1] or amp[i] < amp[i + 1]:
            continue
        f = i * FS / N
        name = next((k for k, v in freqs.items() if abs(v - f) <= 1), None)
        if name == "1x":
            if amp[i] > 1.5:
                problems.append("αζυγοσταθμία (ισχυρό 1x)")
        elif name == "2x":
            if amp[i] > 0.5:
                problems.append("πιθανή κακή ευθυγράμμιση (ισχυρό 2x)")
        else:
            problems.append(f"{name or 'άγνωστη κορυφή'} στα {f:.1f} Hz")
    return problems


def send(payload):
    request = urllib.request.Request(URL, data=json.dumps(payload).encode(), method="POST")
    try:
        urllib.request.urlopen(request, timeout=3).close()
    except OSError as error:
        print(f"{NAME}: δεν βρίσκω τον κόμβο ({error})")


freqs = frequencies()
last = None
beats = 0
while True:
    problems = analyse(signal(freqs), freqs)
    message = {"id": NAME, "ok": not problems}
    # Λεπτομέρειες μόνο όταν αλλάζει κάτι (ή κάθε 10 φορές): λιγότερη κίνηση.
    if problems != last or beats % 10 == 0:
        message["problems"] = problems
    send(message)
    last = problems
    beats += 1
    time.sleep(float(os.getenv("INTERVAL", "0.1")))
