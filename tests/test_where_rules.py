"""
Regression tests for IFC4 EXPRESS WHERE-rule conformance.

The default ifcopenshell validation profile (express_rules=False) does not run the
EXPRESS WHERE rules, so two spec violations survived it undetected: wall bodies
carrying a baked opening boolean were labelled RepresentationType='SweptSolid'
(the WHERE rule requires 'CSG' for an IfcBooleanResult), and the single
IfcOwnerHistory had ChangeAction=ADDED with no LastModifiedDate. These tests
validate at the FULL profile (express_rules=True) so a reappearance fails CI, and
pin the specific fixes.
"""
import ifcopenshell
import ifcopenshell.validate

from aec_ifc_export import export_ifc


def _full_errors(path):
    """Error-level statements under the full EXPRESS WHERE-rule suite.

    ifcopenshell logs every issue via logger.error(...), so statements carry
    level == 'error' (lowercase). The capital-'Error' filter used elsewhere never
    matched, which is how these violations went unnoticed.
    """
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(str(path), logger, express_rules=True)
    return [s for s in logger.statements if s.get("level") == "error"]


def test_walls_and_openings_pass_full_express_validation(sample_walls, sample_openings, tmp_path):
    out = tmp_path / "walls.ifc"
    export_ifc(sample_walls, openings=sample_openings, out_path=str(out))
    errors = _full_errors(out)
    assert errors == [], f"WHERE-rule errors: {[e.get('message', '')[:80] for e in errors]}"


def test_walls_and_framing_pass_full_express_validation(
    sample_walls, sample_framing, sample_panels, tmp_path
):
    out = tmp_path / "framing.ifc"
    export_ifc(sample_walls, framing=sample_framing, panels=sample_panels, out_path=str(out))
    errors = _full_errors(out)
    assert errors == [], f"WHERE-rule errors: {[e.get('message', '')[:80] for e in errors]}"


def test_wall_with_opening_is_csg_and_plain_wall_stays_sweptsolid(
    sample_walls, sample_openings, tmp_path
):
    """The RepresentationType label is chosen per representation, not globally."""
    out = tmp_path / "walls.ifc"
    export_ifc(sample_walls, openings=sample_openings, out_path=str(out))
    model = ifcopenshell.open(str(out))

    labels = {}
    for rep in model.by_type("IfcShapeRepresentation"):
        has_boolean = any(item.is_a("IfcBooleanResult") for item in rep.Items)
        labels.setdefault(rep.RepresentationType, set()).add(has_boolean)

    # Every boolean-bodied representation must be CSG; no SweptSolid may hold a boolean.
    assert labels.get("CSG"), "expected a CSG representation (the wall with an opening)"
    assert labels["CSG"] == {True}, "CSG must be used only for boolean-result bodies"
    assert True not in labels.get("SweptSolid", set()), "SweptSolid must not hold a boolean"


def test_owner_history_has_last_modified_date(sample_walls, sample_openings, tmp_path):
    out = tmp_path / "walls.ifc"
    export_ifc(sample_walls, openings=sample_openings, out_path=str(out))
    model = ifcopenshell.open(str(out))

    histories = model.by_type("IfcOwnerHistory")
    assert len(histories) == 1, "expected exactly one shared owner history"
    oh = histories[0]
    assert oh.ChangeAction == "ADDED"
    assert oh.LastModifiedDate is not None, "ADDED change action requires a LastModifiedDate"
