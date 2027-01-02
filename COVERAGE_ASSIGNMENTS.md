# Coverage Assignment Reference

This document summarizes the behavior implemented in [`coverage_assignments.py`](coverage_assignments.py). It describes the code's current output, not a coaching recommendation or a universal rule for these coverages.

## How to Read This Guide

`assign()` returns `(primary_position, double_team_position)`. These are defensive position labels, not player names. The game service later finds a defender in that position; if the defense has no player at the assigned position, the player lookup can still fail.

The defensive formation string usually contains a front, personnel group, and coverage, for example `43 Under, Nickel Personnel, Cover-4`. The assignment classes inspect these substrings:

| ---------------- | ------------------------------- |
| Formation detail | Meaning to the assignment logic |
| `43`             | 4-3 front check                 |
| `34`             | 3-4 front check                 |
| `Regular`        | Regular personnel check         |
| `Nickel`         | Nickel personnel check          |
| `Dime`           | Dime personnel check            |

The checks are substring tests. Most methods do not validate that the formation has exactly one front or personnel group; unmatched combinations can leave an assignment as `None`.

### Defenders Not on the Field

Every `assign()` passes its result through `CoverageAssignments.finalize()`. If a branch names a defender who is not on the field for that front and personnel group, he is replaced by the player who took his spot, as described in Solecismic's *Defensive Philosophy in Front Office Football*:

| ----- | --------- | ------------------------------- | ------------------------------- |
| Front | Regular   | Nickel                          | Dime                            |
| `43`  | SLB, MLB, WLB | MLB, WLB, NB (for SLB)      | MLB, NB (for SLB), DB (for WLB) |
| `34`  | SLB, SILB, WILB, WLB | SLB, SILB, WLB, NB (for WILB) | SLB, WLB, NB (for WILB), DB (for SILB) |

The swap also runs the other way: in Regular personnel an NB assignment goes to the SLB (`43`) or WILB (`34`), and a DB assignment goes to the WLB (`43`) or SILB (`34`). An MLB assignment in a `34` front goes to the SILB (then to the DB in Dime). In Goal Line personnel the FS is replaced by an extra defensive tackle and nobody plays deep, so an FS assignment is dropped (returned as `None`); the linebackers are the same as Regular. If the double defender ends up the same as the primary, the double is dropped. Formations with no recognized front or personnel are left unchanged.

### Coverage Shell Rules

Before the on-field substitution, Cover-3 Sky, Cover-3 Cloud and Cover-4 apply a rule (`apply_shell()`) that keeps each defender in the part of the field the coverage gives him. Short routes are Screen, Flat, Out, Comeback, Dig, Slant and Curl. Deep outside routes are Deep Out, Corner, Fade, Deep Fade and Wheel. The wheel is counted as deep (see the comment on `DEEP_OUTSIDE_ROUTES`); in zone coverage it is really a hand-off from the flat defender to the deep defender, so this may need adjusting.

Where `apply_shell()` always picks the defender itself, the route rule in `assign()` sets `prim_assigned = SHELL_DECIDES` instead of naming a defender, so a rule that has no effect does not look like one that does. `finalize()` raises if `SHELL_DECIDES` is ever left unresolved.

| ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Coverage      | Rule                                                                                                                                                                                                                                                        |
| Cover-3 Sky   | The FS and both corners are deep. A corner on a short route is replaced by the NB (RCB, weak side) or SS (LCB, strong side). Any other defender on a deep outside route is replaced by the corner on that side.                                                    |
| Cover-4       | Both corners and both safeties are deep. A corner on a short route is replaced by the NB (RCB, weak side) or DB (LCB, strong side). Any other defender on a deep outside route is replaced by the corner on that side.                                             |
| Cover-3 Cloud | The cloud is rotated toward X. On deep outside routes the RCB keeps X with the FS as the double, other weak-side receivers go to the FS, and strong-side receivers go to the LCB. Strong-side Deep In/Post goes to the SS. An LCB on a short route is replaced by the SLB. |

