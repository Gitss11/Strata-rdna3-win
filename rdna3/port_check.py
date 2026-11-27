#!/usr/bin/env python3
"""Refuse to load the model when another Strata engine or a listener already holds the port."""
import socket
import sys

import psutil


def main() -> int:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 47831
    busy = [p for p in psutil.process_iter(["pid", "name"])
            if (p.info["name"] or "").lower() in ("strata.exe", "strata-vision.exe", "strata-vision-hip.exe")]
    if busy:
        print("Another Strata engine is already running: " +
              ", ".join(f"{p.info['name']} (PID {p.info['pid']})" for p in busy))
        print("Close that Strata window first: one model serves at a time on this PC.")
        return 2
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.settimeout(1)
    try:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            print(f"Port {port} is already in use: another program (or a Strata server) holds it.")
            print("Close it, or use a different port.")
            return 3
    finally:
        probe.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
