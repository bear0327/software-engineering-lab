def may_apply(supply: int, reserved: int, delta: int, sold_out: int) -> bool:
    after = reserved + delta
    return after >= 0 and after <= supply and (delta <= 0 or sold_out == 0)


supply: int = nondet_int()
reserved: int = nondet_int()
delta: int = nondet_int()
sold_out: int = nondet_int()
__ESBMC_assume(supply >= 0 and supply <= 1000 and reserved >= 0 and reserved <= supply)
__ESBMC_assume(delta != 0 and delta >= -1000 and delta <= 1000)
__ESBMC_assume(sold_out == 0 or sold_out == 1)
if may_apply(supply, reserved, delta, sold_out):
    assert sold_out == 0 or delta <= 0
