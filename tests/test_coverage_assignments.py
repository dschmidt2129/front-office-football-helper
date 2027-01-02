import pytest

from coverage_assignments import (
    SHELL_DECIDES,
    Cover1Assignment,
    Cover2Assignment,
    Cover3CloudAssignment,
    Cover3SkyAssignment,
    Cover4Assignment,
    CoverageAssignments,
    ManCoverageAssignment,
    Press1Assignment,
    Press2Assignment,
    Tampa2CoverageAssignment,
)


def test_base_class_assign_raises():
    base = CoverageAssignments("2 Slant (5-8)", "X(SE)", "131", "43 Regular")
    with pytest.raises(NotImplementedError):
        base.assign()


@pytest.mark.parametrize(
    "cls,route,position,off_form,def_form",
    [
        (ManCoverageAssignment, "2 Slant (5-8)", "X(SE)", "131", "43 Regular"),
        (Tampa2CoverageAssignment, "2 Slant (5-8)", "Z(FL)", "131", "43 Regular"),
        (Cover1Assignment, "8 Post (19-26)", "RB", "Weak 131", "43 Regular"),
        (Cover2Assignment, "7 Corner (19-26)", "Y", "014 ", "43 Regular"),
        (Cover3CloudAssignment, "2 Slant (5-8)", "X(SE)", "131", "43 Regular"),
        (Cover4Assignment, "2 Slant (5-8)", "X(SE)", "131", "43 Regular"),
        (Press1Assignment, "2 Slant (5-8)", "X(SE)", "131", "43 Regular"),
        (Press2Assignment, "2 Slant (5-8)", "X(SE)", "131", "43 Regular"),
    ],
)
def test_assignment_classes_return_tuple(cls, route, position, off_form, def_form):
    result = cls(route, position, off_form, def_form).assign()
    assert isinstance(result, tuple)
    assert len(result) == 2


def test_man_coverage_unknown_position_returns_no_assignment():
    result = ManCoverageAssignment("2 Slant (5-8)", "UNKNOWN", "131", "43 Regular").assign()
    assert result == (None, None)


ALL_CLASSES = [
    ManCoverageAssignment,
    Tampa2CoverageAssignment,
    Cover1Assignment,
    Cover2Assignment,
    Cover3CloudAssignment,
    Cover3SkyAssignment,
    Cover4Assignment,
    Press1Assignment,
    Press2Assignment,
]
ROUTES = [
    "S Screen (S)", "F Flat (0-4)", "0 Dig (0-4)", "1 Out (5-8)", "2 Slant (5-8)",
    "3 Comeback (9-12)", "4 Curl (9-12)", "5 Deep Out (13-18)", "6 Deep In (13-18)",
    "7 Corner (19-26)", "8 Post (19-26)", "9 Fade (27-39)", "W Wheel (9-18)",
    "D Deep Fade (40+)",
]
POSITIONS = ["X(SE)", "Z(FL)", "R", "S", "V", "Y", "T", "U", "RB", "FB"]
OFF_FORMATIONS = [
    "005 ", "014 ", "014t", "023 ", "104 ", "113 ", "113t", "122 ", "131 ",
    "203 ", "212 ", "221 ", "230 ", "Weak 113 ", "Pro 212 ",
]
FRONTS = ["43 Under", "43 Over", "34 Eagle", "True 34"]
PERSONNEL = ["Regular", "Nickel", "Dime", "Goal Line"]


@pytest.mark.parametrize("cls", ALL_CLASSES, ids=lambda c: c.__name__)
@pytest.mark.parametrize("front", FRONTS)
@pytest.mark.parametrize("personnel", PERSONNEL)
def test_assigned_defenders_are_on_the_field(cls, front, personnel):
    def_form = f"{front}, {personnel} Personnel, Coverage"
    on_field = CoverageAssignments.ON_FIELD[(front.replace("True ", "")[:2], personnel)]
    for route in ROUTES:
        for position in POSITIONS:
            for off_form in OFF_FORMATIONS:
                prim, doub = cls(route, position, off_form, def_form).assign()
                for defender in (prim, doub):
                    assert defender is None or defender in on_field, (
                        f"{cls.__name__} {route} {position} {off_form} {def_form} -> {defender}"
                    )


