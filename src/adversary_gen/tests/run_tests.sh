#!/bin/sh
# advgen's tests: the unit tests, then end-to-end runs of ./advgen whose
# outputs are checked by tests/indep (an independent checker that shares no
# code with advgen).  Exit status 0 only if every check passes.
set -u
cd "$(dirname "$0")/.." || exit 1
ADV=./advgen
IND=./tests/indep
P=tests/problems
I=tests/invalid
O=tests/out
rm -rf "$O"
mkdir -p "$O"
pass=0
fail=0

ok() { pass=$((pass + 1)); }
no() {
    fail=$((fail + 1))
    echo "  FAIL: $*"
}

# run NAME STATUS INPUT ARGS...: run advgen, keep the output, check the exit
# status and that nothing went to standard error.
run() {
    name=$1
    want=$2
    input=$3
    shift 3
    "$ADV" "$@" <"$input" >"$O/$name.json" 2>"$O/$name.err"
    st=$?
    if [ "$st" -eq "$want" ]; then ok; else no "$name: exit status $st, expected $want"; fi
    if [ -s "$O/$name.err" ]; then no "$name: wrote to standard error"; else ok; fi
}
# same NAME TEXT: the output is exactly TEXT and a newline
same() {
    printf '%s\n' "$2" >"$O/$1.expected"
    if cmp -s "$O/$1.json" "$O/$1.expected"; then ok; else no "$1: got $(cat "$O/$1.json")"; fi
}
# has NAME TEXT: the output contains TEXT
has() {
    if grep -qF -- "$2" "$O/$1.json"; then ok; else no "$1: output lacks $2: $(cut -c1-300 "$O/$1.json")"; fi
}
# indep ARGS...: the independent checker passes
indep() {
    if "$IND" "$@" >"$O/indep.log" 2>&1; then ok; else no "indep $*: $(cat "$O/indep.log")"; fi
}
# indep_rejects ARGS...: the independent checker fails (negative controls)
indep_rejects() {
    if "$IND" "$@" >"$O/indep.log" 2>&1; then no "indep accepted a corrupted output: $*"; else ok; fi
}
# witness_checked NAME PROBLEM: if NAME's output is a WITNESS, re-check it
witness_checked() {
    if grep -qF '"verdict":"WITNESS"' "$O/$1.json"; then indep witness "$2" "$O/$1.json"; fi
}

echo "== unit tests"
./tests/unit_tests >"$O/unit.log" 2>&1
ust=$?
grep FAIL "$O/unit.log"
up=$(sed -n 's/^unit: \([0-9]*\) passed, \([0-9]*\) failed$/\1/p' "$O/unit.log")
uf=$(sed -n 's/^unit: \([0-9]*\) passed, \([0-9]*\) failed$/\2/p' "$O/unit.log")
if [ -z "$up" ] || [ -z "$uf" ]; then
    no "unit tests did not report (status $ust)"
    up=0
    uf=0
elif [ "$ust" -ne 0 ] && [ "$uf" -eq 0 ]; then
    no "unit tests exited with status $ust"
fi
echo "   unit: $up passed, $uf failed"

echo "== section 6: class counts (binary 1, 10, 3330; unary 1, 3, 7)"
run bin_counts 0 $P/binary_true.txt L1
has bin_counts '"verdict":"EXHAUSTED","level":"L1","n":3,"sizes_exhausted":[1,2,3],"consumed":{"classes":3341,'
has bin_counts '"classes_per_size":{"1":1,"2":10,"3":3330}}}'
indep l1 $P/binary_true.txt $O/bin_counts.json 50000 3
run un_counts 0 $P/unary_true.txt L1
has un_counts '"classes_per_size":{"1":1,"2":3,"3":7}}}'
indep l1 $P/unary_true.txt $O/un_counts.json 50000 3
run un_counts8 0 $P/unary_true.txt L1 --max-size 8
has un_counts8 '"classes_per_size":{"1":1,"2":3,"3":7,"4":19,"5":47,"6":130,"7":343,"8":951}}}'
run un_counts6 0 $P/unary_true.txt L1 --max-size 6
indep l1 $P/unary_true.txt $O/un_counts6.json 50000 6