**Sides.** These follow the personnel-group diagram in Solecismic's *Offensive Philosophy in Front Office Football*. Every FOF formation is strong to the offense's right; the weak side is the offense's left. A trailing `t` (`014t`, `113t`) is the trips variation, with three receivers on the strong side. Corners use the defense's own left and right, as the *Defensive Philosophy* guide names its linemen (the left end lines up across from the right tackle), so the **LCB is on the strong side, across from Z, and the RCB is on the weak side, across from X**.

"Weak side" means: `X(SE)`, `V`, `Z(FL)` in `131`, `T` in `221`/`230`/`023`/`122`/`131`, `R` in `014`/`104`/`113`, `Y` in `014t`, and a Weak `RB`. Everything else is on the strong side; this includes `R` in `023`, which lines up with `Y` and `Z`.

The tables below show what each branch returns **before** these rules and the on-field substitution.

### Offensive Position Aliases

The game service maps eligible receivers into the positions used by the assignment classes:

| ----------------- | ------------------- |
| Game-log position | Assignment position |
| `SLOT` (first)    | `R`                 |
| `SLOT` (second)   | `S`                 |
| `SLOT` (third)    | `V`                 |
| `TE` (first)      | `Y`                 |
| `TE` (second)     | `T`                 |
| `TE` (third)      | `U`                 |

`X(SE)`, `Z(FL)`, `RB`, and `FB` are used directly. Several branches also depend on offensive formation tokens such as `014`, `014t`, `023`, `131`, `Weak`, and `Pro`.

### Route Names

The implementation matches these exact route labels:

| ----------------------- | ------------------------------------------------------------------------------------------------- |
| Route group             | Exact route labels                                                                                |
| Flat / short outside    | `S Screen (S)`, `F Flat (0-4)`, `1 Out (5-8)`, `3 Comeback (9-12)`                                |
| Short inside            | `0 Dig (0-4)`, `2 Slant (5-8)`, `4 Curl (9-12)`                                                   |
| Deep inside             | `6 Deep In (13-18)`, `8 Post (19-26)`                                                             |
| Deep outside / vertical | `5 Deep Out (13-18)`, `7 Corner (19-26)`, `9 Fade (27-39)`, `D Deep Fade (40+)`, `W Wheel (9-18)` |

## Man Coverage

Route does not affect the primary assignment. It only matters indirectly if the caller interprets the assignment as man coverage.

| -------------------------------- | ------------------------------------------------------------------------ | ---------------- | --------------- |
| Defensive formation condition    | Offensive player / formation                                             | Primary defender | Double defender |
| Any                              | `X(SE)`; `Z(FL)` in `131`; `T` in `221` or `230`                         | RCB              | None            |
| Any                              | Other `Z(FL)` or `U`                                                     | LCB              | None            |
| Any                              | `R` in `014`, `104`, or `113`                                            | NB               | None            |
| Any                              | `V`                                                                      | SS               | None            |
| Any                              | `R` in `005`, `014t`, `023`, `113t`, or `203`                                   | NB               | None            |
| Any                              | `S`                                                                      | DB               | None            |
| Any                              | `Y` in `014t`                                                            | SS               | None            |
| Regular                          | `T` in `023`, `122`, or `131`                                            | WLB              | None            |
| Non-Regular                      | `T` in `023`                                                             | WLB              | None            |
| Non-Regular                      | `T` in `122` or `131`                                                    | NB               | None            |
| Any                              | `Y` in `014`, `113`, `122`, `221`, `113t`, `131`, `212`, `230`, or `023` | SS               | None            |
| `43` front                       | `RB`                                                                     | MLB              | None            |
| Non-`43` front, Weak offense     | `RB`                                                                     | WILB             | None            |
| Non-`43` front, non-Weak offense | `RB`                                                                     | SILB             | None            |
| Any                              | `FB`                                                                     | SLB              | None            |

**Formation breakdown:** the 4-3/3-4 front only changes the RB assignment. Regular/Nickel/Dime changes the `T` assignment. Other listed roles are assigned without a defensive-personnel check. A receiver that matches no row gets no assignment (`None`, `None`), as in the other coverages.

## Tampa 2

This class uses route groups to assign underneath defenders and, for selected routes, a second defender. `FS` and `SS` below are the code's double/help assignments, not a claim that every Tampa 2 call has identical match rules.

