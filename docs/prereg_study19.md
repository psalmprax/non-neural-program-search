# Study 19, registered before the data: the context mixer on a public benchmark (enwik8)

Written 27 November 2026, 18:35 CET. **Status when written: not run.** (Run later the same day, after this file was committed as `43c834d`; results in the README, study 19.) The benchmark file is not on this machine yet (the
workspace cannot reach mattmahoney.net), so nothing below has touched it. What has been run is the
machinery, on program text that was already here (see "Checked without the benchmark file").

## Why

Study 18 showed that a context-mixing predictor with no hidden layer predicts unseen program text
better than a strong n-gram and a small recurrent net trained on the same CPU. Those references were
ours. This study places the same predictor against numbers other people published, on the file they
all use.

## Data

enwik8: the first 10^8 bytes of the English Wikipedia dump of 3 March 2006 (Large Text Compression
Benchmark, Hutter Prize). A copy is accepted only if it has 100,000,000 bytes, MD5
`a1fa5ffddb56f4953e226637dabbb36a` and SHA-1 `57b8363b814821dc9d47aa4d41f58733519076b2`, the values on
the benchmark's data page. The file stays out of this repository.

## Protocol C: compression, the benchmark's own protocol

- The model starts empty and learns while it codes. An arithmetic coder writes a real file (4 bytes
  of format mark, 8 bytes for the length, then the coded bits).
- The file is decoded by a second, empty model and compared with enwik8 byte for byte. The result
  counts only if they are identical.
- Reported size: the bytes of that file. The size of the decompressor is not counted. The
  benchmark's enwik8 column does not count it either; its ranking, which uses enwik9 plus the
  decompressor, is not claimed.
- Setting: the text setting of study 18 with weights per tree node (`nnps/sequence.py`), unchanged.
- **Every choice is made on the first 10 MB only** (`run19.py sweep`):
  1. how the text is cut: one stream; an article ends at `</page>` and learning is immediate; an
     article ends at `</page>` and is added to the tables when it ends;
  2. ten single changes, each kept only if it saves more than 0.002 bits per character on those
     10 MB: without the program-text contexts; global counts up to 1023; local counts up to 255;
     match lengths 6 and 16, or 8 and 24; contexts of up to 8, or 6, characters; mixer step 0.01, or
     0.05; tables of half the size;
  3. the kept changes are combined and run once; if the combination is not better than the best
     single change, the best single change is used.
- Then the whole file is compressed once.

Published sizes for enwik8 (benchmark page, read 27 November 2026):

| program | kind | bytes | bits per character |
|---|---|---|---|
| gzip -9 | LZ77 | 36,445,248 | 2.916 |
| xz -9e | LZ77 | 24,703,772 | 1.976 |
| ppmd J1 | PPM | 21,388,296 | 1.711 |
| lpaq9m | context mixing, light | 17,964,751 | 1.437 |
| paq8px_v206fix1 | context mixing, heavy | 15,849,084 | 1.268 |
| nncp v3.2 | Transformer trained while compressing | 14,915,298 | 1.193 |
| cmix v21 | context mixing with neural models | 14,623,723 | 1.170 |

- **C1**: pass if the file is smaller than ppmd J1's 21,388,296 bytes; fail if larger.
- **C2**: pass if it is smaller than lpaq9m's 17,964,751 bytes, the published design closest to
  this one; fail if larger.
- Expectation, stated now: C1 passes; C2 could go either way; behind paq8px, nncp and cmix in any
  case.
- Also reported: the size after every megabyte, time and memory.

## Protocol L: the split of the neural language-modelling papers

- The first 90 MB are learned (each article predicted before it is added to the tables, as in
  study 18), the next 5 MB are validation, the last 5 MB are the test.
- Setting: the one fixed on the first 10 MB for protocol C. Validation is reported and not used.
- Reported on the test part: bits per character with everything frozen, and while the model keeps
  learning article by article. From the protocol-C run: what its last 5 MB cost.

Published test results on this split, bits per character:

| model | weights | frozen | adapting while it reads (dynamic evaluation) |
|---|---|---|---|
| multiplicative LSTM | 46M | 1.24 | 1.08 |
| AWD-LSTM | 47M | 1.23 | |
| LSTM, 4 layers | 96M | 1.155 | 1.020 |
| Transformer-XL, 12 layers | 41M | 1.06 | |
| Transformer-XL, 24 layers | 277M | 0.993 | 0.940 |
| Compressive Transformer | 277M | 0.97 | |

Sources: Krause et al., [Dynamic evaluation of Transformer language models](https://arxiv.org/abs/1904.08378)
(table 1); Melis et al., [Mogrifier LSTM](https://arxiv.org/abs/1909.01792) (table 2); Rae et al.,
[Compressive Transformers](https://arxiv.org/abs/1911.05507); the split is described in Merity et
al., [An analysis of neural language modeling at multiple scales](https://arxiv.org/abs/1803.08240).

- **L1**: pass if the frozen mixer is at or below 1.24 (the multiplicative LSTM); fail if above.
- **L2**: pass if the mixer that keeps learning is at or below 1.08 (the same network with dynamic
  evaluation); fail if above.
- Expectation, stated now: both fail. These networks have tens to hundreds of millions of weights
  and were trained on GPUs. The point is to measure the distance.

## What the result changes

- C2 passes: the predictor is at the level of the standard light context-mixing compressor on
  prose, not only on program text; it stays "situational" for text streams in general.
- C1 fails: the result of study 18 does not carry over from program text to prose; the component
  is restricted to code and log-like streams.
- L1 and L2 fail by a wide margin: the open question "a stronger neural reference" is answered for
  prose, and the system's claim stays "megabytes of data on a CPU".

## Checked without the benchmark file

- `test_codec.py`: on 1.5 MB of program text, three ways of cutting and learning; what is written
  decodes to the identical text, its size is the model's code length to within 16 bytes, and one
  flipped bit changes the decoded text.
- `run19.py dry`: the whole pipeline (`python3 -I`, compress, decode, compare) on local Python
  files as a stand-in.
- `python3 -m nnps.regress seq`: the faster table-only path added for this study reproduces the
  stored numbers of study 18 exactly.

## Anything that changes

A change made after the file is first read is reported as a change, with the reason.
