from math import isclose

from simulator.sensor_simulator import (
    TANK_CAPACITY_LITERS,
    calculate_available_water_liters,
    estimate_water_loss_liters,
    update_tank_level_for_scenario,
)


def test_tank_percentage_and_available_water():
    available = calculate_available_water_liters(TANK_CAPACITY_LITERS, 77.0)
    assert isclose(available, 7700.0, rel_tol=1e-6)


def test_decreasing_tank_level_for_normal_scenario():
    level = 80.0
    result = update_tank_level_for_scenario("normal", level, 1.0)
    assert result < level
    assert 0.0 <= result <= 100.0


def test_leak_water_loss_calculation():
    water_loss = estimate_water_loss_liters(4.5, 3.0)
    assert isclose(water_loss, 13.5, rel_tol=1e-6)


def test_normal_scenario_maintains_reasonable_range():
    level = update_tank_level_for_scenario("normal", 80.0, 5.0)
    assert 0.0 <= level <= 100.0
    assert level < 80.0


def test_pipe_burst_scenario_causes_rapid_drop():
    level = update_tank_level_for_scenario("pipe_burst", 80.0, 1.0)
    assert level < 80.0
    assert level > 15.0


def test_overflow_scenario_keeps_tank_near_full():
    level = update_tank_level_for_scenario("tank_overflow", 92.0, 1.0)
    assert 90.0 <= level <= 99.8
