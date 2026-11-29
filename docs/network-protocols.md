# Reversing network protocols

A protocol is a format with state. The static method recovers the format; the
dynamic method recovers the state machine; the deliverable is a description good
enough to write a client or a server that interoperates.

Only capture traffic you are authorised to capture: your own client, your own
server, a lab deployment, or a target whose permission explicitly covers it.

## Capture what you need, not everything

```bash
# CLI, no GUI, capture to file first and analyse afterwards
sudo tcpdump -i any -nn -s 0 -w cap.pcap 'host 192.0.2.10 and port 8443'
sudo tcpdump -i any -nn -A 'port 80'            # quick ASCII view

# read it back with field-level filters
tshark -r cap.pcap -Y 'tcp.len > 0' \
  -T fields -e frame.number -e ip.src -e tcp.srcport -e tcp.len
tshark -r cap.pcap -q -z follow,tcp,ascii,0     # one stream, as text
```

For TLS on a client you control, export the session keys instead of fighting the
ciphertext:

```bash
SSLKEYLOGFILE=/tmp/keys.log ./client
# then point Wireshark at /tmp/keys.log (Preferences -> Protocols -> TLS)
```

For an HTTP API, a proxy is faster than packet analysis:

```bash
mitmproxy -p 8080                # interactive, filter with "~u /api"
mitmproxy -p 8080 -w flows.mitm  # save for replay
```

Point the client at it with `HTTPS_PROXY=http://127.0.0.1:8080`, or on Android
with `adb shell settings put global http_proxy 10.0.2.2:8080`. Apps that pin
certificates will reject the proxy's CA; that rejection is itself a finding (see
`mobile-apps.md`).

## Recover the framing first

Everything else depends on knowing where a message starts and ends.

| Framing | Tell | Where to look |
| --- | --- | --- |
| Length prefix | first bytes look like a small number close to the rest of the payload | try 2 and 4 byte prefixes, both endians |
| Delimiter | messages end in `\n`, `\0`, or `\r\n` | text protocols, line-oriented |
| Fixed size | every record is the same length | binary telemetry, audio, tick protocols |
| TLV | a type byte or word and a length field per element | configuration and extension fields |
| HTTP/2 frames | 9-byte header, type and flags | `application/grpc` content type |

A quick check for a length prefix: read the first four bytes as big-endian and
little-endian and compare each to the number of bytes that follow. A match on
either is strong evidence; a match on both happens only for small palindromic
values, so test on a long message.

Nested framing is common: a TLS record holds an HTTP/2 frame, which holds a
gRPC message, which holds a protobuf payload. Peel one layer at a time and record
where each begins.

## Recognise structured payloads

### protobuf

The wire format is small enough to read by hand:

- Each field starts with a varint key: `(field_number << 3) | wire_type`.
- Wire types: `0` varint, `1` 64-bit, `2` length-delimited, `5` 32-bit.
- `08 96 01` is field 1, varint, value 150.
- `12 05 68 65 6c 6c 6f` is field 2, length 5, bytes `hello`.

```bash
protoc --decode_raw < message.bin
```

Field names are absent unless a schema is available, but numbering and types are
enough to write a codec and to see when a field is a nested message (wire type 2
with a payload that decodes cleanly).

### gRPC

HTTP/2 with a five-byte message prefix: one compression flag, then a 4-byte
big-endian length, then the protobuf bytes. The `:path` header carries the method,
so one capture names every call even without a schema. `grpcurl` can list methods
if the server has reflection enabled.

### Others

| Payload | First bytes | Tool |
| --- | --- | --- |
| MessagePack | `0x8x` map, `0x9x` array, `0xa?` string | `msgpack` CLI, `python -m msgpack` |
| CBOR | major type in the top 3 bits | `cbor2` tools |
| BSON | 4-byte length, then `\x10`/`\x02` element types | `bsondump` |
| zlib | `78 01`, `78 9c`, `78 da` | `python3 -c 'import zlib,sys;print(zlib.decompress(sys.stdin.buffer.read()))'` |
| gzip | `1f 8b 08` | `gzip -dc` |
| base64 text | alphabet only, `=` padding | decode before further parsing |

Base64 hides a structured payload without hiding its structure: decode, then look
for the same framing rules. A `Content-Encoding: gzip` header plus a body that
does not start with `1f 8b` means an extra encoding layer, not corruption.

## Recover the state machine

Capture one user action at a time, and label the capture with what you did.

1. Start from a fresh client state, so the first messages are the handshake.
2. Perform exactly one action (login, one list request), stop the capture.
3. Repeat with one variable changed (wrong password, empty list, pagination).
4. Compare the runs. Fields that change with the variable are the request
   parameters; fields that stay constant are headers, IDs, or nonces.

Keep a table per exchange:

| Offset | Size | Value | Changes with | Hypothesis | Confidence |
| --- | --- | --- | --- | --- | --- |
| 0x00 | 2 | `0x000c` | message length | length prefix, big-endian | high |
| 0x02 | 1 | `0x01` | action type | opcode: list = 1 | high |
| 0x03 | 8 | counter | every request | nonce or sequence | medium |
| 0x0b | 4 | `0x1f4` | page size | page size, LE | medium |

Confidence matters. "The fourth byte is a sequence number" is a claim that a
replay will falsify, so mark it and test it.

Checksums are the usual obstacle to replay: change one byte and the server
rejects the message. Recompute candidate checksums over the payload and compare
against the last bytes of the frame. CRC-16/CCITT, CRC-32 (`edb88320` reflected),
and simple additive sums cover most custom protocols.

## Confirm by interoperating

A recovered protocol is confirmed when a client you wrote talks to the real
server, or a mock server answers the real client.

```python
# minimal client: enough to prove the framing and the handshake
import socket, struct
with socket.create_connection((host, port)) as s:
    body = b"\x01" + payload
    s.sendall(struct.pack(">H", len(body) + 2) + body)
    length = struct.unpack(">H", s.recv(2))[0]
    print(s.recv(length - 2))
```

The mock server direction is often easier and safer: reply with recorded bytes,
then remove fields until the client breaks. The first field whose removal breaks
the client is one the parser requires, which is more precise than guessing from
the capture.

Do not fuzz a service you do not own. Even a "harmless" malformed frame can take
down a production endpoint, and that is an availability incident, not a finding.

## Recording the result

- Save the capture and the exact client command that produced it, but not the
  capture if it contains real credentials or personal data.
- Record bytes as offsets, not screenshots.
- Note TLS and compression layers explicitly, so the offsets are unambiguous.
- Keep the field table, with confidence levels, next to the notes file.
- State what the protocol does *not* do: no replay protection, no integrity check,
  no server authentication are all findings.
