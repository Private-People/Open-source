#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bot.py — minimal-RAM Minecraft offline-mode swarm bot.  v23

v30 fixes
  * adds all bots first before chat-spam
    usage:
    
    python bot.py --server "server.example.com" --name bot --bots 1 --v 26.3 --debug
    python bot.py --server "server.example.com" --name bot --bots 10 --v 26.3
    python bot.py --server "mawwrr.aternos.me" --name lo34l2 --v 26.3 --proto 777 --delay 0.5 --chat "Team PrP has hacked this server!" --chat-enable --bots 5 --chat-gap 0.2
    help:
    python bot.py --help
    python.py --help
"""


from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import re
import socket
import struct
import sys
import time
import uuid
import zlib

VERSION_STR = "v30"
MAX_BOTS = 100
MAX_FRAME = 2 * 1024 * 1024
PROTO_PROBE_DELAY = 10.0
MAX_PROTOCOL_PROBE = 850
STATE_FILE_DEFAULT = "bot_state.json"

# ==========================================================================
#  Version tables
# ==========================================================================

VERSION_TO_PROTOCOL = {
    "1.8": 47, "1.8.1": 47, "1.8.2": 47, "1.8.3": 47, "1.8.4": 47,
    "1.8.5": 47, "1.8.6": 47, "1.8.7": 47, "1.8.8": 47, "1.8.9": 47,
    "1.9": 107, "1.9.1": 108, "1.9.2": 109, "1.9.3": 110, "1.9.4": 110,
    "1.10": 210, "1.10.1": 210, "1.10.2": 210,
    "1.11": 315, "1.11.1": 316, "1.11.2": 316,
    "1.12": 335, "1.12.1": 338, "1.12.2": 340,
    "1.13": 393, "1.13.1": 401, "1.13.2": 404,
    "1.14": 477, "1.14.1": 480, "1.14.2": 485, "1.14.3": 490, "1.14.4": 498,
    "1.15": 573, "1.15.1": 575, "1.15.2": 578,
    "1.16": 735, "1.16.1": 736, "1.16.2": 751, "1.16.3": 753,
    "1.16.4": 754, "1.16.5": 754,
    "1.17": 755, "1.17.1": 756,
    "1.18": 757, "1.18.1": 757, "1.18.2": 758,
    "1.19": 759, "1.19.1": 760, "1.19.2": 760,
    "1.19.3": 761, "1.19.4": 762,
    "1.20": 763, "1.20.1": 763,
    "1.20.2": 764, "1.20.3": 765, "1.20.4": 765,
    "1.20.5": 766, "1.20.6": 766,
    "1.21": 767, "1.21.1": 767,
    "1.21.2": 768, "1.21.3": 768,
    "1.21.4": 769,
    "1.21.5": 770,
    "1.21.6": 771, "1.21.7": 771, "1.21.8": 771,
    # 26.3 = 777 VERIFIED against mawwrr.aternos.me / nibblefish.aternos.host
    "26.1": 775, "26.2": 776, "26.3": 777, "26.4": 778,
}

# (keepalive c2s, keepalive s2c, disconnect s2c,
#  position c2s, pos+look c2s, pos+look s2c)
# 767+ rows are from Mojang's own packets report (server jar --reports);
# 47-764 kept from the original table.
PLAY_STATE_IDS = {
    47:  (0x00, 0x00, 0x40, 0x04, 0x06, 0x08),
    107: (0x0B, 0x1F, 0x1A, 0x0D, 0x0E, 0x2E),
    335: (0x0B, 0x1F, 0x1A, 0x0D, 0x0E, 0x2E),
    393: (0x0E, 0x21, 0x1C, 0x10, 0x11, 0x30),
    477: (0x0F, 0x21, 0x1D, 0x11, 0x12, 0x31),
    573: (0x10, 0x22, 0x1E, 0x12, 0x13, 0x32),
    735: (0x10, 0x21, 0x1A, 0x12, 0x13, 0x36),
    759: (0x11, 0x23, 0x17, 0x13, 0x14, 0x3C),
    764: (0x15, 0x24, 0x1B, 0x17, 0x18, 0x3F),
    # 1.20.5/1.20.6 — not covered by the report fixtures; uses 1.21's ids
    766: (0x18, 0x26, 0x1D, 0x1A, 0x1B, 0x40),
    767: (0x18, 0x26, 0x1D, 0x1A, 0x1B, 0x40),   # 1.21 / 1.21.1
    768: (0x1A, 0x27, 0x1D, 0x1C, 0x1D, 0x42),   # 1.21.2 / 1.21.3
    769: (0x1A, 0x27, 0x1D, 0x1C, 0x1D, 0x42),   # 1.21.4
    770: (0x1A, 0x26, 0x1C, 0x1C, 0x1D, 0x41),   # 1.21.5
    771: (0x1B, 0x26, 0x1C, 0x1D, 0x1E, 0x41),   # 1.21.6
    772: (0x1B, 0x26, 0x1C, 0x1D, 0x1E, 0x41),   # 1.21.7 / 1.21.8
    773: (0x1B, 0x2B, 0x20, 0x1D, 0x1E, 0x46),   # 1.21.9 / 1.21.10
    774: (0x1B, 0x2B, 0x20, 0x1D, 0x1E, 0x46),   # 1.21.11
    775: (0x1C, 0x2C, 0x20, 0x1E, 0x1F, 0x48),   # 26.1
    776: (0x1C, 0x2C, 0x20, 0x1E, 0x1F, 0x48),   # 26.2
    777: (0x1C, 0x2D, 0x20, 0x1E, 0x1F, 0x49),   # 26.3
}

# serverbound "client tick end" — empty packet sent every client tick (768+)
CLIENT_TICK_END = {
    768: 0x0B, 769: 0x0B, 770: 0x0B, 771: 0x0C, 772: 0x0C, 773: 0x0C,
    774: 0x0C, 775: 0x0D, 776: 0x0D, 777: 0x0D,
}

# serverbound "player loaded" — empty packet sent once after world load (769+)
PLAYER_LOADED = {
    769: 0x2A, 770: 0x2A, 771: 0x2B, 772: 0x2B, 773: 0x2B, 774: 0x2B,
    775: 0x2C, 776: 0x2C, 777: 0x2C,
}


def client_tick_end_for(protocol: int):
    best = None
    for k in CLIENT_TICK_END:
        if k <= protocol and (best is None or k > best):
            best = k
    return CLIENT_TICK_END.get(best)


def player_loaded_for(protocol: int):
    best = None
    for k in PLAYER_LOADED:
        if k <= protocol and (best is None or k > best):
            best = k
    return PLAYER_LOADED.get(best)

# serverbound play "chat command" — bare command string, no signature fields
CHAT_COMMAND_IDS = {
    767: 0x04, 768: 0x05, 769: 0x05, 770: 0x05,
    771: 0x06, 772: 0x06, 773: 0x06, 774: 0x06,
    775: 0x07, 776: 0x07, 777: 0x07,
}


def chat_command_id_for(protocol: int) -> int:
    best = None
    for k in CHAT_COMMAND_IDS:
        if k <= protocol and (best is None or k > best):
            best = k
    return CHAT_COMMAND_IDS.get(best, 0x05)


# serverbound play "chat message" — best effort, override with --chat-id
CHAT_IDS = {
    47: 0x01, 107: 0x02, 335: 0x02, 393: 0x02, 477: 0x03, 578: 0x03,
    758: 0x03, 759: 0x04, 760: 0x05, 764: 0x05, 766: 0x06, 767: 0x06,
    768: 0x07, 769: 0x07, 770: 0x07, 771: 0x08, 772: 0x08, 773: 0x08,
    774: 0x08, 775: 0x09, 776: 0x09, 777: 0x09,
}

# English text for the disconnect translate-keys we care about
TRANSLATE_TEXT = {
    "multiplayer.disconnect.kicked": "Kicked by an operator",
    "multiplayer.disconnect.ban": "Banned",
    "multiplayer.disconnect.not_whitelisted":
        "You are not whitelisted on this server!",
    "multiplayer.disconnect.duplicate_login":
        "You are already connected to this server!",
    "multiplayer.disconnect.server_full": "The server is full!",
    "multiplayer.disconnect.outdated_client":
        "Outdated client! Please use {}",
    "multiplayer.disconnect.outdated_server":
        "Outdated server! I'm still on {}",
    "multiplayer.disconnect.timeout": "Timed out",
    "multiplayer.disconnect.server_shutdown": "Server closed",
    "multiplayer.disconnect.spam": "Kicked for spamming",
    "multiplayer.disconnect.invalid_packet": "Invalid packet",
    "multiplayer.disconnect.chat_validation_failed": "Chat validation error",
    "multiplayer.disconnect.illegal_characters":
        "Invalid characters in username",
    "multiplayer.disconnect.unverified_username":
        "Failed to verify username!",
}

# ==========================================================================
#  VarInt / string primitives
# ==========================================================================

_VARINT_CACHE = tuple(bytes([i]) for i in range(128))


def pack_varint(value: int) -> bytes:
    if 0 <= value < 128:
        return _VARINT_CACHE[value]
    if value < 0:
        value &= 0xFFFFFFFF
    out = bytearray()
    while True:
        b = value & 0x7F
        value >>= 7
        if value:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def read_varint(buf, offset=0):
    result = 0
    shift = 0
    i = offset
    n = len(buf)
    while True:
        if i >= n:
            return None, offset
        b = buf[i]
        i += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            if result & 0x80000000:
                result -= 0x100000000
            return result, i
        shift += 7
        if shift > 35:
            raise ValueError("varint too big")


def pack_string(s: str) -> bytes:
    b = s.encode("utf-8")
    return pack_varint(len(b)) + b


def read_string(buf, offset=0):
    n, off = read_varint(buf, offset)
    if n is None or n < 0:
        return None, offset
    end = off + n
    if end > len(buf):
        return None, offset
    return buf[off:end].decode("utf-8", "replace"), end


# ==========================================================================
#  Structs
# ==========================================================================

_POS_STRUCT = struct.Struct(">dddffB")
_PORT_STRUCT = struct.Struct(">H")

_COLOR_RE = re.compile(r"\u00a7[0-9a-fk-or]", re.IGNORECASE)
_ASCII_RE = re.compile(rb"[\x20-\x7e]{3,}")


def strip_colors(s: str) -> str:
    return _COLOR_RE.sub("", s)


def printable_runs(data: bytes, limit: int = 200) -> str:
    out = []
    total = 0
    for m in _ASCII_RE.finditer(data):
        piece = m.group(0).decode("ascii", "replace")
        out.append(piece)
        total += len(piece)
        if total >= limit:
            break
    return " ".join(out)[:limit]


# ==========================================================================
#  Chat components (JSON *or* network NBT)
# ==========================================================================

def flatten_chat(node) -> str:
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, (list, tuple)):
        return "".join(flatten_chat(x) for x in node)
    if isinstance(node, dict):
        bits = []
        args = node.get("with")
        arg_texts = [flatten_chat(a) for a in args] if isinstance(args, list) \
            else []
        if "text" in node:
            bits.append(str(node["text"]))
        elif "translate" in node:
            key = str(node["translate"])
            tmpl = TRANSLATE_TEXT.get(key)
            if tmpl is None:
                bits.append(key)
                if arg_texts:
                    bits.append(" " + " ".join(arg_texts))
            elif "{}" in tmpl and arg_texts:
                try:
                    bits.append(tmpl.format(*arg_texts))
                except Exception:
                    bits.append(tmpl.replace("{}", " ".join(arg_texts)))
            else:
                bits.append(tmpl)
                if arg_texts:
                    bits.append(" " + " ".join(arg_texts))
        if "extra" in node:
            bits.append(flatten_chat(node["extra"]))
        return "".join(bits)
    return str(node)


# --- network NBT (1.20.2+: varint lengths for strings/ints) --------------

def _nbt_value(tag, buf, pos):
    if tag == 1:                                     # byte
        v = buf[pos]
        return (v - 256 if v > 127 else v), pos + 1
    if tag == 2:                                     # short
        return struct.unpack_from(">h", buf, pos)[0], pos + 2
    if tag == 3:                                     # int (varint)
        v, p = read_varint(buf, pos)
        if v is None:
            raise ValueError("nbt int")
        return v, p
    if tag == 4:                                     # long (varint)
        v, p = read_varint(buf, pos)
        if v is None:
            raise ValueError("nbt long")
        return v, p
    if tag == 5:                                     # float
        return struct.unpack_from(">f", buf, pos)[0], pos + 4
    if tag == 6:                                     # double
        return struct.unpack_from(">d", buf, pos)[0], pos + 8
    if tag == 7:                                     # byte array
        n, p = read_varint(buf, pos)
        if n is None or n < 0:
            raise ValueError("nbt byte array")
        return bytes(buf[p:p + n]), p + n
    if tag == 8:                                     # string
        n, p = read_varint(buf, pos)
        if n is None or n < 0:
            raise ValueError("nbt string")
        if p + n > len(buf):
            raise ValueError("nbt string overrun")
        return bytes(buf[p:p + n]).decode("utf-8", "replace"), p + n
    if tag == 9:                                     # list
        etype = buf[pos]
        p = pos + 1
        n, p = read_varint(buf, p)
        if n is None or n < 0:
            raise ValueError("nbt list")
        out = []
        for _ in range(min(n, 256)):
            v, p = _nbt_value(etype, buf, p)
            out.append(v)
        return out, p
    if tag == 10:                                    # compound (no name read)
        out = {}
        while True:
            t = buf[pos]
            pos += 1
            if t == 0:
                break
            name, pos = _nbt_value(8, buf, pos)
            v, pos = _nbt_value(t, buf, pos)
            out[name] = v
        return out, pos
    if tag == 11:                                    # int array
        n, p = read_varint(buf, pos)
        if n is None or n < 0:
            raise ValueError("nbt int array")
        out = []
        for _ in range(min(n, 256)):
            v, p = read_varint(buf, p)
            if v is None:
                raise ValueError("nbt int array")
            out.append(v)
        return out, p
    if tag == 12:                                    # long array
        n, p = read_varint(buf, pos)
        if n is None or n < 0:
            raise ValueError("nbt long array")
        out = []
        for _ in range(min(n, 256)):
            v, p = read_varint(buf, p)
            if v is None:
                raise ValueError("nbt long array")
            out.append(v)
        return out, p
    raise ValueError(f"nbt tag {tag}")


def nbt_root(payload: bytes):
    """Parse a root NBT tag laid out as  <type> <name> <value>."""
    tag = payload[0]
    if tag not in (8, 9, 10):
        raise ValueError("not a component root")
    _name, pos = _nbt_value(8, payload, 1)        # the root NAME
    value, _ = _nbt_value(tag, payload, pos)
    return value


def decode_component_strict(payload: bytes) -> str:
    """Only returns text when the payload is *clearly* a text component.

    Used for the "what did the server actually say" scan, so it must never
    guess -- an empty string is the answer for anything ambiguous.
    """
    if not payload:
        return ""
    if payload[0] in (8, 9, 10):
        try:
            node = nbt_root(payload)
            if isinstance(node, str):
                try:
                    node = json.loads(node)
                except Exception:
                    pass
            return strip_colors(flatten_chat(node)).strip()
        except Exception:
            return ""
    n, off = read_varint(payload, 0)
    if n is None or n <= 0:
        return ""
    raw = payload[off:off + n]
    if len(raw) != n:
        return ""
    try:
        s = raw.decode("utf-8")
    except Exception:
        return ""
    if s[:1] in ("{", '"'):
        try:
            node = json.loads(s)
            return strip_colors(flatten_chat(node)).strip()
        except Exception:
            return ""
    return ""


def decode_component(payload: bytes) -> str:
    """Kick reason / chat component: NBT, JSON string, or raw bytes."""
    strict = decode_component_strict(payload)
    if strict:
        return strict
    s, _ = read_string(payload, 0)
    if s is not None:
        txt = strip_colors(s).strip()
        if txt and txt.isprintable():
            return txt
    return printable_runs(payload)


# ==========================================================================
#  Kick-message classifiers
# ==========================================================================

RESOLVE_RE = re.compile(
    r"([A-Za-z0-9][A-Za-z0-9.-]*\.aternos\.(?:host|me))(?::(\d{1,5}))")
HOSTPORT_RE = re.compile(
    r"([A-Za-z0-9][A-Za-z0-9.-]*\.[A-Za-z]{2,}):(\d{1,5})")
CASE_KICK_RE = re.compile(
    r"join using username\s+([A-Za-z0-9_]{1,16}),\s*not\s+[A-Za-z0-9_]{1,16}",
    re.IGNORECASE)
ALREADY_CONN_RE = re.compile(
    r"already connected|duplicate_login|logged in from another", re.IGNORECASE)
OFFLINE_RE = re.compile(r"server is offline|server closed", re.IGNORECASE)
OUTDATED_RE = re.compile(r"Outdated client!?\s*Please use\s+([0-9A-Za-z._-]+)",
                         re.IGNORECASE)
OUTDATED_SERVER_RE = re.compile(
    r"Outdated server!?\s*I'?m still on\s+([0-9A-Za-z._-]+)", re.IGNORECASE)
THROTTLED_RE = re.compile(r"Connection throttled", re.IGNORECASE)
WHITELIST_RE = re.compile(r"not whitelisted|not white-listed", re.IGNORECASE)
CHAT_BAD_RE = re.compile(r"chat|signature|packet|protocol|invalid|malformed",
                         re.IGNORECASE)


# ==========================================================================
#  Packet framing
# ==========================================================================

class Framing:
    __slots__ = ("compression", "threshold", "interesting")

    def __init__(self):
        self.compression = False
        self.threshold = 0
        self.interesting = None

    def enable(self, threshold: int):
        self.compression = True
        self.threshold = max(0, threshold)

    def wrap(self, pid: int, payload: bytes = b"") -> bytes:
        body = pack_varint(pid) + payload
        if self.compression:
            if len(body) >= self.threshold:
                inner = pack_varint(len(body)) + zlib.compress(body)
            else:
                inner = b"\x00" + body
        else:
            inner = body
        return pack_varint(len(inner)) + inner

    def unwrap(self, frame: bytes):
        if self.compression:
            dlen, off = read_varint(frame, 0)
            if dlen is None:
                raise ValueError("truncated frame")
            if dlen:
                # a big compressed frame we don't care about (chunks, the
                # command tree): peek the id out of 16 inflated bytes and
                # drop the rest, so the event loop never inflates it
                if self.interesting is not None and len(frame) > 2048:
                    try:
                        head = zlib.decompressobj().decompress(frame[off:], 16)
                        pid, _ = read_varint(head, 0)
                        if pid is not None and pid not in self.interesting:
                            return pid, None
                    except Exception:
                        pass
                body = zlib.decompress(frame[off:])
                if len(body) != dlen:
                    raise ValueError("decompressed length mismatch")
            else:
                body = frame[off:]
        else:
            body = frame
        pid, off = read_varint(body, 0)
        if pid is None:
            raise ValueError("no packet id")
        return pid, body[off:]


# ==========================================================================
#  Modern sync-position codec (protocol >= 768, 1.21.2+)
# ==========================================================================
# Wire (all versions 768-777): teleportId varint FIRST, then x,y,z +
# dx,dy,dz (6 doubles), yaw,pitch (floats), relatives as a u32 bitfield
# (bit0 x, bit1 y, bit2 z, bit3 yaw, bit4 pitch, bit5 dx ...).
# In 26.2+ (protocol >= 776) accept_teleportation additionally carries
# the resolved x,y,z + yaw,pitch after the id — sending only the id makes
# the server read NaN coordinates and kick with
# "Invalid move player packet received" ~1s after joining.
_MODERN_POS = struct.Struct(">ddddddff")


def _plausible_sync(x, y, z, yaw, pitch):
    for v in (x, y, z, yaw, pitch):
        if v != v:                       # NaN
            return False
        if abs(v) > 3.0e7:               # absurd coordinate
            return False
    return -90.5 <= pitch <= 90.5


def parse_sync_pos_modern(payload: bytes):
    """Returns (teleport_id, x, y, z, yaw, pitch, rel_flags) or None."""
    tid, off = read_varint(payload, 0)
    if tid is None or not (0 <= tid < (1 << 31)):
        return None
    if off + 60 > len(payload):
        return None
    try:
        x, y, z, _dx, _dy, _dz, yaw, pitch = _MODERN_POS.unpack_from(
            payload, off)
    except struct.error:
        return None
    if not _plausible_sync(x, y, z, yaw, pitch):
        return None
    try:
        rels, = struct.unpack_from(">I", payload, off + 56)
    except struct.error:
        rels = 0
    return (tid, x, y, z, yaw, pitch, rels)


def _apply_relatives(cur_x, cur_y, cur_z, cur_yaw, cur_pitch,
                     x, y, z, yaw, pitch, rels):
    if rels & 0x01:
        x += cur_x
    if rels & 0x02:
        y += cur_y
    if rels & 0x04:
        z += cur_z
    if rels & 0x08:
        yaw += cur_yaw
    if rels & 0x10:
        pitch += cur_pitch
    return x, y, z, yaw, pitch


# ==========================================================================
#  Per-protocol state tables
# ==========================================================================

def play_ids_for(protocol: int):
    best = None
    for k in PLAY_STATE_IDS:
        if k <= protocol and (best is None or k > best):
            best = k
    if best is None:
        best = 47
    return PLAY_STATE_IDS[best]


def chat_id_for(protocol: int) -> int:
    best = None
    for k in CHAT_IDS:
        if k <= protocol and (best is None or k > best):
            best = k
    return CHAT_IDS[best] if best is not None else 0x01


def config_ids_for(protocol: int):
    """serverbound/clientbound configuration-state packet ids."""
    if protocol < 764:
        return None, None
    if protocol <= 765:
        c2s = {
            "client_info": 0x00, "plugin": 0x01, "finish": 0x02,
            "keepalive": 0x03, "pong": 0x04, "resource_pack": 0x05,
        }
        s2c = {
            "plugin": 0x00, "disconnect": 0x01, "finish": 0x02,
            "keepalive": 0x03, "ping": 0x04, "registry": 0x05,
            "remove_pack": 0x06, "add_pack": 0x07,
            "feature_flags": 0x08, "tags": 0x09,
        }
    elif protocol <= 768:
        c2s = {
            "client_info": 0x00, "cookie": 0x01, "plugin": 0x02,
            "finish": 0x03, "keepalive": 0x04, "pong": 0x05,
            "resource_pack": 0x06, "known_packs": 0x07,
        }
        s2c = {
            "cookie_request": 0x00, "plugin": 0x01, "disconnect": 0x02,
            "finish": 0x03, "keepalive": 0x04, "ping": 0x05,
            "reset_chat": 0x06,
            "registry": 0x07, "remove_pack": 0x08, "add_pack": 0x09,
            "store_cookie": 0x0A, "transfer": 0x0B,
            "feature_flags": 0x0C, "tags": 0x0D,
            "known_packs": 0x0E,
        }
    elif protocol <= 776:
        c2s = {
            "client_info": 0x00, "cookie": 0x01, "plugin": 0x02,
            "finish": 0x03, "keepalive": 0x04, "pong": 0x05,
            "resource_pack": 0x06, "known_packs": 0x07,
        }
        s2c = {
            "cookie_request": 0x00, "plugin": 0x01, "disconnect": 0x02,
            "finish": 0x03, "keepalive": 0x04, "ping": 0x05,
            "reset_chat": 0x06,
            "registry": 0x07, "remove_pack": 0x08, "add_pack": 0x09,
            "store_cookie": 0x0A, "transfer": 0x0B,
            "feature_flags": 0x0C, "tags": 0x0D, "known_packs": 0x0E,
        }
    else:   # 26.3+ (777) — Mojang report: known_packs at 0x0F
        c2s = {
            "client_info": 0x00, "cookie": 0x01, "plugin": 0x02,
            "finish": 0x03, "keepalive": 0x04, "pong": 0x05,
            "resource_pack": 0x06, "known_packs": 0x07,
        }
        s2c = {
            "cookie_request": 0x00, "plugin": 0x01, "disconnect": 0x02,
            "finish": 0x03, "keepalive": 0x04, "ping": 0x05,
            "reset_chat": 0x06,
            "registry": 0x07, "remove_pack": 0x08, "add_pack": 0x09,
            "store_cookie": 0x0B, "transfer": 0x0C,
            "feature_flags": 0x0D, "tags": 0x0E,
            "known_packs": 0x0F,
        }
    return c2s, s2c


def login_start_payload(name: str, protocol: int) -> bytes:
    out = pack_string(name)
    if protocol <= 573:
        return out
    if protocol <= 758:
        return out + b"\x00"
    if protocol <= 760:
        return out + b"\x00\x00"
    if protocol <= 763:
        return out + b"\x00"
    uid = uuid.uuid3(uuid.NAMESPACE_DNS, "OfflinePlayer:" + name)
    return out + uid.bytes


def client_info_payload(protocol: int, view_distance: int = 6) -> bytes:
    vd = max(2, min(32, view_distance))
    out = pack_string("en_us")
    out += bytes([vd])
    out += pack_varint(0)      # chat: full
    out += b"\x01"             # chat colors
    out += b"\x7f"             # skin parts
    out += pack_varint(1)      # main hand: right
    out += b"\x00"             # text filtering: off
    out += b"\x01"             # allow server listings
    if protocol >= 768:
        out += b"\x00"         # particle status
    return out


# unsigned chat for 1.19.1+ / 26.x — verified against a native-777 client:
# message + timestamp + salt + absent-signature + message-count + 20-bit
# fixed bitset acknowledgement (3 bytes) + checksum byte
# (an unsigned 0 checksum is written as 1).
def chat_payload(protocol: int, text: str, fmt: str = "auto") -> bytes:
    mode = fmt
    if mode == "auto":
        mode = "text" if protocol <= 758 else "modern"
    body = pack_string(text)
    if mode == "text":
        return body
    ts = int(time.time() * 1000) & 0x7FFFFFFFFFFFFFFF
    salt = 0
    body += struct.pack(">q", ts)
    body += struct.pack(">q", salt)
    body += b"\x00"                                  # signature: absent
    if mode == "plain":
        return body
    body += pack_varint(0)                           # message count
    body += b"\x00\x00\x00"                        # acknowledged: 20-bit bitset
    body += b"\x01"                                  # checksum (0 encodes as 1)
    return body


CHAT_MAX_CHARS = 240          # keep every chunk well under the 256 limit


def load_file_chat_lines(path: str):
    """Read a file for chat-printing: splitlines, split long lines into
    <=240-char chunks, blank lines become a single space (vanilla rejects
    empty chat messages). Returns the list of chunks."""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        raw = fh.read().splitlines()
    out = []
    for ln in raw:
        ln = ln.rstrip("\r\n")
        if not ln:
            out.append(" ")
            continue
        while len(ln) > CHAT_MAX_CHARS:
            out.append(ln[:CHAT_MAX_CHARS])
            ln = ln[CHAT_MAX_CHARS:]
        out.append(ln)
    return out


# ==========================================================================
#  Server List Ping
# ==========================================================================

async def status_ping(host: str, port: int, timeout: float = 8.0):
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout)
    except Exception:
        return None
    try:
        hs = (pack_varint(47) + pack_string(host) +
              _PORT_STRUCT.pack(port & 0xFFFF) + pack_varint(1))
        body = pack_varint(0) + hs
        writer.write(pack_varint(len(body)) + body)
        writer.write(b"\x01\x00")
        await writer.drain()

        buf = bytearray()
        deadline = time.monotonic() + timeout
        frame = None
        while frame is None:
            length, off = read_varint(buf, 0)
            if length is not None:
                if length < 0 or length > MAX_FRAME:
                    return None
                if len(buf) >= off + length:
                    frame = bytes(buf[off:off + length])
                    break
            left = deadline - time.monotonic()
            if left <= 0:
                return None
            chunk = await asyncio.wait_for(reader.read(8192), left)
            if not chunk:
                return None
            buf.extend(chunk)

        pid, off = read_varint(frame, 0)
        if pid != 0:
            return None
        raw, _ = read_string(frame, off)
        if raw is None:
            return None
        return json.loads(raw)
    except Exception:
        return None
    finally:
        try:
            writer.close()
        except Exception:
            pass


# ==========================================================================
#  Shared swarm state  +  persistence
# ==========================================================================

class Swarm:
    __slots__ = ("direct", "confirmed_protocol", "_next_connect", "min_interval",
                 "chat_text", "chat_interval", "chat_gap", "last_chat",
                 "chat_disabled", "chat_id", "chat_format",
                 "teleport_layout", "tele_attempts", "troll",
                 "persist_enabled", "state_file", "state",
                 "file_mode", "file_lines", "file_pos", "file_lock",
                 "expected_bots", "joined_bots", "all_joined")

    def __init__(self, min_interval: float = 5.0, chat: str = "",
                 chat_interval: float = 30.0, chat_gap: float = 1.5,
                 chat_id=None, chat_format: str = "auto",
                 teleport_layout: str = "auto", troll: bool = False,
                 persist: bool = True, state_file: str = STATE_FILE_DEFAULT):
        self.direct = None
        self.confirmed_protocol = None
        self._next_connect = 0.0
        self.min_interval = max(0.0, float(min_interval))
        self.chat_text = chat or ""
        self.chat_interval = max(0.3, float(chat_interval))
        self.chat_gap = max(0.0, float(chat_gap))
        self.last_chat = 0.0
        self.chat_disabled = False
        self.chat_id = chat_id
        self.chat_format = chat_format
        # "front" = teleport id first, "tail" = teleport id at offset 33,
        # None = decide per packet by length
        self.teleport_layout = None if teleport_layout == "auto" \
            else teleport_layout
        self.tele_attempts = 0
        self.troll = bool(troll)
        self.file_mode = False
        self.file_lines = []
        self.file_pos = 0
        self.file_lock = asyncio.Lock()
        self.expected_bots = 1
        self.joined_bots = 0
        self.all_joined = asyncio.Event()

        self.persist_enabled = bool(persist)
        self.state_file = state_file
        self.state = {
            "version": VERSION_STR,
            "direct": None,          # [host, port]  Aternos/connect proxy
            "protocol": None,        # last confirmed protocol
            "teleport_layout": None, # "front" / "tail"
            "chat_id": chat_id,
            "chat_format": chat_format,
            "chat_disabled": False,
            "names": [],             # names we've tried
            "hosts": {},             # per-host: last_kick, teleport_layout
        }
        if self.persist_enabled:
            self._load_state()
            # apply persisted settings
            if self.state.get("direct"):
                self.direct = tuple(self.state["direct"])
            if self.state.get("teleport_layout"):
                self.teleport_layout = self.state["teleport_layout"]
            if self.state.get("chat_disabled"):
                self.chat_disabled = True
            if self.state.get("chat_id") is not None:
                self.chat_id = self.state["chat_id"]
            if self.state.get("chat_format"):
                self.chat_format = self.state["chat_format"]
            if self.state.get("protocol") is not None:
                self.confirmed_protocol = int(self.state["protocol"])

    # ---- persistence -------------------------------------------------- #
    def _load_state(self):
        try:
            with open(self.state_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for k in list(self.state.keys()):
                    if k in data:
                        self.state[k] = data[k]
        except FileNotFoundError:
            pass
        except Exception:
            pass

    def persist(self):
        if not self.persist_enabled:
            return
        try:
            self.state["direct"] = list(self.direct) if self.direct else None
            self.state["teleport_layout"] = self.teleport_layout
            self.state["chat_id"] = self.chat_id
            self.state["chat_format"] = self.chat_format
            self.state["chat_disabled"] = self.chat_disabled
            self.state["protocol"] = self.confirmed_protocol
            tmp = self.state_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=2)
            os.replace(tmp, self.state_file)
        except Exception:
            pass

    def remember_host(self, key: str, **kw):
        hosts = self.state.setdefault("hosts", {})
        entry = hosts.get(key, {})
        entry.update(kw)
        hosts[key] = entry

    # ---- connection pacing -------------------------------------------- #
    async def acquire_slot(self):
        """One connection per min_interval, atomic within one loop tick.

        Jitter is upward only so we never dip under the server's per-IP
        connection-throttle window.
        """
        while True:
            now = time.monotonic()
            if now >= self._next_connect:
                self._next_connect = now + self.min_interval * \
                    random.uniform(1.0, 1.12)
                return
            await asyncio.sleep(self._next_connect - now)

    def push_back(self, seconds: float):
        target = time.monotonic() + seconds
        if target > self._next_connect:
            self._next_connect = target

    async def chat_slot(self):
        """Global gap between any two chat lines, across all bots."""
        while True:
            now = time.monotonic()
            if now >= self.last_chat + self.chat_gap:
                self.last_chat = now
                return
            await asyncio.sleep(self.last_chat + self.chat_gap - now)


# ==========================================================================
#  Troll messages
# ==========================================================================

TROLL_MESSAGES = [
    "get rekt",
    "ez",
    "lol u mad?",
    "skill issue",
    "touch grass",
    "ratio",
    "cope",
    "seethe",
    "mald",
    "L + ratio + bozo",
    "cry about it",
    "not even close",
    "git gud",
    "imagine losing",
    "stay mad",
]

# ==========================================================================
#  Bot
# ==========================================================================

class Bot:
    CONNECT_TIMEOUT = 15.0
    LOGIN_TIMEOUT = 20.0
    CONFIG_TIMEOUT = 60.0
    SILENCE_TIMEOUT = 120.0
    FAST_RECONNECT = 2.0     # a kicked (in-play) bot comes straight back
    MIN_RECONNECT = 1.0      # backoff floor
    MAX_RECONNECT = 300.0    # backoff ceiling for never-connected bots
    REJOIN_JITTER = 1.1      # tight jitter so "fast" stays fast
    HEARTBEAT = 5.0          # stay-alive position broadcast

    __slots__ = (
        "host", "port", "name", "protocol", "play", "config_c2s", "config_s2c",
        "reader", "writer", "framing", "inbuf",
        "pos_x", "pos_y", "pos_z", "_yaw", "_pitch",
        "cached_direct", "swarm", "reconnect", "debug", "heartbeat",
        "already_hits", "offline_hits", "throttle_hits", "whitelist_hits",
        "_joined_at", "_delay", "ka_seen", "ka_alias", "eight_hits",
        "_chat_task", "_chat_logged", "_chat_at",
        "_tele_sent_at", "_tele_used", "recent", "_was_in_play",
        "_fail_streak", "_hb_task", "_tele_received", "_first_pos_sent",
        "_tick_task", "_player_loaded_sent",
    )

    def __init__(self, host, port, name, protocol,
                 swarm, reconnect=10.0, debug=False, heartbeat=HEARTBEAT):
        self.host = host
        self.port = port
        self.name = name
        self.protocol = protocol
        self.play = play_ids_for(protocol)
        self.config_c2s, self.config_s2c = config_ids_for(protocol)
        self.reader = None
        self.writer = None
        self.framing = Framing()
        self.inbuf = bytearray()
        self.pos_x = self.pos_y = self.pos_z = 0.0
        self._yaw = 0.0
        self._pitch = 0.0
        self.cached_direct = None
        self.swarm = swarm
        self.reconnect = max(1.0, float(reconnect))
        self.debug = debug
        self.heartbeat = max(1.0, float(heartbeat))
        self.already_hits = 0
        self.offline_hits = 0
        self.throttle_hits = 0
        self.whitelist_hits = 0
        self._joined_at = 0.0
        self._delay = self.reconnect
        self.ka_seen = False
        self.ka_alias = 0
        self.eight_hits = {}
        self._chat_task = None
        self._chat_logged = False
        self._chat_at = 0.0
        self._tele_sent_at = 0.0
        self._tele_used = None
        self.recent = []
        self._was_in_play = False
        self._fail_streak = 0
        self._hb_task = None
        self._tele_received = False
        self._first_pos_sent = False
        self._tick_task = None
        self._player_loaded_sent = False

    def log(self, msg: str):
        print(f"[{self.name}] {msg}", flush=True)

    def dbg(self, msg: str):
        if self.debug:
            print(f"[{self.name}] {msg}", flush=True)

    def _set_protocol(self, p: int):
        self.protocol = p
        self.play = play_ids_for(p)
        self.config_c2s, self.config_s2c = config_ids_for(p)

    # ---- reconnect scheduling ---------------------------------------- #
    def _note_connect_failure(self):
        """A *never-connected* failure — back off so we don't get banned."""
        self._fail_streak += 1

    def _backoff_delay(self) -> float:
        d = self.reconnect * (2 ** min(self._fail_streak, 5))
        return min(max(d, self.MIN_RECONNECT), self.MAX_RECONNECT)

    async def run(self):
        while True:
            self._was_in_play = False
            try:
                await self._attempt()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.log(f"error: {exc.__class__.__name__}: {exc}")
                self._note_connect_failure()

            # FAST reconnect if we were actually in play (got kicked);
            # otherwise use the (exponential) backoff for a bot that never
            # managed to connect.
            if self._was_in_play:
                delay = self.FAST_RECONNECT
            elif self._delay > 0:
                delay = self._delay
            else:
                delay = self._backoff_delay()
            self.dbg(f"next reconnect in {delay:.1f}s "
                     f"(was_in_play={self._was_in_play}, "
                     f"fails={self._fail_streak})")
            await asyncio.sleep(delay * random.uniform(0.9, self.REJOIN_JITTER))

    def _target(self):
        if self.cached_direct:
            return self.cached_direct
        if self.swarm and self.swarm.direct:
            return self.swarm.direct
        return self.host, self.port

    async def _attempt(self):
        host, port = self._target()
        self._delay = self.reconnect

        if self.swarm is not None:
            await self.swarm.acquire_slot()

        self.dbg(f"connect -> {host}:{port}  proto={self.protocol}")
        try:
            self.reader, self.writer = await asyncio.wait_for(
                asyncio.open_connection(host, port), self.CONNECT_TIMEOUT)
        except Exception as exc:
            self.log(f"connect failed: {exc.__class__.__name__}: {exc}")
            return

        try:
            sock = self.writer.get_extra_info("socket")
            if sock is not None:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass

        self.inbuf = bytearray()
        self.framing = Framing()
        self.pos_x = self.pos_y = self.pos_z = 0.0
        self._yaw = self._pitch = 0.0
        self.ka_seen = False
        self.ka_alias = 0
        self.eight_hits = {}
        self._tele_received = False
        self._first_pos_sent = False

        try:
            await self._handshake_and_login(host, port)
        finally:
            try:
                self.writer.close()
            except Exception:
                pass
            self.reader = None
            self.writer = None

    async def _send(self, pid: int, payload: bytes = b"") -> bool:
        try:
            self.writer.write(self.framing.wrap(pid, payload))
            await self.writer.drain()
            return True
        except Exception:
            return False

    def _extract_frame(self):
        if not self.inbuf:
            return None
        length, off = read_varint(self.inbuf, 0)
        if length is None:
            return None
        if length < 0 or length > MAX_FRAME:
            raise ValueError(f"frame length out of range: {length}")
        end = off + length
        if len(self.inbuf) < end:
            return None
        frame = bytes(self.inbuf[off:end])
        del self.inbuf[:end]
        return frame

    async def _recv(self, timeout: float):
        deadline = time.monotonic() + timeout
        while True:
            frame = self._extract_frame()
            if frame is not None:
                return self.framing.unwrap(frame)
            left = deadline - time.monotonic()
            if left <= 0:
                return None
            try:
                chunk = await asyncio.wait_for(self.reader.read(65536), left)
            except asyncio.TimeoutError:
                return None
            if not chunk:
                raise ConnectionError("connection closed by peer")
            self.inbuf.extend(chunk)

    # ------------------------------------------------------------------ #
    async def _handshake_and_login(self, host: str, port: int):
        hs = (pack_varint(self.protocol)
              + pack_string(host)
              + _PORT_STRUCT.pack(port & 0xFFFF)
              + pack_varint(2))
        await self._send(0x00, hs)
        await self._send(0x00, login_start_payload(self.name, self.protocol))

        if not await self._login_phase():
            return
        if self.protocol >= 764:
            if not await self._config_phase():
                return
        await self._play_phase()

    async def _login_phase(self) -> bool:
        deadline = time.monotonic() + self.LOGIN_TIMEOUT
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                self.log("login timeout")
                return False
            try:
                pkt = await self._recv(left)
            except (ConnectionError, OSError) as exc:
                self.log(f"connection closed during login ({exc})")
                return False
            if pkt is None:
                self.log("login timeout")
                return False

            pid, payload = pkt
            self.dbg(f"<- login 0x{pid:02X}  {len(payload)} B")

            if pid == 0x00:
                self._on_disconnect(payload, "login")
                return False
            if pid == 0x02:
                break
            if pid == 0x03:
                threshold, _ = read_varint(payload, 0)
                if threshold is not None:
                    self.framing.enable(threshold)
                    self.dbg(f"compression threshold = {threshold}")
                continue
            if pid == 0x04:                       # login plugin request
                mid, _ = read_varint(payload, 0)
                if mid is not None:
                    await self._send(0x02, pack_varint(mid) + b"\x00")
                continue
            if pid == 0x05:                       # cookie request
                ident, _ = read_string(payload, 0)
                if ident is not None:
                    await self._send(0x04, pack_string(ident) + b"\x00")
                continue
            if pid == 0x01:
                self.log("server is online-mode (encryption requested) — "
                         "can't join")
                return False
            continue

        if self.protocol >= 764:
            if not await self._send(0x03, b""):
                return False
            if not await self._send(0x00, client_info_payload(self.protocol)):
                return False
        return True

    async def _config_phase(self) -> bool:
        c2s = self.config_c2s
        s2c = self.config_s2c
        deadline = time.monotonic() + self.CONFIG_TIMEOUT
        seen = []
        keepalives = 0

        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                self.log(f"configuration timeout — pids seen: {seen[-8:]}")
                return False
            try:
                pkt = await self._recv(left)
            except (ConnectionError, OSError) as exc:
                self.log(f"connection closed during configuration ({exc}) — "
                         f"pids seen: {seen[-8:]}")
                return False
            if pkt is None:
                self.log(f"configuration timeout — pids seen: {seen[-8:]}")
                return False

            pid, payload = pkt
            seen.append(f"0x{pid:02X}")
            self.dbg(f"<- config 0x{pid:02X}  {len(payload)} B  "
                     f"{payload[:24].hex()}")

            if pid == s2c["disconnect"]:
                self._on_disconnect(payload, "config", seen[-8:])
                return False

            if pid == s2c["finish"]:
                await self._send(c2s["finish"], b"")
                return True

            if pid == s2c["keepalive"]:
                keepalives += 1
                if keepalives == 5 and not self.debug:
                    self.log("stuck in configuration: server is alive "
                             "(keepalives) but we're not advancing — rerun "
                             "with --debug")
                await self._send(c2s["keepalive"], payload)
                continue

            if pid == s2c["ping"]:
                await self._send(c2s["pong"], payload)
                continue

            # 1.20.5+ cookie request during configuration — must answer or
            # the server hangs us in config (=> "joined then vanished")
            cr = s2c.get("cookie_request")
            if cr is not None and pid == cr:
                ident, _ = read_string(payload, 0)
                if ident is not None:
                    await self._send(c2s.get("cookie"),
                                     pack_string(ident) + b"\x00")
                continue

            kp = s2c.get("known_packs")
            if kp is not None and pid == kp:
                # echo the offered pack list back verbatim (same format
                # both directions) — telling vanilla we know no packs
                # can make it wait on us forever
                await self._send(c2s["known_packs"], payload)
                continue

            ap = s2c.get("add_pack")
            if ap is not None and pid == ap:
                if len(payload) >= 16:
                    await self._send(c2s["resource_pack"],
                                     payload[:16] + pack_varint(1))
                continue

            continue

    # ------------------------------------------------------------------ #
    async def _play_phase(self):
        ka_c2s, ka_s2c, disc_s2c, _pos_c2s, pos_look_c2s, pos_look_s2c = self.play
        self.log(f"joined {self.host}:{self.port} (proto {self.protocol})")
        self.already_hits = 0
        self.offline_hits = 0
        self.throttle_hits = 0
        self.whitelist_hits = 0
        self._delay = self.reconnect
        self._joined_at = time.monotonic()
        sw0 = self.swarm
        if sw0 is not None:
            sw0.joined_bots += 1
            if sw0.expected_bots and sw0.joined_bots >= sw0.expected_bots:
                sw0.all_joined.set()
        self.ka_seen = False
        self.ka_alias = 0
        self.eight_hits = {}
        self._chat_logged = False
        self._chat_at = 0.0
        self._tele_sent_at = 0.0
        self._tele_used = None
        self.recent = []
        # a successful join resets the never-connected backoff and flips us
        # into "fast reconnect" mode for the next kick
        self._was_in_play = True
        self._fail_streak = 0

        if self.swarm and self.swarm.confirmed_protocol != self.protocol:
            self.swarm.confirmed_protocol = self.protocol
            self.swarm.persist()
            self.dbg(f"swarm: locked protocol at {self.protocol}")

        self.framing.interesting = {ka_s2c, disc_s2c, pos_look_s2c}
        self._player_loaded_sent = False
        if (self.swarm and not self.swarm.chat_disabled
                and (self.swarm.chat_text or self.swarm.file_mode)):
            self._chat_task = asyncio.create_task(self._chat_loop())
        # keep the player "alive" so idle / anti-AFK / movement validators
        # don't drop a silent bot
        self._hb_task = asyncio.create_task(self._heartbeat_loop())
        # 1.21.2+ / 26.x: send client_tick_end every client tick like a
        # real client
        if client_tick_end_for(self.protocol) is not None:
            self._tick_task = asyncio.create_task(self._tick_end_loop())

        try:
            while True:
                try:
                    pkt = await self._recv(self.SILENCE_TIMEOUT)
                except (ConnectionError, OSError) as exc:
                    self._play_closed(str(exc))
                    return
                if pkt is None:
                    self._play_closed("no packets for too long")
                    return

                pid, payload = pkt
                if payload is None:                       # skipped chunk/bulk
                    self.dbg(f"<- play 0x{pid:02X}  (skipped, big)")
                    continue

                # keep the last few small packets: if the link dies without a
                # recognised disconnect packet, one of these is the kick.
                if len(payload) <= 2048:
                    self.recent.append((pid, bytes(payload)))
                    if len(self.recent) > 8:
                        del self.recent[:-8]

                if pid == ka_s2c or (self.ka_alias and pid == self.ka_alias):
                    self.ka_seen = True
                    await self._send(ka_c2s, payload)
                    continue

                if pid == disc_s2c:
                    self._on_disconnect(payload, "play")
                    return

                if pid == pos_look_s2c:
                    await self._handle_teleport(payload, pos_look_c2s)
                    continue

                # safety net: if the keepalive id in the table is wrong for
                # this version, learn it from an exactly-8-byte payload
                if not self.ka_seen and len(payload) == 8:
                    n = self.eight_hits.get(pid, 0) + 1
                    self.eight_hits[pid] = n
                    if n >= 3 and not self.ka_alias:
                        self.ka_alias = pid
                        self.ka_seen = True
                        self.log(f"learned keepalive packet id 0x{pid:02X}")
                        await self._send(ka_c2s, payload)
                        continue

                self.dbg(f"<- play 0x{pid:02X}  {len(payload)} B")
        finally:
            self.framing.interesting = None
            if self._chat_task is not None:
                self._chat_task.cancel()
                self._chat_task = None
            if self._hb_task is not None:
                self._hb_task.cancel()
                self._hb_task = None
            if self._tick_task is not None:
                self._tick_task.cancel()
                self._tick_task = None

    # ------------------------------------------------------------------ #
    async def _tick_end_loop(self):
        pid = client_tick_end_for(self.protocol)
        if pid is None:
            return
        try:
            while True:
                await asyncio.sleep(0.05)
                if self._joined_at == 0.0:
                    return
                if not await self._send(pid, b""):
                    return
        except asyncio.CancelledError:
            return

    async def _player_loaded_once(self):
        pid = player_loaded_for(self.protocol)
        if pid is None or self._player_loaded_sent:
            return
        self._player_loaded_sent = True
        await self._send(pid, b"")

    async def _heartbeat_loop(self):
        _ka_c2s, _ka_s2c, _disc, _pos_c2s, pos_look_c2s, _pls2c = self.play
        # small grace so the first server teleport lands before we assert
        # a position
        await asyncio.sleep(1.5)
        while True:
            await asyncio.sleep(self.heartbeat)
            if self._joined_at == 0.0:
                return
            # gentle random walk so we look like a live player, not a bot
            # frozen at spawn (beats idle / anti-AFK kicks)
            self.pos_x += random.uniform(-0.15, 0.15)
            self.pos_z += random.uniform(-0.15, 0.15)
            self._yaw = (self._yaw + random.uniform(-10.0, 10.0)) % 360.0
            ok = await self._send(
                pos_look_c2s,
                _POS_STRUCT.pack(self.pos_x, self.pos_y, self.pos_z,
                                 self._yaw, self._pitch, 1))
            if not ok:
                return

    def _play_closed(self, reason: str):
        sw = self.swarm
        elapsed = 0.0
        if self._joined_at:
            elapsed = time.monotonic() - self._joined_at
            self._joined_at = 0.0
        self.log(f"connection closed after {elapsed:.1f}s in play ({reason})")

        # did the server send a kick we couldn't identify by packet id?
        for pid, payload in reversed(self.recent):
            txt = decode_component_strict(payload)
            if txt and len(txt) >= 4:
                self.log(f"  last readable text (pid 0x{pid:02X}): {txt[:200]}")
                break
        self.recent = []

        # exactly one confirmation per teleport — duplicated/garbled
        # confirms make vanilla kick ("Invalid teleport id" /
        # "Invalid move player packet received")
        if (sw is not None and self._tele_sent_at
                and time.monotonic() - self._tele_sent_at < 3.0):
            self.log("connection dropped right after teleport confirm — "
                     "server rejected it")

    # ------------------------------------------------------------------ #
    async def _handle_teleport(self, payload: bytes, pos_look_c2s: int):
        p = self.protocol

        # ---------------- legacy layout (1.8 .. 1.21.1) ---------------- #
        if p <= 767:
            if len(payload) < 33:
                return
            try:
                x, y, z, yaw, pitch, flags = _POS_STRUCT.unpack_from(payload, 0)
            except struct.error:
                return
            if flags & 0x01:
                x += self.pos_x
            if flags & 0x02:
                y += self.pos_y
            if flags & 0x04:
                z += self.pos_z
            if flags & 0x08:
                yaw += self._yaw
            if flags & 0x10:
                pitch += self._pitch
            self.pos_x, self.pos_y, self.pos_z = x, y, z
            self._yaw, self._pitch = yaw, pitch
            self._tele_received = True
            self._tele_sent_at = time.monotonic()
            if p == 47:
                # 1.8 has no teleport-confirm packet; pos+look confirms it
                await self._send(pos_look_c2s,
                                 _POS_STRUCT.pack(x, y, z, yaw, pitch, 1))
                return
            # 1.9 .. 1.21.1: teleport id is a varint after the flags byte
            tid, _ = read_varint(payload, 33)
            if tid is None or tid < 0:
                return
            self._tele_used = "legacy"
            await self._send(0x00, pack_varint(tid))
            await self._send(pos_look_c2s,
                             _POS_STRUCT.pack(x, y, z, yaw, pitch, 1))
            await self._player_loaded_once()
            return

        # ---------------- modern layout (1.21.2+ / 26.x) ---------------- #
        parsed = parse_sync_pos_modern(payload)
        if parsed is None:
            self.dbg(f"!! unparsable sync-position packet, {len(payload)} B")
            return
        tid, x, y, z, yaw, pitch, rels = parsed
        x, y, z, yaw, pitch = _apply_relatives(
            self.pos_x, self.pos_y, self.pos_z, self._yaw, self._pitch,
            x, y, z, yaw, pitch, rels)
        self.pos_x, self.pos_y, self.pos_z = x, y, z
        self._yaw, self._pitch = yaw, pitch
        self._tele_received = True
        self._tele_sent_at = time.monotonic()
        self._tele_used = "modern"
        # exactly ONE confirmation, in the shape the server expects
        if p >= 776:   # 26.2+: resolved position rides in accept_teleportation
            confirm = (pack_varint(tid) +
                       struct.pack(">dddff", x, y, z, yaw, pitch))
        else:          # 1.21.2 .. 1.21.11: teleport id only
            confirm = pack_varint(tid)
        await self._send(0x00, confirm)
        # vanilla re-asserts the resolved position right after confirming
        await self._send(pos_look_c2s,
                         _POS_STRUCT.pack(x, y, z, yaw, pitch, 1))
        await self._player_loaded_once()

    # ------------------------------------------------------------------ #
    async def _chat_loop(self):
        sw = self.swarm
        if sw.file_mode:
            await self._file_chat_loop()
            return
        parts = sw.chat_text.split("|") if "|" in sw.chat_text else None
        await self._wait_all_joined()
        await asyncio.sleep(random.uniform(0.3, 0.8))
        idx = 0
        while True:
            if sw.chat_disabled or not sw.chat_text or self._joined_at == 0.0:
                return
            if sw.troll:
                text = random.choice(TROLL_MESSAGES)
            elif parts:
                text = parts[idx % len(parts)]
                idx += 1
            else:
                text = sw.chat_text
            text = text.replace("{name}", self.name)
            await sw.chat_slot()
            if sw.chat_disabled:
                return
            if text.startswith("/"):
                # slash-commands go as chat_command: a bare command string
                # with no signature fields at all, which is the one channel
                # that works on servers with secure chat enforced
                pid = (sw.chat_id if sw.chat_id is not None
                       else chat_command_id_for(self.protocol))
                payload = pack_string(text[1:])
            else:
                pid = (sw.chat_id if sw.chat_id is not None
                       else chat_id_for(self.protocol))
                payload = chat_payload(self.protocol, text, sw.chat_format)
            self._chat_at = time.monotonic()
            ok = await self._send(pid, payload)
            if not self._chat_logged:
                self.log(f"chat -> {text!r}  (packet 0x{pid:02X})")
                self._chat_logged = True
            else:
                self.dbg(f"chat -> {text!r}")
            if not ok:
                return
            delay = sw.chat_interval
            if sw.troll:
                delay = min(delay, 2.0)
            await asyncio.sleep(delay * random.uniform(0.85, 1.15))

    async def _wait_all_joined(self):
        sw = self.swarm
        if sw is None or sw.all_joined.is_set():
            return
        if sw.expected_bots <= 1:
            sw.all_joined.set()
            return
        try:
            await asyncio.wait_for(sw.all_joined.wait(), timeout=90.0)
            self.log("all bots joined — chat starting together")
        except asyncio.TimeoutError:
            self.log("not all bots joined after 90s — starting chat anyway")
            sw.all_joined.set()

    # ------------------------------------------------------------------ #
    async def _file_chat_loop(self):
        sw = self.swarm
        if not sw.file_lines:
            return
        # small grace so the join settles before the banner starts printing
        await self._wait_all_joined()
        await asyncio.sleep(random.uniform(0.3, 0.8))
        pid_msg = sw.chat_id if sw.chat_id is not None else chat_id_for(
            self.protocol)
        pid_cmd = sw.chat_id if sw.chat_id is not None \
            else chat_command_id_for(self.protocol)
        while True:
            if sw.chat_disabled or self._joined_at == 0.0:
                return
            # whole claim happens under one lock: gap wait, fetch next line,
            # stamp time, send — so lines can never interleave or reorder
            async with sw.file_lock:
                now = time.monotonic()
                wait = sw.last_chat + sw.chat_gap - now
                if wait > 0:
                    await asyncio.sleep(wait)
                if sw.chat_disabled or self._joined_at == 0.0:
                    return
                line = sw.file_lines[sw.file_pos]
                n = len(sw.file_lines)
                sw.file_pos = (sw.file_pos + 1) % n
                if line.startswith("/"):
                    pid, payload = pid_cmd, pack_string(line[1:])
                else:
                    pid = pid_msg
                    payload = chat_payload(self.protocol, line, sw.chat_format)
                self._chat_at = time.monotonic()
                sw.last_chat = self._chat_at
                ok = await self._send(pid, payload)
                if not self._chat_logged:
                    self.log(f"file chat: printing {n} chunks line-per-message")
                    self._chat_logged = True
                # always show the send — cheap, and the only way to tell
                # "server ate it" from "we never sent"
                self.log(f"file chat [{sw.file_pos}/{n}] -> {line!r}")
                if not ok:
                    return

    def _on_disconnect(self, payload: bytes, state: str, extra=None):
        text = decode_component(payload)
        self.log(f"kicked ({state}): {text or '<no text>'}")
        self.log(f"  raw: {payload[:64].hex()}")
        if extra:
            self.log(f"  pids seen: {list(extra)}")
        if state == "play" and self._joined_at:
            elapsed = time.monotonic() - self._joined_at
            self.log(f"  (was in play for {elapsed:.1f}s)")
            self._joined_at = 0.0
        self._delay = self.reconnect

        hostkey = f"{self.host}:{self.port}"
        self.swarm.remember_host(hostkey, last_kick=text[:240])

        if state == "play" and self._chat_at \
                and time.monotonic() - self._chat_at < 3.0 \
                and self.swarm is not None and not self.swarm.chat_disabled \
                and CHAT_BAD_RE.search(text or ""):
            self.swarm.chat_disabled = True
            self.swarm.persist()
            self.log("chat disabled — the server rejected our chat packet. "
                     "To re-enable: stop the bot, delete bot_state.json "
                     "(or set \"chat_disabled\": false inside it), "
                     "and restart. Slash-commands (--chat \"/me hi\") "
                     "bypass secure-profile checks.")
        if state == "play":
            self._chat_at = 0.0

        m = RESOLVE_RE.search(text)
        if m:
            rhost = m.group(1)
            rport = int(m.group(2)) if m.group(2) else 25565
            target = (rhost, rport)
            if target != self._target():
                self.cached_direct = target
                if self.swarm and self.swarm.direct is None:
                    self.swarm.direct = target
                self.swarm.persist()
                self.log(f"redirected -> {rhost}:{rport}")
                self._delay = 1.0
            else:
                self._delay = max(self.reconnect, 5.0)
            return

        if WHITELIST_RE.search(text):
            self.whitelist_hits += 1
            self._delay = min(300.0, 60.0 * (2 ** (self.whitelist_hits - 1)))
            self._note_connect_failure()
            self.swarm.persist()
            self.log(f"WHITELIST REQUIRED — admin must run: "
                     f"/whitelist add {self.name}   (retry in {self._delay:.0f}s)")
            return

        m = CASE_KICK_RE.search(text)
        if m:
            wanted = m.group(1)
            if wanted != self.name and wanted.lower() == self.name.lower():
                self.log(f"server wants name {wanted!r} — renaming")
                self.name = wanted
                self._delay = 1.0
            return

        if THROTTLED_RE.search(text):
            self.throttle_hits += 1
            self._note_connect_failure()
            base = max(20.0, self.reconnect)
            self._delay = min(180.0, base * (2 ** (self.throttle_hits - 1)))
            if self.swarm is not None:
                self.swarm.push_back(15.0)
            self.swarm.persist()
            self.log(f"throttled x{self.throttle_hits} — waiting "
                     f"{self._delay:.0f}s")
            return

        if ALREADY_CONN_RE.search(text):
            self.already_hits += 1
            self._delay = min(120.0, 30.0 * (2 ** (self.already_hits - 1)))
            return

        if OFFLINE_RE.search(text):
            self.offline_hits += 1
            self._note_connect_failure()
            self._delay = min(60.0, self.reconnect * (2 ** (self.offline_hits - 1)))
            self.swarm.persist()
            return

        m = OUTDATED_RE.search(text)
        if m:
            wanted = normalize_version(m.group(1))
            p = VERSION_TO_PROTOCOL.get(wanted)
            if p is None or p <= self.protocol:
                p = self.protocol + 1
            if p > MAX_PROTOCOL_PROBE:
                self.log(f"probe hit ceiling {MAX_PROTOCOL_PROBE} — pass "
                         f"--proto N manually")
                self._delay = 60.0
                return
            self._set_protocol(p)
            self.swarm.confirmed_protocol = p
            self.swarm.persist()
            self.log(f"server wants {m.group(1)} — probing up to proto {p} "
                     f"(waiting {PROTO_PROBE_DELAY:.0f}s)")
            self._delay = PROTO_PROBE_DELAY
            return

        m = OUTDATED_SERVER_RE.search(text)
        if m:
            p = max(47, self.protocol - 1)
            self._set_protocol(p)
            self.swarm.confirmed_protocol = p
            self.swarm.persist()
            self.log(f"client too new ({m.group(1)}) — probing down to "
                     f"proto {p}")
            self._delay = PROTO_PROBE_DELAY
            return

        # unknown / generic kick while never having connected -> back off
        if state != "play":
            self._note_connect_failure()


