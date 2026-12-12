#!/bin/bash
B=/root/esbmc/release/bin/esbmc
cd /mnt/c/Users/11690/AppData/Local/Temp/opencode/esbmc-work
timeout 150 $B injected/nights.py --unwind 3 --no-unwinding-assertions > injected/nights.out 2>&1; echo "exit: $?" >> injected/nights.out
timeout 150 $B injected/money.py --unwind 3 --no-unwinding-assertions > injected/money.out 2>&1; echo "exit: $?" >> injected/money.out
timeout 150 $B injected/money_fstring.py --unwind 3 --no-unwinding-assertions > injected/money_fstring.out 2>&1; echo "exit: $?" >> injected/money_fstring.out
timeout 150 $B injected/stock.py --unwind 3 --no-unwinding-assertions > injected/stock.out 2>&1; echo "exit: $?" >> injected/stock.out
timeout 150 $B repaired/nights.py --unwind 3 --no-unwinding-assertions > repaired/nights.out 2>&1; echo "exit: $?" >> repaired/nights.out
timeout 150 $B repaired/money.py --unwind 3 --no-unwinding-assertions > repaired/money.out 2>&1; echo "exit: $?" >> repaired/money.out
timeout 150 $B repaired/money_fstring.py --unwind 3 --no-unwinding-assertions > repaired/money_fstring.out 2>&1; echo "exit: $?" >> repaired/money_fstring.out
timeout 150 $B repaired/stock.py --unwind 3 --no-unwinding-assertions > repaired/stock.out 2>&1; echo "exit: $?" >> repaired/stock.out
