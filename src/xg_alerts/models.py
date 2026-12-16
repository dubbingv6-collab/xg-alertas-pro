
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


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

    # True: kırmızı kart var
    # False: kırmızı kart yok
    # None: bilgi bilinmiyor
    red_card: Optional[bool] = None

    first_half_home_xg: Optional[float] = None
    first_half_away_xg: Optional[float] = None
    first_half_xg_measured: bool = False

    first_half_home_sot: Optional[int] = None
    first_half_away_sot: Optional[int] = None

    first_half_home_shots: Optional[int] = None
    first_half_away_shots: Optional[int] = None

    momentum: List[Dict[str, Any]] = field(default_factory=list)
    xg_per_minute: List[Dict[str, Any]] = field(default_factory=list)
    shotmap: List[Dict[str, Any]] = field(default_factory=list)

    status: Optional[str] = None

    @property
    def total_xg(self):
        if self.home_xg is None or self.away_xg is None:
            return None
        return self.home_xg + self.away_xg

    @property
    def total_sot(self):
        if self.home_sot is None or self.away_sot is None:
            return None
        return self.home_sot + self.away_sot

    @property
    def total_shots(self):
        if self.home_shots is None or self.away_shots is None:
            return None
        return self.home_shots + self.away_shots

    @property
    def first_half_total_xg(self):
        if (
            self.first_half_home_xg is None
            or self.first_half_away_xg is None
        ):
            return None

        return (
            self.first_half_home_xg
            + self.first_half_away_xg
        )

    @property
    def first_half_total_sot(self):
        if (
            self.first_half_home_sot is None
            or self.first_half_away_sot is None
        ):
            return None

        return (
            self.first_half_home_sot
            + self.first_half_away_sot
        )

    @property
    def first_half_total_shots(self):
        if (
            self.first_half_home_shots is None
            or self.first_half_away_shots is None
        ):
            return None

        return (
            self.first_half_home_shots
            + self.first_half_away_shots
        )
