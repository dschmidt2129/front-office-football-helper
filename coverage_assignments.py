from typing import ClassVar


class CoverageAssignments:
    def __init__(self, route, off_position, off_formation, def_formation):
        self.route = route
        self.off_position = off_position
        self.off_formation = off_formation
        self.def_formation = def_formation

    # Defenders on the field for each front and personnel group, per Solecismic's
    # "Defensive Philosophy in Front Office Football":
    #   4-3: the nickel back replaces the SLB in nickel and dime; the sixth DB replaces the WLB in dime.
    #   3-4: the nickel back replaces the WILB in nickel and dime; the sixth DB replaces the SILB in dime.
    #   Goal line: the free safety is replaced by an extra defensive tackle, and the SS plays at the line.
    # Linemen are left out because they always rush the passer.
    ON_FIELD: ClassVar[dict[tuple[str, str], set[str]]] = {
        ('43', 'Regular'): {'LCB', 'RCB', 'FS', 'SS', 'SLB', 'MLB', 'WLB'},
        ('43', 'Nickel'): {'LCB', 'RCB', 'FS', 'SS', 'NB', 'MLB', 'WLB'},
        ('43', 'Dime'): {'LCB', 'RCB', 'FS', 'SS', 'NB', 'DB', 'MLB'},
        ('43', 'Goal Line'): {'LCB', 'RCB', 'SS', 'SLB', 'MLB', 'WLB'},
        ('34', 'Regular'): {'LCB', 'RCB', 'FS', 'SS', 'SLB', 'SILB', 'WILB', 'WLB'},
        ('34', 'Nickel'): {'LCB', 'RCB', 'FS', 'SS', 'NB', 'SLB', 'SILB', 'WLB'},
        ('34', 'Dime'): {'LCB', 'RCB', 'FS', 'SS', 'NB', 'DB', 'SLB', 'WLB'},
        ('34', 'Goal Line'): {'LCB', 'RCB', 'SS', 'SLB', 'SILB', 'WILB', 'WLB'},
    }

    # Who takes over a defender's spot when he is not on the field. The substitutions
    # run both ways: the defensive back who replaces a linebacker in nickel or dime
    # hands the spot back to that linebacker in personnel where the back is off the field.
    # The FS has no replacement: in goal line nobody plays deep, so his assignment is dropped.
    REPLACEMENTS: ClassVar[dict[str, dict[str, str]]] = {
        '43': {'SLB': 'NB', 'WLB': 'DB', 'NB': 'SLB', 'DB': 'WLB',
               'SILB': 'MLB', 'WILB': 'MLB'},
        '34': {'WILB': 'NB', 'SILB': 'DB', 'NB': 'WILB', 'DB': 'SILB',
               'MLB': 'SILB'},
    }

    SHORT_ROUTES: ClassVar[tuple[str, ...]] = (
        'S Screen (S)', 'F Flat (0-4)', '1 Out (5-8)', '3 Comeback (9-12)',
        '0 Dig (0-4)', '2 Slant (5-8)', '4 Curl (9-12)',
    )
    DEEP_INSIDE_ROUTES: ClassVar[tuple[str, ...]] = ('6 Deep In (13-18)', '8 Post (19-26)')
    # The wheel is counted as a deep outside route: it is covered by the deep defender on
    # the receiver's side. If it needs adjusting: the wheel starts as a flat route and turns
    # up the sideline (FOF lists it at 9-18 yards), so in zone coverage it is really a hand-off.
    # The flat defender picks the receiver up and passes him to the deep defender on that
    # side. To model that, take 'W Wheel (9-18)' out of this tuple and give the zone
    # coverages a rule that returns (flat defender, deep defender on that side) for it.
    DEEP_OUTSIDE_ROUTES: ClassVar[tuple[str, ...]] = (
        '5 Deep Out (13-18)', '7 Corner (19-26)', '9 Fade (27-39)', 'D Deep Fade (40+)',
        'W Wheel (9-18)',
    )

    def assign(self):
        # returns a tuple of (primary_defender, double_team_defender)
        # double_team_defender can be None
        raise NotImplementedError("Subclasses should implement this method")

    def _is_left_side(self):
        # The receivers the branches treat as lined up on the defense's left (LCB side).
        pos, form = self.off_position, self.off_formation
        return (pos in ('X(SE)', 'V')
                or (pos == 'Z(FL)' and '131' in form)
                or (pos == 'T' and any(f in form for f in ('221', '230', '023', '122', '131')))
                or (pos == 'R' and any(f in form for f in ('014 ', '023', '104', '113 ')))
                or (pos == 'Y' and '014t' in form)
                or (pos == 'RB' and 'Weak' in form))

    def apply_shell(self, prim_assigned, doub_assigned):
        # Coverage-specific rules for which defenders can play deep or underneath.
        # Subclasses override this; the default leaves assignments unchanged.
        return prim_assigned, doub_assigned

    def _front_and_personnel(self):
        front = '43' if '43' in self.def_formation else '34' if '34' in self.def_formation else None
        personnel = next(
            (p for p in ('Regular', 'Nickel', 'Dime', 'Goal Line') if p in self.def_formation), None
        )
        return front, personnel

    def deep_zone_defender(self):
        # The deep defender covering this receiver's deep route. Overridden by the zone
        # coverages that need it; None means the coverage has no rule for it.
        return None

    def resolve_on_field(self, position):
        # Swap a defender who is not on the field for the player who replaced him.
        # Returns None when nobody replaced him (the FS in goal line).
        # Unknown fronts or personnel are returned unchanged.
        front, personnel = self._front_and_personnel()
        on_field = self.ON_FIELD.get((front, personnel))
        if position is None or on_field is None:
            return position
        seen = set()
        while position not in on_field:
            if position in seen or position not in self.REPLACEMENTS[front]:
                return None
            seen.add(position)
            position = self.REPLACEMENTS[front][position]
        return position

    def finalize(self, prim_assigned, doub_assigned):
        prim_assigned, doub_assigned = self.apply_shell(prim_assigned, doub_assigned)
        prim_assigned = self.resolve_on_field(prim_assigned)
        doub_assigned = self.resolve_on_field(doub_assigned)
        if doub_assigned == prim_assigned:
            doub_assigned = None
        return prim_assigned, doub_assigned

class ManCoverageAssignment(CoverageAssignments):
    # sub class of coverage assignments for man to man coverage
    def assign(self):
        prim_assigned = None
        doub_assigned = None
        if (self.off_position == 'X(SE)' or
            (self.off_position == 'Z(FL)' and '131' in self.off_formation) or
            (self.off_position == 'T' and '221' in self.off_formation) or
            (self.off_position == 'T' and '230' in self.off_formation)):
            prim_assigned = 'LCB'
        elif (self.off_position == 'Z(FL)' or self.off_position == 'U'):
            prim_assigned = 'RCB'
        elif (self.off_position == 'R' and '014' in self.off_formation or
            self.off_position == 'R' and '023' in self.off_formation or
            self.off_position == 'R' and '104' in self.off_formation or
            self.off_position == 'R' and '113' in self.off_formation or
            self.off_position == 'V'):
            if self.off_position == 'V':
                prim_assigned = 'SS'
            else:
                prim_assigned = 'NB'
        elif (self.off_position == 'R' and '005' in self.off_formation or
            self.off_position == 'R' and '014t' in self.off_formation or
            self.off_position == 'R' and '113t' in self.off_formation or
            self.off_position == 'R' and '203' in self.off_formation or
            self.off_position == 'S'
            ):
            if self.off_position == 'R':
                prim_assigned = 'NB'
            else:
                prim_assigned = 'DB'
        elif ((self.off_position == 'Y' and '014t' in self.off_formation) or 
            (self.off_position == 'T' and '023' in self.off_formation) or
            (self.off_position == 'T' and '122' in self.off_formation) or
            (self.off_position == 'T' and '131' in self.off_formation)
            ):
            if self.off_position == 'Y':
                prim_assigned = 'SS'
            else:
                if 'Regular' in self.def_formation:
                    prim_assigned = 'WLB'
                elif 'Nickel' in self.def_formation or 'Dime' in self.def_formation:
                    if '023' in self.off_formation:
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'NB'
        elif ((self.off_position == 'Y' and '014 ' in self.off_formation) or
            (self.off_position == 'Y' and '113 ' in self.off_formation) or
            (self.off_position == 'Y' and '122' in self.off_formation) or
            (self.off_position == 'Y' and '221' in self.off_formation) or
            (self.off_position == 'Y' and '113t' in self.off_formation) or
            (self.off_position == 'Y' and '131' in self.off_formation) or
            (self.off_position == 'Y' and '212' in self.off_formation) or
            (self.off_position == 'Y' and '230' in self.off_formation) or
            (self.off_position == 'Y' and '023' in self.off_formation)
            ):
            prim_assigned = 'SS'
        elif self.off_position == 'RB':
            if '43' in self.def_formation:
                prim_assigned = 'MLB'
            else:
                if 'Weak' in self.off_formation:
                    prim_assigned = 'WILB'
                else:
                    prim_assigned = 'SILB'
        elif self.off_position == 'FB':
            prim_assigned = 'SLB'
        else:
            raise ValueError('coverage assignment not found for route')
        return self.finalize(prim_assigned, None)

