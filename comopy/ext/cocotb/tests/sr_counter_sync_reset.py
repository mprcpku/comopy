# 4-bit counter with synchronous reset for cocotb integration testing.

import comopy.spyre as sr


class CounterSyncReset(sr.SyncResetModule):
    @sr.build
    def ports(s):
        s.enable = sr.Input()
        s.count = sr.Output(4)
        s.skipped = sr.Output()

    @sr.comb
    def update(s):
        s.skipped /= s.rst_n & ~s.enable

    @sr.seq
    def update_ff(s):
        if not s.rst_n:
            s.count <<= 0
        elif s.enable:
            s.count <<= s.count + 1
