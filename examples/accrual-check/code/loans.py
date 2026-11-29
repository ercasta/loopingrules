"""Loans: the code accrual-check checks against the business definition.

Written for the example. It has one deliberate bug: the daily rate divides by 365,
while the bank's definition of accrued interest is ACT/360.
"""

from dataclasses import dataclass


@dataclass
class Loan:
    principal: float
    annual_rate: float  # e.g. 0.05 for 5%
    day_count: str = "ACT/360"

    def _daily_rate(self):
        """The interest rate for one day."""
        return self.annual_rate / 365  # the bug: ACT/360 divides by 360

    def accrued_interest(self, days):
        """Interest accrued over `days` days."""
        daily = self._daily_rate()
        interest = self.principal * daily
        interest *= days
        return interest


def accrual_360(principal, rate, days):
    """Accrued interest, ACT/360, for callers that don't hold a Loan."""
    return principal * rate * days / 360
