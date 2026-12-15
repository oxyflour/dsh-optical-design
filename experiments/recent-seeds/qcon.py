"""Qcon (Forbes) polynomial basis and conversion to even-power asphere terms.

Recurrence from OpTaliX reference manual (Eq. 8.14):
  Q0(x)=1, Q1(x)=6x-5
  Qn(x) = ((2n+3)*(((n+1)(n+2))(2x-1)-4)*Q_{n-1}(x)
           - (n-1)(n+2)(n+3)*Q_{n-2}(x)) / (n(n+1)(n+4))
The Qcon sag is  z = base_conic + u^4 * sum_n a_n Q_n(u^2), u=r/r_norm.
"""
import numpy as np


def qcon_coeffs(nmax):
    """Return list of coefficient arrays (in x=u^2) for Q_0..Q_nmax."""
    qs = [np.array([1.0]), np.array([-5.0, 6.0])]
    if nmax == 0:
        return qs[:1]
    for n in range(2, nmax + 1):
        # (n+1)(n+2)(2x-1) - 4
        a = (n + 1) * (n + 2)
        factor = np.array([-a - 4.0, 2.0 * a])  # x^0, x^1
        # multiply factor * Q_{n-1}
        qm1 = qs[n - 1]
        term = np.convolve(factor, qm1)
        term *= (2 * n + 3)
        qm2 = qs[n - 2]
        term[: qm2.size] -= (n - 1) * (n + 2) * (n + 3) * qm2
        term /= n * (n + 1) * (n + 4)
        qs.append(term)
    return qs


def qcon_even_coeffs(a_coeffs, r_norm):
    """Return even-asphere coefficients A2..A_{4+2*nmax} in r.

    A2 is zero (u^4 starts at r^4).  a_coeffs[n] multiplies Q_n.
    base conic is kept separately (k=0 in the source data).
    """
    qs = qcon_coeffs(len(a_coeffs) - 1)
    max_x = max(q.size for q in qs) + 2
    poly = np.zeros(max_x)  # polynomial in x
    for a, q in zip(a_coeffs, qs):
        poly[: q.size] += a * q
    # u^4 * poly(u^2) = (r/rn)^4 * poly(r^2/rn^2)
    # coefficient of r^(4+2k) is poly[k] / rn^(4+2k)
    out = []
    for k, c in enumerate(poly):
        order = 4 + 2 * k
        out.append(c / (r_norm ** order))
    # out[0] is A4, out[1] A6, ...
    return out


if __name__ == "__main__":
    qs = qcon_coeffs(8)
    for i, q in enumerate(qs):
        print(f"Q{i}:", np.array2string(q, precision=6, suppress_small=True))
