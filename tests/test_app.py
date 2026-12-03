import asyncio
from pathlib import Path

from textual.widgets import DataTable, Input

from ham_query_tui.app import HamQueryApp
from ham_query_tui.config import build_config
from support import write_fixture


def _plain(cell: object) -> str:
    plain = getattr(cell, "plain", None)
    return plain if isinstance(plain, str) else str(cell)


async def _wait_for(app: HamQueryApp, pilot: object, needle: str) -> None:
    for _ in range(60):
        if needle in app.status_text:
            return
        await pilot.pause(0.05)  # type: ignore[attr-defined]
    raise AssertionError(app.status_text)


def test_search_screen_shows_the_matching_license(tmp_path: Path):
    path = tmp_path / "licenses.sqlite"
    write_fixture(path)
    config = build_config(["--sqlite-path", str(path), "--call", "wd6bqx"], discover=False)

    async def scenario() -> None:
        app = HamQueryApp(config)
        async with app.run_test(size=(140, 40)) as pilot:
            await _wait_for(app, pilot, "Found 1 matching record")
            table = app.query_one(DataTable)
            assert table.row_count == 1
            row = table.get_row_at(0)
            assert _plain(row[0]) == "WD6BQX"
            assert _plain(row[1]) == "Arthur"
            assert _plain(row[2]) == "Aronsen"
            assert app.query_one("#call-sign", Input).value == "WD6BQX"

    asyncio.run(scenario())


def test_filter_narrows_the_rows_already_shown(tmp_path: Path):
    path = tmp_path / "licenses.sqlite"
    write_fixture(path)
    config = build_config(
        ["--sqlite-path", str(path), "--city", "Emmett", "--state", "ID"],
        discover=False,
    )

    async def scenario() -> None:
        app = HamQueryApp(config)
        async with app.run_test(size=(140, 40)) as pilot:
            await _wait_for(app, pilot, "Found 2 matching records")
            app.query_one("#filter", Input).focus()
            await pilot.press(*"jordan")
            await pilot.pause()
            assert app.query_one(DataTable).row_count == 1
            assert "Showing 1 of 2 records" in app.status_text

    asyncio.run(scenario())


def test_clear_empties_the_form(tmp_path: Path):
    path = tmp_path / "licenses.sqlite"
    write_fixture(path)
    config = build_config(["--sqlite-path", str(path), "--call", "KI7PSO"], discover=False)

    async def scenario() -> None:
        app = HamQueryApp(config)
        async with app.run_test(size=(140, 40)) as pilot:
            await _wait_for(app, pilot, "Found 1 matching record")
            await pilot.press("ctrl+r")
            await pilot.pause()
            assert app.query_one("#call-sign", Input).value == ""
            assert app.query_one(DataTable).row_count == 0
            assert app.has_searched is False

    asyncio.run(scenario())
