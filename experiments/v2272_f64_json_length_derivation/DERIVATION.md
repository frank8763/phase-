# Conditional finite-float token bound for the unchanged record format

The claim is conditional: a finite, exact Python float, binary64, formatted by
the unmodified CPython3.10.20 repr/JSON behavior described below, needs at most
24 ASCII bytes as a JSON number token. This is an argument about the formatter
contract, not a proof that the deployed executable/extension and ambient module
globals equal the upstream sources. Those runtime bindings remain unqualified.

Both standard JSON paths use float repr for finite numbers: the C accelerator
uses the float type's repr slot; the Python encoder binds float.__repr__.
The float implementation requests repr formatting with the integer-dot flag.
[JSON C source](https://github.com/python/cpython/blob/v3.10.20/Modules/_json.c),
[Python encoder](https://github.com/python/cpython/blob/v3.10.20/Lib/json/encoder.py),
[float implementation](https://github.com/python/cpython/blob/v3.10.20/Objects/floatobject.c).

The upstream shortest formatter uses dtoa mode0. Its contract selects the
shortest decimal sequence that roundtrips under nearest rounding. Binary64's
17 significant decimal digits suffice for roundtrip, so a shortest sequence
cannot need more. The fallback source also specifies17-digit repr precision.
This uses the documented formatter/roundtrip contract; it does not formally
verify the C algorithm or compiler.
[conversion source](https://github.com/python/cpython/blob/v3.10.20/Python/pystrtod.c),
[dtoa source and its license notice](https://github.com/python/cpython/blob/v3.10.20/Python/dtoa.c).

For binary64, the decimal exponent of a nonzero finite output is between-324
and308. Relevant integer checks are `10**15 < 2**53 < 10**16`,
`10**308 < 2**1024 < 10**309`, and `10**323 < 2**1074 < 10**324`.
These checks support the precision/exponent accounting; they are not a
standalone proof of the roundtrip theorem.

In exponential notation, allow1sign,17digits,1point,1exponent marker,
1exponent sign and3exponent digits:24bytes. In fixed notation the source uses
decimal-point positions-3 through16; leading-zero or integer-dot padding gives
at most23bytes. Signed zero is included. The integer branch model checked all
680fixed and21522exponential sign/digit-length/position cases. It enumerates
abstract lengths, not all floating-point values or physical records.
[notation cutoff and padding](https://github.com/python/cpython/blob/v3.10.20/Python/pystrtod.c).

For the existing closed sensor schema,68tokens plus keys/punctuation and the
five-digit native tick give1766compact/1840default bytes. The six-item command
row has five floats plus one bool:132compact/137default; the existing singleton
indentation gives171bytes. Thus the old4096/256 allowances and24-byte check stay
unchanged. No encoder, safety threshold, codec, layout or corpus was modified.

Nonfinite values, custom float subclasses/encoders, error strings/chains,
initialization, contacts/API bounds and all-in record lifecycle/capacity are
outside this argument. It neither admits a new plant nor changes any120/20/new8
count;48formal tasks remain unexecuted. The upstream texts and license are
received-text evidence in the new Release, not installed dependencies. Host
version/float-info observations alone do not prove source/binary identity.
