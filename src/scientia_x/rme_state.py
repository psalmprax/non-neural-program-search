"""RME II development snapshots over the existing proof graph.

Content addressing is not authentication. The caller retains authoritative
pins and trust/revocation policy externally; no snapshot grants evidence access.
"""
from contextlib import contextmanager
from hashlib import sha256
import errno
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from ._rational_kernel import MAX_BYTES, MAX_OPS, _bounded, _json, _pin, _snapshot
from .reasoning_graph import MAX_NODES, audit, node

MAX_GENERATIONS = 64
MAX_TOTAL_WORK = MAX_GENERATIONS * MAX_OPS
SCHEMA = 'rme-state-v1'


def pin(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES:
        raise ValueError('snapshot byte limit')
    return sha256(raw).hexdigest()


def _check_graph_envelope(nodes, revoked):
    """Check canonical graph records, not mathematical proof validity."""
    ids = []
    for record in nodes:
        if type(record) is not dict or set(record) != {'id', 'kind', 'payload', 'dependencies'}:
            raise ValueError('invalid snapshot graph record')
        deps = record['dependencies']
        if (not _pin(record['id']) or type(record['kind']) is not str
                or type(deps) is not list or len(deps) > 8
                or any(not _pin(d) for d in deps) or len(set(deps)) != len(deps)
                or record != node(record['kind'], record['payload'], deps)):
            raise ValueError('invalid snapshot graph record')
        ids.append(record['id'])
    if ids != sorted(set(ids)):
        raise ValueError('noncanonical snapshot node order or duplicate')
    known = set(ids)
    if any(d not in known for record in nodes for d in record['dependencies']):
        raise ValueError('missing snapshot dependency')
    if not set(revoked) <= known:
        raise ValueError('unknown snapshot revocation')


def load(raw, expected_pin):
    """Decode a pinned, structurally valid snapshot; not a proof replay."""
    if not _pin(expected_pin) or pin(raw) != expected_pin:
        raise ValueError('snapshot commitment mismatch')
    try:
        state = json.loads(raw)
        _bounded(state)
        if _json(state) != raw:
            raise ValueError('noncanonical snapshot')
    except (RecursionError, TypeError) as exc:
        raise ValueError('invalid snapshot') from exc
    if (type(state) is not dict or set(state) != {'schema', 'generation', 'parent',
            'nodes', 'revoked', 'trust_pin', 'work', 'total_work', 'limit'}
            or state['schema'] != SCHEMA or type(state['generation']) is not int
            or not 1 <= state['generation'] <= MAX_GENERATIONS
            or (state['parent'] is not None and not _pin(state['parent']))
            or (state['generation'] == 1) != (state['parent'] is None)
            or type(state['nodes']) is not list or not 1 <= len(state['nodes']) <= MAX_NODES
            or type(state['revoked']) is not list or any(not _pin(i) for i in state['revoked'])
            or state['revoked'] != sorted(set(state['revoked']))
            or not _pin(state['trust_pin'])
            or any(type(state[k]) is not int for k in ('work', 'total_work', 'limit'))
            or not 1 <= state['limit'] <= MAX_TOTAL_WORK
            or not 1 <= state['work'] <= min(MAX_OPS, state['total_work']) <= state['limit']
            or state['total_work'] > state['limit']
            or not state['generation']-1 <= state['total_work']-state['work'] <= (state['generation']-1)*MAX_OPS):
        raise ValueError('invalid snapshot schema')
    _check_graph_envelope(state['nodes'], state['revoked'])
    return state


def advance(previous, expected_parent, added, *, trusted_pins=(), revoked_ids=(),
            total_limit=MAX_TOTAL_WORK):
    """Append-only graph transition; recompute proof statuses, never trust them.

    Invalid transitions produce no snapshot. Exhausted proof work can yield
    an unresolved graph, but no proof is promoted by the state machinery.
    Caller-supplied trusted pins must be externally authenticated in production.
    """
    if type(total_limit) is not int or not 1 <= total_limit <= MAX_TOTAL_WORK:
        raise ValueError('invalid cumulative limit')
    if type(added) is not list or len(added) > MAX_NODES:
        raise ValueError('invalid appended nodes')
    # Bind the receipt and serialized snapshot to the same captured graph.
    added = _snapshot(added)
    if len(added) > MAX_NODES:
        raise ValueError('invalid appended nodes')
    if any(type(items) not in (list, tuple) or len(items) > MAX_NODES
           for items in (trusted_pins, revoked_ids)):
        raise ValueError('invalid external pins')
    # Capture both authority inputs before validating either sequence.
    trusted_pins, revoked_ids = tuple(trusted_pins), tuple(revoked_ids)
    for items in (trusted_pins, revoked_ids):
        if len(items) > MAX_NODES or any(not _pin(i) for i in items):
            raise ValueError('invalid external pins')
    state = None if previous is None else load(previous, expected_parent)
    raw, checked = _build_transition(state, expected_parent, added, trusted_pins,
                                     revoked_ids, total_limit)
    load(raw, pin(raw))
    return raw, checked


def _build_transition(state, expected_parent, added, trusted_pins, revoked_ids, total_limit):
    """Shared transition kernel over private, already validated inputs.

    Public advance validates the resulting bytes. Replay instead compares
    them byte-for-byte to the currently validated snapshot. Neither path
    trusts stored proof work or statuses.
    """
    if state is None:
        if expected_parent is not None:
            raise ValueError('unexpected parent')
        generation, existing, prior_revoked, spent = 1, [], [], 0
    else:
        if state['limit'] != total_limit:
            raise ValueError('cumulative limit changed')
        generation, existing, prior_revoked, spent = (state['generation'] + 1,
            state['nodes'], state['revoked'], state['total_work'])
    if generation > MAX_GENERATIONS or spent >= total_limit:
        raise ArithmeticError('state budget exhausted')
    nodes = existing + added
    revoked = sorted(set(prior_revoked).union(revoked_ids))
    trust = sorted(set(trusted_pins))
    trust_pin = sha256(_json(trust)).hexdigest()
    if state is not None and not added and revoked == prior_revoked and trust_pin == state['trust_pin']:
        raise ValueError('unchanged recurrent state')
    # Audit is the fixed existing verifier. No callbacks or stored statuses.
    checked = audit(nodes, trusted_pins=trust, revoked_ids=revoked,
                    max_ops=min(MAX_OPS, total_limit-spent))
    # Charge at least one unit per transition, including no-proof graphs.
    work = max(1, checked['work'])
    body = dict(schema=SCHEMA, generation=generation, parent=expected_parent,
                nodes=sorted(nodes, key=lambda n: n['id']), revoked=revoked,
                trust_pin=trust_pin, work=work, total_work=spent+work, limit=total_limit)
    _bounded(body)
    return _json(body), checked


def replay_chain(snapshots, expected_head, *, trust_history, minimum_head=None):
    """Replay transitions; optionally require an externally retained checkpoint.

    The checkpoint must be authenticated and kept current by the caller.
    Membership in the fully replayed ancestry rejects rollback and forks,
    not stale or forged authority supplied by the caller itself.
    """
    if (type(snapshots) not in (tuple, list) or not 1 <= len(snapshots) <= MAX_GENERATIONS
            or not _pin(expected_head)):
        raise ValueError('invalid replay chain')
    snapshots = tuple(snapshots)
    trust_history = _freeze_trust_history(trust_history)
    if (not 1 <= len(snapshots) <= MAX_GENERATIONS
            or len(trust_history) != len(snapshots) or pin(snapshots[-1]) != expected_head):
        raise ValueError('invalid replay chain')
    raw, checked = _replay_iter(snapshots, trust_history, minimum_head=minimum_head)
    if pin(raw) != expected_head:
        raise ValueError('replayed head commitment mismatch')
    return checked


def _replay_iter(snapshots, trust_history, *, minimum_head=None):
    if minimum_head is not None and not _pin(minimum_head):
        raise ValueError('invalid minimum checkpoint')
    checkpoint_seen = minimum_head is None
    # Retain the preceding validated state, not the entire decoded ancestry.
    previous, prior_state, parent, ids, checked = None, None, None, set(), None
    for raw, trust in zip(snapshots, trust_history, strict=True):
        digest = pin(raw)
        body = load(raw, digest)
        added = [n for n in body['nodes'] if n['id'] not in ids]
        rebuilt, checked = _build_transition(prior_state, parent, added, trust,
                                             body['revoked'], body['limit'])
        if rebuilt != raw:
            raise ValueError('transition replay mismatch')
        previous, prior_state, parent, ids = raw, body, digest, {n['id'] for n in body['nodes']}
        checkpoint_seen = checkpoint_seen or parent == minimum_head
    if not checkpoint_seen:
        raise ValueError('minimum checkpoint absent from replayed ancestry')
    return previous, checked


@contextmanager
def _store_lock(directory, *, exclusive):
    """Cooperative local POSIX lock on the stable, trusted directory inode."""
    import fcntl

    dirfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        mode = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
        fcntl.flock(dirfd, mode | fcntl.LOCK_NB)
        yield dirfd
    finally:
        os.close(dirfd)


def persist(directory, raw, expected_pin):
    """Publish immutable blob without overwrite in a trusted local directory.

    The caller owns head selection. No mutable head, distributed locking,
    authenticated rollback protection or protection against hostile file owners.
    Concurrent publishers share a directory lock; reclamation is exclusive.
    A busy store raises BlockingIOError and may be retried by the caller.
    """
    load(raw, expected_pin)
    directory = Path(directory)
    target = directory / (expected_pin + '.json')
    with _store_lock(directory, exclusive=False) as dirfd:
        fd, temporary = tempfile.mkstemp(prefix='.rme-', dir=directory)
        try:
            # Keep descriptor ownership explicit even if constructing the stream
            # fails. Close before publishing the name; an uncertain directory
            # sync can be retried idempotently against the same content pin.
            try:
                with os.fdopen(fd, 'wb', closefd=False) as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
            finally:
                os.close(fd)
            try:
                os.link(temporary, target)
            except FileExistsError:
                if read(directory, expected_pin) != raw:
                    raise ValueError('existing blob mismatch')
            os.fsync(dirfd)
        finally:
            os.unlink(temporary)
    return target


def reclaim_temporaries(directory, *, max_entries=4096):
    """Reclaim abandoned regular .rme-<8-character> tempfile names only.

    All publishers must use the cooperative directory lock; do not mix with
    older writers or other code using this reserved namespace. A busy store
    fails immediately. The scan is bounded before any deletion; immutable
    snapshot names are never removed. Trusted, stable local directory only.
    An I/O failure during deletion or fsync can leave partial cleanup.
    """
    if type(max_entries) is not int or not 1 <= max_entries <= 65536:
        raise ValueError('invalid snapshot directory scan limit')
    with _store_lock(directory, exclusive=True) as dirfd:
        candidates = []
        with os.scandir(dirfd) as entries:
            for i, entry in enumerate(entries, 1):
                if i > max_entries:
                    raise ValueError('snapshot directory scan limit exceeded')
                if (re.fullmatch(r'\.rme-[a-z0-9_]{8}', entry.name)
                        and entry.is_file(follow_symlinks=False)):
                    candidates.append(entry.name)
        for name in candidates:
            os.unlink(name, dir_fd=dirfd)
        if candidates:
            os.fsync(dirfd)
        return len(candidates)


def read(directory, expected_pin):
    if not _pin(expected_pin):
        raise ValueError('invalid snapshot pin')
    # The directory itself is trusted. Refuse non-regular final components
    # before opening, then check the opened descriptor rather than trusting
    # path metadata. Nonblocking/no-follow flags also protect the open from
    # a FIFO or symlink substituted between the two checks.
    if not hasattr(os, 'O_NOFOLLOW') or not hasattr(os, 'O_NONBLOCK'):
        raise NotImplementedError('safe snapshot reads require POSIX open flags')
    path = Path(directory) / (expected_pin + '.json')
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError('snapshot is not a regular file')
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ValueError('snapshot symlink refused') from exc
        raise
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode)
                or (info.st_dev, info.st_ino) != (before.st_dev, before.st_ino)):
            raise ValueError('snapshot changed during open')
        if not 1 <= info.st_size <= MAX_BYTES:
            raise ValueError('snapshot byte limit')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(MAX_BYTES + 1)
    finally:
        os.close(fd)
    load(raw, expected_pin)
    return raw