SHORT_ROUTES = CoverageAssignments.SHORT_ROUTES
DEEP_OUTSIDE_ROUTES = CoverageAssignments.DEEP_OUTSIDE_ROUTES


def _sweep(cls):
    for front in FRONTS:
        for personnel in PERSONNEL:
            def_form = f"{front}, {personnel} Personnel, Coverage"
            for route in ROUTES:
                for position in POSITIONS:
                    for off_form in OFF_FORMATIONS:
                        prim, doub = cls(route, position, off_form, def_form).assign()
                        yield route, position, off_form, def_form, prim, doub


@pytest.mark.parametrize("cls", [Cover3SkyAssignment, Cover4Assignment], ids=lambda c: c.__name__)
def test_corners_stay_deep_and_nickel_backs_stay_underneath(cls):
    # Cover-3 Sky and Cover-4 both drop the corners into deep zones.
    deep = {"FS", "LCB", "RCB"} if cls is Cover3SkyAssignment else {"FS", "SS", "LCB", "RCB"}
    for route, position, off_form, def_form, prim, _ in _sweep(cls):
        case = f"{route} {position} {off_form} {def_form} -> {prim}"
        if route in SHORT_ROUTES:
            assert prim not in ("LCB", "RCB"), case
        if route in DEEP_OUTSIDE_ROUTES:
            assert prim is None or prim in deep, case


def test_cloud_keeps_deep_outside_routes_with_deep_defenders():
    for route, position, off_form, def_form, prim, _ in _sweep(Cover3CloudAssignment):
        if route in DEEP_OUTSIDE_ROUTES:
            assert prim in (None, "LCB", "FS", "RCB"), f"{route} {position} {off_form} {def_form} -> {prim}"


@pytest.mark.parametrize("cls", [Cover2Assignment, Press2Assignment], ids=lambda c: c.__name__)
def test_two_deep_coverages_assign_the_third_slot(cls):
    for route, position, off_form, def_form, prim, _ in _sweep(cls):
        if position == "V":
            assert prim is not None, f"{route} {off_form} {def_form}"


def test_tampa2_short_routes_have_no_double():
    for route, position, off_form, def_form, prim, doub in _sweep(Tampa2CoverageAssignment):
        if route in SHORT_ROUTES and position in ("X(SE)", "Z(FL)"):
            assert doub is None, f"{route} {position} {off_form} {def_form} -> {doub}"


@pytest.mark.parametrize("cls", ALL_CLASSES, ids=lambda c: c.__name__)
def test_slot_in_104_formation_is_covered(cls):
    for front in FRONTS:
        for personnel in ("Regular", "Nickel", "Dime"):
            def_form = f"{front}, {personnel} Personnel, Coverage"
            for route in ROUTES:
                prim, _ = cls(route, "R", "104 Personnel, I formation", def_form).assign()
                assert prim is not None, f"{route} {def_form}"


@pytest.mark.parametrize(
    "cls", [Cover3CloudAssignment, Cover3SkyAssignment, Cover4Assignment], ids=lambda c: c.__name__
)
def test_rb_deep_routes_are_covered(cls):
    for front in FRONTS:
        for personnel in ("Regular", "Nickel", "Dime"):
            def_form = f"{front}, {personnel} Personnel, Coverage"
            for route in ROUTES:
                for off_form in ("113 Personnel, Weak formation", "113 Personnel, Strong formation"):
                    prim, _ = cls(route, "RB", off_form, def_form).assign()
                    assert prim is not None, f"{route} {off_form} {def_form}"


