"""Historical load-shifting and battery optimization for Dynamic Tariff Analyzer."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from math import inf
from zoneinfo import ZoneInfo

from .models import ConsumptionInterval, MarketPriceInterval, OptimizationSummary
from .tariff import DynamicTariff

_EPSILON = 1e-9


def _weighted_market_price(
    interval: ConsumptionInterval,
    prices: list[MarketPriceInterval],
) -> float | None:
    total_seconds = 0.0
    weighted = 0.0
    for price in prices:
        overlap_start = max(interval.start, price.start)
        overlap_end = min(interval.end, price.end)
        if overlap_end <= overlap_start:
            continue
        seconds = (overlap_end - overlap_start).total_seconds()
        total_seconds += seconds
        weighted += seconds * price.eur_per_kwh
    duration = max(1.0, (interval.end - interval.start).total_seconds())
    if total_seconds / duration < 0.999:
        return None
    return weighted / total_seconds


def _retail_prices(
    intervals: list[ConsumptionInterval],
    prices: list[MarketPriceInterval],
    tariff: DynamicTariff,
) -> dict[datetime, float]:
    """Match sorted consumption intervals to prices in linear time."""
    result: dict[datetime, float] = {}
    ordered_intervals = sorted(intervals, key=lambda item: item.start)
    ordered_prices = sorted(prices, key=lambda item: item.start)
    price_idx = 0
    for interval in ordered_intervals:
        while price_idx < len(ordered_prices) and ordered_prices[price_idx].end <= interval.start:
            price_idx += 1
        idx = price_idx
        total_seconds = 0.0
        weighted = 0.0
        while idx < len(ordered_prices) and ordered_prices[idx].start < interval.end:
            price = ordered_prices[idx]
            overlap_start = max(interval.start, price.start)
            overlap_end = min(interval.end, price.end)
            if overlap_end > overlap_start:
                seconds = (overlap_end - overlap_start).total_seconds()
                total_seconds += seconds
                weighted += seconds * price.eur_per_kwh
            idx += 1
        duration = max(1.0, (interval.end - interval.start).total_seconds())
        if total_seconds / duration >= 0.999:
            result[interval.start] = tariff.retail_price(weighted / total_seconds)
    return result


def _map_energy(intervals: list[ConsumptionInterval]) -> dict[datetime, float]:
    return {item.start: max(0.0, item.kwh) for item in intervals}


def _duration_hours(item: ConsumptionInterval) -> float:
    return max(0.0, (item.end - item.start).total_seconds() / 3600.0)


def _base_fee_for_covered_hours(monthly_base_fee: float, covered_hours: float) -> float:
    return monthly_base_fee * (covered_hours / 24.0) / 30.436875


def dynamic_cost(
    intervals: list[ConsumptionInterval],
    prices: list[MarketPriceInterval],
    tariff: DynamicTariff,
) -> tuple[float, float, float]:
    """Return variable+base cost, covered kWh and covered hours."""
    retail = _retail_prices(intervals, prices, tariff)
    variable = 0.0
    energy = 0.0
    covered_hours = 0.0
    for item in intervals:
        price = retail.get(item.start)
        if price is None:
            continue
        variable += max(0.0, item.kwh) * price
        energy += max(0.0, item.kwh)
        covered_hours += _duration_hours(item)
    return variable + _base_fee_for_covered_hours(tariff.monthly_base_fee, covered_hours), energy, covered_hours


def _session_anchor(local_start: datetime, window_start: time, window_end: time) -> date:
    """Return the date that owns a charging window for a historical EV session."""
    local_date = local_start.date()
    if window_start < window_end:
        return local_date
    # Cross-midnight windows (e.g. 18:00-07:00): early-morning charging
    # belongs to the previous evening's window.
    if local_start.timetz().replace(tzinfo=None) < window_end:
        return local_date - timedelta(days=1)
    return local_date


def _window_bounds(anchor: date, tz: ZoneInfo, start: time, end: time) -> tuple[datetime, datetime]:
    local_start = datetime.combine(anchor, start, tzinfo=tz)
    if start < end:
        local_end = datetime.combine(anchor, end, tzinfo=tz)
    else:
        local_end = datetime.combine(anchor + timedelta(days=1), end, tzinfo=tz)
    return local_start, local_end


def _ev_sessions(
    intervals: list[ConsumptionInterval],
    timezone: str,
    window_start: time,
    window_end: time,
) -> list[tuple[date, list[ConsumptionInterval]]]:
    """Group historical EV energy into contiguous charging sessions."""
    tz = ZoneInfo(timezone)
    positive = [item for item in sorted(intervals, key=lambda row: row.start) if item.kwh > 0.001]
    if not positive:
        return []

    sessions: list[list[ConsumptionInterval]] = [[positive[0]]]
    typical = positive[0].end - positive[0].start
    max_gap = max(timedelta(minutes=20), typical * 2)
    for item in positive[1:]:
        previous = sessions[-1][-1]
        if item.start - previous.end <= max_gap:
            sessions[-1].append(item)
        else:
            sessions.append([item])

    grouped: list[tuple[date, list[ConsumptionInterval]]] = []
    for session in sessions:
        local_start = session[0].start.astimezone(tz)
        grouped.append((_session_anchor(local_start, window_start, window_end), session))
    return grouped


def optimize_ev_on_grid(
    *,
    grid_import: list[ConsumptionInterval],
    ev_energy: list[ConsumptionInterval],
    prices: list[MarketPriceInterval],
    dynamic_tariff: DynamicTariff,
    timezone: str,
    window_start: time,
    window_end: time,
    max_charge_kw: float,
) -> tuple[list[ConsumptionInterval], OptimizationSummary]:
    """Shift grid-supplied historical EV charging into the cheapest allowed slots.

    Only the EV energy that is visible in grid import in the historical interval is
    shifted. This prevents subtracting PV- or battery-supplied EV energy twice when
    the user has only supplied grid import + EV energy sensors.
    """
    base = sorted(grid_import, key=lambda row: row.start)
    if not base or not ev_energy:
        return base, OptimizationSummary(mode="ev_unavailable")

    tz = ZoneInfo(timezone)
    retail = _retail_prices(base, prices, dynamic_tariff)
    grid_map = _map_energy(base)
    ev_map = _map_energy(ev_energy)
    shifted_source: dict[datetime, float] = {}
    allocated: dict[datetime, float] = defaultdict(float)
    sessions = _ev_sessions(ev_energy, timezone, window_start, window_end)

    total_shiftable = 0.0
    total_allocated = 0.0
    for anchor, session in sessions:
        source_energy = 0.0
        for ev_item in session:
            grid_kwh = grid_map.get(ev_item.start, 0.0)
            visible = min(grid_kwh, max(0.0, ev_item.kwh))
            if visible > 0:
                shifted_source[ev_item.start] = shifted_source.get(ev_item.start, 0.0) + visible
                source_energy += visible
        if source_energy <= _EPSILON:
            continue
        total_shiftable += source_energy

        local_start, local_end = _window_bounds(anchor, tz, window_start, window_end)
        utc_start = local_start.astimezone(base[0].start.tzinfo)
        utc_end = local_end.astimezone(base[0].start.tzinfo)
        candidates = [
            item
            for item in base
            if item.start >= utc_start and item.end <= utc_end and item.start in retail
        ]
        candidates.sort(key=lambda item: (retail[item.start], item.start))

        remaining = source_energy
        for slot in candidates:
            if remaining <= _EPSILON:
                break
            capacity = max(0.0, max_charge_kw) * _duration_hours(slot)
            if capacity <= _EPSILON:
                continue
            add = min(remaining, capacity)
            allocated[slot.start] += add
            remaining -= add
            total_allocated += add

        # Preserve energy if the configured window/power is too small by leaving
        # the unshifted remainder at its original historical timestamps.
        if remaining > _EPSILON:
            for ev_item in session:
                original_visible = shifted_source.get(ev_item.start, 0.0)
                if original_visible <= 0:
                    continue
                keep = min(remaining, original_visible)
                allocated[ev_item.start] += keep
                remaining -= keep
                if remaining <= _EPSILON:
                    break

    optimized: list[ConsumptionInterval] = []
    for item in base:
        without_ev = max(0.0, grid_map.get(item.start, 0.0) - shifted_source.get(item.start, 0.0))
        optimized.append(ConsumptionInterval(item.start, item.end, without_ev + allocated.get(item.start, 0.0)))

    before_cost, _, _ = dynamic_cost(base, prices, dynamic_tariff)
    after_cost, after_energy, _ = dynamic_cost(optimized, prices, dynamic_tariff)
    return optimized, OptimizationSummary(
        mode="ev_grid_shift",
        optimized_dynamic_cost_eur=after_cost,
        optimized_grid_import_kwh=after_energy,
        ev_shifted_kwh=round(total_allocated, 6),
        ev_savings_eur=before_cost - after_cost,
    )


def _allocate_ev_load(
    *,
    reference: list[ConsumptionInterval],
    ev_energy: list[ConsumptionInterval],
    prices: list[MarketPriceInterval],
    dynamic_tariff: DynamicTariff,
    timezone: str,
    window_start: time,
    window_end: time,
    max_charge_kw: float,
) -> tuple[dict[datetime, float], dict[datetime, float], float]:
    """Return historical EV removal map and optimized EV load map for full simulation."""
    retail = _retail_prices(reference, prices, dynamic_tariff)
    ev_map = _map_energy(ev_energy)
    reference_starts = {item.start for item in reference}
    removal: dict[datetime, float] = {
        start: value for start, value in ev_map.items() if start in reference_starts and value > 0
    }
    allocated: dict[datetime, float] = defaultdict(float)
    tz = ZoneInfo(timezone)
    total = 0.0

    for anchor, session in _ev_sessions(ev_energy, timezone, window_start, window_end):
        energy = sum(max(0.0, removal.get(item.start, 0.0)) for item in session)
        if energy <= _EPSILON:
            continue
        total += energy
        local_start, local_end = _window_bounds(anchor, tz, window_start, window_end)
        utc_start = local_start.astimezone(reference[0].start.tzinfo)
        utc_end = local_end.astimezone(reference[0].start.tzinfo)
        candidates = [
            item
            for item in reference
            if item.start >= utc_start and item.end <= utc_end and item.start in retail
        ]
        candidates.sort(key=lambda item: (retail[item.start], item.start))
        remaining = energy
        for slot in candidates:
            if remaining <= _EPSILON:
                break
            capacity = max(0.0, max_charge_kw) * _duration_hours(slot)
            add = min(remaining, capacity)
            if add > 0:
                allocated[slot.start] += add
                remaining -= add
        if remaining > _EPSILON:
            for source in session:
                keep = min(remaining, removal.get(source.start, 0.0))
                if keep > 0:
                    allocated[source.start] += keep
                    remaining -= keep
                if remaining <= _EPSILON:
                    break
    return removal, allocated, total


@dataclass(slots=True, frozen=True)
class BatterySettings:
    capacity_kwh: float
    min_soc_percent: float
    max_soc_percent: float
    initial_soc_percent: float
    max_charge_kw: float
    max_discharge_kw: float
    charge_efficiency: float
    discharge_efficiency: float
    degradation_eur_per_kwh: float = 0.0
    allow_grid_charge: bool = True
    feed_in_opportunity_eur_per_kwh: float = 0.0


def _soc_states(settings: BatterySettings) -> tuple[list[float], float, int]:
    minimum = settings.capacity_kwh * settings.min_soc_percent / 100.0
    maximum = settings.capacity_kwh * settings.max_soc_percent / 100.0
    usable = max(0.0, maximum - minimum)
    if usable <= _EPSILON:
        return [minimum], 0.0, 0
    # Keep DP bounded to roughly 21 states. This is accurate enough for tariff
    # backtesting while keeping full-year Home Assistant analyses lightweight.
    step = max(0.05, usable / 20.0)
    count = max(1, round(usable / step))
    step = usable / count
    states = [minimum + step * idx for idx in range(count + 1)]
    initial_kwh = settings.capacity_kwh * settings.initial_soc_percent / 100.0
    initial_idx = min(range(len(states)), key=lambda idx: abs(states[idx] - initial_kwh))
    return states, step, initial_idx


def _battery_optimize_day(
    *,
    intervals: list[ConsumptionInterval],
    net_load_kwh: dict[datetime, float],
    retail_prices: dict[datetime, float],
    settings: BatterySettings,
) -> tuple[dict[datetime, float], float, float, float, float, float]:
    """Dynamic-programming battery dispatch for one local day.

    The state space is deliberately compact and uses back-pointers instead of
    copying complete paths for every state. This keeps year-long backtests fast
    enough for routine Home Assistant use.
    """
    states, step, initial_idx = _soc_states(settings)
    if len(states) == 1:
        imports = {item.start: max(0.0, net_load_kwh.get(item.start, 0.0)) for item in intervals}
        return imports, 0.0, 0.0, 0.0, 0.0, 0.0

    state_count = len(states)
    costs = [inf] * state_count
    costs[initial_idx] = 0.0
    previous_layers: list[list[int]] = []
    transition_layers: list[list[tuple[float, float, float, float, float] | None]] = []

    for item in intervals:
        price = retail_prices.get(item.start)
        duration = _duration_hours(item)
        max_up = max(0.0, settings.max_charge_kw) * duration * max(0.01, settings.charge_efficiency)
        max_down = max(0.0, settings.max_discharge_kw) * duration / max(0.01, settings.discharge_efficiency)
        net = net_load_kwh.get(item.start, 0.0)
        baseline_surplus = max(0.0, -net)

        new_costs = [inf] * state_count
        prev_for_state = [-1] * state_count
        trans_for_state: list[tuple[float, float, float, float, float] | None] = [None] * state_count

        if price is None:
            baseline = max(0.0, net)
            for idx, accumulated in enumerate(costs):
                if accumulated == inf:
                    continue
                new_costs[idx] = accumulated
                prev_for_state[idx] = idx
                trans_for_state[idx] = (baseline, 0.0, 0.0, 0.0, 0.0)
        else:
            for idx, accumulated in enumerate(costs):
                if accumulated == inf:
                    continue
                soc = states[idx]
                low_soc = max(states[0], soc - max_down - step / 2)
                high_soc = min(states[-1], soc + max_up + step / 2)
                low_idx = max(0, int((low_soc - states[0]) / step) - 1)
                high_idx = min(state_count - 1, int((high_soc - states[0]) / step) + 1)

                for next_idx in range(low_idx, high_idx + 1):
                    next_soc = states[next_idx]
                    delta = next_soc - soc
                    if delta > max_up + step / 2 + _EPSILON or -delta > max_down + step / 2 + _EPSILON:
                        continue

                    grid_charge = 0.0
                    pv_charge = 0.0
                    discharge_delivered = 0.0
                    wear = 0.0
                    if delta > _EPSILON:
                        battery_input = delta / max(0.01, settings.charge_efficiency)
                        pv_charge = min(baseline_surplus, battery_input)
                        grid_charge = max(0.0, battery_input - pv_charge)
                        if grid_charge > _EPSILON and not settings.allow_grid_charge:
                            continue
                        net_after = net + battery_input
                    elif delta < -_EPSILON:
                        discharge_delivered = (-delta) * max(0.01, settings.discharge_efficiency)
                        if discharge_delivered > max(0.0, net) + 1e-6:
                            continue
                        net_after = net - discharge_delivered
                        wear = discharge_delivered * max(0.0, settings.degradation_eur_per_kwh)
                    else:
                        net_after = net

                    grid_import = max(0.0, net_after)
                    export_after = max(0.0, -net_after)
                    pv_absorbed = max(0.0, baseline_surplus - export_after)
                    opportunity = pv_absorbed * max(0.0, settings.feed_in_opportunity_eur_per_kwh)
                    objective = accumulated + grid_import * price + wear + opportunity
                    if objective < new_costs[next_idx] - _EPSILON:
                        new_costs[next_idx] = objective
                        prev_for_state[next_idx] = idx
                        trans_for_state[next_idx] = (
                            grid_import,
                            grid_charge,
                            pv_charge,
                            discharge_delivered,
                            wear,
                        )

        costs = new_costs
        previous_layers.append(prev_for_state)
        transition_layers.append(trans_for_state)

    if all(cost == inf for cost in costs):
        imports = {item.start: max(0.0, net_load_kwh.get(item.start, 0.0)) for item in intervals}
        return imports, 0.0, 0.0, 0.0, 0.0, 0.0

    final_idx = initial_idx if costs[initial_idx] < inf else min(range(state_count), key=lambda idx: costs[idx])
    chosen: list[tuple[float, float, float, float, float]] = [(0.0, 0.0, 0.0, 0.0, 0.0)] * len(intervals)
    state_idx = final_idx
    for layer in range(len(intervals) - 1, -1, -1):
        transition = transition_layers[layer][state_idx]
        previous = previous_layers[layer][state_idx]
        if transition is None or previous < 0:
            transition = (max(0.0, net_load_kwh.get(intervals[layer].start, 0.0)), 0.0, 0.0, 0.0, 0.0)
            previous = state_idx
        chosen[layer] = transition
        state_idx = previous

    imports: dict[datetime, float] = {}
    grid_charge_total = 0.0
    pv_charge_total = 0.0
    discharge_total = 0.0
    wear_total = 0.0
    throughput = 0.0
    for item, transition in zip(intervals, chosen, strict=False):
        grid_import, grid_charge, pv_charge, discharge_delivered, wear = transition
        imports[item.start] = grid_import
        grid_charge_total += grid_charge
        pv_charge_total += pv_charge
        discharge_total += discharge_delivered
        wear_total += wear
        throughput += discharge_delivered
    return imports, grid_charge_total, pv_charge_total, discharge_total, wear_total, throughput


def optimize_ev_and_battery(
    *,
    reference_intervals: list[ConsumptionInterval],
    house_consumption: list[ConsumptionInterval],
    pv_generation: list[ConsumptionInterval],
    ev_energy: list[ConsumptionInterval] | None,
    prices: list[MarketPriceInterval],
    dynamic_tariff: DynamicTariff,
    timezone: str,
    ev_window_start: time,
    ev_window_end: time,
    ev_max_charge_kw: float,
    battery: BatterySettings,
) -> tuple[list[ConsumptionInterval], OptimizationSummary]:
    """Optimize flexible EV charging and battery dispatch against historical prices."""
    reference = sorted(reference_intervals, key=lambda row: row.start)
    house_map = _map_energy(house_consumption)
    pv_map = _map_energy(pv_generation)
    retail = _retail_prices(reference, prices, dynamic_tariff)

    ev_removal: dict[datetime, float] = {}
    ev_allocated: dict[datetime, float] = {}
    ev_total = 0.0
    if ev_energy:
        ev_removal, ev_allocated, ev_total = _allocate_ev_load(
            reference=reference,
            ev_energy=ev_energy,
            prices=prices,
            dynamic_tariff=dynamic_tariff,
            timezone=timezone,
            window_start=ev_window_start,
            window_end=ev_window_end,
            max_charge_kw=ev_max_charge_kw,
        )

    historical_net_intervals = [
        ConsumptionInterval(
            item.start,
            item.end,
            max(0.0, max(0.0, house_map.get(item.start, 0.0)) - max(0.0, pv_map.get(item.start, 0.0))),
        )
        for item in reference
    ]
    model_baseline_cost, _, _ = dynamic_cost(historical_net_intervals, prices, dynamic_tariff)

    net_load: dict[datetime, float] = {}
    for item in reference:
        house = max(0.0, house_map.get(item.start, 0.0))
        # If house consumption includes the EV (typical whole-home energy sensor),
        # remove historical EV load and add it back at optimized times.
        flexible_ev = min(house, max(0.0, ev_removal.get(item.start, 0.0)))
        non_ev_house = max(0.0, house - flexible_ev)
        optimized_ev = max(0.0, ev_allocated.get(item.start, 0.0))
        pv = max(0.0, pv_map.get(item.start, 0.0))
        net_load[item.start] = non_ev_house + optimized_ev - pv

    ev_optimized_net_intervals = [
        ConsumptionInterval(item.start, item.end, max(0.0, net_load[item.start]))
        for item in reference
    ]
    ev_optimized_model_cost, _, _ = dynamic_cost(ev_optimized_net_intervals, prices, dynamic_tariff)

    tz = ZoneInfo(timezone)
    days: dict[date, list[ConsumptionInterval]] = defaultdict(list)
    for item in reference:
        days[item.start.astimezone(tz).date()].append(item)

    optimized_import: dict[datetime, float] = {}
    grid_charge_total = 0.0
    pv_charge_total = 0.0
    discharge_total = 0.0
    wear_total = 0.0
    throughput_total = 0.0
    for day in sorted(days):
        day_import, grid_charge, pv_charge, discharged, wear, throughput = _battery_optimize_day(
            intervals=days[day],
            net_load_kwh=net_load,
            retail_prices=retail,
            settings=battery,
        )
        optimized_import.update(day_import)
        grid_charge_total += grid_charge
        pv_charge_total += pv_charge
        discharge_total += discharged
        wear_total += wear
        throughput_total += throughput

    optimized = [
        ConsumptionInterval(item.start, item.end, max(0.0, optimized_import.get(item.start, max(0.0, net_load[item.start]))))
        for item in reference
    ]
    cost, energy, _ = dynamic_cost(optimized, prices, dynamic_tariff)
    usable_capacity = battery.capacity_kwh * max(0.0, battery.max_soc_percent - battery.min_soc_percent) / 100.0
    cycles = throughput_total / usable_capacity if usable_capacity > _EPSILON else 0.0
    return optimized, OptimizationSummary(
        mode="ev_battery_day_ahead" if ev_energy else "battery_day_ahead",
        optimized_dynamic_cost_eur=cost,
        optimized_grid_import_kwh=energy,
        model_baseline_dynamic_cost_eur=model_baseline_cost,
        model_ev_optimized_cost_eur=ev_optimized_model_cost,
        ev_shifted_kwh=ev_total,
        ev_savings_eur=model_baseline_cost - ev_optimized_model_cost,
        battery_savings_eur=ev_optimized_model_cost - cost,
        battery_grid_charge_kwh=grid_charge_total,
        battery_pv_charge_kwh=pv_charge_total,
        battery_discharge_kwh=discharge_total,
        battery_wear_cost_eur=wear_total,
        battery_equivalent_cycles=cycles,
    )
