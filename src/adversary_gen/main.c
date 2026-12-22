/* advgen: command line, input reading and error reporting (interface
   sections 1-3). */
#include "advgen.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static AgProblem g_prob;
static AgBuf g_out;
static int g_level;
static uint64_t g_cap = 50000;
static int g_max_size = 3;
static AgL3Args g_l3;

static void print_error(const char *msg)
{
    AgBuf b = {NULL, 0, 0};
    ag_buf_puts(&b, "{\"error\": ");
    ag_buf_json_string(&b, msg);
    ag_buf_puts(&b, "}\n");
    fwrite(b.s, 1, b.len, stdout);
    fflush(stdout);
    ag_buf_free(&b);
}

static int fail(const char *msg)
{
    print_error(msg);
    return 2;
}

static int parse_sizes(const char *s, AgL3Args *a)
{
    const char *p = s;
    a->nsizes = 0;
    for (;;) {
        char item[32];
        size_t len = strcspn(p, ",");
        uint64_t v;
        if (len == 0 || len >= sizeof item || a->nsizes == AG_L3_MAX_SIZES)
            return 0;
        memcpy(item, p, len);
        item[len] = '\0';
        if (!ag_parse_u64(item, &v) || v < 1)
            return 0;
        a->sizes[a->nsizes++] = v;
        if (p[len] == '\0')
            return 1;
        p += len + 1;
    }
}

static int parse_args(int argc, char **argv, char *err, size_t errsz)
{
    int i, seen_cap = 0, seen_max = 0, seen_seed = 0, seen_restarts = 0, seen_steps = 0, seen_sizes = 0;
    if (argc < 2) {
        snprintf(err, errsz,
                 "usage: advgen L1 [--cap N] [--max-size N] | advgen L3 --seed S [--restarts N] [--steps N] [--sizes A,B,...]");
        return -1;
    }
    if (strcmp(argv[1], "L1") == 0) {
        g_level = 1;
    } else if (strcmp(argv[1], "L3") == 0) {
        g_level = 3;
    } else {
        snprintf(err, errsz, "the first argument must be L1 or L3");
        return -1;
    }
    g_l3.restarts = 10000;
    g_l3.steps = 2000;
    g_l3.nsizes = 2;
    g_l3.sizes[0] = 5;
    g_l3.sizes[1] = 6;
    for (i = 2; i < argc; i += 2) {
        const char *opt = argv[i], *val;
        int *seen;
        if (g_level == 1 && strcmp(opt, "--cap") == 0)
            seen = &seen_cap;
        else if (g_level == 1 && strcmp(opt, "--max-size") == 0)
            seen = &seen_max;
        else if (g_level == 3 && strcmp(opt, "--seed") == 0)
            seen = &seen_seed;
        else if (g_level == 3 && strcmp(opt, "--restarts") == 0)
            seen = &seen_restarts;
        else if (g_level == 3 && strcmp(opt, "--steps") == 0)
            seen = &seen_steps;
        else if (g_level == 3 && strcmp(opt, "--sizes") == 0)
            seen = &seen_sizes;
        else {
            snprintf(err, errsz, "unknown argument '%.60s' for level L%d", opt, g_level);
            return -1;
        }
        if (*seen) {
            snprintf(err, errsz, "%s given twice", opt);
            return -1;
        }
        *seen = 1;
        if (i + 1 >= argc) {
            snprintf(err, errsz, "%s needs a value", opt);
            return -1;
        }
        val = argv[i + 1];
        if (seen == &seen_cap) {
            if (!ag_parse_u64(val, &g_cap)) {
                snprintf(err, errsz, "--cap must be an unsigned 64-bit decimal integer");
                return -1;
            }
        } else if (seen == &seen_max) {
            uint64_t v;
            if (!ag_parse_u64(val, &v) || v < 1 || v > AG_L1_MAX_SIZE) {
                snprintf(err, errsz, "--max-size must be an integer from 1 to %d", AG_L1_MAX_SIZE);
                return -1;
            }
            g_max_size = (int)v;
        } else if (seen == &seen_seed) {
            if (!ag_parse_u64(val, &g_l3.seed)) {
                snprintf(err, errsz, "--seed must be an unsigned 64-bit decimal integer");
                return -1;
            }
        } else if (seen == &seen_restarts || seen == &seen_steps) {
            uint64_t v;
            if (!ag_parse_u64(val, &v) || v > AG_L3_MAX_COUNT) {
                snprintf(err, errsz, "%s must be an integer from 0 to %llu", opt, (unsigned long long)AG_L3_MAX_COUNT);
                return -1;
            }
            if (seen == &seen_restarts)
                g_l3.restarts = v;
            else
                g_l3.steps = v;
        } else {
            if (!parse_sizes(val, &g_l3)) {
                snprintf(err, errsz,
                         "--sizes must be a comma-separated list of 1 to %d positive decimal integers",
                         AG_L3_MAX_SIZES);
                return -1;
            }
        }
    }
    if (g_level == 3 && !seen_seed) {
        snprintf(err, errsz, "L3 needs --seed");
        return -1;
    }
    return 0;
}