@pytest.mark.parametrize(
    "cls,route,position,off_form,def_form,expected",
    [
        # R in 104 lines up on the weak side like R in 014/113.
        (ManCoverageAssignment, "2 Slant (5-8)", "R", "104 Personnel, I formation", "43 Under, Nickel Personnel", ("NB", None)),
        (Cover2Assignment, "9 Fade (27-39)", "R", "104 Personnel, I formation", "43 Under, Nickel Personnel", ("NB", "FS")),
        # RB deep routes go to the deep zone defender on his side.
        (Cover3SkyAssignment, "9 Fade (27-39)", "RB", "113 Personnel, Weak formation", "43 Under, Nickel Personnel", ("RCB", None)),
        (Cover3SkyAssignment, "8 Post (19-26)", "RB", "113 Personnel, Strong formation", "43 Under, Nickel Personnel", ("FS", None)),
        (Cover4Assignment, "6 Deep In (13-18)", "RB", "113 Personnel, Strong formation", "34 Eagle, Regular Personnel", ("SS", None)),
        (Cover4Assignment, "7 Corner (19-26)", "RB", "113 Personnel, Weak formation", "34 Eagle, Regular Personnel", ("RCB", None)),
        (Cover3CloudAssignment, "5 Deep Out (13-18)", "RB", "113 Personnel, Weak formation", "43 Under, Dime Personnel", ("FS", None)),
        (Cover3CloudAssignment, "5 Deep Out (13-18)", "RB", "113 Personnel, Strong formation", "43 Under, Dime Personnel", ("LCB", None)),
        # The wheel counts as a deep outside route: the deep corner on the RB's side covers it.
        (Cover3SkyAssignment, "W Wheel (9-18)", "RB", "113 Personnel, Strong formation", "34 Eagle, Nickel Personnel", ("LCB", None)),
        (Cover4Assignment, "W Wheel (9-18)", "RB", "113 Personnel, Weak formation", "43 Under, Nickel Personnel", ("RCB", None)),
        # Cover-2 safety help now includes the wheel.
        (Cover2Assignment, "W Wheel (9-18)", "Z(FL)", "113 ", "43 Under, Nickel Personnel", ("LCB", "SS")),
        # Cloud: screen to the second TE against a 3-4 nickel.
        (Cover3CloudAssignment, "S Screen (S)", "T", "122 Personnel, I formation", "34 Eagle, Nickel Personnel", ("WLB", None)),
    ],
)
def test_missing_coverages_added(cls, route, position, off_form, def_form, expected):
    assert cls(route, position, off_form, def_form).assign() == expected


@pytest.mark.parametrize(
    "cls,route,position,off_form,def_form,expected",
    [
        # Cover-3 Sky: corners are deep, so the weak flat goes to the nickel back
        # and the strong flat to the rotated-down SS.
        (Cover3SkyAssignment, "F Flat (0-4)", "X(SE)", "113 ", "43 Under, Nickel Personnel", ("NB", None)),
        (Cover3SkyAssignment, "F Flat (0-4)", "Z(FL)", "113 ", "43 Under, Dime Personnel", ("SS", None)),
        (Cover3SkyAssignment, "9 Fade (27-39)", "X(SE)", "113 ", "43 Under, Nickel Personnel", ("RCB", None)),
        # Cover-4: corners keep their deep quarter in every personnel group.
        (Cover4Assignment, "7 Corner (19-26)", "Z(FL)", "113 ", "34 Eagle, Dime Personnel", ("LCB", None)),
        (Cover4Assignment, "1 Out (5-8)", "X(SE)", "113 ", "34 Eagle, Dime Personnel", ("NB", None)),
        # Cover-3 Cloud: the X corner (RCB) is bracketed by the FS, the LCB keeps the deep strong-side third.
        (Cover3CloudAssignment, "9 Fade (27-39)", "X(SE)", "113 ", "43 Under, Nickel Personnel", ("RCB", "FS")),
        (Cover3CloudAssignment, "9 Fade (27-39)", "Z(FL)", "113 ", "43 Under, Nickel Personnel", ("LCB", None)),
        (Cover3CloudAssignment, "8 Post (19-26)", "Z(FL)", "113 ", "43 Under, Nickel Personnel", ("SS", None)),
        (Cover3CloudAssignment, "F Flat (0-4)", "Z(FL)", "113 ", "34 Eagle, Nickel Personnel", ("SLB", None)),
        # Cover-2 / Press-2: the third slot goes to the remaining underneath linebacker.
        (Cover2Assignment, "2 Slant (5-8)", "V", "005 ", "43 Under, Dime Personnel", ("MLB", None)),
        (Press2Assignment, "2 Slant (5-8)", "V", "005 ", "34 Eagle, Dime Personnel", ("SLB", None)),
        # Tampa-2: both corners squat in the flats.
        (Tampa2CoverageAssignment, "F Flat (0-4)", "Z(FL)", "212 ", "43 Under, Regular Personnel", ("LCB", None)),
    ],
)
def test_coverage_shells(cls, route, position, off_form, def_form, expected):
    assert cls(route, position, off_form, def_form).assign() == expected