class Tampa2CoverageAssignment(CoverageAssignments):
    # sub class of coverage assignments for Tampa 2 coverage
    def assign(self):
        prim_assigned = None
        doub_assigned = None
        short_flat_routes = ('S Screen (S)', 'F Flat (0-4)', '1 Out (5-8)', '3 Comeback (9-12)')
        short_inside_routes = ('0 Dig (0-4)', '2 Slant (5-8)', '4 Curl (9-12)')
        deep_inside_routes = ('6 Deep In (13-18)', '8 Post (19-26)')
        deep_outside_routes = ('5 Deep Out (13-18)', '7 Corner (19-26)', '9 Fade (27-39)', 'D Deep Fade (40+)', 'W Wheel (9-18)')

        if (self.off_position == 'X(SE)' or
            (self.off_position == 'Z(FL)' and '131' in self.off_formation) or
            (self.off_position == 'T' and '221' in self.off_formation) or
            (self.off_position == 'T' and '230' in self.off_formation)
            ):
            if self.route in deep_inside_routes:
                prim_assigned = 'MLB'
                doub_assigned = 'FS'
            else:
                prim_assigned = 'LCB'
                # Doubles come only from a deep defender; short routes get no double.
                if self.route in deep_outside_routes:
                    doub_assigned = 'FS'

        elif (self.off_position == 'Z(FL)' or self.off_position == 'U'):
            if self.route in deep_inside_routes:
                prim_assigned = 'MLB'
                doub_assigned = 'FS'
            elif self.route in deep_outside_routes:
                prim_assigned = 'RCB'
                doub_assigned = 'SS'
            elif self.route in short_inside_routes:
                if '43' in self.def_formation:
                    prim_assigned = 'MLB'
                else:
                    prim_assigned = 'SILB'
            else:
                # Corners squat in the flats in a 2-deep shell, matching the X side.
                prim_assigned = 'RCB'

        elif (self.off_position == 'R' and '014 ' in self.off_formation or
              self.off_position == 'R' and '023' in self.off_formation or
              self.off_position == 'R' and '104' in self.off_formation or
              self.off_position == 'R' and '113 ' in self.off_formation or
              self.off_position == 'V'
              ):
            if self.route in deep_inside_routes:
                prim_assigned = 'MLB'
                doub_assigned = 'FS'
            elif self.route in deep_outside_routes:
                if self.off_position == 'V':
                    prim_assigned = 'DB'
                else:
                    prim_assigned = 'NB'
                doub_assigned = 'FS'
            elif self.route in short_inside_routes:
                if '43' in self.def_formation:
                    prim_assigned = 'MLB'
                else:
                    prim_assigned = 'WILB'
            else:
                if self.off_position == 'V':
                    prim_assigned = 'WLB'
                elif 'Regular' in self.def_formation:
                    prim_assigned = 'WLB'
                else:
                    prim_assigned = 'NB'

        elif (self.off_position == 'R' and '005' in self.off_formation or
              self.off_position == 'R' and '014t' in self.off_formation or
              self.off_position == 'R' and '113t' in self.off_formation or
              self.off_position == 'R' and '203' in self.off_formation or
              self.off_position == 'S'
              ):
            if self.route in deep_inside_routes:
                prim_assigned = 'MLB'
                doub_assigned = 'FS'
            elif self.route in deep_outside_routes:
                if self.off_position == 'S':
                    prim_assigned = 'RCB'
                    doub_assigned = 'SS'
                else:
                    prim_assigned = 'NB'
                    doub_assigned = 'SS'
            elif self.route in short_inside_routes:
                if '43' in self.def_formation:
                    prim_assigned = 'MLB'
                else:
                    prim_assigned = 'SILB'
            else:
                if self.off_position == 'S':
                    if 'Regular' in self.def_formation:
                        prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                else:
                    prim_assigned = 'NB'

        elif ((self.off_position == 'Y' and '014t' in self.off_formation) or
              (self.off_position == 'T' and '023' in self.off_formation) or
              (self.off_position == 'T' and '122' in self.off_formation) or
              (self.off_position == 'T' and '131' in self.off_formation)
              ):
            if self.route in deep_inside_routes:
                prim_assigned = 'MLB'
                doub_assigned = 'FS'
            elif self.route in deep_outside_routes:
                prim_assigned = 'FS'
            elif self.route in short_inside_routes:
                if '43' in self.def_formation:
                    prim_assigned = 'MLB'
                else:
                    prim_assigned = 'WLB'
            else:
                prim_assigned = 'WLB'

        elif ((self.off_position == 'Y' and '014 ' in self.off_formation) or
              (self.off_position == 'Y' and '113 ' in self.off_formation) or
              (self.off_position == 'Y' and '122' in self.off_formation) or
              (self.off_position == 'Y' and '221' in self.off_formation) or
              (self.off_position == 'Y' and '113t' in self.off_formation) or
              (self.off_position == 'Y' and '131' in self.off_formation) or
              (self.off_position == 'Y' and '212' in self.off_formation) or
              (self.off_position == 'Y' and '230' in self.off_formation) or
              (self.off_position == 'Y' and '023' in self.off_formation)
              ):
            # Keep Y on 131/weak Tampa-2 in the OLB short-zone family for underneath routes.
            if self.route in deep_inside_routes:
                if '43' in self.def_formation:
                    prim_assigned = 'SLB'
                else:
                    prim_assigned = 'SILB'
                doub_assigned = 'MLB'
            elif self.route in deep_outside_routes:
                prim_assigned = 'SS'
            else:
                if '43' in self.def_formation:
                    prim_assigned = 'SLB'
                elif '34' in self.def_formation:
                    if 'Dime' in self.def_formation:
                        prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'SILB'

        elif self.off_position == 'RB':
            if self.route in deep_inside_routes:
                if 'Weak' in self.off_formation:
                    prim_assigned = 'WLB'
                else:
                    prim_assigned = 'SLB'
                doub_assigned = 'MLB'
            elif self.route in deep_outside_routes:
                if 'Weak' in self.off_formation:
                    prim_assigned = 'FS'
                else:
                    prim_assigned = 'SS'
            elif self.route in short_inside_routes:
                if '43' in self.def_formation:
                    if 'Weak' in self.off_formation:
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'SLB'
                else:
                    if 'Weak' in self.off_formation:
                        prim_assigned = 'WILB'
                    else:
                        prim_assigned = 'SILB'
            elif self.route in short_flat_routes:
                if 'Weak' in self.off_formation:
                    prim_assigned = 'WLB'
                else:
                    prim_assigned = 'SLB'
            else:
                if 'Weak' in self.off_formation:
                    prim_assigned = 'WILB'
                else:
                    prim_assigned = 'SILB'

        elif self.off_position == 'FB':
            if self.route in short_inside_routes and '43' in self.def_formation:
                prim_assigned = 'MLB'
            else:
                prim_assigned = 'SLB'

        return self.finalize(prim_assigned, doub_assigned)