echo "== section 6: associativity => squares commute, witness at n=2"
run sq_l1 0 $P/sq_commute.txt L1
same sq_l1 '{"verdict":"WITNESS","level":"L1","n":2,"structure":{"mul":[0,0,1,1]},"assignment":{"x":0,"y":1},"consumed":{"classes":5,"structures":5,"classes_per_size":{"1":1,"2":4}}}'
indep witness $P/sq_commute.txt $O/sq_l1.json
indep l1 $P/sq_commute.txt $O/sq_l1.json 50000 3

echo "== section 6: group axioms => commutativity, EXHAUSTED(2), stopped_before 3"
run grp_l1 0 $P/group_comm.txt L1
has grp_l1 '{"verdict":"EXHAUSTED","level":"L1","n":2,"sizes_exhausted":[1,2],"stopped_before":3,"classes_at_next_size":265842,"consumed":{"classes":65,'
has grp_l1 '"classes_per_size":{"1":1,"2":64}}}'
indep l1 $P/group_comm.txt $O/grp_l1.json 50000 3

echo "== section 6: theorems never give a witness (L1 and L3)"
for t in assoc_assoc inj_surj; do
    run thm_$t 0 $P/$t.txt L1
    has thm_$t '"verdict":"EXHAUSTED"'
    indep l1 $P/$t.txt $O/thm_$t.json 50000 3
    for seed in 1 2 3 18446744073709551615; do
        run thm_${t}_l3_$seed 0 $P/$t.txt L3 --seed $seed --restarts 300
        has thm_${t}_l3_$seed '"verdict":"BUDGET_SPENT"'
        indep l3 $P/$t.txt $O/thm_${t}_l3_$seed.json $seed 300 2000 5,6
    done
done
run thm_assoc_l3_default 0 $P/assoc_assoc.txt L3 --seed 20261222
has thm_assoc_l3_default '"verdict":"BUDGET_SPENT","level":"L3","consumed":{"seed":20261222,"restarts":10000,'
indep l3 $P/assoc_assoc.txt $O/thm_assoc_l3_default.json 20261222 10000 2000 5,6

