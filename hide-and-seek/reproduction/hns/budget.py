"""Local feasibility checks only. The operator must also set a hard external timeout."""
from __future__ import annotations
from decimal import Decimal, ROUND_CEILING
import math
import re
import time


class Stop(TimeoutError):
    pass


def quote(plan,now=None):
    """Conservative ceiling on one explicitly prepaid external allocation.

    Prior billed work includes all other attempts. Reserve includes everything
    outside the metered timeout, for example storage and transfer. Round the
    runtime UP to the billing unit and runtime charges UP to cents.
    """
    money={"cap_usd","active_usd","prior_usd","reserve_usd","hourly_usd"}
    times={"quantum_s","timeout_s","start_unix","teardown_s"}
    if not isinstance(plan,dict) or set(plan)!=money|times|{"prepaid_only"}:
        raise ValueError("budget keys do not match the operator contract")
    if plan["prepaid_only"] is not True:
        raise ValueError("no out-of-pocket spending")
    if any(type(plan[k]) is not int or not 0<plan[k]<10**11 for k in times):
        raise ValueError("positive integer clock values required")
    if any(not re.fullmatch(r"\d{1,8}(\.\d{1,8})?",str(plan[k])) for k in money):
        raise ValueError("finite non-negative USD amounts required")
    usd={k:Decimal(str(plan[k])) for k in money}
    if usd["hourly_usd"]<=0:
        raise ValueError("positive hourly rate required for metered work")
    elapsed=math.ceil((time.time() if now is None else now)-plan["start_unix"])
    available=plan["timeout_s"]-elapsed-plan["teardown_s"]
    if elapsed<0 or available<=0:
        raise ValueError("invalid billing start or exhausted external timeout")
    q=plan["quantum_s"]
    billed=((plan["timeout_s"]+q-1)//q)*q
    cost=(usd["hourly_usd"]*billed/3600).quantize(Decimal("0.01"),rounding=ROUND_CEILING)
    new=cost+usd["reserve_usd"]
    upper=new+usd["prior_usd"]
    if upper>usd["cap_usd"] or new>usd["active_usd"]:
        raise ValueError("worst case exceeds authorized total or currently active credit")
    return dict(charged_s=billed,job_usd=str(cost),upper_total_usd=str(upper),
                available_s=available,prepaid_only=True)


class Budget:
    """Cooperative monotonic deadline with an independent external billing bound."""
    def __init__(self,seconds,limits=None,now=None,clock=time.monotonic):
        if not math.isfinite(seconds) or seconds<=0:
            raise ValueError("positive finite wall budget required")
        self.start=clock()
        self.bound=quote(limits,now=now) if limits is not None else None
        self.clock=clock
        self.seconds=min(seconds,self.bound["available_s"]) if self.bound else seconds

    def elapsed(self):
        return self.clock()-self.start

    def remaining(self):
        return self.seconds-self.elapsed()

    def check(self,required=0):
        if self.remaining()<=required:
            raise Stop(f"insufficient remaining time ({self.remaining():.1f}s, need > {required:.1f}s)")