| ----------------------------- | ------------------------------------------------------------------------ | ------------------------ | ------------------------------------- | ------------------ |
| Defensive formation condition | Offensive player / formation                                             | Route                    | Primary                               | Double / help      |
| Any                           | `X(SE)`; `Z(FL)` in `131`; `T` in `221` or `230`                         | Deep In / Post           | MLB                                   | FS                 |
| Any                           | Same outside group                                                       | Short inside             | RCB                                   | None               |
| Any                           | Same outside group                                                       | Deep outside / vertical  | RCB                                   | FS                 |
| Any                           | Same outside group                                                       | Flat / short outside     | RCB                                   | None               |
| Any                           | Other `Z(FL)` or `U`                                                     | Deep In / Post           | MLB                                   | FS                 |
| Any                           | Other `Z(FL)` or `U`                                                     | Deep outside / vertical  | LCB                                   | SS                 |
| `43` front                    | Other `Z(FL)` or `U`                                                     | Short inside             | MLB                                   | None               |
| Non-`43` front                | Other `Z(FL)` or `U`                                                     | Short inside             | SILB                                  | None               |
| Any                           | Other `Z(FL)` or `U`                                                     | Flat / short outside     | LCB                                   | None               |
| Any                           | `R` in `014`, `104`, or `113`; or `V`                                | Deep In / Post           | MLB                                   | FS                 |
| Any                           | Same `R`/`V` group                                                       | Deep outside / vertical  | NB (`R`), DB (`V`)                    | FS                 |
| `43` front                    | Same `R`/`V` group                                                       | Short inside             | MLB                                   | None               |
| Non-`43` front                | Same `R`/`V` group                                                       | Short inside             | WILB                                  | None               |
| `V`                           | Same group                                                               | Flat / short outside     | WLB                                   | None               |
| Regular, non-`V`              | Same group                                                               | Flat / short outside     | WLB                                   | None               |
| Non-Regular, non-`V`          | Same group                                                               | Flat / short outside     | NB                                    | None               |
| Any                           | `R` in `005`, `014t`, `023`, `113t`, or `203`; or `S`                           | Deep In / Post           | MLB                                   | FS                 |
| Any                           | Same `R`/`S` group                                                       | Deep outside / vertical  | NB (`R`), LCB (`S`)                   | SS (`R`), SS (`S`) |
| `43` front                    | Same `R`/`S` group                                                       | Short inside             | MLB                                   | None               |
| Non-`43` front                | Same `R`/`S` group                                                       | Short inside             | SILB                                  | None               |
| Regular, `S`                  | Same group                                                               | Flat / short outside     | SLB                                   | None               |
| Non-Regular, `S`              | Same group                                                               | Flat / short outside     | LCB                                   | None               |
| `R` in the same group         | Same group                                                               | Flat / short outside     | NB                                    | None               |
| Any                           | `Y` in `014t`; or `T` in `023`, `122`, or `131`                          | Deep In / Post           | MLB                                   | FS                 |
| Any                           | Same `Y`/`T` group                                                       | Deep outside / vertical  | FS                                    | None               |
| `43` front                    | Same `Y`/`T` group                                                       | Short inside             | MLB                                   | None               |
| Non-`43` front                | Same `Y`/`T` group                                                       | Short inside             | WLB                                   | None               |
| Any                           | Same `Y`/`T` group                                                       | Flat / short outside     | WLB                                   | None               |
| `43` front                    | `Y` in `014`, `113`, `122`, `221`, `113t`, `131`, `212`, `230`, or `023` | Underneath               | SLB                                   | None               |
| `34` front, Dime              | Same `Y` group                                                           | Underneath               | SLB                                   | None               |
| `34` front, non-Dime          | Same `Y` group                                                           | Underneath               | SILB                                  | None               |
| Any front                     | Same `Y` group                                                           | Deep In / Post           | SLB (`43`), SILB (otherwise)          | MLB                |
| Any                           | Same `Y` group                                                           | Deep outside / vertical  | SS                                    | None               |
| Any                           | `RB`                                                                     | Deep In / Post           | WLB (Weak offense), SLB (otherwise)   | MLB                |
| Any                           | `RB`                                                                     | Deep outside / vertical  | FS (Weak offense), SS (otherwise)     | None               |
| `43` front                    | `RB`                                                                     | Short inside             | WLB (Weak offense), SLB (otherwise)   | None               |
| Non-`43` front                | `RB`                                                                     | Short inside             | WILB (Weak offense), SILB (otherwise) | None               |
| Any                           | `RB`                                                                     | Flat / short outside     | WLB (Weak offense), SLB (otherwise)   | None               |
| Any                           | `RB`                                                                     | Other/unrecognized route | WILB (Weak offense), SILB (otherwise) | None               |
| `43` front, short inside      | `FB`                                                                     | Short inside             | MLB                                   | None               |
| Other                         | `FB`                                                                     | Any route                | SLB                                   | None               |