@pytest.mark.parametrize(
    "cls,route,position,off_form,def_form,expected",
    [
        # Tampa-2 deep middle: 3-4 has no MLB, so the strong inside linebacker carries it.
        (Tampa2CoverageAssignment, "8 Post (19-26)", "X(SE)", "113 ", "True 34, Regular Personnel", ("SILB", "FS")),
        # 3-4 dime: SILB and WILB are both replaced; the RB goes to their replacements.
        (ManCoverageAssignment, "F Flat (0-4)", "RB", "113 ", "34 Eagle, Dime Personnel", ("DB", None)),
        (ManCoverageAssignment, "F Flat (0-4)", "RB", "Weak 113 ", "34 Eagle, Nickel Personnel", ("NB", None)),
        # 4-3 nickel: the nickel back takes the SLB's spot on the fullback.
        (Cover1Assignment, "F Flat (0-4)", "FB", "212 ", "43 Under, Nickel Personnel", ("NB", None)),
        # 4-3 dime: the sixth DB takes the WLB's spot on the second tight end.
        (ManCoverageAssignment, "F Flat (0-4)", "T", "023 ", "43 Over, Dime Personnel", ("DB", None)),
        # Regular personnel has no nickel back: the 4-3 SLB covers the slot instead.
        (ManCoverageAssignment, "F Flat (0-4)", "R", "113 ", "43 Under, Regular Personnel", ("SLB", None)),
        # Goal line has no nickel back: the 4-3 SLB covers the slot.
        (ManCoverageAssignment, "F Flat (0-4)", "R", "113 ", "43 Under, Goal Line Personnel, Man to Man, Buzz", ("SLB", None)),
        # Goal line has no FS, so the FS help on a post is dropped.
        (Cover1Assignment, "8 Post (19-26)", "X(SE)", "113 ", "43 Under, Goal Line Personnel, Cover-1", ("RCB", None)),
        # Unrecognized personnel is left unchanged.
        (ManCoverageAssignment, "F Flat (0-4)", "R", "113 ", "43 Under, Coverage", ("NB", None)),
    ],
)
def test_off_field_defenders_are_replaced(cls, route, position, off_form, def_form, expected):
    assert cls(route, position, off_form, def_form).assign() == expected


@pytest.mark.parametrize(
    "cls,route,position,off_form,def_form,expected",
    [
        # Corners use the defense's own left: the LCB faces Z on the strong side, the RCB faces X.
        (ManCoverageAssignment, "9 Fade (27-39)", "X(SE)", "113 Personnel, I formation", "43 Under, Nickel Personnel", ("RCB", None)),
        (ManCoverageAssignment, "9 Fade (27-39)", "Z(FL)", "113 Personnel, I formation", "43 Under, Nickel Personnel", ("LCB", None)),
        # In 131 the Z lines up wide on the weak side, so the RCB takes him.
        (ManCoverageAssignment, "9 Fade (27-39)", "Z(FL)", "131 Personnel, I formation", "43 Under, Regular Personnel", ("RCB", None)),
        # In 023 the R lines up on the strong side with Y and Z.
        (Cover3SkyAssignment, "S Screen (S)", "R", "023 Personnel", "43 Under, Nickel Personnel", ("SS", None)),
        (Cover4Assignment, "9 Fade (27-39)", "R", "023 Personnel", "43 Under, Nickel Personnel", ("LCB", None)),
    ],
)
def test_strong_and_weak_side_alignment(cls, route, position, off_form, def_form, expected):
    assert cls(route, position, off_form, def_form).assign() == expected


