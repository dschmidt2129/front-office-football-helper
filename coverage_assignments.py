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
        ('43', 'Regular'): {'RCB', 'LCB', 'FS', 'SS', 'SLB', 'MLB', 'WLB'},
        ('43', 'Nickel'): {'RCB', 'LCB', 'FS', 'SS', 'NB', 'MLB', 'WLB'},
        ('43', 'Dime'): {'RCB', 'LCB', 'FS', 'SS', 'NB', 'DB', 'MLB'},
        ('43', 'Goal Line'): {'RCB', 'LCB', 'SS', 'SLB', 'MLB', 'WLB'},
        ('34', 'Regular'): {'RCB', 'LCB', 'FS', 'SS', 'SLB', 'SILB', 'WILB', 'WLB'},
        ('34', 'Nickel'): {'RCB', 'LCB', 'FS', 'SS', 'NB', 'SLB', 'SILB', 'WLB'},
        ('34', 'Dime'): {'RCB', 'LCB', 'FS', 'SS', 'NB', 'DB', 'SLB', 'WLB'},
        ('34', 'Goal Line'): {'RCB', 'LCB', 'SS', 'SLB', 'SILB', 'WILB', 'WLB'},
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

    # Route groups used by the coverages that split short routes by direction.
    SHORT_FLAT_ROUTES: ClassVar[tuple[str, ...]] = (
        'S Screen (S)', 'F Flat (0-4)', '1 Out (5-8)', '3 Comeback (9-12)',
    )
    SHORT_INSIDE_ROUTES: ClassVar[tuple[str, ...]] = ('0 Dig (0-4)', '2 Slant (5-8)', '4 Curl (9-12)')

    # Corners follow the defense's own left and right, as the "Defensive Philosophy" guide
    # names its linemen (the left end lines up across from the right tackle). The LCB is on
    # the offense's strong side (across from Z) and the RCB on the weak side (across from X).
    #
    # Receiver groups, from the personnel-group diagram in Solecismic's "Offensive Philosophy
    # in Front Office Football". Every FOF formation is strong to the offense's right, so the
    # weak side is the offense's left: X lines up there and Z on the strong side. A trailing
    # 't' (014t, 113t) is the trips variation, with three receivers on the strong side.
    # Codes with a trailing space ('014 ', '113 ') keep them from matching the trips codes.
    # Each coverage's assign() checks the groups in this order.
    def _lines_up_in(self, position, *formation_codes):
        return (self.off_position == position
                and any(code in self.off_formation for code in formation_codes))

    def _is_weak_side_outside(self):
        # The outermost weak-side receiver: X, the Z in 131, or the inline T in 221 and 230.
        return (self.off_position == 'X(SE)'
                or self._lines_up_in('Z(FL)', '131')
                or self._lines_up_in('T', '221', '230'))

    def _is_strong_side_outside(self):
        return self.off_position == 'U' or (
            self.off_position == 'Z(FL)' and '131' not in self.off_formation)

    def _is_weak_side_slot(self):
        return self.off_position == 'V' or self._lines_up_in('R', '014 ', '104', '113 ')

    def _is_strong_side_slot(self):
        # In 023 the R lines up with Y and Z on the strong side.
        return self.off_position == 'S' or self._lines_up_in('R', '005', '014t', '023', '113t', '203')

    def _is_weak_side_te(self):
        return self._lines_up_in('Y', '014t') or self._lines_up_in('T', '023', '122', '131')

    def _is_strong_side_te(self):
        return self._lines_up_in(
            'Y', '014 ', '113 ', '122', '221', '113t', '131', '212', '230', '023')

    def _is_weak_side_receiver(self):
        # Every receiver the diagram puts on the weak side, in any personnel group.
        return (self._is_weak_side_outside()
                or self._is_weak_side_te()
                or self.off_position == 'V'
                or self._lines_up_in('R', '014 ', '113 ', '104'))

    def _is_weak_side(self):
        # Weak-side receivers plus the running back in a Weak formation.
        return self._is_weak_side_receiver() or self._lines_up_in('RB', 'Weak')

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

    def deep_zone_candidates(self):
        # Defenders who could have the deep zone over this receiver, most likely first.
        # FOF sometimes moves a different back into the deep zone than the coverage
        # names (in Cover-3 Sky it can drop the LCB underneath and send the NB deep), so
        # the play table picks the first of these it lists in Deep Zone. The coverage's
        # own deep defender comes first, then the deep players on the receiver's side,
        # then the extra backs, then the far side.
        if self.route in self.DEEP_INSIDE_ROUTES:
            order = ['SS', 'FS'] if not self._is_weak_side() else ['FS', 'SS']
            order += ['NB', 'DB', 'LCB', 'RCB']
        elif self._is_weak_side():
            order = ['RCB', 'FS', 'NB', 'DB', 'SS', 'LCB']
        else:
            order = ['LCB', 'SS', 'NB', 'DB', 'FS', 'RCB']
        preferred = self.deep_zone_defender()
        if preferred is not None:
            order = [preferred] + [p for p in order if p != preferred]
        return order

    # Defenders FOF lists in Deep Zone who still cover short routes by design. Empty
    # except in Tampa-2, where the MLB runs through the short middle on his way deep.
    DEEP_ZONE_UNDERNEATH: ClassVar[frozenset[str]] = frozenset()

    def short_zone_candidates(self):
        # Defenders who could have the short zone this receiver ran into, most likely
        # first: the flat defenders on his side for routes to the sideline, the hook
        # linebackers on his side for routes inside, then the rest of the underneath
        # players, then the far side. The play table picks the first one it lists in
        # Short Zone.
        weak = self._is_weak_side()
        if self.route in self.SHORT_INSIDE_ROUTES:
            if weak:
                return ['WLB', 'WILB', 'MLB', 'NB', 'SILB', 'SLB', 'DB', 'SS', 'RCB', 'LCB', 'FS']
            return ['SLB', 'SILB', 'MLB', 'DB', 'SS', 'WILB', 'WLB', 'NB', 'LCB', 'RCB', 'FS']
        if weak:
            return ['RCB', 'NB', 'WLB', 'WILB', 'MLB', 'SILB', 'SLB', 'DB', 'SS', 'LCB', 'FS']
        return ['LCB', 'SS', 'DB', 'SLB', 'SILB', 'MLB', 'WILB', 'WLB', 'NB', 'RCB', 'FS']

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
        if self._is_weak_side_outside():
            prim_assigned = 'RCB'
        elif self._is_strong_side_outside():
            prim_assigned = 'LCB'
        elif self._is_weak_side_slot():
            if self.off_position == 'V':
                prim_assigned = 'SS'
            else:
                prim_assigned = 'NB'
        elif self._is_strong_side_slot():
            if self.off_position == 'R':
                prim_assigned = 'NB'
            else:
                prim_assigned = 'DB'
        elif self._is_weak_side_te():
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
        elif self._is_strong_side_te():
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
        # Unrecognized receivers fall through with no assignment, as in the other coverages.
        return self.finalize(prim_assigned, None)