def recover(directory, expected_head, *, trust_history, minimum_head=None):
    """Recover only the ancestry of an externally retained authoritative pin.

    Unpublished/orphan blobs cannot change head selection. Require complete
    history and replay every transition before exposing recovered proof statuses.
    An optional externally retained minimum_head must occur in that ancestry.
    Local trusted store only; this authenticates neither external commitment.
    """
    if not _pin(expected_head):
        raise ValueError('invalid recovery contract')
    trust_history = _freeze_trust_history(trust_history)
    if minimum_head is not None and not _pin(minimum_head):
        raise ValueError('invalid minimum checkpoint')
    ancestry, seen = [], set()
    current = expected_head
    for generation in range(len(trust_history), 0, -1):
        if not _pin(current) or current in seen:
            raise ValueError('invalid recovery ancestry')
        seen.add(current)
        raw = read(directory, current)
        state = load(raw, current)
        if state['generation'] != generation:
            raise ValueError('recovery generation mismatch')
        ancestry.append(current)
        current = state['parent']
    if current is not None:
        raise ValueError('incomplete recovery ancestry')
    if minimum_head is not None and minimum_head not in seen:
        raise ValueError('minimum checkpoint absent from recovery ancestry')
    ancestry.reverse()
    del raw, state
    # Reverse traversal stores only pins. Read and verify each immutable
    # blob again in forward order. Missing or changed bytes fail closed.
    raw, checked = _replay_iter((read(directory, p) for p in ancestry), trust_history,
                                minimum_head=minimum_head)
    if pin(raw) != expected_head:
        raise ValueError('replayed head commitment mismatch')
    return raw, checked


