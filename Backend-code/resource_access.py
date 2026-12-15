"""Reusable SQLAlchemy filters for resource-level authorization."""
from sqlalchemy import and_, or_


def authority_assignment_filter(model, authority_id, authority_name, allow_legacy_name=False):
    """Match rows assigned to an authority ID, with safe unique-name legacy fallback."""
    conditions = [model.authority_id == authority_id]
    if allow_legacy_name:
        conditions.append(
            and_(
                model.authority_id.is_(None),
                model.authority_name == authority_name,
            )
        )
    return or_(*conditions)


def citizen_complaint_filter(model, username):
    """Scope citizen complaints to the authenticated account username."""
    return model.from_user == username


def authority_report_filter(model, authority_id):
    """Scope evidence reports to the authority that created them."""
    return model.authority_id == authority_id
