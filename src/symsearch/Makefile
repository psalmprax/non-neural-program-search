CC ?= gcc
CFLAGS ?= -O3 -std=gnu11 -Wall -Wextra -Werror

symsearch: symsearch.c
	$(CC) $(CFLAGS) -o $@ $<

clean:
	rm -f symsearch

.PHONY: clean
