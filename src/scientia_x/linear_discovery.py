"""Discover a scalar linear recurrence from finite-field observations.

Berlekamp--Massey over one declared prime field. A fitted candidate is not
a global identity until an independent system-level certificate is checked.
"""
MODULUS = 1_000_003
MAX_ORDER = 128


def discover(observations):
    if (type(observations) is not list or not 8 <= len(observations) <= 512
            or any(type(x) is not int or not 0 <= x < MODULUS for x in observations)):
        raise ValueError("expected canonical finite-field observations")
    p = MODULUS
    connection, prior = [1], [1]
    order, shift, previous = 0, 1, 1
    for i, value in enumerate(observations):
        discrepancy = (value + sum(connection[j]*observations[i-j]
                                   for j in range(1,order+1))) % p
        if not discrepancy:
            shift += 1
            continue
        saved = connection[:]
        factor = discrepancy * pow(previous,-1,p) % p
        if len(connection) < len(prior)+shift:
            connection.extend([0]*(len(prior)+shift-len(connection)))
        for j,c in enumerate(prior):
            connection[j+shift] = (connection[j+shift]-factor*c)%p
        if 2*order <= i:
            order = i+1-order
            prior,previous,shift = saved,discrepancy,1
        else:
            shift += 1
    # Demand two observation lengths per fitted degree plus at least 4
    # extra observations. Preserve zero tail coefficients (transients).
    if order > MAX_ORDER or 2*order+4 > len(observations):
        raise ValueError("insufficient observations for a bounded recurrence")
    lag = (connection+[0]*order)[1:order+1]
    if any((observations[i]+sum(lag[j]*observations[i-j-1] for j in range(order)))%p
           for i in range(order,len(observations))):
        raise ArithmeticError("invalid fitted connection")
    return dict(modulus=p,lag=lag,initial=observations[:order],observed=len(observations))
