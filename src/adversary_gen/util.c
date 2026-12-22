/* Allocation with an out-of-memory escape, output buffers, splitmix64. */
#include "advgen.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

jmp_buf ag_oom_jmp;
int ag_oom_armed = 0;

static void ag_oom(void)
{
    if (ag_oom_armed)
        longjmp(ag_oom_jmp, 1);
    fputs("advgen: out of memory\n", stderr);
    abort();
}

void *ag_malloc(size_t n)
{
    void *p = malloc(n ? n : 1);
    if (!p)
        ag_oom();
    return p;
}

void *ag_calloc(size_t n, size_t size)
{
    void *p = calloc(n ? n : 1, size ? size : 1);
    if (!p)
        ag_oom();
    return p;
}

void *ag_realloc(void *q, size_t n)
{
    void *p = realloc(q, n ? n : 1);
    if (!p)
        ag_oom();
    return p;
}

/* ---- output buffer ---- */

static void buf_reserve(AgBuf *b, size_t extra)
{
    if (b->len + extra + 1 > b->cap) {
        size_t nc = b->cap ? b->cap : 256;
        while (nc < b->len + extra + 1)
            nc *= 2;
        b->s = ag_realloc(b->s, nc);
        b->cap = nc;
    }
}

void ag_buf_putn(AgBuf *b, const char *s, size_t n)
{
    buf_reserve(b, n);
    memcpy(b->s + b->len, s, n);
    b->len += n;
    b->s[b->len] = '\0';
}

void ag_buf_puts(AgBuf *b, const char *s) { ag_buf_putn(b, s, strlen(s)); }

void ag_buf_putc(AgBuf *b, char c) { ag_buf_putn(b, &c, 1); }

void ag_buf_u64(AgBuf *b, uint64_t v)
{
    char tmp[24];
    int i = 0;
    do {
        tmp[i++] = (char)('0' + (int)(v % 10));
        v /= 10;
    } while (v);
    while (i)
        ag_buf_putc(b, tmp[--i]);
}

void ag_buf_json_string(AgBuf *b, const char *s)
{
    static const char hex[] = "0123456789abcdef";
    ag_buf_putc(b, '"');
    for (; *s; ++s) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\') {
            ag_buf_putc(b, '\\');
            ag_buf_putc(b, (char)c);
        } else if (c < 0x20 || c >= 0x7f) {
            char e[6] = {'\\', 'u', '0', '0', hex[c >> 4], hex[c & 15]};
            ag_buf_putn(b, e, 6);
        } else {
            ag_buf_putc(b, (char)c);
        }
    }
    ag_buf_putc(b, '"');
}

void ag_buf_free(AgBuf *b)
{
    free(b->s);
    b->s = NULL;
    b->len = b->cap = 0;
}

/* ---- splitmix64, exactly as the interface states ---- */

uint64_t ag_rng_next(AgRng *r)
{
    uint64_t z;
    r->state += UINT64_C(0x9E3779B97F4A7C15);
    z = r->state;
    z = (z ^ (z >> 30)) * UINT64_C(0xBF58476D1CE4E5B9);
    z = (z ^ (z >> 27)) * UINT64_C(0x94D049BB133111EB);
    return z ^ (z >> 31);
}

/* Uniform integer in [0, m) by rejection: draws below 2^64 mod m are thrown
   away, so the accepted draws are a whole number of copies of [0, m). */
uint64_t ag_rng_below(AgRng *r, uint64_t m)
{
    uint64_t threshold = (UINT64_C(0) - m) % m;
    for (;;) {
        uint64_t x = ag_rng_next(r);
        if (x >= threshold)
            return x % m;
    }
}

int ag_parse_u64(const char *s, uint64_t *out)
{
    uint64_t v = 0;
    if (!s || !*s)
        return 0;
    for (; *s; ++s) {
        unsigned d;
        if (*s < '0' || *s > '9')
            return 0;
        d = (unsigned)(*s - '0');
        if (v > (UINT64_MAX - d) / 10)
            return 0;
        v = v * 10 + d;
    }
    *out = v;
    return 1;
}
