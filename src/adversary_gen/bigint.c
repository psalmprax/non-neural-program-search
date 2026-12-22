/* Minimal non-negative big integers, for exact class counts. */
#include "advgen.h"

#include <stdlib.h>
#include <string.h>

void ag_big_init(AgBig *b)
{
    b->d = NULL;
    b->len = 0;
    b->cap = 0;
}

void ag_big_free(AgBig *b)
{
    free(b->d);
    ag_big_init(b);
}

static void big_reserve(AgBig *b, int n)
{
    if (n > b->cap) {
        int nc = b->cap ? b->cap : 4;
        while (nc < n)
            nc *= 2;
        b->d = ag_realloc(b->d, (size_t)nc * sizeof *b->d);
        b->cap = nc;
    }
}

void ag_big_set_u64(AgBig *b, uint64_t v)
{
    big_reserve(b, 2);
    b->len = 0;
    while (v) {
        b->d[b->len++] = (uint32_t)v;
        v >>= 32;
    }
}

void ag_big_copy(AgBig *dst, const AgBig *src)
{
    big_reserve(dst, src->len > 0 ? src->len : 1);
    if (src->len)
        memcpy(dst->d, src->d, (size_t)src->len * sizeof *src->d);
    dst->len = src->len;
}

void ag_big_mul_u32(AgBig *b, uint32_t m)
{
    uint64_t carry = 0;
    int i;
    if (m == 0 || b->len == 0) {
        b->len = 0;
        return;
    }
    for (i = 0; i < b->len; ++i) {
        uint64_t t = (uint64_t)b->d[i] * m + carry;
        b->d[i] = (uint32_t)t;
        carry = t >> 32;
    }
    if (carry) {
        big_reserve(b, b->len + 1);
        b->d[b->len++] = (uint32_t)carry;
    }
}

void ag_big_add(AgBig *a, const AgBig *b)
{
    int n = a->len > b->len ? a->len : b->len, i;
    uint64_t carry = 0;
    big_reserve(a, n + 1);
    for (i = 0; i < n; ++i) {
        uint64_t t = carry;
        if (i < a->len)
            t += a->d[i];
        if (i < b->len)
            t += b->d[i];
        a->d[i] = (uint32_t)t;
        carry = t >> 32;
    }
    a->len = n;
    if (carry)
        a->d[a->len++] = (uint32_t)carry;
}

uint32_t ag_big_divmod_u32(AgBig *b, uint32_t m)
{
    uint64_t rem = 0;
    int i;
    for (i = b->len - 1; i >= 0; --i) {
        uint64_t cur = (rem << 32) | b->d[i];
        b->d[i] = (uint32_t)(cur / m);
        rem = cur % m;
    }
    while (b->len > 0 && b->d[b->len - 1] == 0)
        b->len--;
    return (uint32_t)rem;
}

int ag_big_cmp_u64(const AgBig *b, uint64_t v)
{
    uint64_t x = 0;
    if (b->len > 2)
        return 1;
    if (b->len >= 1)
        x = b->d[0];
    if (b->len == 2)
        x |= (uint64_t)b->d[1] << 32;
    return x < v ? -1 : x > v ? 1 : 0;
}

void ag_big_to_buf(const AgBig *b, AgBuf *out)
{
    AgBig t;
    uint32_t *chunks;
    int nc = 0, i, k;
    if (b->len == 0) {
        ag_buf_putc(out, '0');
        return;
    }
    ag_big_init(&t);
    ag_big_copy(&t, b);
    chunks = ag_malloc((size_t)(2 * b->len + 1) * sizeof *chunks);
    while (t.len > 0)
        chunks[nc++] = ag_big_divmod_u32(&t, 1000000000u);
    ag_buf_u64(out, chunks[nc - 1]);
    for (i = nc - 2; i >= 0; --i) {
        char digits[9];
        uint32_t c = chunks[i];
        for (k = 8; k >= 0; --k) {
            digits[k] = (char)('0' + (int)(c % 10));
            c /= 10;
        }
        ag_buf_putn(out, digits, 9);
    }
    free(chunks);
    ag_big_free(&t);
}