class Tampa2CoverageAssignment(CoverageAssignments):
    # sub class of coverage assignments for Tampa 2 coverage
    DEEP_ZONE_UNDERNEATH: ClassVar[frozenset[str]] = frozenset({'MLB'})

    def assign(self):
        prim_assigned = None
        doub_assigned = None

        if self._is_weak_side_outside():
            if self.route in self.DEEP_INSIDE_ROUTES:
                prim_assigned = 'MLB'
                doub_assigned = 'FS'
            else:
                prim_assigned = 'RCB'
                # Doubles come only from a deep defender; short routes get no double.
                if self.route in self.DEEP_OUTSIDE_ROUTES:
                    doub_assigned = 'FS'

        elif self._is_strong_side_outside():
            if self.route in self.DEEP_INSIDE_ROUTES:
                prim_assigned = 'MLB'
                doub_assigned = 'FS'
            elif self.route in self.DEEP_OUTSIDE_ROUTES:
                prim_assigned = 'LCB'
                doub_assigned = 'SS'
            elif self.route in self.SHORT_INSIDE_ROUTES:
                if '43' in self.def_formation:
                    prim_assigned = 'MLB'
                else:
                    prim_assigned = 'SILB'
            else:
                # Corners squat in the flats in a 2-deep shell, matching the X side.
                prim_assigned = 'LCB'

        elif self._is_weak_side_slot():
            if self.route in self.DEEP_INSIDE_ROUTES:
                prim_assigned = 'MLB'
                doub_assigned = 'FS'
            elif self.route in self.DEEP_OUTSIDE_ROUTES:
                if self.off_position == 'V':
                    prim_assigned = 'DB'
                else:
                    prim_assigned = 'NB'
                doub_assigned = 'FS'
            elif self.route in self.SHORT_INSIDE_ROUTES:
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

        elif self._is_strong_side_slot():
            if self.route in self.DEEP_INSIDE_ROUTES:
                prim_assigned = 'MLB'
                doub_assigned = 'FS'
            elif self.route in self.DEEP_OUTSIDE_ROUTES:
                if self.off_position == 'S':
                    prim_assigned = 'LCB'
                    doub_assigned = 'SS'
                else:
                    prim_assigned = 'NB'
                    doub_assigned = 'SS'
            elif self.route in self.SHORT_INSIDE_ROUTES:
                if '43' in self.def_formation:
                    prim_assigned = 'MLB'
                else:
                    prim_assigned = 'SILB'
            else:
                if self.off_position == 'S':
                    if 'Regular' in self.def_formation:
                        prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'LCB'
                else:
                    prim_assigned = 'NB'

        elif self._is_weak_side_te():
            if self.route in self.DEEP_INSIDE_ROUTES:
                prim_assigned = 'MLB'
                doub_assigned = 'FS'
            elif self.route in self.DEEP_OUTSIDE_ROUTES:
                prim_assigned = 'FS'
            elif self.route in self.SHORT_INSIDE_ROUTES:
                if '43' in self.def_formation:
                    prim_assigned = 'MLB'
                else:
                    prim_assigned = 'WLB'
            else:
                prim_assigned = 'WLB'

        elif self._is_strong_side_te():
            # Keep Y on 131/weak Tampa-2 in the OLB short-zone family for underneath routes.
            if self.route in self.DEEP_INSIDE_ROUTES:
                if '43' in self.def_formation:
                    prim_assigned = 'SLB'
                else:
                    prim_assigned = 'SILB'
                doub_assigned = 'MLB'
            elif self.route in self.DEEP_OUTSIDE_ROUTES:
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
            if self.route in self.DEEP_INSIDE_ROUTES:
                if 'Weak' in self.off_formation:
                    prim_assigned = 'WLB'
                else:
                    prim_assigned = 'SLB'
                doub_assigned = 'MLB'
            elif self.route in self.DEEP_OUTSIDE_ROUTES:
                if 'Weak' in self.off_formation:
                    prim_assigned = 'FS'
                else:
                    prim_assigned = 'SS'
            elif self.route in self.SHORT_INSIDE_ROUTES:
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
            elif self.route in self.SHORT_FLAT_ROUTES:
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
            if self.route in self.SHORT_INSIDE_ROUTES and '43' in self.def_formation:
                prim_assigned = 'MLB'
            else:
                prim_assigned = 'SLB'

        return self.finalize(prim_assigned, doub_assigned)


