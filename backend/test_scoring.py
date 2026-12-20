"""Unit tests verifying the spatial-temporal confidence & trap-catching engine."""

import asyncio
from scoring import compute_confidence_and_risk, evaluate_city_grounds


def test_fresh_local_beats_stale_distant():
    # Ground A: nearby fresh station (0.7 km, 10 min ago), raw AQI 142
    fresh = compute_confidence_and_risk(observed_aqi=142, distance_km=0.7, age_minutes=10, hour_ist=8)
    # Ground B: distant stale station (8.9 km, 275 min ago), lower raw AQI 118
    stale = compute_confidence_and_risk(observed_aqi=118, distance_km=8.9, age_minutes=275, hour_ist=8)

    assert fresh["confidence_score"] > 80
    assert stale["confidence_score"] < 30
    assert fresh["effective_aqi"] < stale["effective_aqi"], (
        f"Expected fresh local ground ({fresh['effective_aqi']}) to beat stale distant ground ({stale['effective_aqi']})"
    )


def test_patchy_smog_mode_catches_trap():
    res = asyncio.run(evaluate_city_grounds(city_key="mumbai", activity="cricket", mode="patchy_smog"))
    assert res["trap_caught"] is not None
    assert res["recommended"]["ground_id"] != "bandra-reclamation"


if __name__ == "__main__":
    test_fresh_local_beats_stale_distant()
    test_patchy_smog_mode_catches_trap()
    print("ALL TESTS PASSED!")
