# ADR-009: EXPRESS WHERE-rule conformance (CSG label + owner-history date)

**Status:** Accepted (2026-07-21)

## Context

Stage 2 of the persistence work found that `ifcopenshell.validate`'s default
profile (`express_rules=False`) does not run the IFC4 EXPRESS WHERE rules. Under
the full profile (`express_rules=True`), the exported models carry error-level
violations that the default profile, and therefore every existing validity test,
never surfaced. On the portfolio case-study plan (`plan-008557`) there were 13:

1. **12 x `IfcShapeRepresentation` type mismatch.** ADR-008 bakes each opening as
   an `IfcBooleanResult` (DIFFERENCE) into the wall body. The representation was
   still labelled `RepresentationType='SweptSolid'` (the `add_wall_representation`
   default). The WHERE rule `IfcShapeRepresentationTypes` requires a `SweptSolid`
   representation's items to be swept-area solids; an `IfcBooleanResult` is not one.
2. **1 x `IfcOwnerHistory`.** The single owner history had `ChangeAction=.ADDED.`
   with no `LastModifiedDate`. The owner-history WHERE rule (`CorrectChangeAction`)
   requires a `LastModifiedDate` for that change action.

The geometry was correct throughout (the files open and render correctly); these
are conformance-label defects, not geometry defects, which is why the geometry
tests never caught them.

## Decision

### 1. Label the boolean-bodied wall representations `CSG`, per representation

In `walls.py`, after `add_boolean` replaces the body item with an
`IfcBooleanResult`, set that representation's `RepresentationType = "CSG"`. Walls
with no openings are untouched and keep the correct `SweptSolid` default.

**Why `CSG` and not `Clipping`.** The `IfcShapeRepresentationTypes` WHERE rule
admits, for `'CSG'`, items of type `IfcCsgSolid`, `IfcBooleanResult`, or
`IfcCsgPrimitive3D`; for `'Clipping'` it admits **only** `IfcBooleanClippingResult`.
The cut-out we subtract (`openings.py` `wall_local_cutout`) is an
`IfcExtrudedAreaSolid` (a rectangular box), not an `IfcHalfSpaceSolid`, so
`add_boolean` produces a plain `IfcBooleanResult` (confirmed in the output:
`IfcBooleanResult(.DIFFERENCE.,#wall,#cutout)`), not the `Clipping` subtype.
`'Clipping'` is defined for boolean results built from half-space clipping; this
is the general solid-minus-solid case, which is `'CSG'`. Labelling it `'Clipping'`
would itself fail the WHERE rule, because the item is not an
`IfcBooleanClippingResult`.

The label is chosen **per representation**, not globally: relabelling every
representation to `CSG` would make the check pass while mislabelling the hundreds
of genuine swept-solid member and wall bodies. A regression test
(`test_where_rules.py`) pins that only boolean-bodied representations are `CSG` and
no `SweptSolid` representation holds a boolean.

### 2. Set `LastModifiedDate` on the owner history

In `_setup.py`, set `LastModifiedDate` (and `LastModifyingUser` /
`LastModifyingApplication`, for internal consistency) to the creation values.
`CreationDate` was already `int(time.time())`, a wall-clock timestamp, so mirroring
it into `LastModifiedDate` introduces **no new nondeterminism** and does not create
any new entities. The JSON pipeline artifacts and `summary.json` contain no
owner-history data, so the Stage 1 byte-stable locks are unaffected; the IFC
structural signature is entity-count based, and no entities were added, so it is
unaffected in structure (only its full-profile `error_count` drops from 13 to 0).

## Result

`pipeline-000`, `plan-008557`, and `plan-016374` all validate with **0 errors under
the full EXPRESS WHERE-rule suite** (`express_rules=True`), up from 4, 13, and 9
respectively.

## Rejected alternatives

- **Label everything `CSG`** to make validation pass: rejected. It mislabels every
  genuine swept-solid body and hides the real distinction the WHERE rule enforces.
- **Rebuild openings as half-space clipping and use `Clipping`**: rejected. It is a
  larger geometry change for no benefit; the cut is a bounded box, which is a solid
  difference (`CSG`), not a half-space clip.
- **Change `ChangeAction` to `NOCHANGE`/`NOTDEFINED`** to satisfy the owner-history
  rule without a date: rejected. `ADDED` is semantically correct for freshly
  authored entities; the fix is to add the required date, not to weaken the truth.
- **Validate only at the default profile** and leave the WHERE-rule errors: rejected.
  The portfolio claims "0 IFC validation errors"; a reviewer running full validation
  would see 13. The claim should be true under strict conformance.
