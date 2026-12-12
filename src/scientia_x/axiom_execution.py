"""POSIX trusted executable adapter with bounded output and authenticated records.

Not a sandbox: only administrator-approved binaries may be configured.
"""
import hashlib
import hmac
import json
import math
import os
import resource
import subprocess
import tempfile
import time
from pathlib import Path

def canonical(record):
    return json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def verify(record,key):
    body=dict(record)
    signature=body.pop("hmac_sha256","")
    return isinstance(signature,str) and hmac.compare_digest(signature,hmac.new(key,canonical(body),hashlib.sha256).hexdigest())

def execute(executable, expected_digest, x, nonce, key, *, timeout=3.0):
    """Single trusted executable, integer argument, finite numeric stdout."""
    if not isinstance(key,bytes) or len(key)<32:
        raise ValueError("minimum 32-byte authentication key")
    if type(x) is not int or not -(2**63)<=x<2**63 or not isinstance(nonce,str) or not 1<=len(nonce)<=128:
        raise ValueError("invalid input or nonce")
    if not math.isfinite(timeout) or not 0<timeout<=60:
        raise ValueError("invalid timeout")
    path=Path(executable).resolve(strict=True)
    with path.open("rb") as f:
        digest=hashlib.file_digest(f,"sha256").hexdigest()
    if not hmac.compare_digest(digest,expected_digest):
        raise ValueError("unapproved executable digest")
    def limits():
        resource.setrlimit(resource.RLIMIT_FSIZE,(4096,4096))
        resource.setrlimit(resource.RLIMIT_CPU,(math.ceil(timeout),math.ceil(timeout)+1))
        resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
    start=time.monotonic_ns()
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    with tempfile.TemporaryFile() as output:
        p=subprocess.Popen([str(path),str(x)],stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.DEVNULL,
                           env={"PATH":"/usr/bin:/bin","LANG":"C"},start_new_session=True,preexec_fn=limits)
        try:
            code=p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            import signal
            os.killpg(p.pid,signal.SIGKILL)
            p.wait()
            raise TimeoutError("experiment exceeded deadline")
        if code!=0:
            raise RuntimeError("experiment failed")
        output.seek(0)
        data=output.read(4097)
    if len(data)>4096:
        raise ValueError("oversized measurement")
    value=float(data.decode("ascii").strip())
    if not math.isfinite(value):
        raise ValueError("nonfinite measurement")
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    record={"schema":"axiom-execution-v1","nonce":nonce,"x":x,"measurement":value,
            "executable_sha256":digest,"wall_ns":time.monotonic_ns()-start,
            "child_cpu_seconds":after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
            "children_peak_rss_platform_units":after.ru_maxrss,
            "energy_joules":None}
    record["hmac_sha256"]=hmac.new(key,canonical(record),hashlib.sha256).hexdigest()
    return record
