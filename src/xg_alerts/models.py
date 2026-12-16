from dataclasses import dataclass
from typing import Optional


@dataclass
class MatchSnapshot:

    event_id: str

    home: str
    away: str

    minute: int
    period: str

    home_goals: int
    away_goals: int

    home_xg: Optional[float]
    away_xg: Optional[float]

    home_sot: Optional[int]
    away_sot: Optional[int]

    home_shots: Optional[int]
    away_shots: Optional[int]

    xg_measured: bool

    red_card: bool = False

    @property
    def total_xg(self):

        if self.home_xg is None:
            return None

        if self.away_xg is None:
            return None

        return self.home_xg + self.away_xg

    @property
    def total_sot(self):

        if self.home_sot is None:
            return None

        if self.away_sot is None:
            return None

        return self.home_sot + self.away_sot

    @property
    def total_shots(self):

        if self.home_shots is None:
            return None

        if self.away_shots is None:
            return None

        return self.home_shots + self.away_shots