@pytest.mark.parametrize("cls", [Cover2Assignment, Press2Assignment], ids=lambda c: c.__name__)
@pytest.mark.parametrize("route", ["S Screen (S)", "F Flat (0-4)", "1 Out (5-8)", "3 Comeback (9-12)"])
@pytest.mark.parametrize("position,def_form,expected", [
    # Strong-side tight end: the SLB, or the nickel back who replaces him in a 4-3.
    ("Y", "43 Under, Regular Personnel", "SLB"),
    ("Y", "43 Under, Nickel Personnel", "NB"),
    ("Y", "True 34, Regular Personnel", "SLB"),
    ("Y", "True 34, Nickel Personnel", "SLB"),
    # Weak-side tight end: the WLB.
    ("T", "43 Under, Regular Personnel", "WLB"),
    ("T", "True 34, Regular Personnel", "WLB"),
    ("T", "43 Under, Goal Line Personnel", "WLB"),
    # The sixth DB replaces the WLB in a 4-3 dime.
    ("T", "43 Under, Dime Personnel", "DB"),
])
def test_outside_linebackers_take_tight_ends_on_short_outside_routes(cls, route, position, def_form, expected):
    assert cls(route, position, "122 Personnel, Weak formation", def_form).assign() == (expected, None)


@pytest.mark.parametrize("cls", [Cover2Assignment, Press2Assignment], ids=lambda c: c.__name__)
def test_mlb_keeps_the_strong_side_tight_end_on_inside_routes(cls):
    assert cls("2 Slant (5-8)", "Y", "122 Personnel, Weak formation",
               "43 Under, Regular Personnel").assign() == ("MLB", None)


def test_r_in_023_is_on_the_strong_side():
    assert Cover3SkyAssignment("F Flat (0-4)", "R", "023 Personnel", "")._is_strong_side_slot()
    assert not Cover3SkyAssignment("F Flat (0-4)", "R", "023 Personnel", "")._is_weak_side()


def test_cover3sky_assignment_returns_without_double():
    result = Cover3SkyAssignment(
        "2 Slant (5-8)", "X(SE)", "131", "43 Under, Regular Personnel, Cover-3 Sky"
    ).assign()
    assert result == ("MLB", None)


@pytest.mark.parametrize(
    "def_form,expected",
    [
        ("43 Under, Dime Personnel, Cover-3 Cloud", "NB"),
        ("43 Under, Regular Personnel, Cover-3 Cloud", "WLB"),
    ],
)
def test_cover3cloud_weak_rb_flat_uses_defensive_formation(def_form, expected):
    result = Cover3CloudAssignment("F Flat (0-4)", "RB", "Weak", def_form).assign()
    assert result == (expected, None)


@pytest.mark.parametrize("cls", [ManCoverageAssignment, Cover1Assignment, Press1Assignment], ids=lambda c: c.__name__)
@pytest.mark.parametrize(
    "front,off_form,expected",
    [
        ("43 Under", "122 Personnel, I formation", "SLB"),
        ("43 Under", "131 Personnel, I formation", "SLB"),
        ("43 Under", "023 Personnel, I formation", "WLB"),
        ("34 Eagle", "122 Personnel, I formation", "WILB"),
        ("34 Eagle", "023 Personnel, I formation", "WLB"),
    ],
)
def test_second_tight_end_is_covered_in_goal_line(cls, front, off_form, expected):
    def_form = f"{front}, Goal Line Personnel"
    assert cls("F Flat (0-4)", "T", off_form, def_form).assign() == (expected, None)


@pytest.mark.parametrize(
    "cls,route,position,expected",
    [
        # Cover-2 names no deep defender of its own, so the order is by side and route only.
        (Cover2Assignment, "8 Post (19-26)", "X(SE)", ["FS", "SS", "NB", "DB", "LCB", "RCB"]),
        (Cover2Assignment, "8 Post (19-26)", "Z(FL)", ["SS", "FS", "NB", "DB", "LCB", "RCB"]),
        (Cover2Assignment, "9 Fade (27-39)", "X(SE)", ["RCB", "FS", "NB", "DB", "SS", "LCB"]),
        (Cover2Assignment, "9 Fade (27-39)", "Z(FL)", ["LCB", "SS", "NB", "DB", "FS", "RCB"]),
        # Cover-3 Sky puts its own deep defender, the FS, ahead of the SS.
        (Cover3SkyAssignment, "8 Post (19-26)", "Z(FL)", ["FS", "SS", "NB", "DB", "LCB", "RCB"]),
    ],
)
def test_deep_zone_candidate_order(cls, route, position, expected):
    coverage = cls(route, position, "113 Personnel, I formation", "43 Under, Nickel Personnel")
    assert coverage.deep_zone_candidates() == expected


