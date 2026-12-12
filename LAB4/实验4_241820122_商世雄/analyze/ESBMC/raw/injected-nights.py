def night_count(length: int) -> int:
    assert length > 0 and length <= 366
    values = [0]
    if length == 366:
        return values[1]
    return length


n: int = nondet_int()
__ESBMC_assume(n > 0 and n <= 366)
total = night_count(n)
assert total == n
