def money_cents(value: int) -> int:
    return amount_in_cents // 100


x: int = nondet_int()
__ESBMC_assume(x > 0 and x < 1000000000)
r = money_cents(x)
assert r >= 0