class Cover1Assignment(CoverageAssignments):
    # sub class of coverage assignments for cover 1 coverage
    def assign(self):
        prim_assigned = None
        doub_assigned = None
        if (self.off_position == 'X(SE)' or
            (self.off_position == 'Z(FL)' and '131' in self.off_formation) or
            (self.off_position == 'T' and '221' in self.off_formation) or
            (self.off_position == 'T' and '230' in self.off_formation)
            ):
            prim_assigned = 'LCB'
        elif (self.off_position == 'Z(FL)' or self.off_position == 'U'):
            prim_assigned = 'RCB'
        elif (self.off_position == 'R' and '014' in self.off_formation or
            self.off_position == 'R' and '023' in self.off_formation or
            self.off_position == 'R' and '104' in self.off_formation or
            self.off_position == 'R' and '113' in self.off_formation or
            self.off_position == 'V'):
            if self.off_position == 'V':
                prim_assigned = 'SS'
            else:
                prim_assigned = 'NB'
        elif (self.off_position == 'R' and '005' in self.off_formation or
                self.off_position == 'R' and '014t' in self.off_formation or
                self.off_position == 'R' and '113t' in self.off_formation or
                self.off_position == 'R' and '203' in self.off_formation or
                self.off_position == 'S'
                ):
                # todo: need to see if more logical defensive formations need ot be added because some formations don't use nickel or dime
                if self.off_position == 'R':
                    prim_assigned = 'NB' 
                else:
                    prim_assigned = 'DB'
        elif (self.off_position == 'Y' and '014t' in self.off_formation or 
            (self.off_position == 'T' and '023' in self.off_formation) or
            (self.off_position == 'T' and '122' in self.off_formation) or
            (self.off_position == 'T' and '131' in self.off_formation)
            ):
            if self.off_position == 'Y':
                prim_assigned = 'SS'
            elif self.off_position == 'T':
                if 'Regular' in self.def_formation:
                    prim_assigned = 'WLB'
                elif 'Nickel' in self.def_formation or 'Dime' in self.def_formation:
                    if '023' in self.off_formation:
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'NB'
            # todo: check to see if additional coverages are needed here
        elif ((self.off_position == 'Y' and '014 ' in self.off_formation) or
                (self.off_position == 'Y' and '113 ' in self.off_formation) or
                (self.off_position == 'Y' and '122' in self.off_formation) or
                (self.off_position == 'Y' and '221' in self.off_formation) or
                (self.off_position == 'Y' and '113t' in self.off_formation) or
                (self.off_position == 'Y' and '131' in self.off_formation) or
                (self.off_position == 'Y' and '212' in self.off_formation) or
                (self.off_position == 'Y' and '230' in self.off_formation) or
                (self.off_position == 'Y' and '023' in self.off_formation)
                ):
            prim_assigned = 'SS'
        elif self.off_position == 'RB':
            if '43' in self.def_formation:
                prim_assigned = 'MLB'
            else:
                if 'Weak' in self.off_formation:
                    prim_assigned = 'WILB'
                else:
                    prim_assigned = 'SILB'
        elif self.off_position == 'FB':
            prim_assigned = 'SLB'
        if self.route == '6 Deep In (13-18)' or self.route == '8 Post (19-26)':
            doub_assigned = 'FS'
        return self.finalize(prim_assigned, doub_assigned)

