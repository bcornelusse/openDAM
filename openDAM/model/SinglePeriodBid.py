from openDAM.model.Bid import *


class SinglePeriodBid(Bid):
    """Single-period step bid of the day-ahead energy market.

    :param volume: Volume of the bid in MWh (positive for supply, negative for demand).
    :param price: Limit price per unit of volume in EUR/MWh.
    :param period: Market period index (1-based).
    :param location: Identifier of the bidding zone.
    """

    def __init__(self, volume=0.0, price=0.0, period=0, location=None):
        Bid.__init__(self, location=location, type='SB')
        self.volume = volume  #: Volume of the bid, positive for supply.
        self.price = price  #: Limit price of the bid.
        self.period = period  #: Period of the bid.

    def collect(self):
        """Return a single-element list containing this bid."""
        return [self]