def _freeze_trust_history(trust_history):
    if (type(trust_history) not in (list, tuple)
            or not 1 <= len(trust_history) <= MAX_GENERATIONS):
        raise ValueError('invalid checkpoint trust history')
    trust_history = tuple(trust_history)
    if not 1 <= len(trust_history) <= MAX_GENERATIONS:
        raise ValueError('invalid checkpoint trust history')
    history = []
    for trust in trust_history:
        if type(trust) not in (list, tuple) or len(trust) > MAX_NODES:
            raise ValueError('invalid checkpoint trust history')
        trust = tuple(trust)
        if len(trust) > MAX_NODES or any(not _pin(p) for p in trust):
            raise ValueError('invalid checkpoint trust history')
        history.append(tuple(sorted(set(trust))))
    return tuple(history)


def _checkpoint_fields(head, stream, epoch, trust_history):
    """Canonical signed envelope; caller owns authority and freshness."""
    if not _pin(head) or not _pin(stream) or type(epoch) is not int or not 1 <= epoch < 2**63:
        raise ValueError('invalid checkpoint contract')
    history = _freeze_trust_history(trust_history)
    return dict(schema='rme-checkpoint-hmac-v1', head=head, stream=stream,
                epoch=epoch, generation=len(history),
                trust_history_pin=sha256(_json(history)).hexdigest())


