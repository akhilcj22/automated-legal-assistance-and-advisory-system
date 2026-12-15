"""Lightweight standalone worker for complaint notification delivery.

This module intentionally does not import app.py, so scheduled delivery does
not initialize the legal NLP models or Flask application.
"""
import os
from datetime import datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import MetaData, Table, and_, create_engine, select, update

from notification_outbox import retry_delay, retry_state


def create_worker_engine():
    load_dotenv(Path(__file__).resolve().parent / ".env")
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return create_engine(database_url, pool_pre_ping=True)
    database_path = Path(__file__).resolve().parent / "instance" / "app.db"
    return create_engine(f"sqlite:///{database_path}", pool_pre_ping=True)


def process_notification_outbox(engine, gmail, batch_size=25, max_attempts=5):
    metadata = MetaData()
    outbox = Table("notification_outbox", metadata, autoload_with=engine)
    resolved = Table("resolved_complaint", metadata, autoload_with=engine)
    now = datetime.utcnow()
    stale_lock = now - timedelta(minutes=10)

    with engine.begin() as connection:
        # Recover abandoned work; exhausted events become terminal.
        connection.execute(
            update(outbox)
            .where(and_(
                outbox.c.status == "processing",
                outbox.c.locked_at < stale_lock,
                outbox.c.attempts >= max_attempts,
            ))
            .values(status="failed", locked_at=None, last_error="WorkerLeaseExpired")
        )
        connection.execute(
            update(outbox)
            .where(and_(
                outbox.c.status == "processing",
                outbox.c.locked_at < stale_lock,
                outbox.c.attempts < max_attempts,
            ))
            .values(status="pending", locked_at=None)
        )
        event_ids = connection.execute(
            select(outbox.c.id)
            .where(and_(
                outbox.c.status == "pending",
                outbox.c.next_attempt_at <= now,
            ))
            .order_by(outbox.c.created_at.asc())
            .limit(max(1, min(int(batch_size), 100)))
        ).scalars().all()

    sent = retried = permanently_failed = 0
    sender = os.getenv("NOTIFICATION_SENDER", os.getenv("PASSWORD_RESET_SENDER", "alaas072424@gmail.com"))

    for event_id in event_ids:
        claim_time = datetime.utcnow()
        with engine.begin() as connection:
            claimed = connection.execute(
                update(outbox)
                .where(and_(
                    outbox.c.id == event_id,
                    outbox.c.status == "pending",
                    outbox.c.next_attempt_at <= claim_time,
                ))
                .values(
                    status="processing",
                    locked_at=claim_time,
                    attempts=outbox.c.attempts + 1,
                )
            )
            if claimed.rowcount != 1:
                continue
            event = connection.execute(
                select(outbox).where(outbox.c.id == event_id)
            ).mappings().one()

        try:
            gmail.send_message(
                to=event["recipient_email"],
                sender=sender,
                subject=event["subject"],
                msg_plain=event["body"],
            )
        except Exception as exc:
            attempts = event["attempts"]
            status = retry_state(attempts, max_attempts)
            with engine.begin() as connection:
                connection.execute(
                    update(outbox)
                    .where(outbox.c.id == event_id)
                    .values(
                        status=status,
                        next_attempt_at=datetime.utcnow() + retry_delay(attempts),
                        locked_at=None,
                        last_error=type(exc).__name__[:100],
                    )
                )
            if status == "failed":
                permanently_failed += 1
            else:
                retried += 1
            continue

        with engine.begin() as connection:
            connection.execute(
                update(outbox)
                .where(outbox.c.id == event_id)
                .values(
                    status="sent",
                    sent_at=datetime.utcnow(),
                    locked_at=None,
                    last_error=None,
                )
            )
            connection.execute(
                update(resolved)
                .where(and_(
                    resolved.c.id == event["id"].replace("complaint-resolved:", ""),
                    resolved.c.status == "resolved",
                ))
                .values(status="notified")
            )
        sent += 1

    return {
        "claimed": len(event_ids),
        "sent": sent,
        "retried": retried,
        "permanently_failed": permanently_failed,
    }