**Formation breakdown:** branches commonly differ on `43` versus non-`43`, and sometimes on Regular versus Nickel/Dime. `34` is only explicitly checked in the second `Y` group; an unmatched front/personnel can leave that player's assignment unset.

## Cover 1

The primary assignment is route-independent and follows the Man Coverage table. The exception is deep-inside routes: `6 Deep In (13-18)` and `8 Post (19-26)` also get `FS` as the double/help defender.

In a `Cover-1, Buzz` or `Press-1, Buzz` call, the short inside routes `0 Dig (0-4)`, `2 Slant (5-8)` and `4 Curl (9-12)` get `MLB` as the double/help defender. He is only recorded when the play table shows him in `Short Zone`. In a `34` front the on-field substitution applies (SILB, or DB in Dime).

| ----------------------------------------------------------- | ------------------------------------ | ---------------------------- | ------------- |
| Defensive formation condition                               | Offensive player / formation         | Primary defender             | Double / help |
| Same position and offensive-formation rules as Man Coverage | All supported routes                 | Same primary as Man Coverage | None          |
| Any                                                         | Any receiver running Deep In or Post | Unchanged                    | FS            |
| `Cover-1, Buzz`                                             | Any receiver on a Dig, Slant or Curl | Unchanged                    | MLB           |

The front and personnel effects are the same as Man Coverage: `43` changes the RB assignment, and Regular/Nickel/Dime changes some `T` assignments.

## Cover 2

Short outside routes are `S Screen (S)`, `F Flat (0-4)`, `1 Out (5-8)` and `3 Comeback (9-12)`; short inside routes are `0 Dig (0-4)`, `2 Slant (5-8)` and `4 Curl (9-12)`. Press 2 uses the same groups.

| ------------------------------------ | ----------------------------------------------------------------------------------------------------- | ---------------------------------- | ------------------------------------- | ----------------------------------- |
| Defensive formation condition        | Offensive player / formation                                                                          | Route                              | Primary                               | Double / help                       |
| Any                                  | `X(SE)`; `Z(FL)` in `131`; `T` in `221` or `230`                                                      | Any                                | RCB                                   | None                                |
| Any                                  | Other `Z(FL)` or `U`                                                                                  | Any                                | LCB                                   | None                                |
| Any                                  | `R` in `014`, `104`, or `113`                                                                         | Any                                | NB                                    | None                                |
| Any                                  | `S` in `005`, `014t`, `113t`, or `203`                                                                | Any                                | DB                                    | None                                |
| Any                                  | `R` in `005`, `014t`, `023`, `113t`, or `203`                                                                | Any                                | NB                                    | None                                |
| Any                                  | `V`                                                                                                   | Any                                | MLB (`43`), SLB (otherwise)           | None except deep-outside help below |
| Any                                  | `Y` in `014t`; or `T` in `023`, `122`, or `131`                                                       | Short outside                      | WLB                                   | None                                |
| `43` front                           | Same `Y`/`T` group                                                                                    | Short inside                       | MLB                                   | None                                |
| Non-`43` front                       | Same `Y`/`T` group                                                                                    | Short inside                       | SILB                                  | None                                |
| Regular or Nickel                    | Same `Y`/`T` group                                                                                    | Deep routes                        | WLB (`43`), SILB (`34`)               | None                                |
| Dime / other non-Regular, non-Nickel | Same `Y`/`T` group                                                                                    | Deep routes                        | MLB (`43`), WLB (otherwise)           | None                                |
| Any                                  | `Y` in `014`, `113`, `122`, `221`, `113t`, `131`, `212`, `230`, or `023`                              | Short outside                      | SLB                                   | None                                |
| `43` front                           | Same `Y` group                                                                                        | Short inside                       | MLB                                   | None                                |
| Non-`43` front                       | Same `Y` group                                                                                        | Short inside                       | SLB                                   | None                                |
| Regular or Nickel                    | Same `Y` group                                                                                        | Deep routes                        | MLB (`43`), SILB (`34`)               | None                                |
| Dime / other non-Regular, non-Nickel | Same `Y` group                                                                                        | Deep routes                        | MLB (`43`), SLB (otherwise)           | None                                |
| `43` front                           | `RB`                                                                                                  | Any                                | MLB                                   | None                                |
| Non-`43` front                       | `RB`                                                                                                  | Short routes                       | SLB                                   | None                                |
| Non-`43` front                       | `RB`                                                                                                  | Other routes                       | WILB (Weak offense), SILB (otherwise) | None                                |
| Any                                  | `FB`                                                                                                  | Any                                | SLB                                   | None                                |
| Any                                  | Deep outside / vertical route by an outside group, `V`, selected `T`/`R` formations, or `Y` in `014t` | Deep outside / vertical            | Primary above, if one was assigned    | FS for listed groups; SS otherwise  |

