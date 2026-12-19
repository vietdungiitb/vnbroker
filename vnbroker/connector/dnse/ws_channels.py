"""Pure helpers for DNSE WebSocket channel names and argument validation.

Split out of ``websocket.py`` (which exceeded the 800-line budget) with no
behaviour change: every function here is the exact code the client used to
carry inline. ``websocket.py`` re-exports the names it always exposed.
"""
from __future__ import annotations

from typing import Dict, List, Mapping, Optional

#: Friendly alias -> wire channel prefix. The middle and last segments
#: (board id / resolution, encoding) are added by :func:`channel_name`.
CHANNEL_ALIASES: Dict[str, str] = {
    "trade": "tick",
    "quote": "top_price",
    "trade_extra": "tick_extra",
    "expected_price": "expected_price",
    "sec_def": "security_definition",
    "security_definition": "security_definition",
    "ohlc": "ohlc",
    "ohlc_closed": "ohlc_closed",
    "market_index": "market_index",
    "estimated_market_index": "estimated_market_index",
    "market_index_influence": "market_index_influence",
    "foreign_investor": "foreign",
    "foreign": "foreign",
    "session": "session",
}

#: Channels whose middle segment is a candle resolution, not a board id.
RESOLUTION_CHANNELS = frozenset({"ohlc", "ohlc_closed"})
#: Channels whose middle segment is a market index name.
INDEX_CHANNELS = frozenset({"market_index", "estimated_market_index"})
#: Channels shaped `{prefix}.{index}.{resolution}.{enc}` - index first,
#: resolution second. SDK `python/dnse/websocket/client.py:356`:
#:     f"market_index_influence.{index_name}.{resolution}.json"
#: Not the same as `INDEX_CHANNELS` (2 segments, no resolution) nor
#: `RESOLUTION_CHANNELS` (resolution is the *middle* segment).
INDEX_RESOLUTION_CHANNELS = frozenset({"market_index_influence"})

#: Kept as a public alias for backwards compatibility with the old,
#: incorrect vocabulary.
CHANNELS: Dict[str, str] = {
    "quote": "Real-time quote updates -> top_price.{board}.{enc}",
    "trade": "Real-time trades -> tick.{board}.{enc}",
    "trade_extra": "Extended trade data -> tick_extra.{board}.{enc}",
    "ohlc": "Intraday OHLC -> ohlc.{resolution}.{enc}",
    "ohlc_closed": "Closed candles -> ohlc_closed.{resolution}.{enc}",
    "expected_price": "Expected price (ATO/ATC) -> expected_price.{board}.{enc}",
    "foreign_investor": "Foreign investor flow -> foreign.{board}.{enc}",
    "market_index": "Market index -> market_index.{index}.{enc}",
    "sec_def": "Security definition -> security_definition.{board}.{enc}",
}


def channel_name(
    channel: str,
    *,
    encoding: str,
    board_id: str,
    resolution: Optional[str],
    market_index: Optional[str],
    product_group_id: Optional[str],
) -> str:
    """Turn a friendly alias into the wire name ``{prefix}.{mid}.{encoding}``.

    A name that already looks like a wire name (two dots) is passed through
    untouched, so callers who migrated early are not forced through the alias
    table.
    """
    if channel.count(".") == 2:
        return channel

    prefix = CHANNEL_ALIASES.get(channel)
    if prefix is None:
        raise ValueError(
            f"Unknown channel {channel!r}. Supported aliases: "
            f"{sorted(CHANNEL_ALIASES)}, or a full wire name "
            "like 'tick.G1.json' (format: {prefix}.{mid}.{encoding}; "
            "the symbol goes in `symbols`, never in the channel name)."
        )

    if prefix in RESOLUTION_CHANNELS:
        mid = resolution or "1"
    elif prefix in INDEX_RESOLUTION_CHANNELS:
        # index comes first, resolution second, and board_id is not part
        # of this channel name at all.
        mid = f"{market_index or 'VNINDEX'}.{resolution or '1'}"
    elif prefix in INDEX_CHANNELS:
        mid = market_index or "VNINDEX"
    elif prefix == "session":
        mid = f"{product_group_id or 'STO'}.{board_id}"
    else:
        mid = board_id
    return f"{prefix}.{mid}.{encoding}"


def wire_names(
    channels: List[str],
    *,
    encoding: str,
    board_id: str,
    resolution: Optional[str],
    market_index: Optional[str],
    product_group_id: Optional[str],
) -> List[str]:
    """Map every channel through :func:`channel_name`."""
    return [
        channel_name(
            channel,
            encoding=encoding,
            board_id=board_id,
            resolution=resolution,
            market_index=market_index,
            product_group_id=product_group_id,
        )
        for channel in channels
    ]


def normalise_symbols(symbols: Optional[List[str]]) -> List[str]:
    """Symbols must be uppercase - the provider requires it."""
    if not symbols:
        return []
    return [s.strip().upper() for s in symbols]


def validate_subscription_args(
    channels: List[str],
    symbols: Optional[List[str]],
    *,
    caller: str,
) -> None:
    """Reject argument shapes that would silently subscribe to nothing.

    Measured against the live provider (2026-10-09): passing
    `{"quote": ["ACB"]}` as `channels` read the dict keys as channel names,
    left `symbols` at its default, and put this on the wire:

        {"action":"subscribe","channels":[{"name":"top_price.G1.json","symbols":[]}]}

    The server answered `subscribed` / `active` / `symbols: None`. So the
    caller believed two symbols were streaming and received a subscription
    for none — no exception, no warning. A bare string is the same class of
    slip: `"quote"` iterates to five one-letter channel names.

    Type hints do not help here, because a `dict` satisfies no runtime
    check against `List[str]` in plain Python.
    """
    if isinstance(channels, Mapping):
        raise TypeError(
            f"{caller}() takes channels and symbols as two separate "
            f"arguments, not one mapping. Got {type(channels).__name__} "
            f"with keys {sorted(channels)!r}.\n"
            f"Correct call: {caller}({sorted(channels)!r}, "
            f"{[v for v in channels.values()]!r})\n"
            f"A mapping here does not raise - it subscribes to zero symbols "
            f"and the server still reports 'active'."
        )
    if isinstance(channels, str) or not isinstance(channels, (list, tuple)):
        raise TypeError(
            f"{caller}() expects a list of channel names, got "
            f"{type(channels).__name__}. Pass a list: {caller}([{channels!r}], "
            f"[...]) - a bare string would be split into "
            f"{len(channels) if isinstance(channels, str) else 0} channels."
        )
    for channel in channels:
        if not isinstance(channel, str):
            raise TypeError(
                f"{caller}() channel names must be strings, got "
                f"{type(channel).__name__}: {channel!r}"
            )
    if symbols is not None and (
        isinstance(symbols, (str, bytes, Mapping))
        or not isinstance(symbols, (list, tuple))
    ):
        raise TypeError(
            f"{caller}() expects symbols as a list of strings, got "
            f"{type(symbols).__name__}. Correct call: "
            f"{caller}({list(channels)!r}, {list(symbols) if isinstance(symbols, (list, tuple)) else symbols!r})"
        )
    for symbol in symbols or ():
        if not isinstance(symbol, str):
            raise TypeError(
                f"{caller}() symbols must be strings, got "
                f"{type(symbol).__name__}: {symbol!r}"
            )