echo "== section 6: invalid input exits with status 2 and one JSON error object"
for f in $I/*.txt; do
    b=$(basename "$f" .txt)
    run bad_$b 2 "$f" L1
    indep error $O/bad_$b.json
    run bad3_$b 2 "$f" L3 --seed 1
    indep error $O/bad3_$b.json
done
i=0
for args in "" "L2" "l1" "L1 --cap" "L1 --cap -1" "L1 --cap 18446744073709551616" "L1 --cap 1e3" \
    "L1 --max-size 0" "L1 --max-size 9" "L1 --cap 5 --cap 6" "L1 --seed 1" "L1 --max-size=3" \
    "L3" "L3 --seed" "L3 --seed x" "L3 --seed -1" "L3 --seed 18446744073709551616" \
    "L3 --seed 1 --restarts 4294967296" "L3 --seed 1 --steps -2" "L3 --seed 1 --sizes 0" \
    "L3 --seed 1 --sizes 5,,6" "L3 --seed 1 --sizes 5,6," "L3 --seed 1 --sizes ,5" \
    "L3 --seed 1 --sizes 5;6" "L3 --seed 1 --cap 5" "L3 --seed 1 --seed 2" "L3 --restarts 5"; do
    i=$((i + 1))
    # shellcheck disable=SC2086
    run arg_$i 2 $P/sq_commute.txt $args
    indep error $O/arg_$i.json
done
"$ADV" L3 --seed 1 --sizes "" <$P/sq_commute.txt >$O/arg_empty_sizes.json 2>&1
if [ $? -eq 2 ]; then ok; else no "--sizes '' accepted"; fi
indep error $O/arg_empty_sizes.json

echo "== the cap rule"
run cap0 0 $P/binary_true.txt L1 --cap 0
same cap0 '{"verdict":"EXHAUSTED","level":"L1","n":0,"sizes_exhausted":[],"stopped_before":1,"classes_at_next_size":1,"consumed":{"classes":0,"structures":0,"classes_per_size":{}}}'
indep l1 $P/binary_true.txt $O/cap0.json 0 3
for c in 1 10 11 3340 3341 18446744073709551615; do
    run cap_$c 0 $P/binary_true.txt L1 --cap $c
    indep l1 $P/binary_true.txt $O/cap_$c.json $c 3
done
has cap_10 '"n":1,"sizes_exhausted":[1],"stopped_before":2,"classes_at_next_size":10,'
has cap_11 '"n":2,"sizes_exhausted":[1,2],"stopped_before":3,"classes_at_next_size":3330,'
has cap_3340 '"stopped_before":3,"classes_at_next_size":3330,'
has cap_3341 '"n":3,"sizes_exhausted":[1,2,3],"consumed"'
for c in 64 65; do
    run grp_cap_$c 0 $P/group_comm.txt L1 --cap $c
    indep l1 $P/group_comm.txt $O/grp_cap_$c.json $c 3
done
has grp_cap_64 '"n":1,"sizes_exhausted":[1],"stopped_before":2,"classes_at_next_size":64,'
has grp_cap_65 '"n":2,"sizes_exhausted":[1,2],"stopped_before":3,"classes_at_next_size":265842,'
run two_binary 0 $P/two_binary_true.txt L1
has two_binary '"n":2,"sizes_exhausted":[1,2],"stopped_before":3,"classes_at_next_size":64573605,'
run two_binary_m2 0 $P/two_binary_true.txt L1 --max-size 2
indep l1 $P/two_binary_true.txt $O/two_binary_m2.json 50000 2
run lattice_l1 0 $P/lattice_distrib.txt L1
has lattice_l1 '"stopped_before":3,"classes_at_next_size":64573605,'
run tern_l1 0 $P/majority_proj.txt L1
indep l1 $P/majority_proj.txt $O/tern_l1.json 50000 3
run tern_true 0 $P/majority_proj.txt L1 --cap 137
has tern_true '"verdict":"WITNESS"'
printf 'symbol m 3\nconsequence t true\n' >$O/ternary_true.txt
run tern_cap 0 $O/ternary_true.txt L1
has tern_cap '"n":2,"sizes_exhausted":[1,2],"stopped_before":3,"classes_at_next_size":1270933717887,'
printf 'symbol a 3\nsymbol b 3\nsymbol c 3\nsymbol d 3\nsymbol e 3\nsymbol f 3\nsymbol g 3\nsymbol h 3\nconsequence t true\n' >$O/eight_ternary.txt
run eight_ternary 0 $O/eight_ternary.txt L1
has eight_ternary '"n":1,"sizes_exhausted":[1],"stopped_before":2,"classes_at_next_size":9223372039002259456,'
# a class count beyond 64 bits, printed exactly (value from a separate Python computation)
run five_binary 0 $P/five_binary_true.txt L1 --cap 1000000
has five_binary '"n":2,"sizes_exhausted":[1,2],"stopped_before":3,"classes_at_next_size":492385451093553791610,'
has five_binary '"classes_per_size":{"1":1,"2":524800}}}'
run five_binary_m2 0 $P/five_binary_true.txt L1 --cap 1000000 --max-size 2
indep l1 $P/five_binary_true.txt $O/five_binary_m2.json 1000000 2

echo "== L1 on more signatures and formulas (each compared with the brute force)"
for t in fixed_point const_ternary nested_quant nested_forall no_symbols inconsistent conseq_false \
    keywords_as_names monoid_comm quasigroup_comm band_comm semigroup_comm depth64; do
    run l1_$t 0 $P/$t.txt L1
    indep l1 $P/$t.txt $O/l1_$t.json 50000 3
    witness_checked l1_$t $P/$t.txt
done
same l1_fixed_point '{"verdict":"WITNESS","level":"L1","n":2,"structure":{"f":[1,0]},"assignment":{},"consumed":{"classes":4,"structures":4,"classes_per_size":{"1":1,"2":3}}}'
has l1_no_symbols '"n":2,"structure":{},"assignment":{"x":0,"y":1},'
has l1_conseq_false '{"verdict":"WITNESS","level":"L1","n":1,"structure":{"mul":[0]},"assignment":{},'
has l1_inconsistent '"verdict":"EXHAUSTED","level":"L1","n":3,'
for m in 1 2 4 5; do
    run fp_m$m 0 $P/fixed_point.txt L1 --max-size $m
    indep l1 $P/fixed_point.txt $O/fp_m$m.json 50000 $m
done
has fp_m1 '{"verdict":"EXHAUSTED","level":"L1","n":1,"sizes_exhausted":[1],"consumed"'

echo "== L1 determinism"
for t in sq_commute group_comm assoc_assoc quasigroup_comm; do
    "$ADV" L1 <$P/$t.txt >$O/det_a.json
    "$ADV" L1 <$P/$t.txt >$O/det_b.json
    if cmp -s $O/det_a.json $O/det_b.json; then ok; else no "L1 not deterministic on $t"; fi
done

echo "== L3: witnesses, all re-checked independently"
for t in sq_commute semigroup_comm monoid_comm band_comm quasigroup_comm lattice_distrib majority_proj \
    const_ternary nested_quant nested_forall fixed_point no_symbols conseq_false keywords_as_names; do
    for seed in 1 7; do
        run l3_${t}_$seed 0 $P/$t.txt L3 --seed $seed --restarts 1000
        has l3_${t}_$seed '"verdict":"WITNESS","level":"L3"'
        indep l3 $P/$t.txt $O/l3_${t}_$seed.json $seed 1000 2000 5,6
    done
done
run l3_sq_default 0 $P/sq_commute.txt L3 --seed 1
indep l3 $P/sq_commute.txt $O/l3_sq_default.json 1 10000 2000 5,6

echo "== L3: determinism for a fixed seed, sizes, budgets, UNAVAILABLE"
for t in lattice_distrib group_comm quasigroup_comm; do
    "$ADV" L3 --seed 99 --restarts 40 <$P/$t.txt >$O/l3det_a.json
    "$ADV" L3 --seed 99 --restarts 40 <$P/$t.txt >$O/l3det_b.json
    if cmp -s $O/l3det_a.json $O/l3det_b.json; then ok; else no "L3 not deterministic on $t"; fi
done
run l3_grp 0 $P/group_comm.txt L3 --seed 5 --restarts 30
same l3_grp "$(cat $O/l3_grp.json)"
indep l3 $P/group_comm.txt $O/l3_grp.json 5 30 2000 5,6
run l3_n1 0 $P/conseq_false.txt L3 --seed 3 --sizes 1
has l3_n1 '{"verdict":"WITNESS","level":"L3","n":1,"structure":{"mul":[0]},"assignment":{},"consumed":{"seed":3,"restarts":1,"steps":0,"models":1}}'
run l3_incons 0 $P/inconsistent.txt L3 --seed 3 --restarts 50
same l3_incons '{"verdict":"BUDGET_SPENT","level":"L3","consumed":{"seed":3,"restarts":50,"steps":0,"models":0}}'
run l3_r0 0 $P/sq_commute.txt L3 --seed 3 --restarts 0
same l3_r0 '{"verdict":"BUDGET_SPENT","level":"L3","consumed":{"seed":3,"restarts":0,"steps":0,"models":0}}'
run l3_s0 0 $P/assoc_assoc.txt L3 --seed 3 --restarts 200 --steps 0
has l3_s0 '"restarts":200,"steps":0,'
indep l3 $P/assoc_assoc.txt $O/l3_s0.json 3 200 0 5,6
run l3_sizes 0 $P/lattice_distrib.txt L3 --seed 8 --restarts 100 --sizes 4,5,6,7
indep l3 $P/lattice_distrib.txt $O/l3_sizes.json 8 100 2000 4,5,6,7
run l3_big 0 $P/sq_commute.txt L3 --seed 1 --sizes 300
same l3_big '{"verdict":"UNAVAILABLE","level":"L3","reason":"size 300 exceeds the largest supported size 255","consumed":{"seed":1,"restarts":0,"steps":0,"models":0}}'
indep l3 $P/sq_commute.txt $O/l3_big.json 1 10000 2000 300
run l3_big_unused 0 $P/sq_commute.txt L3 --seed 1 --sizes 5,300 --restarts 1
has l3_big_unused '"level":"L3"'
printf 'symbol t 3\nsymbol u 3\naxiom a (forall (x y z w) (= (t x y z) (u y z w)))\nconsequence c true\n' >$O/huge.txt
run l3_huge 0 $O/huge.txt L3 --seed 1 --sizes 200
has l3_huge '"verdict":"UNAVAILABLE","level":"L3","reason":"size 200:'

echo "== negative controls: the independent checker rejects corrupted outputs"
sed 's/"mul":\[0,0,1,1\]/"mul":[0,1,1,1]/' $O/sq_l1.json >$O/bad_table.json
indep_rejects witness $P/sq_commute.txt $O/bad_table.json
sed 's/"y":1/"y":0/' $O/sq_l1.json >$O/bad_assign.json
indep_rejects witness $P/sq_commute.txt $O/bad_assign.json
sed 's/"classes":5/"classes":6/' $O/sq_l1.json >$O/bad_classes.json
indep_rejects l1 $P/sq_commute.txt $O/bad_classes.json 50000 3
sed 's/265842/265843/' $O/grp_l1.json >$O/bad_next.json
indep_rejects l1 $P/group_comm.txt $O/bad_next.json 50000 3
sed 's/"assignment"/"zassignment"/' $O/sq_l1.json >$O/bad_key.json
indep_rejects witness $P/sq_commute.txt $O/bad_key.json
printf '{"verdict":"WITNESS","level":"L1","n":2,"structure":{"mul":[0,0,0,1]},"assignment":{"x":0,"y":1},"consumed":{"classes":2,"structures":2,"classes_per_size":{"1":1,"2":1}}}\n' >$O/bad_order.json
indep_rejects l1 $P/sq_commute.txt $O/bad_order.json 50000 3
sed 's/,"level"/, "level"/' $O/sq_l1.json >$O/bad_space.json
indep_rejects witness $P/sq_commute.txt $O/bad_space.json
printf '{"error":"no space after the colon"}\n' >$O/bad_error.json
indep_rejects error $O/bad_error.json

echo "== other builds give the same bytes (gcc -O0, and clang if installed)"
cc -std=c11 -O0 -Wall -Wextra -Werror -o $O/advgen_O0 util.c parse.c eval.c bigint.c burnside.c enumerate.c l1.c l3.c main.c -lm || no "gcc -O0 build failed"
builds="$O/advgen_O0"
if command -v clang >/dev/null 2>&1; then
    clang -std=c11 -O2 -Wall -Wextra -Werror -o $O/advgen_clang util.c parse.c eval.c bigint.c burnside.c enumerate.c l1.c l3.c main.c -lm || no "clang build failed"
    builds="$builds $O/advgen_clang"
fi
for b in $builds; do
    for t in sq_commute group_comm lattice_distrib quasigroup_comm; do
        "$ADV" L1 <$P/$t.txt >$O/x_a.json
        "$b" L1 <$P/$t.txt >$O/x_b.json
        if cmp -s $O/x_a.json $O/x_b.json; then ok; else no "$b L1 differs on $t"; fi
        "$ADV" L3 --seed 12345 --restarts 25 <$P/$t.txt >$O/x_a.json
        "$b" L3 --seed 12345 --restarts 25 <$P/$t.txt >$O/x_b.json
        if cmp -s $O/x_a.json $O/x_b.json; then ok; else no "$b L3 differs on $t"; fi
    done
done

total_pass=$((pass + up))
total_fail=$((fail + uf))
echo "end-to-end: $pass passed, $fail failed"
echo "make test: $total_pass passed, $total_fail failed"
[ "$total_fail" -eq 0 ]
