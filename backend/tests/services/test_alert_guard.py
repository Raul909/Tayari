"""The same warning goes out once, and a warning that failed may be tried again."""

import asyncio
import unittest
from datetime import timedelta
from unittest import mock

from sqlalchemy import update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.models.db_models import AlertORM
from app.models.schemas import AlertRequest, RiskLevel
from app.services import alert_guard
from app.services.alert_guard import AlreadyAlerted, Earlier

PHONE = "+252610000001"
REQUEST = AlertRequest(basin_id="shabelle", phone_numbers=[PHONE])


class AlertGuardTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # One connection, because a database in memory lives as long as its connection.
        engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.addAsyncCleanup(engine.dispose)
        self.sessions = async_sessionmaker(engine, expire_on_commit=False)
        for name, value in (("SessionLocal", self.sessions), ("_last_sent", {})):
            patch = mock.patch.object(alert_guard, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    async def reserve(self):
        async with self.sessions() as session:
            return await alert_guard.reserve(session, "shabelle", REQUEST)

    async def test_two_requests_at_once_send_one_alert(self):
        results = await asyncio.gather(self.reserve(), self.reserve(), return_exceptions=True)
        refused = [r for r in results if isinstance(r, AlreadyAlerted)]
        self.assertEqual([r.earlier for r in refused], [Earlier.BEING_SENT])

    async def test_an_alert_that_went_out_is_not_repeated_for_twelve_hours(self):
        alert_id = await self.reserve()
        await alert_guard.record(alert_id, RiskLevel.HIGH, "Move to high ground")
        with self.assertRaises(AlreadyAlerted) as refusal:
            await self.reserve()
        self.assertEqual(refusal.exception.earlier, Earlier.SENT)

        async with self.sessions() as session:
            sent_at = (await session.get(AlertORM, alert_id)).sent_at
            await session.execute(update(AlertORM).values(
                sent_at=sent_at - alert_guard.REPEAT_AFTER - timedelta(minutes=1)
            ))
            await session.commit()
        self.assertNotEqual(await self.reserve(), alert_id)

    async def test_an_alert_that_failed_may_be_tried_again(self):
        await alert_guard.release(await self.reserve())
        await self.reserve()

    async def test_a_phone_waits_five_minutes_even_without_a_database(self):
        self.assertIsNone(alert_guard.cooldown_message([PHONE]))
        alert_guard.start_cooldown([PHONE])
        self.assertIn(PHONE, alert_guard.cooldown_message([PHONE, "+252610000002"]))
        with self.assertRaises(ConnectionError):
            await alert_guard.reserve(None, "shabelle", REQUEST)