class Cover2Assignment(CoverageAssignments):
    # sub class of coverage assignments for cover 2 coverage
    def assign(self):
        prim_assigned = None
        doub_assigned = None
        short_flat_routes = ('S Screen (S)', 'F Flat (0-4)', '1 Out (5-8)', '3 Comeback (9-12)')
        short_inside_routes = ('0 Dig (0-4)', '2 Slant (5-8)', '4 Curl (9-12)')
        deep_inside_routes = ('6 Deep In (13-18)', '8 Post (19-26)')
        deep_outside_routes = ('5 Deep Out (13-18)', '7 Corner (19-26)', '9 Fade (27-39)', 'D Deep Fade (40+)', 'W Wheel (9-18)')
        
        if (self.off_position == 'X(SE)' or
            (self.off_position == 'Z(FL)' and '131' in self.off_formation) or
            (self.off_position == 'T' and '221' in self.off_formation) or
            (self.off_position == 'T' and '230' in self.off_formation)
            ):
            prim_assigned = 'LCB'
        elif (self.off_position == 'Z(FL)' or self.off_position == 'U'):
            prim_assigned = 'RCB'
        elif (self.off_position == 'R' and '014 ' in self.off_formation or
                self.off_position == 'R' and '023' in self.off_formation or
                self.off_position == 'R' and '104' in self.off_formation or
                self.off_position == 'R' and '113 ' in self.off_formation or
                self.off_position == 'V'
                ):
            if self.off_position == 'V':
                # Both safeties are deep, so the remaining underneath linebacker takes the third slot.
                prim_assigned = 'MLB' if '43' in self.def_formation else 'SLB'
            else:
                prim_assigned = 'NB'
        elif (self.off_position == 'R' and '005' in self.off_formation or
                self.off_position == 'R' and '014t' in self.off_formation or
                self.off_position == 'R' and '113t' in self.off_formation or
                self.off_position == 'R' and '203' in self.off_formation or
                self.off_position == 'S'
                ):
                if self.off_position == 'R':
                    prim_assigned = 'NB' 
                else:
                    prim_assigned = 'DB'
        elif ((self.off_position == 'Y' and '014t' in self.off_formation) or 
            (self.off_position == 'T' and '023' in self.off_formation) or
            (self.off_position == 'T' and '122' in self.off_formation) or
            (self.off_position == 'T' and '131' in self.off_formation)
            ):
            if self.route in short_inside_routes or self.route in short_flat_routes:
                if '43' in self.def_formation:
                    prim_assigned = 'MLB'
                else:
                    prim_assigned = 'SILB'
            else:
                if('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                    prim_assigned = 'WLB'
                else:   
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        prim_assigned = 'WLB'
        elif ((self.off_position == 'Y' and '014 ' in self.off_formation) or
                (self.off_position == 'Y' and '113 ' in self.off_formation) or
                (self.off_position == 'Y' and '122' in self.off_formation) or
                (self.off_position == 'Y' and '221' in self.off_formation) or
                (self.off_position == 'Y' and '113t' in self.off_formation) or
                (self.off_position == 'Y' and '131' in self.off_formation) or
                (self.off_position == 'Y' and '212' in self.off_formation) or
                (self.off_position == 'Y' and '230' in self.off_formation) or
                (self.off_position == 'Y' and '023' in self.off_formation)
                ):
                    if self.route in short_inside_routes or self.route in short_flat_routes:
                        if '43' in self.def_formation:
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        if('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            if ('43' in self.def_formation):
                                prim_assigned = 'MLB'
                            elif ('34' in self.def_formation):
                                prim_assigned = 'SILB'
                        else:
                            if '43' in self.def_formation:
                                prim_assigned = 'MLB'
                            else:
                                prim_assigned = 'SLB'
        elif self.off_position == 'RB':
            if self.route in short_inside_routes or self.route in short_flat_routes:
                if '43' in self.def_formation:
                    prim_assigned = 'MLB'
                else:
                    prim_assigned = 'SLB'
            else:
                if '43' in self.def_formation:
                    prim_assigned = 'MLB'
                else:
                    if 'Weak' in self.off_formation:
                        prim_assigned = 'WILB'
                    else:
                        prim_assigned = 'SILB'
        elif self.off_position == 'FB':
            prim_assigned = 'SLB'
        if self.route in self.DEEP_OUTSIDE_ROUTES:  # includes the wheel; see DEEP_OUTSIDE_ROUTES
            if (self.off_position == 'X(SE)' or
                (self.off_position == 'Z(FL)' and '131' in self.off_formation) or
                (self.off_position == 'T' and '221' in self.off_formation) or
                (self.off_position == 'T' and '230' in self.off_formation) or
                (self.off_position == 'T' and '023' in self.off_formation) or
                (self.off_position == 'T' and '122' in self.off_formation) or
                (self.off_position == 'T' and '131' in self.off_formation) or
                (self.off_position == 'V') or
                (self.off_position == 'R' and '014 ' in self.off_formation) or
                (self.off_position == 'R' and '113 ' in self.off_formation) or
                (self.off_position == 'R' and '104' in self.off_formation) or
                (self.off_position == 'Y' and '014t' in self.off_formation)
                ):
                doub_assigned = 'FS'
            else:
                doub_assigned = 'SS'
        return self.finalize(prim_assigned, doub_assigned)

class Cover3CloudAssignment(CoverageAssignments):
    # sub class of coverage assignments for cover 3 cloud coverage

    def deep_zone_defender(self):
        # Left side: the FS's deep third. Right side: the SS's deep middle or the RCB's deep third.
        if self._is_left_side():
            return 'FS'
        return 'SS' if self.route in self.DEEP_INSIDE_ROUTES else 'RCB'

    def apply_shell(self, prim_assigned, doub_assigned):
        # Both safeties and the corner away from the rotation play deep. The cloud is
        # rotated toward the X side: the LCB stays with that receiver with the FS over
        # the top, the SS takes the deep middle and the RCB takes the deep right third.
        if prim_assigned is None:
            return prim_assigned, doub_assigned
        if self.route in self.DEEP_OUTSIDE_ROUTES:
            if self._is_left_side():
                if prim_assigned == 'LCB':
                    doub_assigned = 'FS'
                elif prim_assigned != 'FS':
                    # Only the FS covers other left-side deep outside routes (including the wheel).
                    prim_assigned = 'FS'
            else:
                prim_assigned = 'RCB'
        elif self.route in self.DEEP_INSIDE_ROUTES and not self._is_left_side():
            prim_assigned = 'SS'
        elif self.route in self.SHORT_ROUTES and prim_assigned == 'RCB':
            # The RCB is in the deep third; the strong-side underneath defender takes it.
            prim_assigned = 'SLB'
        return prim_assigned, doub_assigned

    def assign(self):
        prim_assigned = None
        doub_assigned = None
        if (self.off_position == 'X(SE)' or
            (self.off_position == 'Z(FL)' and '131' in self.off_formation) or
            (self.off_position == 'T' and '221' in self.off_formation) or
            (self.off_position == 'T' and '230' in self.off_formation)
            ):
            prim_assigned = 'LCB'
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = 'WLB'
                    # else:
                    #     doub_assigned = 'LCB' # LCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = 'WLB'
                    # else:
                    #     doub_assigned = 'LCB' # LCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            doub_assigned = 'MLB'                                        
                        else:
                            doub_assigned = 'WLB'                                                                       
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                            doub_assigned = 'WLB'                                                                         
                        else:
                            doub_assigned = 'WILB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = 'WLB'
                    else:
                        doub_assigned = None # was LCB but LCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            doub_assigned = 'MLB'                                        
                        else:
                            doub_assigned = 'WLB'                                                                           
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                            doub_assigned = 'WLB'                                                                                
                        else:
                            doub_assigned = 'WILB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = 'WLB'                                    
                    else:
                        doub_assigned = None # was LCB but LCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            doub_assigned = 'MLB'                                        
                        else:
                            doub_assigned = 'WLB'                                       
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                            doub_assigned = 'WLB'                                        
                        else:
                            doub_assigned = 'WILB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = None # was LCB but LCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                    else:
                        doub_assigned = 'NB'
                case '6 Deep In (13-18)':
                    doub_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = None # was LCB but LCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                    else:
                        doub_assigned = 'NB'
                case '8 Post (19-26)':
                    doub_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = None # was LCB but LCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                    else:
                        doub_assigned = 'NB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = None # was LCB but LCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                    else:
                        doub_assigned = 'NB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = None # was LCB but LCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                    else:
                        doub_assigned = 'NB'
        elif (self.off_position == 'Z(FL)' or self.off_position == 'U'):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case '0 Dig (0-4)':
                    if ('Regular' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            prim_assigned = 'SILB'
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'                                    
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'NB'                            
                        else:
                            prim_assigned = 'SILB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'                                    
                    else:
                        if ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                            prim_assigned = 'SLB'                            
                        else:
                            prim_assigned = 'SILB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'                                    
                    elif ('34' in self.def_formation):
                        if ('Nickel Personnel' in self.def_formation or 'Dime Personnel' in self.def_formation):
                            prim_assigned = 'SLB'                            
                        else:
                            prim_assigned = 'SILB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'SS'
                case '6 Deep In (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    else:
                        prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'SS'
                case '8 Post (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    else:
                        prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'SS'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'SS'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'SS'
        elif (self.off_position == 'R' and '014 ' in self.off_formation or
                self.off_position == 'R' and '023' in self.off_formation or
                self.off_position == 'R' and '104' in self.off_formation or
                self.off_position == 'R' and '113 ' in self.off_formation or
                self.off_position == 'V'
                ):
            match self.route:
                case 'S Screen (S)':
                    if ('Dime Personnel' in self.def_formation):
                        prim_assigned = 'NB'
                    else:
                        prim_assigned = 'WLB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'WLB'
                    elif ('Dime Personnel' in self.def_formation):
                        prim_assigned = 'NB'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'                                    
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'WLB'                            
                        elif ('Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        elif ('Regular' in self.def_formation):
                            prim_assigned = 'WILB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'WLB'
                    elif ('Dime Personnel' in self.def_formation):
                        prim_assigned = 'NB'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Dime Personnel' in self.def_formation):
                            prim_assigned = 'WLB'                            
                        elif ('Nickel Personnel' in self.def_formation):
                            prim_assigned = 'SILB'
                        elif ('Regular' in self.def_formation):
                            prim_assigned = 'WILB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'WLB'
                    elif ('Dime Personnel' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'DB'
                        elif ('34'in self.def_formation):
                            prim_assigned = 'WLB'
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'                                    
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'WLB'                            
                        elif ('Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        elif ('Regular' in self.def_formation):
                            prim_assigned = 'WILB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'FS'
                    elif ('Nickel Personnel' in self.def_formation):
                        prim_assigned = 'NB'
                    elif ('Dime Personnel' in self.def_formation):
                        prim_assigned = 'DB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'FS'
                    elif ('Nickel Personnel' in self.def_formation):
                        prim_assigned = 'NB'
                    elif ('Dime Personnel' in self.def_formation):
                        prim_assigned = 'DB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'FS'
                    elif ('Nickel Personnel' in self.def_formation):
                        prim_assigned = 'NB'
                    elif ('Dime Personnel' in self.def_formation):
                        prim_assigned = 'DB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'FS'
                    elif ('Nickel Personnel' in self.def_formation):
                        prim_assigned = 'NB'
                    elif ('Dime Personnel' in self.def_formation):
                        prim_assigned = 'DB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'FS'
                    elif ('Nickel Personnel' in self.def_formation):
                        prim_assigned = 'NB'
                    elif ('Dime Personnel' in self.def_formation):
                        prim_assigned = 'DB'
        elif (self.off_position == 'R' and '005' in self.off_formation or
                self.off_position == 'R' and '014t' in self.off_formation or
                self.off_position == 'R' and '113t' in self.off_formation or
                self.off_position == 'R' and '203' in self.off_formation or
                self.off_position == 'S'
                ):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    elif ('Nickel Personnel' in self.def_formation or 'Dime Personnel' in self.def_formation):
                        prim_assigned = 'NB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel Personnel' in self.def_formation or 'Dime Personnel' in self.def_formation):
                        prim_assigned = 'RCB'    
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'                                    
                    elif ('34' in self.def_formation):
                        if ('Dime Personnel' in self.def_formation):
                            prim_assigned = 'NB'                                        
                        else:
                            prim_assigned = 'SILB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'RCB'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                            prim_assigned = 'SLB'
                        else:
                            prim_assigned = 'SILB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'RCB'                                       
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                            prim_assigned = 'SLB'
                        else:
                            prim_assigned = 'SILB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'SS'
                case '6 Deep In (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    else:
                        prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'SS'
                case '8 Post (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    else:
                        prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'SS'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'SS'                                   
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'SS'
        elif ((self.off_position == 'Y' and '014t' in self.off_formation) or 
                (self.off_position == 'T' and '023' in self.off_formation) or
                (self.off_position == 'T' and '122' in self.off_formation) or
                (self.off_position == 'T' and '131' in self.off_formation)
                ):
            match self.route:
                case 'S Screen (S)':
                    # Same as the flat route: the WLB is on the field in Regular and Nickel for both fronts.
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'WLB'
                    elif ('Dime' in self.def_formation):
                        prim_assigned = 'NB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'NB'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'WLB'                                        
                        elif('Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'WILB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'WLB'
                    elif ('Dime' in self.def_formation):
                        prim_assigned = 'NB'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'WLB'                                        
                        elif('Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'WILB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'WLB'
                    elif ('Dime' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'DB'
                        elif ('34' in self.def_formation):
                            prim_assigned = 'WLB'
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Dime Personnel' in self.def_formation):
                            prim_assigned = 'WLB'                                        
                        elif('Nickel Personnel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'WILB'                              
                case '5 Deep Out (13-18)':
                    if('Regular' in self.def_formation):
                        prim_assigned = 'FS'
                    elif ('Nickel' in self.def_formation):
                        prim_assigned = 'NB'
                    elif ('Dime' in self.def_formation):
                        prim_assigned = 'DB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'                          
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'FS'
                    elif ('Nickel' in self.def_formation):
                        prim_assigned = 'NB'
                    elif ('Dime' in self.def_formation):
                        prim_assigned = 'DB'                               
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'FS'
                    elif ('Nickel Personnel' in self.def_formation):
                        prim_assigned = 'NB'
                    elif ('Dime Personnel' in self.def_formation):
                        prim_assigned = 'DB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'FS'
                    elif ('Nickel Personnel' in self.def_formation):
                        prim_assigned = 'NB'
                    elif ('Dime Personnel' in self.def_formation):
                        prim_assigned = 'DB'                                   
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'FS'
                    elif ('Nickel Personnel' in self.def_formation):
                        prim_assigned = 'NB'
                    elif ('Dime Personnel' in self.def_formation):
                        prim_assigned = 'DB'
        elif ((self.off_position == 'Y' and '014 ' in self.off_formation) or
                (self.off_position == 'Y' and '113 ' in self.off_formation) or
                (self.off_position == 'Y' and '122' in self.off_formation) or
                (self.off_position == 'Y' and '221' in self.off_formation) or
                (self.off_position == 'Y' and '113t' in self.off_formation) or
                (self.off_position == 'Y' and '131' in self.off_formation) or
                (self.off_position == 'Y' and '212' in self.off_formation) or
                (self.off_position == 'Y' and '230' in self.off_formation) or
                (self.off_position == 'Y' and '023' in self.off_formation)
                ):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'RCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'RCB'
                case '0 Dig (0-4)':
                    if('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            prim_assigned = 'SILB'                                        
                        elif('Nickel' in self.def_formation):
                            prim_assigned = 'SLB'
                case '1 Out (5-8)':
                    if('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'RCB'
                case '2 Slant (5-8)':
                    if('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'SILB'                                        
                        elif('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                            prim_assigned = 'SLB'                                        
                case '3 Comeback (9-12)':
                    if('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif('Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                        # todo: rewrite this logic expression to a more organized state
                    elif('Dime' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'RCB'
                        elif ('34'in self.def_formation):
                            prim_assigned = 'SLB'                                       
                case '4 Curl (9-12)':
                    if('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SLB'                                        
                        elif('Regular' in self.def_formation):
                            prim_assigned = 'SILB'                                 
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'SS'                                      
                case '6 Deep In (13-18)':
                    if('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'SS'                             
                case '8 Post (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'FS'                                        
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    elif ('Nickel Personnel' in self.def_formation or 'Dime Personnel' in self.def_formation):
                        prim_assigned = 'FS'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'SS'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'FS'
        elif (self.off_position == 'RB' and
              self.route in self.DEEP_INSIDE_ROUTES + self.DEEP_OUTSIDE_ROUTES):
            prim_assigned = self.deep_zone_defender()
        elif self.off_position == 'RB':
            if ('Weak' in self.off_formation):
                match self.route:
                    case 'S Screen (S)':
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'NB'
                        else:
                            prim_assigned = 'WLB'
                    case 'F Flat (0-4)':
                        # todo: need to confirm this coverage
                        if ('Dime Personnel'in self.def_formation):
                            prim_assigned = 'NB'
                        else:
                            prim_assigned = 'WLB'
                    case '0 Dig (0-4)':
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'WLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'SILB'
                            elif ('Regular' in self.def_formation):
                                prim_assigned = 'WILB'
                    case '1 Out (5-8)':
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'NB'
                    case '2 Slant (5-8)':
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'WLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'SILB'
                            elif ('Regular' in self.def_formation):
                                prim_assigned = 'WILB'
                    case '3 Comeback (9-12)':
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'WLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'SILB'
                            elif ('Regular' in self.def_formation):
                                prim_assigned = 'WILB'
                    case '4 Curl (9-12)':
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'WLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'SILB'
                            elif ('Regular' in self.def_formation):
                                prim_assigned = 'WILB'
                    case 'W Wheel (9-18)':
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'NB'
            else:
                match self.route:
                    case 'S Screen (S)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'SLB'
                        else:
                            prim_assigned = 'RCB'
                    case 'F Flat (0-4)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'SLB'
                        else:
                            prim_assigned = 'RCB'
                    case '0 Dig (0-4)':
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Regular' in self.def_formation):
                                prim_assigned = 'SILB'
                    case '1 Out (5-8)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'SLB'
                        else:
                            prim_assigned = 'RCB'
                    case '2 Slant (5-8)':
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Regular' in self.def_formation):
                                prim_assigned = 'SILB'
                    case '3 Comeback (9-12)':
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Regular' in self.def_formation):
                                prim_assigned = 'SILB'
                    case '4 Curl (9-12)':
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Regular' in self.def_formation):
                                prim_assigned = 'SILB'
                    case 'W Wheel (9-18)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'SLB'
                        else:
                            prim_assigned = 'RCB'
        elif self.off_position == 'FB':
            if ('43' in self.def_formation):
                prim_assigned = 'MLB'
            else:
                if ('Pro' in self.off_formation):
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SILB'
                    else:
                        prim_assigned = 'SLB'
                else:
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WILB'
                    elif ('Nickel Personnel' in self.def_formation):
                        prim_assigned = 'SILB'
                    elif ('Dime Personnel' in self.def_formation):
                        prim_assigned = 'WLB'
        return self.finalize(prim_assigned, doub_assigned)

class Cover3SkyAssignment(CoverageAssignments):
    # sub class of coverage assignments for cover 3 sky coverage

    def deep_zone_defender(self):
        # The FS has the deep middle third; each corner has the deep third on his side.
        if self.route in self.DEEP_INSIDE_ROUTES:
            return 'FS'
        return 'LCB' if self._is_left_side() else 'RCB'

    def apply_shell(self, prim_assigned, doub_assigned):
        # The FS and both corners play deep thirds; the SS rotates down to the strong flat.
        if self.route in self.SHORT_ROUTES:
            if prim_assigned == 'LCB':
                prim_assigned = 'NB'
            elif prim_assigned == 'RCB':
                prim_assigned = 'SS'
        elif (self.route in self.DEEP_OUTSIDE_ROUTES and prim_assigned is not None
              and prim_assigned not in ('FS', 'LCB', 'RCB')):
            # Only the three deep defenders cover deep outside routes (including the wheel).
            prim_assigned = 'LCB' if self._is_left_side() else 'RCB'
        return prim_assigned, doub_assigned

    def assign(self):
        prim_assigned = None
        doub_assigned = None
        if (self.off_position == 'X(SE)' or
            (self.off_position == 'Z(FL)' and '131' in self.off_formation) or
            (self.off_position == 'T' and '221' in self.off_formation) or
            (self.off_position == 'T' and '230' in self.off_formation)
            ):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            prim_assigned = 'MLB'                                        
                        else:
                            prim_assigned = 'WLB'                                                                          
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'WLB'                                                                        
                        else:
                            prim_assigned = 'WILB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            prim_assigned = 'MLB'                                        
                        else:
                            prim_assigned = 'WLB'                                                                        
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'WLB'                                                                              
                        else:
                            prim_assigned = 'WILB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'                                    
                    else:
                        prim_assigned = 'LCB'
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            prim_assigned = 'MLB'                                        
                        else:
                            prim_assigned = 'WLB'
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'WLB'                                                                             
                        else:
                            prim_assigned = 'WILB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'                                                                      
        elif (self.off_position == 'Z(FL)' or self.off_position == 'U'):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif('Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif('Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SILB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif('Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case '2 Slant (5-8)':
                    if('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    elif('Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SS'
                    elif('Dime' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif('Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case '4 Curl (9-12)':
                    # todo: there is a better way to write these conditional statements
                    if('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    elif('Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SS'
                    else:
                        if ('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
        elif (self.off_position == 'R' and '014 ' in self.off_formation or
                self.off_position == 'R' and '023' in self.off_formation or
                self.off_position == 'R' and '104' in self.off_formation or
                self.off_position == 'R' and '113 ' in self.off_formation or
                self.off_position == 'V'
                ):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            prim_assigned = 'MLB'                                        
                        else:
                            prim_assigned = 'WLB'                                                                            
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'WLB'                                                                     
                        else:
                            prim_assigned = 'WILB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            prim_assigned = 'MLB'                                        
                        else:
                            prim_assigned = 'WLB'                                        
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'WLB'                                                                         
                        else:
                            prim_assigned = 'WILB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'                                    
                    else:
                        prim_assigned = 'LCB'
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            prim_assigned = 'MLB'                                        
                        else:
                            prim_assigned = 'WLB'                                        
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'WLB'                                                                           
                        else:
                            prim_assigned = 'WILB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
        elif (self.off_position == 'R' and '005' in self.off_formation or
                self.off_position == 'R' and '014t' in self.off_formation or
                self.off_position == 'R' and '113t' in self.off_formation or
                self.off_position == 'R' and '203' in self.off_formation or
                self.off_position == 'S'
                ):
                # todo: there are better ways to write these conditional statements
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    elif ('Nickel' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'                                    
                    else:
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'SS'                                        
                        else:
                            prim_assigned = 'SILB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case '2 Slant (5-8)':
                    if('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    elif ('Nickel' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SS'
                    else:
                        if('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case '4 Curl (9-12)':
                    if('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    elif ('Nickel' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SS'
                    else:
                        if('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'                                 
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'                                  
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
        elif ((self.off_position == 'Y' and '014t' in self.off_formation) or 
                (self.off_position == 'T' and '023' in self.off_formation) or
                (self.off_position == 'T' and '122' in self.off_formation) or
                (self.off_position == 'T' and '131' in self.off_formation)
                ):
            match self.route:
                case 'S Screen (S)':
                    if ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'LCB'
                        elif ('34' in self.def_formation):
                            prim_assigned = 'WLB'
                    else:
                        if('43' in self.def_formation):
                            prim_assigned = 'WLB'
                        elif ('34' in self.def_formation):
                            prim_assigned = 'WILB'
                case 'F Flat (0-4)':
                    if ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'LCB'
                        elif ('34' in self.def_formation):
                            prim_assigned = 'WLB'    
                    else:
                        if('43' in self.def_formation):
                            prim_assigned = 'WLB'
                        elif ('34' in self.def_formation):
                            prim_assigned = 'WILB'                               
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            prim_assigned = 'MLB'                                        
                        else:
                            prim_assigned = 'WLB'                                              
                    elif ('34' in self.def_formation):
                        if ('Dime Personnel' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SILB'                   
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'WLB'
                        elif ('34' in self.def_formation):
                            prim_assigned = 'WILB'
                    else:
                        if('43' in self.def_formation):
                            prim_assigned = 'LCB'
                        elif ('34' in self.def_formation):
                            prim_assigned = 'WLB'                                            
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            prim_assigned = 'MLB'                                        
                        else:
                            prim_assigned = 'WLB'                                                                          
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SILB'                                    
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'WLB'
                        elif ('34' in self.def_formation):
                            prim_assigned = 'WILB'
                    else:
                        if('43' in self.def_formation):
                            prim_assigned = 'LCB'
                        elif ('34' in self.def_formation):
                            prim_assigned = 'WLB'                                                  
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        if ('Dime' in self.def_formation or 'Regular' in self.def_formation):
                            prim_assigned = 'MLB'                                        
                        else:
                            prim_assigned = 'WLB'                                            
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SILB'                                          
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'                                  
                case '9 Fade (27-39)':
                    prim_assigned = 'FS'                             
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'                                 
                case 'D Deep Fade (40+)':
                    prim_assigned = 'FS'
        elif ((self.off_position == 'Y' and '014 ' in self.off_formation) or
                (self.off_position == 'Y' and '113 ' in self.off_formation) or
                (self.off_position == 'Y' and '122' in self.off_formation) or
                (self.off_position == 'Y' and '221' in self.off_formation) or
                (self.off_position == 'Y' and '113t' in self.off_formation) or
                (self.off_position == 'Y' and '131' in self.off_formation) or
                (self.off_position == 'Y' and '212' in self.off_formation) or
                (self.off_position == 'Y' and '230' in self.off_formation) or
                (self.off_position == 'Y' and '023' in self.off_formation)
                ):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        if '43' in self.def_formation:
                            prim_assigned = 'SS'
                        elif '34' in self.def_formation:
                            prim_assigned = 'SILB'
                    else:
                        prim_assigned = 'SS'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        if '43' in self.def_formation:
                            prim_assigned = 'SS'
                        elif '34' in self.def_formation:
                            prim_assigned = 'SILB'
                    else:
                        prim_assigned = 'SS'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        if ('Nickel' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SS'
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SILB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        if '43' in self.def_formation:
                            prim_assigned = 'SS'
                        elif '34' in self.def_formation:
                            prim_assigned = 'SILB'
                    else:
                        prim_assigned = 'SS'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        if ('Nickel' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SS'
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SILB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        if '43' in self.def_formation:
                            prim_assigned = 'SLB'
                        elif '34' in self.def_formation:
                            prim_assigned = 'SS'
                    elif ('Nickel' in self.def_formation):
                        prim_assigned = 'SS'
                    else:
                        if '43' in self.def_formation:
                            prim_assigned = 'RCB'
                        elif '34' in self.def_formation:
                            prim_assigned = 'SLB'
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        if ('Nickel' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SS'
                    elif ('34' in self.def_formation):
                        if ('Dime' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SILB'
                case '5 Deep Out (13-18)':
                    if ('Dime' in self.def_formation):
                        prim_assigned = 'DB'
                    else:
                        prim_assigned = 'RCB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    prim_assigned = 'FS'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case 'D Deep Fade (40+)':
                    prim_assigned = 'FS'
        elif (self.off_position == 'RB' and
              self.route in self.DEEP_INSIDE_ROUTES + self.DEEP_OUTSIDE_ROUTES):
            prim_assigned = self.deep_zone_defender()
        elif self.off_position == 'RB':
            if ('Weak' in self.off_formation):
                match self.route:
                    case 'S Screen (S)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'LCB'
                    case 'F Flat (0-4)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'LCB'
                    case '0 Dig (0-4)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'WLB'
                            else:
                                prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'WILB'
                            else:
                                prim_assigned = 'WLB'
                    case '1 Out (5-8)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'LCB'
                    case '2 Slant (5-8)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'WLB'
                            else:
                                prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'WILB'
                            else:
                                prim_assigned = 'WLB'
                    case '3 Comeback (9-12)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'WLB'
                            else:
                                prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'WILB'
                            else:
                                prim_assigned = 'WLB'
                    case '4 Curl (9-12)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'WLB'
                            else:
                                prim_assigned = 'MLB'
                        elif ('34' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'WILB'
                            else:
                                prim_assigned = 'WLB'
                    case 'W Wheel (9-18)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'LCB'
            else:
                match self.route:
                    case 'S Screen (S)':
                        if ('43' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'SS'
                            else:
                                prim_assigned = 'RCB'
                        elif ('34' in self.def_formation):
                            if ('Dime Personnel' in self.def_formation):
                                prim_assigned = 'RCB'
                            else:
                                prim_assigned = 'SLB'
                    case 'F Flat (0-4)':
                        if ('43' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'SS'
                            else:
                                prim_assigned = 'RCB'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'RCB'
                            else:
                                prim_assigned = 'SLB'
                    case '0 Dig (0-4)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'MLB'
                            else:
                                prim_assigned = 'SS'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'SLB'
                            else:
                                prim_assigned = 'SS'
                    case '1 Out (5-8)':
                        if ('43' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'SS'
                            else:
                                prim_assigned = 'RCB'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'RCB'
                            else:
                                prim_assigned = 'SLB'
                    case '2 Slant (5-8)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'MLB'
                            else:
                                prim_assigned = 'SS'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'SLB'
                            else:
                                prim_assigned = 'SS'
                    case '3 Comeback (9-12)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'MLB'
                            else:
                                prim_assigned = 'SS'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'SLB'
                            else:
                                prim_assigned = 'SS'
                    case '4 Curl (9-12)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'MLB'
                            else:
                                prim_assigned = 'SS'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'SLB'
                            else:
                                prim_assigned = 'SS'
                    case 'W Wheel (9-18)':
                        if ('43' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'SS'
                            else:
                                prim_assigned = 'RCB'
                        elif ('34' in self.def_formation and 'Dime' in self.def_formation):
                            prim_assigned = 'RCB'
        elif self.off_position == 'FB':
            # todo: check to see if more route based logic is needed here
            if ('34' in self.def_formation):
                if ('Dime' in self.def_formation):
                    prim_assigned = 'SS'
                else:
                    prim_assigned = 'SILB'
            else:
                if ('Pro' in self.off_formation):
                    if ('Nickel' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        prim_assigned = 'SS'
                else:
                    if ('Nickel' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'MLB'
        return self.finalize(prim_assigned, doub_assigned)

class Cover4Assignment(CoverageAssignments):
    # sub class of coverage assignments for cover 4 coverage

    def deep_zone_defender(self):
        # Safeties have the two inside quarters, corners the two outside quarters.
        left = self._is_left_side()
        if self.route in self.DEEP_INSIDE_ROUTES:
            return 'FS' if left else 'SS'
        return 'LCB' if left else 'RCB'

    def apply_shell(self, prim_assigned, doub_assigned):
        # Both safeties and both corners play deep quarters; nickel and dime backs play underneath.
        if self.route in self.SHORT_ROUTES:
            if prim_assigned == 'LCB':
                prim_assigned = 'NB'
            elif prim_assigned == 'RCB':
                prim_assigned = 'DB'
        elif (self.route in self.DEEP_OUTSIDE_ROUTES and prim_assigned is not None
              and prim_assigned not in ('FS', 'SS', 'LCB', 'RCB')):
            # Only the four deep defenders cover deep outside routes (including the wheel).
            prim_assigned = 'LCB' if self._is_left_side() else 'RCB'
        return prim_assigned, doub_assigned

    def assign(self):
        prim_assigned = None
        doub_assigned = None
        if (self.off_position == 'X(SE)' or
            (self.off_position == 'Z(FL)' and '131' in self.off_formation) or
            (self.off_position == 'T' and '221' in self.off_formation) or
            (self.off_position == 'T' and '230' in self.off_formation)
            ):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
        elif (self.off_position == 'Z(FL)' or self.off_position == 'U'):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    elif ('34' in self.def_formation):
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'SS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case '8 Post (19-26)':
                    prim_assigned = 'SS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case 'W Wheel (9-18)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
        elif (self.off_position == 'R' and '014 ' in self.off_formation or
                self.off_position == 'R' and '023' in self.off_formation or
                self.off_position == 'R' and '104' in self.off_formation or
                self.off_position == 'R' and '113 ' in self.off_formation or
                self.off_position == 'V'
                ):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
        elif (self.off_position == 'R' and '005' in self.off_formation or
                self.off_position == 'R' and '014t' in self.off_formation or
                self.off_position == 'R' and '113t' in self.off_formation or
                self.off_position == 'R' and '203' in self.off_formation or
                self.off_position == 'S'
                ):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'SS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case '8 Post (19-26)':
                    prim_assigned = 'SS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case 'W Wheel (9-18)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
        elif ((self.off_position == 'Y' and '014t' in self.off_formation) or
                (self.off_position == 'T' and '023' in self.off_formation) or
                (self.off_position == 'T' and '122' in self.off_formation) or
                (self.off_position == 'T' and '131' in self.off_formation)
                ):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'LCB'
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'NB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    prim_assigned = 'FS'
                case 'W Wheel (9-18)':
                    prim_assigned = 'FS'
                case 'D Deep Fade (40+)':
                    prim_assigned = 'FS'
        elif ((self.off_position == 'Y' and '014 ' in self.off_formation) or
                (self.off_position == 'Y' and '113 ' in self.off_formation) or
                (self.off_position == 'Y' and '122' in self.off_formation) or
                (self.off_position == 'Y' and '221' in self.off_formation) or
                (self.off_position == 'Y' and '113t' in self.off_formation) or
                (self.off_position == 'Y' and '131' in self.off_formation) or
                (self.off_position == 'Y' and '212' in self.off_formation) or
                (self.off_position == 'Y' and '230' in self.off_formation) or
                (self.off_position == 'Y' and '023' in self.off_formation)
                ):
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case '0 Dig (0-4)':
                    if ('43' in self.def_formation):
                        if ('Nickel' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '1 Out (5-8)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case '2 Slant (5-8)':
                    if ('43' in self.def_formation):
                        if ('Nickel' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '3 Comeback (9-12)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'RCB'
                case '4 Curl (9-12)':
                    if ('43' in self.def_formation):
                        if ('Nickel' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'MLB'
                    else:
                        if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                            prim_assigned = 'SILB'
                        else:
                            prim_assigned = 'SLB'
                case '5 Deep Out (13-18)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'DB'
                case '8 Post (19-26)':
                    prim_assigned = 'SS'
                case '9 Fade (27-39)':
                    prim_assigned = 'SS'
                case 'W Wheel (9-18)':
                    prim_assigned = 'SS'
                case 'D Deep Fade (40+)':
                    prim_assigned = 'SS'
        elif (self.off_position == 'RB' and
              self.route in self.DEEP_INSIDE_ROUTES + self.DEEP_OUTSIDE_ROUTES):
            prim_assigned = self.deep_zone_defender()
        elif self.off_position == 'RB':
            if ('Weak' in self.off_formation):
                match self.route:
                    case 'S Screen (S)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'LCB'
                    case 'F Flat (0-4)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'LCB'
                    case '0 Dig (0-4)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'WLB'
                            else:
                                prim_assigned = 'MLB'
                        else:
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'WILB'
                            else:
                                prim_assigned = 'WLB'
                    case '1 Out (5-8)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'LCB'
                    case '2 Slant (5-8)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'WLB'
                            else:
                                prim_assigned = 'MLB'
                        else:
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'WILB'
                            else:
                                prim_assigned = 'WLB'
                    case '3 Comeback (9-12)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'WLB'
                            else:
                                prim_assigned = 'MLB'
                        else:
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'WILB'
                            else:
                                prim_assigned = 'WLB'
                    case '4 Curl (9-12)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'WLB'
                            else:
                                prim_assigned = 'MLB'
                        else:
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'WILB'
                            else:
                                prim_assigned = 'WLB'
                    case 'W Wheel (9-18)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'LCB'
            else:
                match self.route:
                    case 'S Screen (S)':
                        if ('43' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'MLB'
                            else:
                                prim_assigned = 'RCB'
                        else:
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'RCB'
                            else:
                                prim_assigned = 'SLB'
                    case 'F Flat (0-4)':
                        if ('43' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'MLB'
                            else:
                                prim_assigned = 'RCB'
                        else:
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'RCB'
                            else:
                                prim_assigned = 'SLB'
                    case '0 Dig (0-4)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'WLB'
                            else:
                                prim_assigned = 'MLB'
                        else:
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'SLB'
                            else:
                                prim_assigned = 'SILB'
                    case '1 Out (5-8)':
                        if ('43' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'MLB'
                            else:
                                prim_assigned = 'RCB'
                        else:
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'RCB'
                            else:
                                prim_assigned = 'SLB'
                    case '2 Slant (5-8)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'WLB'
                            else:
                                prim_assigned = 'MLB'
                        else:
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'SLB'
                            else:
                                prim_assigned = 'SILB'
                    case '3 Comeback (9-12)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'WLB'
                            else:
                                prim_assigned = 'MLB'
                        else:
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'SLB'
                            else:
                                prim_assigned = 'SILB'
                    case '4 Curl (9-12)':
                        if ('43' in self.def_formation):
                            if ('Nickel' in self.def_formation):
                                prim_assigned = 'WLB'
                            else:
                                prim_assigned = 'MLB'
                        else:
                            if ('Dime Personnel' in self.def_formation):
                                prim_assigned = 'SLB'
                            else:
                                prim_assigned = 'SILB'
                    case 'W Wheel (9-18)':
                        if ('43' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'MLB'
                            else:
                                prim_assigned = 'RCB'
                        else:
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'RCB'
                            else:
                                prim_assigned = 'SLB'
        elif self.off_position == 'FB':
            # todo: may need route based coverage rather than formation
            if ('43' in self.def_formation):
                if ('Nickel' in self.def_formation):
                    prim_assigned = 'WLB'
                else:
                    prim_assigned = 'MLB'
            else:
                if ('Pro' in self.off_formation):
                    if ('Dime' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'SILB'
                else:
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WILB'
                    else:
                        prim_assigned = 'WLB'
        return self.finalize(prim_assigned, doub_assigned)

class Press1Assignment(CoverageAssignments):
    # sub class of coverage assignments for bump and run coverage
    def assign(self):
        prim_assigned = None
        doub_assigned = None
        if (self.off_position == 'X(SE)' or
            (self.off_position == 'Z(FL)' and '131' in self.off_formation) or
            (self.off_position == 'T' and '221' in self.off_formation) or
            (self.off_position == 'T' and '230' in self.off_formation)
            ):
            prim_assigned = 'LCB'
        elif (self.off_position == 'Z(FL)' or self.off_position == 'U'):
            prim_assigned = 'RCB'
        elif (self.off_position == 'R' and '014' in self.off_formation or
            self.off_position == 'R' and '023' in self.off_formation or
            self.off_position == 'R' and '104' in self.off_formation or
            self.off_position == 'R' and '113' in self.off_formation or
            self.off_position == 'V'):
            if self.off_position == 'V':
                prim_assigned = 'SS'
            else:
                prim_assigned = 'NB'
        elif (self.off_position == 'R' and '005' in self.off_formation or
                self.off_position == 'R' and '014t' in self.off_formation or
                self.off_position == 'R' and '113t' in self.off_formation or
                self.off_position == 'R' and '203' in self.off_formation or
                self.off_position == 'S'
                ):
                if self.off_position == 'R':
                    prim_assigned = 'NB' 
                else:
                    prim_assigned = 'DB'
        elif (self.off_position == 'Y' and '014t' in self.off_formation or 
            (self.off_position == 'T' and '023' in self.off_formation) or
            (self.off_position == 'T' and '122' in self.off_formation) or
            (self.off_position == 'T' and '131' in self.off_formation)
            ):
            if self.off_position == 'Y':
                prim_assigned = 'SS'
            else:
                if 'Regular' in self.def_formation:
                    prim_assigned = 'WLB'
                else:
                    if '023' in self.off_formation:
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'NB'
        elif ((self.off_position == 'Y' and '014 ' in self.off_formation) or
                (self.off_position == 'Y' and '113 ' in self.off_formation) or
                (self.off_position == 'Y' and '122' in self.off_formation) or
                (self.off_position == 'Y' and '221' in self.off_formation) or
                (self.off_position == 'Y' and '113t' in self.off_formation) or
                (self.off_position == 'Y' and '131' in self.off_formation) or
                (self.off_position == 'Y' and '212' in self.off_formation) or
                (self.off_position == 'Y' and '230' in self.off_formation) or
                (self.off_position == 'Y' and '023' in self.off_formation)
                ):
            prim_assigned = 'SS'
        elif self.off_position == 'RB':
            if '43' in self.def_formation:
                prim_assigned = 'MLB'
            else:
                if 'Weak' in self.off_formation:
                    prim_assigned = 'WILB'
                else:
                    prim_assigned = 'SILB'
        elif self.off_position == 'FB':
            prim_assigned = 'SLB'
        # Check for implicit zone double coverages (deep zones).
        if (self.route == '6 Deep In (13-18)' or
            self.route == '8 Post (19-26)'):     
            doub_assigned = 'FS'
        return self.finalize(prim_assigned, doub_assigned)

class Press2Assignment(CoverageAssignments):
    # sub class of coverage assignments for bump and run coverager
    def assign(self):
        prim_assigned = None
        doub_assigned = None
        if (self.off_position == 'X(SE)' or
            (self.off_position == 'Z(FL)' and '131' in self.off_formation) or
            (self.off_position == 'T' and '221' in self.off_formation) or
            (self.off_position == 'T' and '230' in self.off_formation)
            ):
            prim_assigned = 'LCB'
        elif (self.off_position == 'Z(FL)' or self.off_position == 'U'):
            prim_assigned = 'RCB'
        elif (self.off_position == 'R' and '014 ' in self.off_formation or
                self.off_position == 'R' and '023' in self.off_formation or
                self.off_position == 'R' and '104' in self.off_formation or
                self.off_position == 'R' and '113 ' in self.off_formation or
                self.off_position == 'V'
                ):
            if self.off_position == 'V':
                # Both safeties are deep, so the remaining underneath linebacker takes the third slot.
                prim_assigned = 'MLB' if '43' in self.def_formation else 'SLB'
            else:
                prim_assigned = 'NB'
        elif (self.off_position == 'R' and '005' in self.off_formation or
                self.off_position == 'R' and '014t' in self.off_formation or
                self.off_position == 'R' and '113t' in self.off_formation or
                self.off_position == 'R' and '203' in self.off_formation or
                self.off_position == 'S'
                ):
                if self.off_position == 'R':
                    prim_assigned = 'NB' 
                else:
                    prim_assigned = 'DB'
        elif ((self.off_position == 'Y' and '014t' in self.off_formation) or 
            (self.off_position == 'T' and '023' in self.off_formation) or
            (self.off_position == 'T' and '122' in self.off_formation) or
            (self.off_position == 'T' and '131' in self.off_formation)
            ):
            if('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                prim_assigned = 'WLB'
            else:   
                if ('43' in self.def_formation):
                    prim_assigned = 'MLB'
                else:
                    prim_assigned = 'WLB'
        elif ((self.off_position == 'Y' and '014 ' in self.off_formation) or
                (self.off_position == 'Y' and '113 ' in self.off_formation) or
                (self.off_position == 'Y' and '122' in self.off_formation) or
                (self.off_position == 'Y' and '221' in self.off_formation) or
                (self.off_position == 'Y' and '113t' in self.off_formation) or
                (self.off_position == 'Y' and '131' in self.off_formation) or
                (self.off_position == 'Y' and '212' in self.off_formation) or
                (self.off_position == 'Y' and '230' in self.off_formation) or
                (self.off_position == 'Y' and '023' in self.off_formation)
                ):
                    if('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SILB'
                    else:
                        if '43' in self.def_formation:
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
        elif self.off_position == 'RB':
            if '43' in self.def_formation:
                prim_assigned = 'MLB'
            else:
                if 'Weak' in self.off_formation:
                    prim_assigned = 'WILB'
                else:
                    prim_assigned = 'SILB'
        elif self.off_position == 'FB':
            prim_assigned = 'SLB'
        if self.route in self.DEEP_OUTSIDE_ROUTES:  # includes the wheel; see DEEP_OUTSIDE_ROUTES
            if (self.off_position == 'X(SE)' or
                (self.off_position == 'Z(FL)' and '131' in self.off_formation) or
                (self.off_position == 'T' and '221' in self.off_formation) or
                (self.off_position == 'T' and '230' in self.off_formation) or
                (self.off_position == 'T' and '023' in self.off_formation) or
                (self.off_position == 'T' and '122' in self.off_formation) or
                (self.off_position == 'T' and '131' in self.off_formation) or
                (self.off_position == 'V') or
                (self.off_position == 'R' and '014 ' in self.off_formation) or
                (self.off_position == 'R' and '113 ' in self.off_formation) or
                (self.off_position == 'R' and '104' in self.off_formation) or
                (self.off_position == 'Y' and '014t' in self.off_formation)
                ):
                doub_assigned = 'FS'
            else:
                doub_assigned = 'SS'
        return self.finalize(prim_assigned, doub_assigned)
