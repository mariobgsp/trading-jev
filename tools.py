#!/usr/bin/env python3
"""The one place that knows how to reach trading-tools.

trading-tools is a plain directory of stdlib scripts, not an installed package, so it is loaded
by explicit path. Every module here that needs its indicators gets them from this file — do not
copy the loading code, one definition of the dependency or none.

Set TRADING_TOOLS_DIR if trading-tools does not live beside this repo.

The load is lazy on purpose: importing this module must never fail, so that
offline code paths (market rules, the journal, the e2e harness setup) import
cleanly and the missing-checkout error surfaces once, at first use, with the
fix attached. When trading-tools is present the loaded module is cached and
identical to an eager import.
"""
import importlib.util
import os

import market

TOOLS = os.environ.get("TRADING_TOOLS_DIR") or os.path.expanduser("~/Projects/trading-tools")
_SCREENER = os.path.join(TOOLS, "ihsg-screener", "ihsg_screener.py")

_screener = None


def _load():
    """Load ihsg_screener by explicit path, once. Only this function knows how."""
    global _screener
    if _screener is None:
        _spec = importlib.util.spec_from_file_location("ihsg_screener", _SCREENER)
        if _spec is None or _spec.loader is None:
            raise RuntimeError(f"cannot load {_SCREENER} — clone trading-tools beside "
                               f"this repo or set TRADING_TOOLS_DIR")
        try:
            mod = importlib.util.module_from_spec(_spec)
            # exec puts trading-tools/ on sys.path, which is what ihsg_screener's own
            # `common.net` import needs
            _spec.loader.exec_module(mod)
        except FileNotFoundError:
            raise RuntimeError(f"cannot load {_SCREENER} — clone trading-tools beside "
                               f"this repo or set TRADING_TOOLS_DIR") from None
        _screener = mod
    return _screener


def __getattr__(name):
    if name == "screener":
        try:
            return _load()
        except RuntimeError as e:
            return _MissingScreener(str(e))
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class _MissingScreener:
    """Placeholder when the trading-tools checkout is absent. Importing must never
    fail — every offline path (market rules, the journal, the e2e harness) imports
    cleanly — so the guided error surfaces here, at first real use, instead."""

    def __init__(self, reason):
        self._reason = reason

    def __getattr__(self, name):
        raise RuntimeError(self._reason)


def bars_for(code, rng="6mo"):
    """Daily bars for a bare IDX code or an already-suffixed Yahoo symbol, via trading-tools'
    cached, politeness-paced Yahoo fetcher.

    This is the one place a price series enters the program, so it is also the one place it
    gets normalised: market.normalise_series tags the bars the vendor adjusted without telling
    us, keeps the raw close where it survives, and never rescales anything - see the KNOWN
    LIMITATION note in market.py for why a rights-issue adjustment cannot be repaired here.
    """
    symbol = code if code.startswith("^") else f"{code}.JK"
    return market.normalise_series(_load().fetch(symbol, rng))