static char *read_all(FILE *f, size_t *len, int *too_big, int *read_error)
{
    size_t cap = 65536, n = 0;
    char *buf = ag_malloc(cap);
    *too_big = 0;
    *read_error = 0;
    for (;;) {
        size_t got;
        if (n == cap) {
            if (cap > (size_t)AG_MAX_INPUT) {
                *too_big = 1;
                break;
            }
            cap *= 2;
            buf = ag_realloc(buf, cap);
        }
        got = fread(buf + n, 1, cap - n, f);
        n += got;
        if (got == 0)
            break;
    }
    if (ferror(f))
        *read_error = 1;
    if (n > (size_t)AG_MAX_INPUT)
        *too_big = 1;
    *len = n;
    return buf;
}

static void print_oom(void)
{
    int n;
    if (g_level == 1) {
        printf("{\"verdict\":\"UNAVAILABLE\",\"level\":\"L1\",\"reason\":\"out of memory\","
               "\"consumed\":{\"classes\":%llu,\"structures\":%llu,\"classes_per_size\":{",
               (unsigned long long)ag_l1c.classes, (unsigned long long)ag_l1c.structures);
        for (n = 1; n <= ag_l1c.sizes_started; ++n)
            printf("%s\"%d\":%llu", n > 1 ? "," : "", n, (unsigned long long)ag_l1c.per_size[n]);
        printf("}}}\n");
    } else {
        printf("{\"verdict\":\"UNAVAILABLE\",\"level\":\"L3\",\"reason\":\"out of memory\","
               "\"consumed\":{\"seed\":%llu,\"restarts\":%llu,\"steps\":%llu,\"models\":%llu}}\n",
               (unsigned long long)ag_l3c.seed, (unsigned long long)ag_l3c.restarts,
               (unsigned long long)ag_l3c.steps, (unsigned long long)ag_l3c.models);
    }
    fflush(stdout);
}

int main(int argc, char **argv)
{
    static char err[1024];
    static char *text;
    static size_t len;
    int too_big, read_error;

    if (parse_args(argc, argv, err, sizeof err) < 0)
        return fail(err);
    ag_oom_armed = 1;
    if (setjmp(ag_oom_jmp) != 0) {
        print_oom();
        return 0;
    }
    text = read_all(stdin, &len, &too_big, &read_error);
    if (read_error)
        return fail("could not read standard input");
    if (too_big)
        return fail("input exceeds 16 MiB");
    if (ag_parse_problem(text, len, &g_prob, err, sizeof err) < 0)
        return fail(err);
    free(text);
    text = NULL;
    if (g_level == 1)
        ag_run_l1(&g_prob, g_cap, g_max_size, &g_out);
    else
        ag_run_l3(&g_prob, &g_l3, &g_out);
    fwrite(g_out.s, 1, g_out.len, stdout);
    fflush(stdout);
    ag_buf_free(&g_out);
    ag_free_problem(&g_prob);
    return 0;
}
