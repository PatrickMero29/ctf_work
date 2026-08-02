#!/usr/bin/env python3
"""
mystery server I exploit.

Reverse-engineered from the provided `client` binary (a Rust program using
prost/protobuf + the `cobs` crate for framing). The client only builds and
prints request bytes to stdout -- it does NOT talk to the network itself,
so normal usage is `./client <subcommand> ... | nc HOST PORT`.

Protocol (from DWARF debug info + disassembly of the binary):

    message ClientToServer {
      oneof msg {
        string echo_request              = 1;
        StoreMessage store_data          = 2;
        uint32 read_msg_index            = 3;
        ReadFlag read_flag               = 4;   // empty message
        ReadMultipleMessages read_multiple = 5;  // not exposed by the CLI
      }
    }
    message StoreMessage {
      string msg = 1;
      StoreMessage next = 2;   // optional, recursive (linked list)
    }
    message ReadMultipleMessages {
      uint32 start = 1;
      uint32 count = 2;
    }

Each ClientToServer is protobuf-encoded, then COBS-encoded, then a single
0x00 byte is appended as a frame delimiter.

The client's `readflag` subcommand is an unimplemented stub (`todo!()` --
confirmed by actually running it: "not yet implemented: Implement encode
flag reading"). This script builds that missing payload by hand: the
ReadFlag message is empty, so its protobuf encoding is just the field tag
for field 4 (wire type 2, length-delimited) followed by a zero length byte:
    0x22 0x00
COBS-encoding that (verified against the binary's own echo/store/read
outputs, which all decode/re-encode identically with this implementation)
gives:
    02 22 01 00

Comments and breakdown written by claude
"""

import socket
import sys

HOST = "34.40.133.67"
PORT = 6767


def cobs_encode(data: bytes) -> bytes:
    out = bytearray()
    idx = 0
    while True:
        zpos = data.find(b"\x00", idx)
        if zpos == -1:
            seg = data[idx:]
            out.append(len(seg) + 1)
            out.extend(seg)
            break
        else:
            seg = data[idx:zpos]
            out.append(len(seg) + 1)
            out.extend(seg)
            idx = zpos + 1
    return bytes(out)


def cobs_decode(data: bytes) -> bytes:
    out = bytearray()
    idx = 0
    while idx < len(data):
        code = data[idx]
        idx += 1
        run = data[idx:idx + code - 1]
        out.extend(run)
        idx += code - 1
        if code < 0xFF and idx < len(data):
            out.append(0)
    return bytes(out)


def build_readflag_payload() -> bytes:
    # empty ReadFlag message -> field 4, wire type 2 (length-delimited), len 0
    protobuf = bytes([0x22, 0x00])
    return cobs_encode(protobuf) + b"\x00"


def decode_varint(buf: bytes, pos: int):
    result = 0
    shift = 0
    while True:
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            break
        shift += 7
    return result, pos


def try_parse_protobuf(pb: bytes):
    """Best-effort generic protobuf field dump, since we don't know the
    server->client message schema."""
    fields = []
    pos = 0
    try:
        while pos < len(pb):
            tag, pos = decode_varint(pb, pos)
            field_no = tag >> 3
            wire_type = tag & 0x7
            if wire_type == 0:  # varint
                val, pos = decode_varint(pb, pos)
                fields.append((field_no, "varint", val))
            elif wire_type == 2:  # length-delimited
                length, pos = decode_varint(pb, pos)
                val = pb[pos:pos + length]
                pos += length
                fields.append((field_no, "bytes", val))
            elif wire_type == 5:
                val = pb[pos:pos + 4]
                pos += 4
                fields.append((field_no, "fixed32", val))
            elif wire_type == 1:
                val = pb[pos:pos + 8]
                pos += 8
                fields.append((field_no, "fixed64", val))
            else:
                break
    except (IndexError, ValueError):
        pass
    return fields


def main():
    payload = build_readflag_payload()
    print("[*] Sending readflag payload:", payload.hex())

    with socket.create_connection((HOST, PORT), timeout=10) as s:
        s.sendall(payload)
        s.settimeout(5)
        data = b""
        try:
            while True:
                chunk = s.recv(4096)
                if not chunk:
                    break
                data += chunk
                if b"\x00" in chunk:
                    break
        except socket.timeout:
            pass

    print("[*] Raw response bytes:", data.hex())

    if not data:
        print("[!] No response received.")
        return

    # Frame delimiter is 0x00; decode everything up to (not including) it.
    frame = data.split(b"\x00")[0] + bytes([data[len(data.split(b'\x00')[0])]]) if False else None
    # simpler: split on the first 0x00 delimiter
    parts = data.split(b"\x00", 1)
    cobs_frame = parts[0]
    try:
        protobuf_bytes = cobs_decode(cobs_frame)
        print("[*] COBS-decoded protobuf bytes:", protobuf_bytes.hex())
        fields = try_parse_protobuf(protobuf_bytes)
        for field_no, wtype, val in fields:
            if wtype == "bytes":
                try:
                    text = val.decode("utf-8")
                    print(f"    field {field_no} ({wtype}): {val!r}  -> text: {text!r}")
                except UnicodeDecodeError:
                    print(f"    field {field_no} ({wtype}): {val!r}")
            else:
                print(f"    field {field_no} ({wtype}): {val!r}")
    except Exception as e:
        print("[!] Failed to COBS/protobuf-decode response:", e)
        print("[*] Raw bytes as text (best-effort):", data.decode(errors="replace"))


if __name__ == "__main__":
    main()