# ==========================================================================
#  CLI / startup
# ==========================================================================

def normalize_version(raw: str) -> str:
    s = (raw or "").strip().lower()
    if s.startswith("mc"):
        s = s[2:]
    elif s.startswith("v"):
        s = s[1:]
    return s


def resolve_protocol(raw: str):
    s = normalize_version(raw)
    if s in VERSION_TO_PROTOCOL:
        return VERSION_TO_PROTOCOL[s]
    if "." in s and not s.startswith("1.") and not s.startswith("2"):
        cand = "1." + s
        if cand in VERSION_TO_PROTOCOL:
            return VERSION_TO_PROTOCOL[cand]
    return None


def parse_server(spec: str):
    spec = spec.strip()
    if spec.startswith("["):
        host, _, rest = spec[1:].partition("]")
        if rest.startswith(":"):
            return host, int(rest[1:])
        return host, 25565
    if ":" in spec:
        host, _, port = spec.rpartition(":")
        return host, int(port)
    return spec, 25565


def make_names(base: str, count: int):
    base = (base or "bot")[:16]
    if count <= 1:
        return [base]
    seen = set()
    out = []
    for _ in range(count):
        nm = base
        for _try in range(64):
            suffix = "-" + str(random.randint(1, 100))
            cand = base[:16 - len(suffix)] + suffix
            if cand not in seen:
                nm = cand
                break
        seen.add(nm)
        out.append(nm)
    return out


