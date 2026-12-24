import unittest
from hns.budget import quote, Budget, Stop


def guard():
    return dict(cap_usd="2.00",active_usd="5.00",prior_usd="0.10",reserve_usd="0.13",
                hourly_usd="1.80",quantum_s=60,timeout_s=1801,start_unix=1000,
                teardown_s=45,prepaid_only=True)


class CostChecks(unittest.TestCase):
    def test_includes_setup_transfer_quantization_retries(self):
        cost=quote(guard(),now=1100)
        self.assertEqual(cost["charged_s"],1860)
        self.assertEqual(cost["job_usd"],"0.93")
        self.assertEqual(cost["upper_total_usd"],"1.16")
        self.assertEqual(cost["available_s"],1656)
        self.assertEqual(quote(guard()|dict(hourly_usd="1.81"),now=1100)["job_usd"],"0.94")
        for override in [dict(prior_usd="1"),dict(active_usd="1.05"),dict(quantum_s=0),
                         dict(prepaid_only=False),dict(hourly_usd="NaN"),dict(cap_usd="Infinity"),
                         dict(reserve_usd="-1"),dict(teardown_s=0),dict(transfers=True),
                         dict(hourly_usd="0"),dict(start_unix=1101),dict(timeout_s=120)]:
            with self.subTest(override=override),self.assertRaises(ValueError):
                quote(guard()|override,now=1100)

    def test_no_unbounded_start_no_overrun(self):
        now=[0]
        b=Budget(10,clock=lambda:now[0])
        b.check(9)
        with self.assertRaises(Stop): b.check(10)
        now[0]=10
        with self.assertRaises(Stop): b.check()
        with self.assertRaises(ValueError): Budget(float("nan"))
        with self.assertRaises(ValueError): Budget(0)
        b=Budget(5000,limits=guard(),now=1100,clock=lambda:now[0])
        self.assertEqual(b.remaining(),1656)
        self.assertEqual(b.bound["upper_total_usd"],"1.16")
