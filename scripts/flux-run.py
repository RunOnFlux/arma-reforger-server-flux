#!/usr/bin/env python3
"""PID 1: runs the launcher, restarts it on schedule, forwards a stop.

  FLUX_RESTART_TIME  HH:MM in the container's TZ. Empty = no scheduled restart.

A scheduled restart is the launcher's own graceful stop (SIGTERM: the server saves and exits)
followed by the next start, which is also when SteamCMD updates the game. A real stop (Docker's
SIGTERM) is forwarded and ends the container. A launcher that dies on its own ends the container
with its exit code, as the base image does, so Flux's own recovery applies.
"""
import os
import signal
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flux_schedule  # noqa: E402

RULE = "=" * 69


def log(message):
    print(f"[flux] {message}", flush=True)


def banner():
    for line in (
        RULE,
        " Arma Reforger server image by FluxCloud - https://runonflux.com",
        " Host this and 30+ other games in one click: https://runonflux.com/games",
        RULE,
    ):
        print(line, flush=True)


stopping = threading.Event()
restart_due = threading.Event()
child = None
# The launcher is told to stop ONCE per generation: a second SIGTERM while it is saving makes the
# base launcher kill the game (KeyboardInterrupt inside its wait() ends in proc.kill()).
told = threading.Lock()
told_child = None


def tell_child_to_stop(proc):
    global told_child
    with told:
        if told_child is proc or proc is None or proc.poll() is not None:
            return
        told_child = proc
        proc.send_signal(signal.SIGTERM)


def forward_stop(signum, _frame):
    stopping.set()
    tell_child_to_stop(child)


def scheduler(target_minute, proc):
    wait = flux_schedule.seconds_until(target_minute)
    log(f"scheduled restart at {os.environ.get('FLUX_RESTART_TIME', '').strip()} ({os.environ.get('TZ') or 'UTC'}), in {wait // 60} minutes")
    due = time.monotonic() + wait
    # Short sleeps, so a clock that moves or a launcher that ended is noticed.
    while time.monotonic() < due:
        if proc.poll() is not None or stopping.is_set():
            return
        time.sleep(min(30, max(0.1, due - time.monotonic())))
    if proc.poll() is None and not stopping.is_set():
        restart_due.set()
        log("scheduled restart: stopping the server, it saves first")
        tell_child_to_stop(proc)


def main():
    global child
    signal.signal(signal.SIGTERM, forward_stop)
    signal.signal(signal.SIGINT, forward_stop)
    banner()
    target = flux_schedule.parse(os.environ.get("FLUX_RESTART_TIME", ""))
    if target is None and os.environ.get("FLUX_RESTART_TIME", "").strip():
        log(f"WARN FLUX_RESTART_TIME='{os.environ['FLUX_RESTART_TIME']}' is not HH:MM; no scheduled restart")
    while True:
        restart_due.clear()
        if stopping.is_set():
            return 0
        child = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "flux-launch.py")])
        if stopping.is_set():
            tell_child_to_stop(child)  # a stop that came between two generations
        if target is not None:
            threading.Thread(target=scheduler, args=(target, child), daemon=True).start()
        code = child.wait()
        if stopping.is_set():
            return code
        if restart_due.is_set():
            log(f"server stopped (exit {code}); starting the next one")
            continue
        log(f"the launcher exited with {code}")
        return code


if __name__ == "__main__":
    sys.exit(main())