The final help rule applies to `5 Deep Out`, `7 Corner`, `9 Fade`, `D Deep Fade`, and `W Wheel`.

**Formation breakdown:** the front (`43`/`34`) changes linebacker choices. Regular/Nickel/Dime changes `Y`/`T` deep-route assignments. Outside receiver and slot assignments are mostly formation-independent, apart from the selected double/help rule.

## Cover 3 Cloud

The code treats `X(SE)` and selected `Z(FL)`/`T` formations as the cloud-side outside receiver. For those routes, the primary is RCB; the route-specific second assignment is shown below.

| ----------------------------- | ---------------------------- | ---------------------------------------- | ------------------------------------------ | ----------------------------------- |
| Defensive formation condition | Offensive player / formation | Route                                    | Primary                                    | Double / help                       |
| Regular                       | Cloud-side outside group     | Screen, Flat, Out, Comeback              | RCB                                        | WLB                                 |
| Non-Regular                   | Cloud-side outside group     | Screen, Flat, Out, Comeback              | RCB                                        | None                                |
| `43` front                    | Cloud-side outside group     | Dig, Slant, Curl                         | RCB                                        | MLB (Regular/Dime), WLB (otherwise) |
| `34` front                    | Cloud-side outside group     | Dig, Slant, Curl                         | RCB                                        | WLB (Nickel/Dime), WILB (otherwise) |
| Regular                       | Cloud-side outside group     | Deep Out, Corner, Fade, Wheel, Deep Fade | RCB                                        | None                                |
| Non-Regular                   | Cloud-side outside group     | Deep Out, Corner, Fade, Wheel, Deep Fade | RCB                                        | NB                                  |
| Any                           | Cloud-side outside group     | Deep In, Post                            | RCB                                        | FS                                  |
| Any                           | Other `Z(FL)` or `U`         | Screen, Flat, Out, Comeback              | SLB (Regular), LCB (otherwise)             | None                                |
| `43` front                    | Other `Z(FL)` or `U`         | Dig, Slant, Curl                         | MLB                                        | None                                |
| `34` front                    | Other `Z(FL)` or `U`         | Dig                                      | SILB (Regular/non-Dime), NB (Dime)         | None                                |
| `34` front                    | Other `Z(FL)` or `U`         | Slant/Curl                               | SILB or SLB depending on Nickel/Dime token | None                                |
| Regular                       | Other `Z(FL)` or `U`         | Deep Out, Corner, Fade, Wheel, Deep Fade | LCB                                        | None                                |
| Non-Regular                   | Other `Z(FL)` or `U`         | Deep Out, Corner, Fade, Wheel, Deep Fade | SS                                         | None                                |
| Regular                       | Other `Z(FL)` or `U`         | Deep In, Post                            | SS                                         | None                                |
| Non-Regular                   | Other `Z(FL)` or `U`         | Deep In, Post                            | FS                                         | None                                |