def parse_args():
    ap = argparse.ArgumentParser(
        prog="bot.py", description="low-RAM offline-mode Minecraft swarm bot")
    ap.add_argument("--server", required=True, help="host or host:port")
    ap.add_argument("--name", default="bot", help="base name (max 16 chars)")
    ap.add_argument("--bots", type=int, default=1,
                    help=f"1..{MAX_BOTS} bots")
    ap.add_argument("--v", dest="version", default="1.8",
                    help="MC version: 1.8, 1.20.4, 26.3, ...")
    ap.add_argument("--proto", type=int, default=0,
                    help="raw protocol number (overrides --v)")
    ap.add_argument("--mc", dest="software", default="vanilla",
                    help="server software (informational)")
    ap.add_argument("--reconnect", type=float, default=10.0,
                    help="base reconnect delay in seconds")
    ap.add_argument("--connect-delay", type=float, default=5.0,
                    help="min seconds between bot connections "
                         "(vanilla throttle is 4s — don't go below 4.5)")
    ap.add_argument("--view-distance", type=int, default=6,
                    help="client render distance 2..32")
    ap.add_argument("--teleport-layout", choices=("auto", "front", "tail"),
                    default="auto",
                    help="teleport-confirm id position; auto = by packet size")
    ap.add_argument("--chat", default="",
                    help="message, or a|b|c to rotate; {name} = bot name; "
                         "or path to a file to print line-per-message "
                         "(loops forever, split at 240 chars)")
    ap.add_argument("--troll", action="store_true",
                    help="troll mode: spam chat with built-in troll messages")
    ap.add_argument("--chat-enable", action="store_true",
                    help="force re-enable chat: clears the persisted "
                         "chat_disabled latch and saves it")
    ap.add_argument("--delay", type=float, default=30.0,
                    help="seconds between chat messages per bot "
                         "(min 0.3; also set --chat-gap lower)")
    ap.add_argument("--chat-gap", type=float, default=1.5,
                    help="min seconds between any two chat lines (swarm-wide)")
    ap.add_argument("--chat-id", type=lambda s: int(s, 0), default=None,
                    help="override serverbound chat_message packet id")
    ap.add_argument("--chat-format", choices=("auto", "text", "plain", "modern"),
                    default="auto", help="chat packet payload layout")
    ap.add_argument("--heartbeat", type=float, default=Bot.HEARTBEAT,
                    help="seconds between stay-alive position broadcasts")
    ap.add_argument("--persist", dest="persist", action="store_true",
                    default=True,
                    help="remember protocol/redirect/teleport layout across "
                         "restarts (default on)")
    ap.add_argument("--no-persist", dest="persist", action="store_false",
                    help="disable the state file")
    ap.add_argument("--state-file", default=STATE_FILE_DEFAULT,
                    help="path to the persisted state json")
    ap.add_argument("--debug", action="store_true",
                    help="print every received packet id")
    ap.add_argument("--no-ping", action="store_true",
                    help="skip the startup server-list ping")
    return ap.parse_args()


