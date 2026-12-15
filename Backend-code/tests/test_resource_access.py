import unittest

from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from resource_access import (
    authority_assignment_filter,
    authority_report_filter,
    citizen_complaint_filter,
)


Base = declarative_base()


class ProcessedEmailRecord(Base):
    __tablename__ = "processed_email_records"
    id = Column(Integer, primary_key=True)
    authority_id = Column(Integer, nullable=True)
    authority_name = Column(String(100), nullable=False)


class ComplaintRecord(Base):
    __tablename__ = "complaint_records"
    id = Column(Integer, primary_key=True)
    from_user = Column(String(100), nullable=False)


class ReportRecord(Base):
    __tablename__ = "report_records"
    id = Column(Integer, primary_key=True)
    authority_id = Column(Integer, nullable=False)


class ResourceOwnershipTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        self.session = sessionmaker(bind=engine)()

    def tearDown(self):
        self.session.close()

    def test_authority_id_scope_does_not_include_other_authorities(self):
        self.session.add_all([
            ProcessedEmailRecord(id=1, authority_id=10, authority_name="Police"),
            ProcessedEmailRecord(id=2, authority_id=20, authority_name="Police"),
        ])
        self.session.commit()

        rows = self.session.query(ProcessedEmailRecord).filter(
            authority_assignment_filter(
                ProcessedEmailRecord, 10, "Police", allow_legacy_name=False
            )
        ).all()
        self.assertEqual([row.id for row in rows], [1])

    def test_unique_legacy_authority_name_can_be_migrated_safely(self):
        self.session.add_all([
            ProcessedEmailRecord(id=1, authority_id=10, authority_name="Police"),
            ProcessedEmailRecord(id=2, authority_id=None, authority_name="Police"),
            ProcessedEmailRecord(id=3, authority_id=20, authority_name="Police"),
        ])
        self.session.commit()

        rows = self.session.query(ProcessedEmailRecord).filter(
            authority_assignment_filter(
                ProcessedEmailRecord, 10, "Police", allow_legacy_name=True
            )
        ).all()
        self.assertEqual({row.id for row in rows}, {1, 2})
        self.assertNotIn(3, {row.id for row in rows})

    def test_citizen_complaints_are_scoped_by_authenticated_username(self):
        self.session.add_all([
            ComplaintRecord(id=1, from_user="alice"),
            ComplaintRecord(id=2, from_user="bob"),
        ])
        self.session.commit()

        rows = self.session.query(ComplaintRecord).filter(
            citizen_complaint_filter(ComplaintRecord, "alice")
        ).all()
        self.assertEqual([row.id for row in rows], [1])

    def test_evidence_reports_are_scoped_by_authority_id(self):
        self.session.add_all([
            ReportRecord(id=1, authority_id=10),
            ReportRecord(id=2, authority_id=20),
        ])
        self.session.commit()

        rows = self.session.query(ReportRecord).filter(
            authority_report_filter(ReportRecord, 10)
        ).all()
        self.assertEqual([row.id for row in rows], [1])


if __name__ == "__main__":
    unittest.main()
