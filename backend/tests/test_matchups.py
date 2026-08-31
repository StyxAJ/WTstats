"""The BR bracket maths -- the reason this project exists."""

import pytest

from backend.app.services.matchups import BR_SPREAD, MIN_BR, br_bracket


# --------------------------------------------------------------------------
# Pure bracket calculation
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "battle_rating,expected",
    [
        (4.7, (3.7, 5.7)),
        (4.0, (3.0, 5.0)),
        (7.3, (6.3, 8.3)),
        (11.0, (10.0, 12.0)),
    ],
)
def test_bracket_is_plus_minus_one(battle_rating, expected):
    assert br_bracket(battle_rating) == expected


@pytest.mark.parametrize("battle_rating", [1.0, 1.3, 1.7, 2.0])
def test_bracket_never_drops_below_the_game_minimum(battle_rating):
    br_min, _ = br_bracket(battle_rating)
    assert br_min >= MIN_BR


def test_bottom_of_the_br_range_does_not_go_negative():
    assert br_bracket(1.0) == (1.0, 2.0)


@pytest.mark.parametrize("battle_rating", [1.3, 2.7, 8.3])
def test_bracket_bounds_are_exact_at_float_hostile_ratings(battle_rating):
    """Regression: these ratings break if the bounds are not rounded.

    In binary floating point ``2.7 - 1.0`` is 1.7000000000000002 -- just
    *above* 1.7 -- so an unrounded lower bound silently excludes every
    aircraft sitting exactly on the boundary. 4.7 happens to be unaffected,
    which is exactly why it is not sufficient to test on its own.
    """
    br_min, br_max = br_bracket(battle_rating)
    assert br_min == round(max(MIN_BR, battle_rating - BR_SPREAD), 1)
    assert br_max == round(battle_rating + BR_SPREAD, 1)
    # The bound is the value a player would actually read off the stat card.
    assert br_min == float(f"{br_min:.1f}")
    assert br_max == float(f"{br_max:.1f}")


# --------------------------------------------------------------------------
# The endpoint
# --------------------------------------------------------------------------
def test_matchups_returns_the_bracket_and_groups_by_nation(client, make_plane):
    subject = make_plane(name="P-51D-5", nation="USA", battle_rating=4.7)
    make_plane(name="Bf 109 F-4", nation="Germany", battle_rating=4.0)
    make_plane(name="Fw 190 A-5", nation="Germany", battle_rating=4.7)
    make_plane(name="La-5FN", nation="USSR", battle_rating=4.7)

    body = client.get(f"/planes/{subject.id}/matchups").json()

    assert body["br_min"] == 3.7
    assert body["br_max"] == 5.7
    assert body["plane"]["name"] == "P-51D-5"
    assert body["total_matchups"] == 3
    assert set(body["by_nation"]) == {"Germany", "USSR"}
    assert {p["name"] for p in body["by_nation"]["Germany"]} == {"Bf 109 F-4", "Fw 190 A-5"}


def test_matchups_include_planes_exactly_on_both_boundaries(client, make_plane):
    subject = make_plane(name="P-51D-5", battle_rating=4.7)
    make_plane(name="Spitfire Mk Vb", nation="Britain", battle_rating=3.7)
    make_plane(name="Bf 109 K-4", nation="Germany", battle_rating=5.7)

    names = _matchup_names(client, subject.id)
    assert names == {"Spitfire Mk Vb", "Bf 109 K-4"}


def test_boundary_inclusion_at_a_float_hostile_rating(client, make_plane):
    """The 2.7 case, end to end -- an unrounded bound loses the 1.7 plane."""
    subject = make_plane(name="Bf 109 E-3", nation="Germany", battle_rating=2.7)
    make_plane(name="He 51 A-1", nation="Germany", battle_rating=1.7)
    make_plane(name="Spitfire Mk Vb", nation="Britain", battle_rating=3.7)

    names = _matchup_names(client, subject.id)
    assert names == {"He 51 A-1", "Spitfire Mk Vb"}


