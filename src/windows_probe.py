"""Isolated Windows IPv4 echo sender for attribution validation."""

import ctypes
import os
import sys
from ipaddress import IPv4Address

from config import CONFIG
from models import PingResult
from probe_attribution import TOKEN_SIZE


_DWORD = ctypes.c_uint32
_POINTER = ctypes.c_void_p
_INVALID_HANDLE = _POINTER(-1).value
_IP_SUCCESS = 0
_NO_ECHO = {11002, 11003, 11004, 11005, 11009, 11010, 11013, 11014}


def _ip_address(address):
    return int.from_bytes(IPv4Address(address).packed, sys.byteorder)


class WindowsEchoSender:
    def __init__(self):
        if os.name != "nt":
            raise OSError("Windows IP Helper is required for tagged echo probes.")
        self._api = ctypes.WinDLL("iphlpapi.dll", use_last_error=True)
        self._api.IcmpCreateFile.argtypes = []
        self._api.IcmpCreateFile.restype = _POINTER
        self._api.IcmpCloseHandle.argtypes = [_POINTER]
        self._api.IcmpCloseHandle.restype = ctypes.c_int
        self._api.IcmpSendEcho2Ex.argtypes = [
            _POINTER, _POINTER, _POINTER, _POINTER, _DWORD, _DWORD,
            _POINTER, ctypes.c_uint16, _POINTER, _POINTER, _DWORD, _DWORD,
        ]
        self._api.IcmpSendEcho2Ex.restype = _DWORD

    def _open_handle(self):
        handle = self._api.IcmpCreateFile()
        if handle in (None, _INVALID_HANDLE):
            raise ctypes.WinError(ctypes.get_last_error())
        return handle

    def _close_handle(self, handle):
        if not self._api.IcmpCloseHandle(handle):
            raise ctypes.WinError(ctypes.get_last_error())

    def send(self, registry, adapter_id, source, target,
             timeout_ms=CONFIG.discovery.ping_timeout_ms):
        if not isinstance(timeout_ms, int) or not 1 <= timeout_ms <= 0xFFFFFFFF:
            raise ValueError("Timeout must be a positive Win32 DWORD in milliseconds.")
        source_address = _ip_address(source)
        target_address = _ip_address(target)
        target = str(IPv4Address(target))
        handle = self._open_handle()
        try:
            # Leave time for the capture callback to process a reply.
            token = registry.register(adapter_id, source, target, timeout_ms / 1000 + 1)
            if token is None:
                raise RuntimeError("Probe registry is full.")

            request = ctypes.create_string_buffer(token, TOKEN_SIZE)
            # Space for one reply, its data, ICMP errors, and IO_STATUS_BLOCK.
            reply = ctypes.create_string_buffer(256 + TOKEN_SIZE)
            count = self._api.IcmpSendEcho2Ex(
                handle, None, None, None, source_address, target_address,
                request, TOKEN_SIZE, None, reply, len(reply), timeout_ms,
            )
            if not count:
                error = ctypes.get_last_error()
                if error in _NO_ECHO:
                    return PingResult(ip=target, responsive=False)
                raise ctypes.WinError(error)

            # Address, Status and RoundTripTime are the first three DWORDs
            # of both documented response layouts.
            address, status, rtt = (_DWORD * 3).from_buffer(reply)
            if status == _IP_SUCCESS and address == target_address:
                return PingResult(ip=target, responsive=True, latency_ms=float(rtt))
            return PingResult(ip=target, responsive=False)
        finally:
            self._close_handle(handle)