async def amain(args) -> int:
    host, port = parse_server(args.server)
    count = max(1, min(5, min(MAX_BOTS, args.bots)))
    proto = args.proto if args.proto else resolve_protocol(args.version)
    if not proto:
        print(f"unknown version {args.version!r} — pass --proto N", flush=True)
        return 2

    if args.troll and not args.chat:
        args.chat = "troll"

    # --chat pointing at an existing file prints the file line-per-message
    file_lines = None
    if args.chat and os.path.isfile(args.chat):
        try:
            file_lines = load_file_chat_lines(args.chat)
        except OSError as exc:
            print(f"could not read chat file {args.chat!r}: {exc}",
                  flush=True)
            return 2
        if not file_lines:
            print(f"chat file {args.chat!r} has no content — nothing to print",
                  flush=True)
            return 2

    swarm = Swarm(min_interval=args.connect_delay,
                  chat=args.chat, chat_interval=args.delay,
                  chat_gap=args.chat_gap, chat_id=args.chat_id,
                  chat_format=args.chat_format,
                  teleport_layout=args.teleport_layout,
                  troll=args.troll,
                  persist=args.persist, state_file=args.state_file)
    swarm.expected_bots = count       # join barrier: chat waits for everyone
    if file_lines is not None:
        swarm.file_mode = True
        swarm.file_lines = file_lines
        swarm.chat_text = ""            # file owns the chat slot now
    if args.chat_enable and swarm.chat_disabled:
        print("chat: DISABLED persisted flag found — clearing it "
              "(--chat-enable)", flush=True)
        swarm.chat_disabled = False
        swarm.persist()

    # a persisted redirect (Aternos/connect proxy) wins over the raw arg;
    # the startup ping may still override it with a fresher proxy
    if swarm.direct:
        dhost, dport = swarm.direct
        print(f"[persist] using saved redirect {dhost}:{dport}", flush=True)
        host, port = dhost, dport

    # prefer a previously *confirmed* protocol so we skip re-probing
    if not args.proto and swarm.confirmed_protocol:
        print(f"[persist] resuming on confirmed protocol "
              f"{swarm.confirmed_protocol}", flush=True)
        proto = swarm.confirmed_protocol

    if not args.no_ping:
        info = await status_ping(host, port)
        if info:
            desc = strip_colors(flatten_chat(info.get("description")))
            print(f"server list: {desc!r}", flush=True)
            if "aternos" in desc.lower():
                m = HOSTPORT_RE.search(desc)
                if m:
                    rhost, rport = m.group(1), int(m.group(2))
                    if (rhost, rport) != (host, port):
                        print(f"  -> MOTD advertises {rhost}:{rport} "
                              f"(Aternos connect proxy), using that",
                              flush=True)
                        host, port = rhost, rport

    names = make_names(args.name, count)[::-1]
    print("bot.py V30.6 (join-barrier chat, 0.3s floor)", flush=True)
    print(f"spawning {count} bot(s) -> {host}:{port} "
          f"(proto {proto}, {args.software}, "
          f"connect-delay {args.connect_delay}s, "
          f"eta ~{count * args.connect_delay:.0f}s)", flush=True)
    for nm in names:
        print(f"  - {nm}", flush=True)
    if swarm.file_mode:
        print(f"file chat: {args.chat!r} — {len(swarm.file_lines)} chunks, "
              f"line-per-message, looping forever, gap {args.chat_gap:.2f}s "
              f"(--chat-gap 0 for max speed)", flush=True)
    elif args.chat:
        print(f"chat: {args.chat!r} every {args.delay:.0f}s per bot "
              f"(global gap {args.chat_gap:.1f}s)", flush=True)
    if args.troll:
        print("troll mode: ON (chat spammer)", flush=True)
    if swarm.chat_disabled:
        print("chat: DISABLED (persisted — server rejected our chat)",
              flush=True)
    if swarm.teleport_layout:
        # deprecated: layout is now auto-detected from the wire format
        print("note: --teleport-layout is deprecated and ignored",
              flush=True)
    persist_label = f"on ({args.state_file})" if args.persist else "off"
    print(f"persistence: {persist_label}", flush=True)

    if args.name not in swarm.state.get("names", []):
        swarm.state.setdefault("names", [])
        if args.name not in swarm.state["names"]:
            swarm.state["names"].append(args.name)
            swarm.persist()

    bots = [Bot(host=host, port=port, name=nm, protocol=proto,
                swarm=swarm, reconnect=args.reconnect, debug=args.debug,
                heartbeat=args.heartbeat)
            for nm in names]

    try:
        await asyncio.gather(*(b.run() for b in bots))
    except asyncio.CancelledError:
        pass
    return 0


def main():
    args = parse_args()
    try:
        rc = asyncio.run(amain(args))
    except KeyboardInterrupt:
        rc = 0
    sys.exit(rc or 0)


if __name__ == "__main__":
    main()