def _checkpoint_mac(fields, key):
    import hmac
    if type(key) is not bytes or len(key) != 32:
        raise ValueError('checkpoint authority key must be 32 bytes')
    return hmac.digest(key, b'RME-II checkpoint v1\x00' + _json(fields), 'sha256').hex()


def sign_checkpoint(head, *, stream, epoch, trust_history, key):
    """Authority-side symmetric authentication; no key generation or storage."""
    fields = _checkpoint_fields(head, stream, epoch, trust_history)
    return dict(fields, mac=_checkpoint_mac(fields, key))


def recover_authenticated(directory, ticket, *, stream, minimum_epoch,
                          minimum_head, trust_history, key):
    """Require authenticated head, external epoch floor and replayed ancestry.

    This is symmetric authentication, not an independently hosted authority.
    Caller must retain the key, monotonic epoch and minimum head separately
    from the snapshot store. Never infer freshness from the signed blob alone.
    """
    import hmac
    if type(ticket) is not dict:
        raise ValueError('invalid authenticated checkpoint')
    ticket = ticket.copy()
    if (set(ticket) != {'schema', 'head', 'stream',
            'epoch', 'generation', 'trust_history_pin', 'mac'}
            or not _pin(ticket['mac']) or not _pin(minimum_head)
            or type(minimum_epoch) is not int or not 1 <= minimum_epoch < 2**63):
        raise ValueError('invalid authenticated checkpoint')
    trust_history = _freeze_trust_history(trust_history)
    fields = _checkpoint_fields(ticket['head'], stream, ticket['epoch'], trust_history)
    if (fields != {k: v for k, v in ticket.items() if k != 'mac'}
            or type(ticket['generation']) is not int
            or fields['epoch'] < minimum_epoch
            or not hmac.compare_digest(ticket['mac'], _checkpoint_mac(fields, key))):
        raise ValueError('checkpoint authentication or freshness failure')
    return recover(directory, fields['head'], trust_history=trust_history,
                   minimum_head=minimum_head)


def _public_fields(head, stream, epoch, trust_history, authority):
    fields = _checkpoint_fields(head, stream, epoch, trust_history)
    if not _pin(authority):
        raise ValueError('invalid checkpoint authority ID')
    return dict(fields, schema='rme-checkpoint-ed25519-v1', authority=authority)