The remaining slot, tight-end, RB, and FB branches are route-specific and use additional Regular/Nickel/Dime and `43`/`34` checks. Their complete direct mapping is in the `Cover3CloudAssignment.assign()` method. Two notable current behaviors:

- A Weak-offense `RB` on `F Flat (0-4)` gets NB against Dime personnel and WLB otherwise.
- RB deep routes (Deep Out, Deep In, Corner, Post, Fade, Deep Fade, Wheel) go to the deep zone defender on his side: FS for a Weak RB; SS (Deep In/Post) or LCB otherwise.

**Formation breakdown:** cloud-side doubles and underneath assignments change with Regular/Nickel/Dime and the `43`/`34` front. Some checks require the literal phrase `Nickel Personnel` or `Dime Personnel`, while others only check `Nickel` or `Dime`.

## Cover 3 Sky

Cover 3 Sky is heavily route- and formation-dependent. It returns a primary defender but does not assign a second defender in this class.

These are the final answers in Regular, Nickel and Dime, after the shell rule and on-field substitution. Goal Line and every other exact answer are in `tests/coverage_rules.csv`.

| ----------------------------- | ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Defensive formation condition | Offensive player / formation                                             | Route behavior                                                                                                                                                                                                                             |
| Any                           | `X(SE)`; `Z(FL)` in `131`; `T` in `221` or `230`                         | Screen/Flat/Out/Comeback: WLB in Regular, otherwise NB. Dig/Slant/Curl: `43`: WLB in Nickel, otherwise MLB; `34`: WILB in Regular, otherwise WLB. Deep outside: RCB. Deep In/Post: FS.                                                     |
| Any                           | Other `Z(FL)` or `U`                                                     | Screen/Flat/Out/Comeback: SLB in Regular and `34` Nickel, otherwise SS. Dig: MLB in `43`; `34`: SS in Dime, otherwise SILB. Slant/Curl: MLB in `43` Nickel, SLB in `34` Dime, otherwise SS. Deep outside: LCB. Deep In/Post: FS.           |
| Any                           | `R` in `014`, `104`, or `113`                                            | Screen/Flat/Out/Comeback: WLB in Regular, otherwise NB. Dig/Slant/Curl: `43`: WLB in Nickel, otherwise MLB; `34`: WILB in Regular, otherwise WLB. Deep outside: RCB. Deep In/Post: FS.                                                     |
| Any                           | `R` in `005`, `014t`, `023`, `113t`, or `203`; or `S`                           | Screen/Flat/Out/Comeback: SLB in Regular and `34` Nickel, otherwise SS; Screen in Regular: WLB. Dig: MLB in `43`; `34`: SS in Dime, otherwise SILB. Slant/Curl: MLB in `43` Nickel, SLB in `34` Dime, otherwise SS. Deep outside: LCB. Deep In/Post: FS. |
| Any                           | `Y` in `014t`; `T` in `023`, `122`, or `131`                             | Screen/Flat/Out/Comeback: `43`: WLB in Regular, otherwise NB; `34`: WILB in Regular, otherwise WLB. Dig/Slant/Curl: `43`: WLB in Nickel, otherwise MLB; `34`: SS in Dime, otherwise SILB. Deep Out/Corner/Wheel: RCB. Deep In/Post/Fade/Deep Fade: FS. |
| Any                           | `Y` in `014`, `113`, `122`, `221`, `113t`, `131`, `212`, `230`, or `023` | Screen/Flat/Out: SILB in `34` Regular, otherwise SS. Comeback: SLB in `43` Regular and `34` Dime, otherwise SS. Dig/Slant/Curl: MLB in `43` Nickel, SILB in `34` Regular/Nickel, otherwise SS. Deep Out/Corner/Wheel: LCB. Deep In/Post/Fade/Deep Fade: FS. |
| Any                           | Weak `RB`                                                                | Screen/Flat/Out/Comeback: WLB in Regular, otherwise NB. Dig/Slant/Curl: MLB/WLB/WILB by front and package. Deep routes and Wheel: RCB; FS on Deep In/Post.                                                                                 |
| Any                           | Non-Weak `RB`                                                            | Short routes: SLB/SS/MLB by front and package. Deep routes and Wheel: LCB; FS on Deep In/Post.                                                                                                            |
| `34` front                    | `FB`                                                                     | Dime: SS; other `34`: SILB                                                                                                                                                                                                                 |
| Non-`34` front                | `FB`                                                                     | Pro formation: MLB in Nickel, otherwise SS. Non-Pro: WLB in Nickel, otherwise MLB.                                                                                                                                                         |