class Cover1Assignment(CoverageAssignments):
    # sub class of coverage assignments for cover 1 coverage
    def assign(self):
        prim_assigned = None
        doub_assigned = None
        if self._is_weak_side_outside():
            prim_assigned = 'RCB'
        elif self._is_strong_side_outside():
            prim_assigned = 'LCB'
        elif self._is_weak_side_slot():
            if self.off_position == 'V':
                prim_assigned = 'SS'
            else:
                prim_assigned = 'NB'
        elif self._is_strong_side_slot():
                # todo: need to see if more logical defensive formations need ot be added because some formations don't use nickel or dime
                if self.off_position == 'R':
                    prim_assigned = 'NB' 
                else:
                    prim_assigned = 'DB'
        elif self._is_weak_side_te():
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
        elif self._is_strong_side_te():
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
        if self.route in self.DEEP_INSIDE_ROUTES:
            doub_assigned = 'FS'
        return self.finalize(prim_assigned, doub_assigned)

class Cover2Assignment(CoverageAssignments):
    # sub class of coverage assignments for cover 2 coverage
    def assign(self):
        prim_assigned = None
        doub_assigned = None
        
        if self._is_weak_side_outside():
            prim_assigned = 'RCB'
        elif self._is_strong_side_outside():
            prim_assigned = 'LCB'
        elif self._is_weak_side_slot():
            if self.off_position == 'V':
                # Both safeties are deep, so the remaining underneath linebacker takes the third slot.
                prim_assigned = 'MLB' if '43' in self.def_formation else 'SLB'
            else:
                prim_assigned = 'NB'
        elif self._is_strong_side_slot():
                if self.off_position == 'R':
                    prim_assigned = 'NB' 
                else:
                    prim_assigned = 'DB'
        elif self._is_weak_side_te():
            if self.route in self.SHORT_INSIDE_ROUTES or self.route in self.SHORT_FLAT_ROUTES:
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
        elif self._is_strong_side_te():
                    if self.route in self.SHORT_INSIDE_ROUTES or self.route in self.SHORT_FLAT_ROUTES:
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
            if self.route in self.SHORT_INSIDE_ROUTES or self.route in self.SHORT_FLAT_ROUTES:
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
            if self._is_weak_side_receiver():
                doub_assigned = 'FS'
            else:
                doub_assigned = 'SS'
        return self.finalize(prim_assigned, doub_assigned)

