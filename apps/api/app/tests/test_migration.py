"""A database created by the first version must open without help, and lose nothing."""

import os

from app.db import init as db


async def test_a_database_from_the_first_version_opens():
    name = f"{os.environ['MONGODB_DB_NAME']}_old"
    old = db._client[name]
    try:
        await old.blocked_slots.insert_one({"date": "2026-01-01", "slot": "ALL"})
        await old.blocked_slots.create_index([("date", 1), ("slot", 1)])
        await old.sessions.create_index([("expires_at", 1)])
        for _ in range(2):  # every start runs it again
            await db._migrate(old)
            for model in db.DOCUMENT_MODELS:
                indexes = [i.document for i in getattr(model.Settings, "indexes", [])]
                if indexes and model.Settings.name in ("blocked_slots", "sessions"):
                    await old.command("createIndexes", model.Settings.name, indexes=[dict(i) for i in indexes])
        assert "date_slot" in await old.blocked_slots.index_information()
        assert await old.blocked_slots.count_documents({}) == 1
    finally:
        await db._client.drop_database(name)