**Formation breakdown:** assignments in this class often test the base front first, then personnel. Conditions do not always cover every combination, especially some `34` Nickel cases.

## Cover 4

These are the final answers in Regular, Nickel and Dime, after the shell rule and on-field substitution. Goal Line and every other exact answer are in `tests/coverage_rules.csv`.

| ----------------------------- | ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Defensive formation condition | Offensive player / formation                                             | Route behavior                                                                                                                                                                                                           |
| Any                           | `X(SE)`; `Z(FL)` in `131`; `T` in `221` or `230`                         | Screen/Flat/Out/Comeback: WLB in Regular, otherwise NB. Dig/Slant/Curl: MLB in `43`; `34`: SLB in Dime, otherwise SILB. Deep outside: RCB. Deep In/Post: FS.                                                             |
| Any                           | Other `Z(FL)` or `U`                                                     | Screen/Flat/Out/Comeback: MLB in `43` Nickel/Dime, otherwise SLB. Dig/Slant/Curl: MLB in `43`; `34`: SLB in Dime, otherwise SILB. Deep outside: LCB. Deep In/Post: SS.                                                   |
| Any                           | `R` in `014`, `104`, or `113`                                            | Screen/Flat/Out/Comeback: WLB in Regular, otherwise NB. Dig/Slant/Curl: MLB in `43`; `34`: SLB in Dime, otherwise SILB. Deep outside: RCB. Deep In/Post: FS.                                                             |
| Any                           | `R` in `005`, `014t`, `023`, `113t`, or `203`; or `S`                           | Screen/Flat/Out/Comeback: MLB in `43` Nickel/Dime, otherwise SLB. Dig/Slant/Curl: MLB in `43`; `34`: SLB in Dime, otherwise SILB. Deep outside: LCB. Deep In/Post: SS.                                                   |
| Any                           | `Y` in `014t`; `T` in `023`, `122`, or `131`                             | Screen/Flat/Out/Comeback: WLB in Regular, otherwise NB. Dig/Slant/Curl: MLB in `43`; `34`: SLB in Dime, otherwise SILB. Deep Out/Corner: RCB. All other deep routes: FS.                                                 |
| Any                           | `Y` in `014`, `113`, `122`, `221`, `113t`, `131`, `212`, `230`, or `023` | Screen/Flat/Out/Comeback: DB in Dime, MLB in `43` Nickel, otherwise SLB. Dig/Slant/Curl: `43`: WLB in Nickel, otherwise MLB; `34`: SLB in Dime, otherwise SILB. Deep Out/Corner: LCB. Deep In: FS. All other deep routes: SS. |
| Any                           | Weak `RB`                                                                | Screen/Flat/Out/Comeback: WLB in Regular, otherwise NB. Dig/Slant/Curl: MLB/WILB/WLB by front/personnel. Deep routes and Wheel: RCB; FS on Deep In/Post.                                                                     |
| Any                           | Non-Weak `RB`                                                            | Short routes: SLB/MLB/WLB/SILB/DB by front and package. Deep routes and Wheel: LCB; SS on Deep In/Post.                                                                                   |
| `43` front                    | `FB`                                                                     | WLB in Nickel; otherwise MLB                                                                                                                                                                                             |
| Non-`43` front                | `FB`                                                                     | Pro: SLB in Dime, otherwise SILB. Non-Pro: WILB in Regular, otherwise WLB.                                                                                                                                               |

**Formation breakdown:** the code branches on `43` versus non-`43` in most underneath assignments. `34` checks and Regular/Nickel/Dime checks further change linebacker or defensive-back choices.

## Press 1

The primary assignment is route-independent and follows the Man Coverage table. For `6 Deep In (13-18)` and `8 Post (19-26)`, the class also assigns FS as the double/help defender. In a `Press-1, Buzz` call, the MLB helps on short inside routes exactly as in `Cover-1, Buzz`.

