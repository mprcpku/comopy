# 4-bit full adder for cocotb integration testing.

import comopy.spyre as sr


class FullAdder(sr.RawModule):
    @sr.build
    def ports(s):
        s.a = sr.Input(4)
        s.b = sr.Input(4)
        s.cin = sr.Input()
        s.sum = sr.Output(4)
        s.cout = sr.Output()

    @sr.build
    def calculate(s):
        s.result = sr.Logic(5)
        s.result @= s.a.ext(5) + s.b.ext(5) + s.cin.ext(5)
        s.sum @= s.result[:4]
        s.cout @= s.result[4]
