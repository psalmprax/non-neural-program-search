"""Dependency-free bounded stable-JSON result encoding for both workers."""
import json


def result_packet(result, output_bytes):
    """Preflight stable JSON results before creating large encoder chunks.

    This bounds serialization scratch space, not the dispatcher allocation
    of the original result. Preserve the existing default JSON wire format.
    """
    remaining = output_bytes - 1  # protocol tag
    active = set()
    encode_string = json.encoder.encode_basestring_ascii

    class ResultLimit(Exception):
        pass

    def charge(size):
        nonlocal remaining
        remaining -= size
        if remaining < 0:
            raise ResultLimit

    def check(value):
        if isinstance(value, str):
            charge(len(value) + 2)
            # Exact escaped length, with at most 8192 source characters in
            # each temporary encoding. Avoid a large allocation on overflow.
            for i in range(0, len(value), 8192):
                part = value[i:i+8192]
                charge(len(encode_string(part)) - 2 - len(part))
        elif isinstance(value, (list, tuple, dict)):
            ident = id(value)
            if ident in active:
                raise ValueError('circular result')
            charge(2 + 2 * max(0, len(value)-1))
            active.add(ident)
            try:
                if isinstance(value, dict):
                    for key, item in value.items():
                        charge(2)  # default colon separator
                        if not isinstance(key, (str, int, float)) and key is not None:
                            raise TypeError('invalid result key')
                        if not isinstance(key, str):
                            charge(2)  # scalar keys are quoted
                        check(key)
                        check(item)
                else:
                    for item in value:
                        check(item)
            finally:
                active.remove(ident)
        elif value is True:
            charge(4)
        elif value is False:
            charge(5)
        elif value is None:
            charge(4)
        elif isinstance(value, int):
            # Conservative decimal-length bound before integer conversion.
            charge(max(1, (int.bit_length(value)-1)*3//10))
        elif isinstance(value, float):
            charge(1)
        else:
            raise TypeError('invalid result value')

    try:
        check(result)
    except ResultLimit:
        return b'R'
    packet = bytearray(b'=')
    for chunk in json.JSONEncoder(allow_nan=False).iterencode(result):
        data = chunk.encode('utf-8')
        if len(data) + len(packet) > output_bytes:
            return b'R'
        packet.extend(data)
    return packet
