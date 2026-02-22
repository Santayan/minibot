"""Alpaca Trading API tools for minibot."""

from minibot.config.schema import AlpacaConfig


def _get_client(config: AlpacaConfig):
    """Lazy-import and create TradingClient."""
    if not config.api_key or not config.secret_key:
        raise ValueError("Alpaca api_key and secret_key must be set in config.")
    from alpaca.trading.client import TradingClient
    kwargs = dict(
        api_key=config.api_key,
        secret_key=config.secret_key,
        paper=config.paper,
    )
    if config.base_url:
        kwargs["url_override"] = config.base_url.rstrip("/")
    return TradingClient(**kwargs)


async def alpaca_get_account(config: AlpacaConfig) -> str:
    """Get Alpaca account info (buying power, equity, status)."""
    client = _get_client(config)
    account = client.get_account()
    return (
        f"Account ID: {account.id}\n"
        f"Status: {account.status}\n"
        f"Buying power: {account.buying_power}\n"
        f"Cash: {account.cash}\n"
        f"Portfolio value: {account.portfolio_value}\n"
        f"Pattern day trader: {account.pattern_day_trader}\n"
    )


async def alpaca_get_positions(config: AlpacaConfig) -> str:
    """Get all open positions."""
    client = _get_client(config)
    positions = client.get_all_positions()
    if not positions:
        return "No open positions."
    lines = []
    for p in positions:
        lines.append(
            f"{p.symbol}: qty={p.qty}, market_value={p.market_value}, "
            f"cost_basis={p.cost_basis}, current_price={p.current_price}, unrealized_pl={p.unrealized_pl}"
        )
    return "\n".join(lines)


async def alpaca_get_quote(config: AlpacaConfig, symbol: str) -> str:
    """Get latest quote for a symbol (bid/ask)."""
    try:
        from alpaca.data.historical import StockHistoricalDataClient
        from alpaca.data.requests import StockLatestQuoteRequest
        kwargs = dict(api_key=config.api_key, secret_key=config.secret_key)
        if config.data_url:
            kwargs["url_override"] = config.data_url.rstrip("/")
        data_client = StockHistoricalDataClient(**kwargs)
        request = StockLatestQuoteRequest(symbol_or_symbols=symbol.upper())
        quote = data_client.get_stock_latest_quote(request)
        if symbol.upper() not in quote or quote[symbol.upper()] is None:
            return f"No quote found for {symbol}."
        q = quote[symbol.upper()]
        return f"{symbol}: bid={q.bid_price} (size {q.bid_size}), ask={q.ask_price} (size {q.ask_size}), time={q.timestamp}"
    except Exception as e:
        return f"Error getting quote: {e}"


async def alpaca_place_order(
    config: AlpacaConfig,
    symbol: str,
    side: str,
    quantity: float,
    order_type: str = "market",
    limit_price: float | None = None,
    stop_price: float | None = None,
) -> str:
    """Place a stock order. side: buy or sell; order_type: market or limit or stop or stop_limit."""
    from alpaca.trading.enums import OrderSide, TimeInForce
    from alpaca.trading.requests import (
        LimitOrderRequest,
        MarketOrderRequest,
        StopLimitOrderRequest,
        StopOrderRequest,
    )
    client = _get_client(config)
    symbol = symbol.upper()
    side_enum = OrderSide.BUY if str(side).lower() == "buy" else OrderSide.SELL
    order_type = order_type.lower()
    qty = int(quantity) if quantity == int(quantity) else quantity
    try:
        if order_type == "market":
            req = MarketOrderRequest(symbol=symbol, qty=qty, side=side_enum, time_in_force=TimeInForce.DAY)
        elif order_type == "limit":
            if limit_price is None:
                return "Error: limit_price required for limit order."
            req = LimitOrderRequest(symbol=symbol, qty=qty, side=side_enum, limit_price=limit_price, time_in_force=TimeInForce.DAY)
        elif order_type == "stop":
            if stop_price is None:
                return "Error: stop_price required for stop order."
            req = StopOrderRequest(symbol=symbol, qty=qty, side=side_enum, stop_price=stop_price, time_in_force=TimeInForce.DAY)
        elif order_type == "stop_limit":
            if limit_price is None or stop_price is None:
                return "Error: limit_price and stop_price required for stop_limit order."
            req = StopLimitOrderRequest(symbol=symbol, qty=qty, side=side_enum, limit_price=limit_price, stop_price=stop_price, time_in_force=TimeInForce.DAY)
        else:
            return f"Error: order_type must be market, limit, stop, or stop_limit (got {order_type})."
        order = client.submit_order(order_data=req)
        return f"Order submitted: id={order.id}, symbol={order.symbol}, side={order.side}, qty={order.qty}, type={order.type}, status={order.status}"
    except Exception as e:
        return f"Error placing order: {e}"