def sign_public_checkpoint(head, *, stream, epoch, trust_history, private_key):
    """Authority-only signing; the verifier never receives the private key."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    if type(private_key) is not bytes or len(private_key) != 32:
        raise ValueError('Ed25519 authority seed must be 32 bytes')
    signer = Ed25519PrivateKey.from_private_bytes(private_key)
    public = signer.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    fields = _public_fields(head, stream, epoch, trust_history, sha256(public).hexdigest())
    return dict(fields, signature=signer.sign(b'RME-II public checkpoint v1\x00'+_json(fields)).hex())


def recover_public(directory, ticket, *, stream, floor_epoch, floor_head, trust_history, public_policy):
    """Verify public signatures, key epoch ranges and the retained head floor.

    public_policy is an externally pinned mapping of key SHA256 to
    (raw Ed25519 public key, first epoch, last epoch), with no overlap.
    Caller must independently protect and update the policy and floor.
    No distributed authority or protection against a compromised signer.
    """
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    if type(ticket) is not dict:
        raise ValueError('invalid public checkpoint contract')
    ticket = ticket.copy()
    if (set(ticket) != {'schema', 'head', 'stream', 'epoch',
            'generation', 'trust_history_pin', 'authority', 'signature'}
            or type(ticket['signature']) is not str or not re.fullmatch('[0-9a-f]{128}', ticket['signature'])
            or not _pin(floor_head) or type(floor_epoch) is not int or not 1 <= floor_epoch < 2**63
            or type(public_policy) is not dict or not 1 <= len(public_policy) <= 16):
        raise ValueError('invalid public checkpoint contract')
    # Snapshot caller-owned policy/history before authentication and replay.
    entries = tuple(public_policy.items())
    if not 1 <= len(entries) <= 16:
        raise ValueError('invalid checkpoint key policy')
    intervals = []
    for authority, policy in entries:
        if not _pin(authority) or type(policy) not in (tuple, list) or len(policy) != 3:
            raise ValueError('invalid checkpoint key policy')
        policy = tuple(policy)
        if (len(policy) != 3 or type(policy[0]) is not bytes or len(policy[0]) != 32
                or sha256(policy[0]).hexdigest() != authority
                or type(policy[1]) is not int or type(policy[2]) is not int
                or not 1 <= policy[1] <= policy[2] < 2**63):
            raise ValueError('invalid checkpoint key policy')
        intervals.append((policy[1], policy[2], authority, policy[0]))
    intervals.sort()
    if any(a[1] >= b[0] for a, b in zip(intervals, intervals[1:])):
        raise ValueError('overlapping checkpoint key policy')
    trust_history = _freeze_trust_history(trust_history)
    fields = _public_fields(ticket['head'], stream, ticket['epoch'], trust_history, ticket['authority'])
    if (fields != {k: v for k, v in ticket.items() if k != 'signature'}
            or type(ticket['generation']) is not int or fields['epoch'] < floor_epoch
            or fields['epoch'] == floor_epoch and fields['head'] != floor_head):
        raise ValueError('checkpoint binding or freshness failure')
    active = next((p for p in intervals if p[0] <= fields['epoch'] <= p[1]), None)
    if active is None or active[2] != fields['authority']:
        raise ValueError('checkpoint authority not valid at epoch')
    try:
        Ed25519PublicKey.from_public_bytes(active[3]).verify(bytes.fromhex(ticket['signature']),
            b'RME-II public checkpoint v1\x00'+_json(fields))
    except InvalidSignature as exc:
        raise ValueError('checkpoint signature failure') from exc
    return recover(directory, fields['head'], trust_history=trust_history, minimum_head=floor_head)


# A local head is a signed ticket, never an authority or a freshness source.
# Callers retain the expected ticket pin and epoch/head floor independently.
_MAX_HEAD_BYTES = 4096


def _head_name(stream):
    if not _pin(stream):
        raise ValueError('invalid checkpoint stream')
    return 'head-' + stream + '.json'


def _read_public_head(dirfd, name):
    try:
        before = os.stat(name, dir_fd=dirfd, follow_symlinks=False)
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(before.st_mode):
        raise ValueError('checkpoint head is not a regular file')
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dirfd)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or
                (info.st_dev, info.st_ino) != (before.st_dev, before.st_ino)):
            raise ValueError('checkpoint head changed during open')
        if not 1 <= info.st_size <= _MAX_HEAD_BYTES:
            raise ValueError('checkpoint head byte limit')
        with os.fdopen(fd, 'rb', closefd=False) as handle:
            raw = handle.read(_MAX_HEAD_BYTES+1)
    finally:
        os.close(fd)
    if not 1 <= len(raw) <= _MAX_HEAD_BYTES:
        raise ValueError('checkpoint head byte limit')
    try:
        ticket = json.loads(raw)
        _bounded(ticket)
        if type(ticket) is not dict or _json(ticket) != raw:
            raise ValueError('noncanonical checkpoint head')
    except (RecursionError, TypeError) as exc:
        raise ValueError('invalid checkpoint head') from exc
    return ticket, raw


def publish_public_head(directory, ticket, *, expected_ticket_pin, stream,
                        floor_epoch, floor_head, trust_history, public_policy):
    """Publish a verified local Ed25519 head using compare-and-swap.

    expected_ticket_pin is the independently retained previous ticket digest
    (None only for initialization). The previous pointer must match that
    digest AND the external epoch/head floor. An identical verified retry
    succeeds even after an uncertain replace/fsync. All writers must use the
    cooperative lock; this is not a distributed authority or rollback store.
    Caller must independently retain the returned digest and updated floor.
    """
    name = _head_name(stream)
    if expected_ticket_pin is not None and not _pin(expected_ticket_pin):
        raise ValueError('invalid expected ticket pin')
    if not _pin(floor_head) or type(floor_epoch) is not int or not 1 <= floor_epoch < 2**63:
        raise ValueError('invalid external checkpoint floor')
    ticket = _snapshot(ticket)
    if type(ticket) is not dict:
        raise ValueError('invalid checkpoint ticket')
    raw = _json(ticket)
    if len(raw) > _MAX_HEAD_BYTES:
        raise ValueError('checkpoint head byte limit')
    digest = sha256(raw).hexdigest()
    with _store_lock(directory, exclusive=True) as dirfd:
        current = _read_public_head(dirfd, name)
        identical = current is not None and current[1] == raw
        if not identical:
            actual = None if current is None else sha256(current[1]).hexdigest()
            if actual != expected_ticket_pin:
                raise ValueError('checkpoint compare-and-swap mismatch')
            if current is not None:
                prior = current[0]
                if (prior.get('stream') != stream or prior.get('head') != floor_head
                        or type(prior.get('epoch')) is not int or prior['epoch'] != floor_epoch):
                    raise ValueError('current checkpoint differs from external floor')
                if type(ticket.get('epoch')) is not int or ticket['epoch'] <= floor_epoch:
                    raise ValueError('checkpoint epoch must advance')
        # Authentication and complete ancestry replay precede any replacement,
        # including retries. No unverified status or head is published.
        recover_public(directory, ticket, stream=stream, floor_epoch=floor_epoch,
                       floor_head=floor_head, trust_history=trust_history, public_policy=public_policy)
        if not identical:
            fd, temporary = tempfile.mkstemp(prefix='.rme-', dir=directory)
            temporary_name = os.path.basename(temporary)
            try:
                try:
                    with os.fdopen(fd, 'wb', closefd=False) as handle:
                        handle.write(raw)
                        handle.flush()
                        os.fsync(handle.fileno())
                finally:
                    os.close(fd)
                os.replace(temporary_name, name, src_dir_fd=dirfd, dst_dir_fd=dirfd)
            finally:
                try:
                    os.unlink(temporary_name, dir_fd=dirfd)
                except FileNotFoundError:
                    pass
        os.fsync(dirfd)
    return digest


def recover_public_head(directory, *, stream, floor_epoch, floor_head, trust_history, public_policy):
    """Read and authenticate the local ticket, then replay its complete graph.

    The externally retained floor and policy are mandatory. Return ticket,
    canonical ticket digest, snapshot bytes and recomputed receipt. No local
    pointer alone is authoritative; trusted stable local POSIX store only.
    """
    name = _head_name(stream)
    with _store_lock(directory, exclusive=False) as dirfd:
        current = _read_public_head(dirfd, name)
        if current is None:
            raise FileNotFoundError('checkpoint head not published')
        ticket, raw = current
        snapshot, receipt = recover_public(directory, ticket, stream=stream, floor_epoch=floor_epoch,
                                            floor_head=floor_head, trust_history=trust_history,
                                            public_policy=public_policy)
        return ticket, sha256(raw).hexdigest(), snapshot, receipt
