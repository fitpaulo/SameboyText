import socket

from sameboy_text.retroarch import read_core_memory

from tests.helpers import ReplySock, memory_packet


def test_read_core_memory() -> None:
    real_socket = socket.socket
    try:
        socket.socket = lambda *_args, **_kwargs: ReplySock(memory_packet(0xC3A0, b"\x01\x02"))
        assert read_core_memory(0xC3A0, 2) == b"\x01\x02"
        socket.socket = lambda *_args, **_kwargs: ReplySock(memory_packet(0xC3A0, b"\x01"))
        try:
            read_core_memory(0xC3A0, 2)
        except ConnectionError:
            pass
        else:
            raise AssertionError("short reply was accepted")
        socket.socket = lambda *_args, **_kwargs: ReplySock(memory_packet(0xC3A0, b"\x01\x02\x03"))
        try:
            read_core_memory(0xC3A0, 2)
        except ConnectionError:
            pass
        else:
            raise AssertionError("long reply was accepted")
        socket.socket = lambda *_args, **_kwargs: ReplySock(memory_packet(0xC3A1, b"\x01\x02"))
        try:
            read_core_memory(0xC3A0, 2)
        except ConnectionError:
            pass
        else:
            raise AssertionError("mismatched address was accepted")
    finally:
        socket.socket = real_socket
