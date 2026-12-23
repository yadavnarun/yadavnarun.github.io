#!/bin/bash
# Checks for heavy.py: ./heavy-test.sh, next to it. About 15 seconds, starts nothing big, cleans up after itself.
# From https://narun.in/notes/coding-agents-one-laptop (MIT licence)
P="${PY:-python3}"; HERE=$(cd "$(dirname "$0")" && pwd); H="$P -I ${HEAVY:-$HERE/heavy.py} --min-free 5 --min-disk 1"; D=$(mktemp -d); cd $D
t() { local want=$1 name=$2; shift 2; HEAVY_LOCK=$D/$RANDOM$RANDOM.lock "$@" >/dev/null 2>$D/err$BASHPID; local got=$?; [ $got = $want ] && echo "ok   $name" || { echo "BAD  $name: $got, wanted $want"; cat $D/err$BASHPID; }; }
excl() { export HEAVY_LOCK; for i in 1 2 3 4; do $H -- sh -c "echo in >> $D/x; sleep .4; echo out >> $D/x" & done; wait; [ "$(tr '\n' ' ' < $D/x)" = "in out in out in out in out " ]; }
crash() { export HEAVY_LOCK; $H sleep 4 & P1=$!; sleep 1.2; kill -9 $P1; $H --wait 1 true; [ $? = 75 ] && $H --wait 6 true; }
term() { export HEAVY_LOCK; $H -- sh -c "sleep 77.$$ & sleep 78.$$" & P1=$!; sleep 1.2; kill -$1 $P1; wait $P1; ! pgrep -f "sleep 7[78][.]$$" >/dev/null; }
twice() { export HEAVY_LOCK; $H -- sh -c "trap '' TERM; sleep 71.$$; sleep 71.$$" & P1=$!; sleep 1.2; kill -TERM $P1; sleep .3; kill -TERM $P1; wait $P1; ! pgrep -f "sleep 71[.]$$" >/dev/null; }
stubborn() { export HEAVY_LOCK; $H --turn 0.02 -- sh -c "sh -c 'trap \"\" TERM; while :; do sleep 0.2; done; echo stub.$$' & exec sleep 72.$$"; ! pgrep -f "stub[.]$$" >/dev/null; }
busy() { export HEAVY_LOCK; $H sleep 4 & sleep 1; $H --wait 1 true; r=$?; wait; return $r; }
DETACH='import subprocess,sys,time; subprocess.Popen([sys.executable,"-c",sys.argv[1]],start_new_session=True); time.sleep(float((sys.argv+[20])[2]))'
detached() { export HEAVY_LOCK; $H -- python3 -c "$DETACH" "import time;time.sleep(30) # det.$$" 3; ! pgrep -f "det[.]$$" >/dev/null; }
orphan() { export HEAVY_LOCK; $H -- sh -c "sleep 20 >/dev/null 2>&1 &" ; $H --wait 2 true; }
batch() { export HEAVY_LOCK; printf '0.01 echo a >> %s/b\n# note\n0.01 echo b >> %s/b\n' $D $D > $D/j; $H --batch $D/j && [ "$(tr -d '\n' < $D/b)" = ab ]; }
full() { export HEAVY_LOCK; printf '0.05 echo f >> %s/f\n0.05 echo g >> %s/f\n' $D $D > $D/jf; $H --turn 0.05 --batch $D/jf && [ "$(tr -d '\n' < $D/f)" = fg ]; }
nestb() { export HEAVY_LOCK; echo "0.01 echo n >> $D/n" > $D/jn; $H --turn 0.2 -- $H --batch $D/jn && [ "$(cat $D/n)" = n ]; }
late() { export HEAVY_LOCK; printf '0.03 sleep 1.5; echo l >> %s/l\n0.03 echo m >> %s/l\n' $D $D > $D/jl; $H --turn 0.03 --wait 1 --batch $D/jl & P1=$!; sleep .7; $H sleep 3 & wait $P1; r=$?; wait; [ $r = 0 ] && [ "$(tr -d '\n' < $D/l)" = lm ]; }
quick() { export HEAVY_LOCK; $H sleep 3 & sleep .7; HEAVY_LOCK=$D/quick.lock $H --wait 1 true; r=$?; wait; return $r; }
t 0 "one at a time" excl &
t 0 "kill -9 the wrapper: job keeps the lock, then it frees itself" crash &
t 0 "SIGTERM kills the job and its children" term TERM &
t 75 "queue timeout says 75" busy &
t 0 "a leftover child does not keep the lock" orphan &
t 0 "a job that ignores SIGTERM still goes, even with a second SIGTERM" twice &
t 0 "a child that ignores SIGTERM goes with the job" stubborn &
t 0 "a child that detached itself goes with the job" detached &
wait
t 124 "turn limit says 124" $H --turn 0.02 sleep 20 &
t 125 "memory limit says 125" $H --max-gb 0.2 -- python3 -c "import time;b=bytearray(b'x')*400_000_000;time.sleep(20)" &
t 125 "disk floor says 125" $H --min-disk 99999 -- sleep 20 &
t 125 "memory limit counts a child that detached itself" $H --max-gb 0.2 -- python3 -c "$DETACH" "import time;b=bytearray(b'x')*400_000_000;time.sleep(20)" &
t 7 "passes the command's own exit code on" $H -- sh -c "exit 7" &
t 137 "a job killed by a signal says 128 + signal" $H -- sh -c 'kill -9 $$' &
t 127 "missing command says 127" $H no-such-command-here &
t 0 "nested call does not wait for itself" $H -- $H true &
t 0 "nested batch does not wait for itself" nestb &
t 0 "batch runs in order" batch &
t 0 "batch job as long as the turn still runs" full &
t 0 "a batch that has started never says nothing ran" late &
t 0 "a second lock is a second lane" quick &
wait
t 0 "closing the terminal (SIGHUP) stops the job" term HUP
rm -rf $D