| ----------------------------------------------------------- | ------------------------------------ | ---------------------------- | ------------- |
| Defensive formation condition                               | Offensive player / formation         | Primary defender             | Double / help |
| Same position and offensive-formation rules as Man Coverage | All supported routes                 | Same primary as Man Coverage | None          |
| Any                                                         | Any receiver running Deep In or Post | Unchanged                    | FS            |

The class comment calls this bump-and-run coverage, but its assignment method does not otherwise distinguish press technique by route.

## Press 2

The base primary mapping is similar to Man Coverage, with different treatment for `V` and the `Y`/`T` tight-end groups. Deep-outside routes add a safety assignment.

| -------------------------------- | ------------------------------------------------------------------------------------------------------- | --------------------------------- | ----------------------------------------------------------- | ----------------------------------- |
| Defensive formation condition    | Offensive player / formation                                                                            | Route                             | Primary                                                     | Double / help                       |
| Any                              | `X(SE)`; `Z(FL)` in `131`; `T` in `221` or `230`                                                        | Any                               | RCB                                                         | None                                |
| Any                              | Other `Z(FL)` or `U`                                                                                    | Any                               | LCB                                                         | None                                |
| Any                              | `R` in `014`, `104`, or `113`                                                                           | Any                               | NB                                                          | None                                |
| Any                              | `V`                                                                                                     | Any                               | MLB (`43`), SLB (otherwise)                                 | None except deep-outside help below |
| Any                              | `R` in `005`, `014t`, `023`, `113t`, or `203`                                                                  | Any                               | NB                                                          | None                                |
| Any                              | `S` in `005`, `014t`, `113t`, or `203`                                                                  | Any                               | DB                                                          | None                                |
| Any                              | `Y` in `014t`; or `T` in `023`, `122`, or `131`                                                         | Short outside                     | WLB                                                         | None                                |
| Any                              | Same `Y`/`T` group                                                                                      | Other routes                      | WLB in Regular/Nickel; otherwise MLB in `43`, WLB otherwise | None                                |
| Any                              | `Y` in the other listed formations                                                                      | Short outside                     | SLB                                                         | None                                |
| Regular or Nickel, `43` front    | Same `Y` group                                                                                          | Other routes                      | MLB                                                         | None                                |
| Regular or Nickel, `34` front    | Same `Y` group                                                                                          | Other routes                      | SILB                                                        | None                                |
| Other personnel, `43` front      | Same `Y` group                                                                                          | Other routes                      | MLB                                                         | None                                |
| Other personnel, non-`43` front  | Same `Y` group                                                                                          | Other routes                      | SLB                                                         | None                                |
| `43` front                       | `RB`                                                                                                    | Any                               | MLB                                                         | None                                |
| Non-`43` front, Weak offense     | `RB`                                                                                                    | Any                               | WILB                                                        | None                                |
| Non-`43` front, non-Weak offense | `RB`                                                                                                    | Any                               | SILB                                                        | None                                |
| Any                              | `FB`                                                                                                    | Any                               | SLB                                                         | None                                |
| Any                              | Deep outside / vertical route by the listed outside, `V`, selected `T`/`R` formations, or `Y` in `014t` | Deep Out, Corner, Fade, Deep Fade | Primary above, if assigned                                  | FS for listed groups; SS otherwise  |

The deep-outside help rule includes Wheel.

**Formation breakdown:** `43`/non-`43` controls RB and some TE assignments. Regular/Nickel versus other personnel changes the second `Y` group. Outside assignments otherwise do not depend on defensive package.

## Current Limitations to Keep in Mind

- A `None` primary means the code did not select a defender position; it is not the same as a defender being assigned to a zone.
- A double/help position is only returned as a position. It does not confirm that a player in that role is present or that the defense's actual call uses that responsibility.
- Several branches depend on precise offensive formation tokens and inconsistent spacing (for example `014 ` versus `014t`).
- Some assignments vary by game-log role mapping: `R`, `S`, and `V` represent the first, second, and third slot receivers; `Y`, `T`, and `U` represent the first, second, and third tight ends.
- The current tests mainly check that methods return tuples. They do not validate most position/route/formation combinations.

For exact branch-level behavior, see [`coverage_assignments.py`](coverage_assignments.py). The player-position resolution happens in [`game_service.py`](game_service.py).
