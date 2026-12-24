"""Small verification of the TSV aggregator. Not a study result."""
from activity import daily
import numpy as np

raw=b"1\t1383260400000\t0\t1\t\t\t2\t4\r\n1\t1383260400000\t39\t3.1\t4\t\t\t1\n10000\t1383261000000\t39\t\t\t1.2\t\t\n"
a,m=daily(raw,0)
assert m['rows']==3 and m['slots']==2 and m['outside_calendar_rows']==0
np.testing.assert_allclose(a[:,0],[4.1,4.,0.,2.,5.])
np.testing.assert_allclose(a[:,-1],[0,0,1.2,0,0])
assert a[:,1:-1].sum()==0
for invalid in [raw.replace(b'10000\t',b'10001\t'),raw.replace(b'3.1',b'-3.1')]:
    try:
        daily(invalid,0)
    except ValueError:
        continue
    raise AssertionError('Should reject invalid rows')
print("PASS illustrative cells, country addition, missing values, two slots, last cell, invalid rows")