def test_planes_outside_the_bracket_are_excluded(client, make_plane):
    subject = make_plane(name="P-51D-5", battle_rating=4.7)
    make_plane(name="Ki-61-I otsu", nation="Japan", battle_rating=3.3)
    make_plane(name="Ta 152 H-1", nation="Germany", battle_rating=6.0)

    assert _matchup_names(client, subject.id) == set()


def test_plane_is_excluded_from_its_own_matchups(client, make_plane):
    subject = make_plane(name="P-51D-5", battle_rating=4.7)
    make_plane(name="Fw 190 A-5", nation="Germany", battle_rating=4.7)

    assert "P-51D-5" not in _matchup_names(client, subject.id)


def test_identically_named_stats_do_not_confuse_exclusion(client, make_plane):
    """Exclusion is by id. A same-BR twin must still show up as an opponent."""
    subject = make_plane(name="Spitfire LF Mk IX", nation="Britain", battle_rating=5.0)
    make_plane(name="Spitfire LF Mk IXc", nation="Britain", battle_rating=5.0)

    assert _matchup_names(client, subject.id) == {"Spitfire LF Mk IXc"}


def test_no_opponents_in_range_returns_empty_not_an_error(client, make_plane):
    subject = make_plane(name="MiG-25PD", nation="USSR", battle_rating=10.7)
    make_plane(name="P-51D-5", nation="USA", battle_rating=4.7)

    response = client.get(f"/planes/{subject.id}/matchups")
    assert response.status_code == 200
    body = response.json()
    assert body["by_nation"] == {}
    assert body["total_matchups"] == 0
    assert body["br_min"] == 9.7
    assert body["br_max"] == 11.7


def test_lowest_br_plane_matchups_do_not_break(client, make_plane):
    subject = make_plane(name="I-15bis", nation="USSR", battle_rating=1.0)
    make_plane(name="P-26A-34 M2", nation="USA", battle_rating=1.3)
    make_plane(name="P-51D-5", nation="USA", battle_rating=4.7)

    body = client.get(f"/planes/{subject.id}/matchups").json()
    assert body["br_min"] == 1.0
    assert body["by_nation"]["USA"][0]["name"] == "P-26A-34 M2"
    assert body["total_matchups"] == 1


def test_matchups_include_full_stats_for_comparison(client, make_plane):
    """A side-by-side comparison must not need a second request."""
    subject = make_plane(name="P-51D-5", battle_rating=4.7)
    make_plane(
        name="Bf 109 F-4",
        nation="Germany",
        battle_rating=4.0,
        top_speed_kph=650,
        climb_rate_ms=17.8,
        turn_time_s=20.5,
        armament=["1x 20mm MG 151", "2x 7.92mm MG 17"],
    )

    opponent = client.get(f"/planes/{subject.id}/matchups").json()["by_nation"]["Germany"][0]
    assert opponent["top_speed_kph"] == 650
    assert opponent["climb_rate_ms"] == 17.8
    assert opponent["turn_time_s"] == 20.5
    assert opponent["armament"] == ["1x 20mm MG 151", "2x 7.92mm MG 17"]


def test_matchups_for_missing_plane_returns_404(client):
    assert client.get("/planes/9999/matchups").status_code == 404


def test_own_nation_is_not_filtered_out(client, make_plane):
    """Air RB teams are mixed -- you can meet your own nation's aircraft."""
    subject = make_plane(name="P-51D-5", nation="USA", battle_rating=4.7)
    make_plane(name="P-47D-28", nation="USA", battle_rating=5.0)

    assert _matchup_names(client, subject.id) == {"P-47D-28"}


def _matchup_names(client, plane_id):
    body = client.get(f"/planes/{plane_id}/matchups").json()
    return {p["name"] for planes in body["by_nation"].values() for p in planes}
