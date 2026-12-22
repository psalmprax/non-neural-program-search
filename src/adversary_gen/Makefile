# advgen: levels L1 and L3 of the UMSD adversary generator.
#   make        builds ./advgen
#   make test   builds and runs the tests (exit status 0 only if all pass)
#   make CC=clang ...   to build with clang

CC = cc
CFLAGS = -std=c11 -O2 -Wall -Wextra -Werror
LDLIBS = -lm

LIBSRCS = util.c parse.c eval.c bigint.c burnside.c enumerate.c l1.c l3.c
LIBOBJS = $(LIBSRCS:.c=.o)

all: advgen

advgen: $(LIBOBJS) main.o
	$(CC) $(CFLAGS) -o $@ $(LIBOBJS) main.o $(LDLIBS)

util.o: util.c advgen.h
	$(CC) $(CFLAGS) -c -o $@ util.c
parse.o: parse.c advgen.h
	$(CC) $(CFLAGS) -c -o $@ parse.c
eval.o: eval.c advgen.h
	$(CC) $(CFLAGS) -c -o $@ eval.c
bigint.o: bigint.c advgen.h
	$(CC) $(CFLAGS) -c -o $@ bigint.c
burnside.o: burnside.c advgen.h
	$(CC) $(CFLAGS) -c -o $@ burnside.c
enumerate.o: enumerate.c advgen.h
	$(CC) $(CFLAGS) -c -o $@ enumerate.c
l1.o: l1.c advgen.h
	$(CC) $(CFLAGS) -c -o $@ l1.c
l3.o: l3.c advgen.h
	$(CC) $(CFLAGS) -c -o $@ l3.c
main.o: main.c advgen.h
	$(CC) $(CFLAGS) -c -o $@ main.c

# Unit tests link the program's modules; the independent checker shares no
# code with the program.
tests/unit_tests: tests/unit_tests.c $(LIBOBJS) advgen.h
	$(CC) $(CFLAGS) -I. -o $@ tests/unit_tests.c $(LIBOBJS) $(LDLIBS)

tests/indep: tests/indep.c
	$(CC) $(CFLAGS) -o $@ tests/indep.c $(LDLIBS)

test: advgen tests/unit_tests tests/indep
	@sh tests/run_tests.sh

clean:
	rm -f advgen *.o tests/unit_tests tests/indep
	rm -rf tests/out

.PHONY: all test clean