@pytest.mark.parametrize(
    "route,position,first,last",
    [
        # Inside routes go to the hook linebackers on that side, routes outside to the flat defenders.
        ("2 Slant (5-8)", "X(SE)", ["WLB", "WILB", "MLB"], "FS"),
        ("2 Slant (5-8)", "Z(FL)", ["SLB", "SILB", "MLB"], "FS"),
        ("F Flat (0-4)", "X(SE)", ["RCB", "NB", "WLB"], "FS"),
        ("F Flat (0-4)", "Z(FL)", ["LCB", "SS", "DB"], "FS"),
    ],
)
def test_short_zone_candidate_order(route, position, first, last):
    candidates = Cover2Assignment(
        route, position, "113 Personnel, I formation", "43 Under, Nickel Personnel").short_zone_candidates()
    assert candidates[:3] == first
    assert candidates[-1] == last
    # Every defender who can play underneath is listed once.
    assert sorted(candidates) == sorted(set().union(*CoverageAssignments.ON_FIELD.values()))


def test_finalize_raises_when_the_shell_leaves_no_defender():
    coverage = CoverageAssignments("9 Fade (27-39)", "X(SE)", "113 ", "43 Under, Nickel Personnel")
    with pytest.raises(ValueError, match=r"left no defender for X\(SE\) on 9 Fade"):
        coverage.finalize(SHELL_DECIDES, None)


@pytest.mark.parametrize("cls", [Cover3SkyAssignment, Cover4Assignment], ids=lambda c: c.__name__)
def test_unknown_route_has_no_defender_where_every_rule_is_by_route(cls):
    for position in POSITIONS:
        if position == "FB":  # covered by formation, whatever his route
            continue
        for off_form in [*OFF_FORMATIONS, "113 Personnel, Weak formation"]:
            result = cls("X New Route", position, off_form, "43 Under, Nickel Personnel").assign()
            assert result == (None, None), f"{position} {off_form}"


def test_unknown_route_in_cloud_leaves_only_the_cloud_corner():
    for position in POSITIONS:
        if position == "FB":
            continue
        for off_form in [*OFF_FORMATIONS, "113 Personnel, Weak formation"]:
            coverage = Cover3CloudAssignment("X New Route", position, off_form, "43 Under, Nickel Personnel")
            expected = "RCB" if coverage._is_weak_side_outside() else None
            assert coverage.assign() == (expected, None), f"{position} {off_form}"


@pytest.mark.parametrize("off_form", ["113 Personnel, Weak formation", "113 Personnel, I formation"])
def test_unknown_route_for_the_back_in_tampa2_has_no_defender(off_form):
    assert Tampa2CoverageAssignment(
        "X New Route", "RB", off_form, "43 Under, Nickel Personnel").assign() == (None, None)


@pytest.mark.parametrize("cls", ALL_CLASSES, ids=lambda c: c.__name__)
@pytest.mark.parametrize("def_form", ["New Front, Regular Personnel", "New Front, Nickel Personnel",
                                      "New Front, Dime Personnel", "43 Under, New Personnel",
                                      "34 Eagle, New Personnel", "New Front, New Personnel"])
def test_unknown_defense_gives_a_real_position_or_nobody(cls, def_form):
    known = {None}.union(*CoverageAssignments.ON_FIELD.values())
    for route in ROUTES:
        for position in POSITIONS:
            for off_form in [*OFF_FORMATIONS, "113 Personnel, Weak formation"]:
                assert set(cls(route, position, off_form, def_form).assign()) <= known, (
                    f"{route} {position} {off_form}")