class Cover3CloudAssignment(CoverageAssignments):
    # sub class of coverage assignments for cover 3 cloud coverage

    def deep_zone_defender(self):
        # Weak side: the FS's deep third. Strong side: the SS's deep middle or the LCB's deep third.
        if self._is_weak_side():
            return 'FS'
        return 'SS' if self.route in self.DEEP_INSIDE_ROUTES else 'LCB'

    def apply_shell(self, prim_assigned, doub_assigned):
        # Both safeties and the corner away from the rotation play deep. The cloud is
        # rotated toward the X (weak) side: the RCB stays with that receiver with the FS over
        # the top, the SS takes the deep middle and the LCB takes the deep strong-side third.
        if prim_assigned is None:
            return prim_assigned, doub_assigned
        if self.route in self.DEEP_OUTSIDE_ROUTES:
            if self._is_weak_side():
                if prim_assigned == 'RCB':
                    doub_assigned = 'FS'
                elif prim_assigned != 'FS':
                    # Only the FS covers other weak-side deep outside routes (including the wheel).
                    prim_assigned = 'FS'
            else:
                prim_assigned = 'LCB'
        elif self.route in self.DEEP_INSIDE_ROUTES and not self._is_weak_side():
            prim_assigned = 'SS'
        elif self.route in self.SHORT_ROUTES and prim_assigned == 'LCB':
            # The LCB is in the deep third; the strong-side underneath defender takes it.
            prim_assigned = 'SLB'
        return prim_assigned, doub_assigned

    def assign(self):
        prim_assigned = None
        doub_assigned = None
        if self._is_weak_side_outside():
            prim_assigned = 'RCB'
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = 'WLB'
                    # else:
                    #     doub_assigned = 'RCB' # RCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = 'WLB'
                    # else:
                    #     doub_assigned = 'RCB' # RCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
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
                        doub_assigned = None # was RCB but RCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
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
                        doub_assigned = None # was RCB but RCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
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
                        doub_assigned = None # was RCB but RCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                    else:
                        doub_assigned = 'NB'
                case '6 Deep In (13-18)':
                    doub_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = None # was RCB but RCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                    else:
                        doub_assigned = 'NB'
                case '8 Post (19-26)':
                    doub_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = None # was RCB but RCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                    else:
                        doub_assigned = 'NB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = None # was RCB but RCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                    else:
                        doub_assigned = 'NB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        doub_assigned = None # was RCB but RCB is primary in this coverage so not sure if this should be none or if there is a better assignment here
                    else:
                        doub_assigned = 'NB'
        elif self._is_strong_side_outside():
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'LCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'SS'
                case '6 Deep In (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    else:
                        prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'SS'
                case '8 Post (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    else:
                        prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'SS'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'SS'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'SS'
        elif self._is_weak_side_slot():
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
        elif self._is_strong_side_slot():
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
                        prim_assigned = 'LCB'    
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
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'                                       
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
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'SS'
                case '6 Deep In (13-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    else:
                        prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'SS'
                case '8 Post (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    else:
                        prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'SS'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'SS'                                   
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'SS'
        elif self._is_weak_side_te():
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
        elif self._is_strong_side_te():
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'LCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
                        # todo: rewrite this logic expression to a more organized state
                    elif('Dime' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'SS'                                      
                case '6 Deep In (13-18)':
                    if('Regular' in self.def_formation):
                        prim_assigned = 'SS'
                    elif ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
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
                            prim_assigned = 'LCB'
                    case 'F Flat (0-4)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'SLB'
                        else:
                            prim_assigned = 'LCB'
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
                            prim_assigned = 'LCB'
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
                            prim_assigned = 'LCB'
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
        return 'RCB' if self._is_weak_side() else 'LCB'

    def apply_shell(self, prim_assigned, doub_assigned):
        # The FS and both corners play deep thirds; the SS rotates down to the strong flat.
        if self.route in self.SHORT_ROUTES:
            if prim_assigned == 'RCB':
                prim_assigned = 'NB'
            elif prim_assigned == 'LCB':
                prim_assigned = 'SS'
        elif (self.route in self.DEEP_OUTSIDE_ROUTES and prim_assigned is not None
              and prim_assigned not in ('FS', 'RCB', 'LCB')):
            # Only the three deep defenders cover deep outside routes (including the wheel).
            prim_assigned = 'RCB' if self._is_weak_side() else 'LCB'
        return prim_assigned, doub_assigned

    def assign(self):
        prim_assigned = None
        doub_assigned = None
        if self._is_weak_side_outside():
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'RCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'                                                                      
        elif self._is_strong_side_outside():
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
                        prim_assigned = 'LCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif('Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
        elif self._is_weak_side_slot():
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'RCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
        elif self._is_strong_side_slot():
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
                        prim_assigned = 'LCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'SS'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'                                 
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'                                  
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
        elif self._is_weak_side_te():
            match self.route:
                case 'S Screen (S)':
                    if ('Nickel' in self.def_formation or 'Dime' in self.def_formation):
                        if('43' in self.def_formation):
                            prim_assigned = 'RCB'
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
                            prim_assigned = 'RCB'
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
                            prim_assigned = 'RCB'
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
                            prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'                                  
                case '9 Fade (27-39)':
                    prim_assigned = 'FS'                             
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'                                 
                case 'D Deep Fade (40+)':
                    prim_assigned = 'FS'
        elif self._is_strong_side_te():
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
                            prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    prim_assigned = 'FS'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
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
                            prim_assigned = 'RCB'
                    case 'F Flat (0-4)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'RCB'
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
                            prim_assigned = 'RCB'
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
                            prim_assigned = 'RCB'
            else:
                match self.route:
                    case 'S Screen (S)':
                        if ('43' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'SS'
                            else:
                                prim_assigned = 'LCB'
                        elif ('34' in self.def_formation):
                            if ('Dime Personnel' in self.def_formation):
                                prim_assigned = 'LCB'
                            else:
                                prim_assigned = 'SLB'
                    case 'F Flat (0-4)':
                        if ('43' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'SS'
                            else:
                                prim_assigned = 'LCB'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'LCB'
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
                                prim_assigned = 'LCB'
                        elif ('34' in self.def_formation):
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'LCB'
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
                                prim_assigned = 'LCB'
                        elif ('34' in self.def_formation and 'Dime' in self.def_formation):
                            prim_assigned = 'LCB'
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
        weak = self._is_weak_side()
        if self.route in self.DEEP_INSIDE_ROUTES:
            return 'FS' if weak else 'SS'
        return 'RCB' if weak else 'LCB'

    def apply_shell(self, prim_assigned, doub_assigned):
        # Both safeties and both corners play deep quarters; nickel and dime backs play underneath.
        if self.route in self.SHORT_ROUTES:
            if prim_assigned == 'RCB':
                prim_assigned = 'NB'
            elif prim_assigned == 'LCB':
                prim_assigned = 'DB'
        elif (self.route in self.DEEP_OUTSIDE_ROUTES and prim_assigned is not None
              and prim_assigned not in ('FS', 'SS', 'RCB', 'LCB')):
            # Only the four deep defenders cover deep outside routes (including the wheel).
            prim_assigned = 'RCB' if self._is_weak_side() else 'LCB'
        return prim_assigned, doub_assigned

    def assign(self):
        prim_assigned = None
        doub_assigned = None
        if self._is_weak_side_outside():
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'RCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'RCB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
        elif self._is_strong_side_outside():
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
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'SS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case '8 Post (19-26)':
                    prim_assigned = 'SS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
        elif self._is_weak_side_slot():
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'RCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case '8 Post (19-26)':
                    prim_assigned = 'FS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case 'W Wheel (9-18)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'RCB'
                case 'D Deep Fade (40+)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
        elif self._is_strong_side_slot():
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
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'SS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case '8 Post (19-26)':
                    prim_assigned = 'SS'
                case '9 Fade (27-39)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
        elif self._is_weak_side_te():
            match self.route:
                case 'S Screen (S)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'RCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'WLB'
                    else:
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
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
                        prim_assigned = 'RCB'
                    else:
                        prim_assigned = 'NB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'RCB'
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
        elif self._is_strong_side_te():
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
                        prim_assigned = 'LCB'
                case 'F Flat (0-4)':
                    if ('Regular' in self.def_formation):
                        prim_assigned = 'SLB'
                    elif ('Nickel' in self.def_formation):
                        if ('43' in self.def_formation):
                            prim_assigned = 'MLB'
                        else:
                            prim_assigned = 'SLB'
                    else:
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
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
                        prim_assigned = 'LCB'
                    else:
                        prim_assigned = 'DB'
                case '6 Deep In (13-18)':
                    prim_assigned = 'FS'
                case '7 Corner (19-26)':
                    if ('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                        prim_assigned = 'LCB'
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
                            prim_assigned = 'RCB'
                    case 'F Flat (0-4)':
                        if ('Regular' in self.def_formation):
                            prim_assigned = 'WLB'
                        else:
                            prim_assigned = 'RCB'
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
                            prim_assigned = 'RCB'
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
                            prim_assigned = 'RCB'
            else:
                match self.route:
                    case 'S Screen (S)':
                        if ('43' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'MLB'
                            else:
                                prim_assigned = 'LCB'
                        else:
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'LCB'
                            else:
                                prim_assigned = 'SLB'
                    case 'F Flat (0-4)':
                        if ('43' in self.def_formation):
                            if ('Regular' in self.def_formation):
                                prim_assigned = 'SLB'
                            elif ('Nickel' in self.def_formation):
                                prim_assigned = 'MLB'
                            else:
                                prim_assigned = 'LCB'
                        else:
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'LCB'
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
                                prim_assigned = 'LCB'
                        else:
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'LCB'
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
                                prim_assigned = 'LCB'
                        else:
                            if ('Dime' in self.def_formation):
                                prim_assigned = 'LCB'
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
        if self._is_weak_side_outside():
            prim_assigned = 'RCB'
        elif self._is_strong_side_outside():
            prim_assigned = 'LCB'
        elif self._is_weak_side_slot():
            if self.off_position == 'V':
                prim_assigned = 'SS'
            else:
                prim_assigned = 'NB'
        elif self._is_strong_side_slot():
                if self.off_position == 'R':
                    prim_assigned = 'NB' 
                else:
                    prim_assigned = 'DB'
        elif self._is_weak_side_te():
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
        elif self._is_strong_side_te():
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
        if self.route in self.DEEP_INSIDE_ROUTES:
            doub_assigned = 'FS'
        return self.finalize(prim_assigned, doub_assigned)

class Press2Assignment(CoverageAssignments):
    # sub class of coverage assignments for bump and run coverager
    def assign(self):
        prim_assigned = None
        doub_assigned = None
        if self._is_weak_side_outside():
            prim_assigned = 'RCB'
        elif self._is_strong_side_outside():
            prim_assigned = 'LCB'
        elif self._is_weak_side_slot():
            if self.off_position == 'V':
                # Both safeties are deep, so the remaining underneath linebacker takes the third slot.
                prim_assigned = 'MLB' if '43' in self.def_formation else 'SLB'
            else:
                prim_assigned = 'NB'
        elif self._is_strong_side_slot():
                if self.off_position == 'R':
                    prim_assigned = 'NB' 
                else:
                    prim_assigned = 'DB'
        elif self._is_weak_side_te():
            if('Regular' in self.def_formation or 'Nickel' in self.def_formation):
                prim_assigned = 'WLB'
            else:   
                if ('43' in self.def_formation):
                    prim_assigned = 'MLB'
                else:
                    prim_assigned = 'WLB'
        elif self._is_strong_side_te():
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
            if self._is_weak_side_receiver():
                doub_assigned = 'FS'
            else:
                doub_assigned = 'SS'
        return self.finalize(prim_assigned, doub_assigned)
