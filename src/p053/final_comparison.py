"""Shared identifiers and exact cost replay for the expanded final comparison."""
import numpy as np

VALUE_MOMENTUM = "Dynamic half WML + half HML Devil"
MONTHLY_DM = "DM2016, monthly rebalancing"
BENCHMARK = "WML constant 1x"
ORIGINAL_CANDIDATES = (
    BENCHMARK, "WML vol-matched", "WML 3-factor hedged", "BS2015", "cdVol", "DM2016",
    MONTHLY_DM, "DM2016 hedge + timing", "skt: k+risk", "skt: mu+risk", "skt: risk x Ib",
    "WML + panic overlay", "WIN 3f-hedged, static", "WIN 3f-hedged, BS2015",
)


def replay_costs(frame, stock_bp=10., loser_borrow=.015, winner_borrow=.005,
                 value_borrow=.015):
    """Reprice frozen positions, preserving each ledger's published cost convention.

    For the value combination, both sleeves have a short side even when q flips.
    A signal estimated from hedged WML does not mean a hedge is traded here.
    """
    if frame["kind"].dropna().eq("value_momentum").any():
        held = frame.held_each
        fees = (np.where(held >= 0, loser_borrow, winner_borrow) + value_borrow) * held.abs() / 252
        return frame.gross - (1 + frame.gross) * stock_bp / 1e4 * frame.traded - fees - frame.financing
    held = frame.w.shift(1)
    fees = np.where(held >= 0, loser_borrow, winner_borrow) * held.abs() / 252
    fees = fees.where(frame["kind"].eq("wml"), 0.)
    return (1 + frame.gross) * (1 - stock_bp / 1e4 * frame.traded) * (1 - frame.hedge) - 1 - fees - frame.financing
