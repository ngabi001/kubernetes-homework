"""Kubernetes homework: one image, two modes (APP_MODE=server | load-generator)."""
import logging
import math
import os
import signal
import socket
import time
from concurrent.futures import ThreadPoolExecutor

VERSION = "1.0"
MESSAGE = "Hello from Python!"
MAX_SECONDS = 15.0
DEFAULT_SECONDS = 5.0

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("app")


def hostname():
    return os.environ.get("HOSTNAME") or socket.gethostname()


def count_primes(seconds):
    """Count primes by trial division until the time is up."""
    deadline = time.monotonic() + seconds
    count, number = 0, 2
    while time.monotonic() < deadline:
        if all(number % d for d in range(2, math.isqrt(number) + 1)):
            count += 1
        number += 1
    return count


def create_app():
    from flask import Flask, jsonify, request

    app = Flask(__name__)

    @app.get("/api/message")
    def message():
        return jsonify(message=MESSAGE, application="Kubernetes homework")

    @app.get("/api/info")
    def info():
        return jsonify(hostname=hostname(), version=VERSION)

    @app.get("/api/compute")
    def compute():
        try:
            seconds = float(request.args.get("seconds", DEFAULT_SECONDS))
        except ValueError:
            return jsonify(error="seconds must be a number"), 400
        if not math.isfinite(seconds) or seconds < 0:
            return jsonify(error="seconds must be a non-negative number"), 400
        seconds = min(seconds, MAX_SECONDS)
        start = time.monotonic()
        result = count_primes(seconds)
        return jsonify(
            hostname=hostname(),
            execution_time=round(time.monotonic() - start, 2),
            calculation="prime numbers",
            result=result,
        )

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    return app


def run_server():
    from waitress import serve

    def stop(*_):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    log.info("server mode, version %s, port 5000", VERSION)
    serve(create_app(), host="0.0.0.0", port=5000, threads=32)


def send_request(url, duration):
    import requests

    try:
        # A new connection per request lets the Service balance between Pods.
        response = requests.get(url, params={"seconds": duration}, timeout=duration + 30)
        response.raise_for_status()
        data = response.json()
        log.info("OK host=%s time=%ss result=%s",
                 data["hostname"], data["execution_time"], data["result"])
    except (requests.RequestException, ValueError, KeyError) as error:
        log.error("request failed: %s", error)


def run_load_generator():
    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    url = os.environ["BACKEND_URL"].rstrip("/") + "/api/compute"
    interval = float(os.environ["REQUEST_INTERVAL"])
    duration = float(os.environ["COMPUTE_DURATION"])
    concurrent = int(os.environ["CONCURRENT_REQUESTS"])
    log.info("load-generator mode: url=%s interval=%s duration=%s concurrent=%s",
             url, interval, duration, concurrent)
    with ThreadPoolExecutor(max_workers=concurrent) as pool:
        while True:
            list(pool.map(lambda _: send_request(url, duration), range(concurrent)))
            time.sleep(interval)


if __name__ == "__main__":
    mode = os.environ.get("APP_MODE", "server")
    if mode == "server":
        run_server()
    elif mode == "load-generator":
        run_load_generator()
    else:
        raise SystemExit(f"Unknown APP_MODE: {mode!r}")
