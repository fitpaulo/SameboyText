# Read the SameBoy tile map from RetroArch over UDP.

from __future__ import annotations

import socket

from .decoder import HEIGHT, WIDTH

PORT = 55355
TILEMAP = 0xC3A0
BATTLE_FLAG = 0xD034

WAITING = (
    "RetroArch is not answering on port 55355.\n"
    "Quit RetroArch and open it again."
)


def read_core_memory(addr: int, length: int) -> bytes:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(0.4)
    try:
        sock.sendto(f"READ_CORE_MEMORY {addr:X} {length}\n".encode(), ("127.0.0.1", PORT))
        packet = sock.recv(8192)
    except TimeoutError:
        raise ConnectionError(WAITING) from None
    finally:
        sock.close()
    reply = packet.decode("ascii", "replace").strip()
    if not reply.startswith("READ_CORE_MEMORY"):
        raise ConnectionError(reply or WAITING)
    payload = reply[len("READ_CORE_MEMORY"):].strip()
    got_addr, _, rest = payload.partition(" ")
    if rest.startswith("-1") or not rest:
        detail = rest.removeprefix("-1").strip()
        if "memory map" in detail or "descriptor" in detail:
            raise ConnectionError("RetroArch is up. Load the game.")
        raise ConnectionError(detail or "RetroArch could not read the screen.")
    try:
        answered = int(got_addr, 16)
        data = bytes(int(part, 16) for part in rest.split())
    except ValueError:
        raise ConnectionError("RetroArch could not read the screen.") from None
    # Keep a reply only when it is the requested address and the requested length.
    if answered != addr or len(data) != length:
        raise ConnectionError("RetroArch could not read the screen.")
    return data


def read_tilemap() -> bytes:
    return read_core_memory(TILEMAP, WIDTH * HEIGHT)
