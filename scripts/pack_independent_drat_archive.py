"""Deterministic content-addressed, solid-XZ proof packaging; no proof loss."""
import argparse,gzip,hashlib,json,lzma,re
from pathlib import Path

CHUNK_BYTES=1_000_000
MAX_RAW_BYTES=128*1024*1024

def digest(b):return hashlib.sha256(b).hexdigest()
def records(base):
    return [r['proof'] for name in ('receipt.json','unseen-receipt.json') for r in json.loads((base/name).read_bytes())['rows']]

def pack(base,compressed=None):
    expected={r['proof_file']:r for r in records(base)}
    files=sorted(base.glob('*.drat.gz'))
    if {p.name for p in files}!=set(expected):raise ValueError('proof coverage mismatch')
    objects={};aliases={};buf=bytearray()
    for path in files:
        blob=path.read_bytes();raw=gzip.decompress(blob);h=digest(raw);r=expected[path.name]
        if h!=r['proof_sha256'] or digest(blob)!=r['proof_gzip_sha256']:raise ValueError('source object hash mismatch')
        if h not in objects:
            objects[h]={'offset':len(buf),'size':len(raw)};buf.extend(raw)
        elif raw!=buf[objects[h]['offset']:objects[h]['offset']+objects[h]['size']]:raise ValueError('digest collision')
        aliases[path.name]=h
    if len(buf)>MAX_RAW_BYTES:raise ValueError('raw archive limit')
    xz=compressed.read_bytes() if compressed else lzma.compress(buf,format=lzma.FORMAT_XZ,preset=9|lzma.PRESET_EXTREME,check=lzma.CHECK_CRC64)
    if lzma.decompress(xz,format=lzma.FORMAT_XZ,memlimit=MAX_RAW_BYTES)!=buf:raise ValueError('compressed bytes differ')
    chunks=[]
    for i,offset in enumerate(range(0,len(xz),CHUNK_BYTES)):
        data=xz[offset:offset+CHUNK_BYTES];name=f'proof-objects.part{i:03d}.xz';(base/name).write_bytes(data);chunks.append({'file':name,'size':len(data),'sha256':digest(data)})
    manifest={'schema':'scientia-x-drat-solid-v1','compression':'xz-lzma2-crc64','chunk_limit_bytes':CHUNK_BYTES,
              'compressed_size':len(xz),'compressed_sha256':digest(xz),'raw_size':len(buf),'raw_sha256':digest(buf),
              'objects':objects,'aliases':aliases,'chunks':chunks}
    (base/'proof-objects-index.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
    return manifest

class PackedProofs:
    """Strictly indexed, bounded in-memory decoder; no archive path extraction."""
    def __init__(self,base):
        m=json.loads((base/'proof-objects-index.json').read_bytes())
        if m['schema']!='scientia-x-drat-solid-v1' or m['compression']!='xz-lzma2-crc64' or m['chunk_limit_bytes']!=CHUNK_BYTES:raise ValueError('unsupported proof package')
        if type(m['raw_size']) is not int or not 0<m['raw_size']<=MAX_RAW_BYTES:raise ValueError('raw size limit')
        if type(m['compressed_size']) is not int or not 0<m['compressed_size']<=MAX_RAW_BYTES:raise ValueError('compressed size limit')
        if not isinstance(m['chunks'],list) or not 0<len(m['chunks'])<=MAX_RAW_BYTES//CHUNK_BYTES+1:raise ValueError('chunk count limit')
        data=bytearray();comp=hashlib.sha256();dec=lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=MAX_RAW_BYTES);total=0
        for i,c in enumerate(m['chunks']):
            name=f'proof-objects.part{i:03d}.xz'
            if c['file']!=name or type(c['size']) is not int or not 0<c['size']<=CHUNK_BYTES:raise ValueError('chunk metadata')
            p=base/name
            if p.stat().st_size!=c['size']:raise ValueError('chunk size')
            b=p.read_bytes()
            if digest(b)!=c['sha256']:raise ValueError('chunk hash')
            comp.update(b);total+=len(b)
            if total>m['compressed_size'] or dec.eof:raise ValueError('unexpected compressed tail')
            data.extend(dec.decompress(b,max_length=m['raw_size']+1-len(data)))
            if len(data)>m['raw_size'] or dec.unused_data or not (dec.needs_input or dec.eof):raise ValueError('unbounded or trailing XZ data')
        if total!=m['compressed_size'] or comp.hexdigest()!=m['compressed_sha256'] or not dec.eof or len(data)!=m['raw_size'] or digest(data)!=m['raw_sha256']:raise ValueError('archive hash or size mismatch')
        self.data=data;self.objects=m['objects'];self.aliases=m['aliases']
        expected={r['proof_file']:r['proof_sha256'] for r in records(base)}
        if expected!=self.aliases or set(self.aliases.values())!=set(self.objects):raise ValueError('proof alias coverage mismatch')
        end=0
        for h,o in sorted(self.objects.items(),key=lambda x:x[1]['offset']):
            start,n=o['offset'],o['size']
            if not re.fullmatch('[0-9a-f]{64}',h) or type(start) is not int or type(n) is not int or start!=end or not 0<n<=len(data)-start:raise ValueError('offset or length')
            end=start+n
            if digest(data[start:end])!=h:raise ValueError('object hash')
        if end!=len(data):raise ValueError('unindexed proof bytes')
    def get(self,name,expected_hash):
        if self.aliases.get(name)!=expected_hash:raise ValueError('wrong proof alias')
        o=self.objects[expected_hash];return bytes(self.data[o['offset']:o['offset']+o['size']])

def main():
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('--compressed',type=Path,help='Optional external XZ stream; exact decoded bytes must match')
    a=p.parse_args();m=pack(a.archive,a.compressed);PackedProofs(a.archive)
    print(json.dumps({k:m[k] for k in ('raw_size','raw_sha256','compressed_size','compressed_sha256')},sort_keys=True))
if __name__=='__main__':main()
