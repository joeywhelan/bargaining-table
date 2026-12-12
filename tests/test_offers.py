"""The two approaches, value by value, as listed in assets/plan.md."""

from bargaining_table.offers import haggle_offer, largest_offer, lookup_offer


def test_haggle_climbs_5_10_15_and_stops_at_the_maximum():
    assert [haggle_offer(15, refused) for refused in (0, 5, 10, 15)] == [5, 10, 15, 15]


def test_haggle_last_step_is_the_maximum_even_when_it_is_not_a_round_number():
    assert [haggle_offer(11, refused) for refused in (0, 5, 10)] == [5, 10, 11]


def test_haggle_jumps_to_a_larger_maximum_after_10():
    assert haggle_offer(25, 10) == 25


def test_haggle_offers_nothing_when_the_maximum_is_0():
    assert haggle_offer(0, 0) == 0


def test_lookup_offer_depends_only_on_the_number_of_reasons():
    assert [lookup_offer(15, reasons) for reasons in (0, 1, 2, 3)] == [0, 10, 15, 15]


def test_lookup_never_goes_above_the_maximum():
    assert lookup_offer(8, 1) == 8
    assert lookup_offer(0, 2) == 0


def test_largest_offer():
    assert largest_offer("haggle", 15, 0) == 15
    assert largest_offer("lookup", 15, 1) == 10
