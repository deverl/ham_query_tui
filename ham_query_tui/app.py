"""The search screen."""

from __future__ import annotations

import subprocess
from pathlib import Path

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.content import Content
from textual.style import Style
from textual.widgets import Button, Checkbox, DataTable, Footer, Header, Input, Label, Static

from ham_query_tui.codes import LICENSE_STATUSES, OPERATOR_CLASSES, Code
from ham_query_tui.config import AppConfig
from ham_query_tui.database import DatabaseError, DatabaseInfo, LicenseDatabase
from ham_query_tui.links import license_url, site_title
from ham_query_tui.query import LicenseQuery
from ham_query_tui.records import (
    COLUMN_KEYS,
    COLUMN_LABELS,
    COLUMN_WIDTHS,
    LicenseRecord,
    copy_text,
    csv_text,
)
from ham_query_tui.system import copy_to_clipboard, open_url
from ham_query_tui.timing import result_summary, timing_label

SEARCH_FIELDS = ("call-sign", "first-name", "last-name", "city", "state")


class LabeledInput(Horizontal):
    """A one-line label and text field."""

    DEFAULT_CSS = """
    LabeledInput {
        height: 3;
        width: 1fr;
    }
    LabeledInput Label {
        width: 12;
        height: 3;
        content-align: right middle;
        padding-right: 1;
        text-style: bold;
    }
    LabeledInput Input {
        width: 1fr;
    }
    LabeledInput.narrow {
        width: 22;
        min-width: 22;
        max-width: 22;
    }
    """

    def __init__(
        self,
        label: str,
        input_id: str,
        placeholder: str = "",
        value: str = "",
        *,
        narrow: bool = False,
        max_length: int | None = None,
    ) -> None:
        super().__init__(classes="narrow" if narrow else "")
        self.field_label = label
        self.input_id = input_id
        self.placeholder = placeholder
        self.field_value = value
        self.max_length = max_length

    def compose(self) -> ComposeResult:
        yield Label(self.field_label)
        yield Input(
            value=self.field_value,
            placeholder=self.placeholder,
            id=self.input_id,
            max_length=self.max_length,
        )


class MarkedCheckbox(Checkbox):
    """A checkbox whose box is blank until it is turned on.

    Textual always draws an X and uses color to show the state. In a terminal
    without color, every box would look selected.
    """

    @property
    def _button(self) -> Content:
        button_style = self.get_visual_style("toggle--button")
        side_style = Style(
            foreground=button_style.background,
            background=self.background_colors[1],
        )
        return Content.assemble(
            (self.BUTTON_LEFT, side_style),
            ("X" if self.value else " ", button_style),
            (self.BUTTON_RIGHT, side_style),
        )


class ExportDialog(ModalScreen[str | None]):
    """Asks where to write the rows currently shown."""

    BINDINGS = [Binding("escape", "cancel", "Cancel", show=False)]
    DEFAULT_CSS = """
    ExportDialog {
        align: center middle;
    }
    #export-dialog {
        width: 72;
        height: auto;
        padding: 1 2;
        background: $panel;
        border: thick $primary;
    }
    #export-dialog Input {
        margin-top: 1;
    }
    #export-actions {
        height: 3;
        margin-top: 1;
    }
    #export-actions Button {
        margin-right: 1;
    }
    """

    def __init__(self, default_path: str) -> None:
        super().__init__()
        self.default_path = default_path

    def compose(self) -> ComposeResult:
        with Vertical(id="export-dialog"):
            yield Label("Export the rows currently shown")
            yield Input(value=self.default_path, id="export-path")
            with Horizontal(id="export-actions"):
                yield Button("Save", id="save", variant="primary")
                yield Button("Cancel", id="cancel")

    def on_mount(self) -> None:
        field = self.query_one(Input)
        field.focus()
        field.cursor_position = len(field.value)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "save":
            self.dismiss(self.query_one(Input).value.strip())
        else:
            self.dismiss(None)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self.dismiss(event.value.strip())

    def action_cancel(self) -> None:
        self.dismiss(None)


class HamQueryApp(App[None]):
    """Search call sign, name, city, and state. Connection settings stay in config."""

    ENABLE_COMMAND_PALETTE = False
    TITLE = "Ham Radio Lookup"
    BINDINGS = [
        Binding("ctrl+s", "search", "Search"),
        Binding("ctrl+p", "toggle_options", "Options"),
        Binding("ctrl+f", "focus_filter", "Filter"),
        Binding("ctrl+y", "copy_row", "Copy"),
        Binding("ctrl+e", "export", "Export"),
        Binding("ctrl+o", "open_license", "Open"),
        Binding("ctrl+r", "clear_form", "Clear"),
        Binding("ctrl+q", "quit", "Quit"),
    ]
    CSS = """
    .fields {
        height: 3;
        padding: 0 1;
    }
    #option-summary {
        height: 1;
        padding: 0 1;
        color: $text-muted;
    }
    #actions {
        height: 3;
        padding: 0 1;
    }
    #actions Button {
        margin-right: 1;
    }
    #options {
        display: none;
        height: auto;
        padding: 0 1 1 1;
    }
    #options.-open {
        display: block;
    }
    #options Label.section {
        height: 1;
        text-style: bold;
        margin-top: 1;
    }
    .checks {
        layout: grid;
        grid-gutter: 0 1;
        height: auto;
    }
    #status-checks {
        grid-size: 2 4;
        height: 4;
    }
    #class-checks {
        grid-size: 2 3;
        height: 3;
    }
    .checks Checkbox {
        width: 100%;
        height: 1;
        margin: 0;
    }
    #title-case {
        height: 1;
        width: auto;
        margin-top: 1;
    }
    #hint {
        height: 2;
        color: $text-muted;
    }
    #filter-row {
        height: 3;
        padding: 0 1;
    }
    #filter-row Label {
        width: 12;
        height: 3;
        content-align: right middle;
        padding-right: 1;
        text-style: bold;
    }
    #filter {
        width: 1fr;
    }
    #results {
        height: 1fr;
    }
    #status {
        height: 1;
        padding: 0 1;
        color: $text-muted;
    }
    #status.error {
        color: $error;
        text-style: bold;
    }
    """

    def __init__(self, config: AppConfig, database: LicenseDatabase | None = None) -> None:
        super().__init__()
        self.config = config
        self.database = database or LicenseDatabase(config)
        self.records: list[LicenseRecord] = []
        self.shown: list[LicenseRecord] = []
        self.database_info: DatabaseInfo | None = None
        self.status_text = ""
        self.filter_text = ""
        self.sort_key: str | None = None
        self.sort_reverse = False
        self.seconds: float | None = None
        self.generation = 0
        self.has_searched = False
        self.had_criteria = False
        self.is_searching = False
        self.error_text: str | None = None
        self._suppress_filter = False

    def compose(self) -> ComposeResult:
        config = self.config
        yield Header()
        with Horizontal(classes="fields"):
            yield LabeledInput("Call Sign", "call-sign", "Exact", config.call_sign.upper())
            yield LabeledInput("First Name", "first-name", "Starts with", config.first_name)
            yield LabeledInput("Last Name", "last-name", "Starts with", config.last_name)
        with Horizontal(classes="fields"):
            yield LabeledInput("City", "city", "Starts with", config.city)
            yield LabeledInput(
                "State",
                "state",
                "ID",
                config.state.upper(),
                narrow=True,
                max_length=2,
            )
        yield Static(id="option-summary")
        with Horizontal(id="actions"):
            yield Button("Search", id="search", variant="primary")
            yield Button("Clear", id="clear")
            yield Button("Copy", id="copy")
            yield Button("Export", id="export")
            yield Button(f"Open at {site_title(config.license_site)}", id="open")
        with Vertical(id="options"):
            yield Label("License Status", classes="section")
            with Horizontal(id="status-checks", classes="checks"):
                for item in LICENSE_STATUSES:
                    yield MarkedCheckbox(
                        f"{item.code}  {item.title}",
                        value=item.code in config.statuses,
                        id=f"status-{item.code}",
                        compact=True,
                    )
            yield Label("Operator Class", classes="section")
            with Horizontal(id="class-checks", classes="checks"):
                for item in OPERATOR_CLASSES:
                    yield MarkedCheckbox(
                        f"{item.code}  {item.title}",
                        value=item.code in config.classes,
                        id=f"class-{item.code}",
                        compact=True,
                    )
            yield MarkedCheckbox(
                "Apply Title Case",
                value=config.title_case,
                id="title-case",
                compact=True,
            )
            yield Static(
                "Call sign and state are exact. Name and city match from the start. "
                "No boxes checked means every status or class.",
                id="hint",
            )
        with Horizontal(id="filter-row"):
            yield Label("Filter")
            yield Input(placeholder="Narrow the rows already shown", id="filter")
        yield DataTable(
            id="results",
            cursor_type="row",
            zebra_stripes=True,
            fixed_columns=1,
            show_row_labels=False,
        )
        yield Static(id="status")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        for key in COLUMN_KEYS:
            table.add_column(COLUMN_LABELS[key], key=key, width=COLUMN_WIDTHS[key])
        self.sub_title = self.config.location_label
        self._refresh_summary()
        if self.current_query().has_criteria:
            self.action_search()
        else:
            self._set_status("Checking the license database…")
        self.describe_worker()
        self.query_one("#call-sign", Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        action = {
            "search": self.action_search,
            "clear": self.action_clear_form,
            "copy": self.action_copy_row,
            "export": self.action_export,
            "open": self.action_open_license,
        }.get(event.button.id or "")
        if action is not None:
            action()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id in SEARCH_FIELDS:
            self.action_search()
        elif event.input.id == "filter" and self.shown:
            self.query_one(DataTable).focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id in {"call-sign", "state"}:
            upper = event.value.upper()
            if event.value != upper:
                event.input.value = upper
                return
        if event.input.id == "filter" and not self._suppress_filter:
            self.filter_text = event.value
            self.refill()

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        del event
        self._refresh_summary()

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        key = str(event.column_key.value)
        if key not in COLUMN_LABELS:
            return
        if self.sort_key == key:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_key = key
            self.sort_reverse = False
        self.refill()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if not 0 <= event.cursor_row < len(self.shown):
            return
        record = self.shown[event.cursor_row]
        self.query_one("#call-sign", Input).value = record.call_sign
        for field_id in ("#first-name", "#last-name", "#city", "#state"):
            self.query_one(field_id, Input).value = ""
        self.action_search()

    def action_search(self) -> None:
        query = self.current_query()
        self.generation += 1
        token = self.generation
        self.has_searched = True
        self.error_text = None
        self.sort_key = None
        self.sort_reverse = False
        self._suppress_filter = True
        self.filter_text = ""
        filter_field = self.query_one("#filter", Input)
        filter_field.value = ""
        self._suppress_filter = False
        if not query.has_criteria:
            self.had_criteria = False
            self.is_searching = False
            self.records = []
            self.seconds = None
            self.query_one("#search", Button).disabled = False
            self.refill()
            self._set_status("Enter a call sign, name, city, or state.")
            return
        self.had_criteria = True
        self.is_searching = True
        self.query_one("#search", Button).disabled = True
        self._set_status("Searching…")
        self.search_worker(token, query)

    def action_clear_form(self) -> None:
        self.generation += 1
        self.is_searching = False
        self.has_searched = False
        self.had_criteria = False
        self.error_text = None
        self.records = []
        self.seconds = None
        self.sort_key = None
        self.sort_reverse = False
        self.query_one("#search", Button).disabled = False
        self._set_field("#call-sign", "")
        self._set_field("#first-name", "")
        self._set_field("#last-name", "")
        self._set_field("#city", "")
        self._set_field("#state", "")
        self._suppress_filter = True
        self.filter_text = ""
        self.query_one("#filter", Input).value = ""
        self._suppress_filter = False
        for item in LICENSE_STATUSES:
            self.query_one(f"#status-{item.code}", Checkbox).value = item.code in self.config.statuses
        for item in OPERATOR_CLASSES:
            self.query_one(f"#class-{item.code}", Checkbox).value = item.code in self.config.classes
        self.query_one("#title-case", Checkbox).value = self.config.title_case
        self.refill()
        self._refresh_summary()
        if self.database_info is not None:
            self._set_status(self.database_info.idle_message(), error=self.database_info.missing)
        else:
            self._set_status("Checking the license database…")
        self.query_one("#call-sign", Input).focus()

    def action_toggle_options(self) -> None:
        self.query_one("#options").toggle_class("-open")

    def action_focus_filter(self) -> None:
        self.query_one("#filter", Input).focus()

    def action_copy_row(self) -> None:
        record = self.highlighted()
        if record is None:
            self.notify("Select a row first.")
            return
        try:
            copy_to_clipboard(copy_text([record]))
        except (OSError, subprocess.CalledProcessError) as exc:
            self.notify(str(exc), severity="error")
            return
        self.notify(f"Copied {record.call_sign}.")

    def action_export(self) -> None:
        rows = list(self.shown)
        if not rows:
            self.notify("There are no rows to export.")
            return
        default = str(Path.cwd() / "Ham Radio Lookup.csv")

        def done(path: str | None) -> None:
            if not path:
                return
            destination = Path(path).expanduser()
            try:
                destination.write_text(csv_text(rows), encoding="utf-8")
            except OSError as exc:
                self.notify(f"Could not export: {exc.strerror or exc}", severity="error")
                return
            noun = "row" if len(rows) == 1 else "rows"
            self.notify(f"Exported {len(rows)} {noun} to {destination}")

        self.push_screen(ExportDialog(default), done)

    def action_open_license(self) -> None:
        record = self.highlighted()
        if record is None:
            self.notify("Select a row first.")
            return
        url = license_url(self.config.license_site, record.call_sign, record.system_id)
        if url is None:
            if self.config.license_site == "fcc":
                self.notify("This license has no FCC system ID to open.")
            else:
                self.notify("This call sign cannot be opened.")
            return
        try:
            open_url(url)
        except (OSError, subprocess.CalledProcessError) as exc:
            self.notify(str(exc), severity="error")

    @work(exclusive=True, thread=True, group="search", exit_on_error=False)
    def search_worker(self, token: int, query: LicenseQuery) -> None:
        import time

        started = time.perf_counter()
        try:
            records = self.database.search(query)
        except Exception as exc:
            message = str(exc) or "The search failed."
            self.call_from_thread(self.finish_search, token, None, None, message)
            return
        self.call_from_thread(self.finish_search, token, records, time.perf_counter() - started, None)

    @work(thread=True, group="describe", exit_on_error=False)
    def describe_worker(self) -> None:
        try:
            info = self.database.describe()
        except Exception as exc:
            self.call_from_thread(self.apply_database_info, None, str(exc) or "Could not read the database.")
            return
        self.call_from_thread(self.apply_database_info, info, None)

    def finish_search(
        self,
        token: int,
        records: list[LicenseRecord] | None,
        elapsed: float | None,
        error: str | None,
    ) -> None:
        if token != self.generation:
            return
        self.is_searching = False
        self.query_one("#search", Button).disabled = False
        self.seconds = elapsed
        self.error_text = error
        self.records = [] if records is None else records
        self.refill()

    def apply_database_info(self, info: DatabaseInfo | None, error: str | None) -> None:
        if info is not None:
            self.database_info = info
        if self.has_searched or self.is_searching:
            return
        if error:
            self._set_status(error, error=True)
        elif info is not None:
            self._set_status(info.idle_message(), error=info.missing)

    def current_query(self) -> LicenseQuery:
        return LicenseQuery(
            call_sign=self.query_one("#call-sign", Input).value,
            first_name=self.query_one("#first-name", Input).value,
            last_name=self.query_one("#last-name", Input).value,
            city=self.query_one("#city", Input).value,
            state=self.query_one("#state", Input).value,
            statuses=self._checked(LICENSE_STATUSES, "status"),
            classes=self._checked(OPERATOR_CLASSES, "class"),
            title_case=self.query_one("#title-case", Checkbox).value,
        )

    def highlighted(self) -> LicenseRecord | None:
        table = self.query_one(DataTable)
        if not self.shown or table.row_count == 0:
            return None
        row = table.cursor_row
        if not 0 <= row < len(self.shown):
            return None
        return self.shown[row]

    def refill(self) -> None:
        self.shown = self._visible_records()
        table = self.query_one(DataTable)
        previous = table.cursor_row if table.row_count else 0
        table.clear()
        if self.shown:
            table.add_rows(record.cells() for record in self.shown)
            table.move_cursor(row=min(previous, len(self.shown) - 1))
        self._show_summary()

    def _visible_records(self) -> list[LicenseRecord]:
        needle = self.filter_text.strip()
        rows = [record for record in self.records if record.matches(needle)]
        if self.sort_key:
            key = self.sort_key
            rows.sort(key=lambda record: record.sort_value(key).casefold(), reverse=self.sort_reverse)
        return rows

    def _show_summary(self) -> None:
        if self.is_searching:
            self._set_status("Searching…")
            return
        if self.error_text and not self.records:
            self._set_status(self.error_text, error=True)
            return
        if not self.has_searched:
            return
        if not self.had_criteria:
            self._set_status("Enter a call sign, name, city, or state.")
            return
        total = len(self.records)
        shown = len(self.shown)
        if total == 0:
            timing = f" in {timing_label(self.seconds)}" if self.seconds is not None else ""
            self._set_status(f"No licenses matched this search{timing}.")
            return
        text = result_summary(
            total=total,
            shown=shown,
            seconds=self.seconds,
            filtered=bool(self.filter_text.strip()),
        )
        if text and self.sort_key:
            direction = "descending" if self.sort_reverse else "ascending"
            text = f"{text} · sorted by {COLUMN_LABELS[self.sort_key]} {direction}"
        self._set_status(text or "")

    def _refresh_summary(self) -> None:
        self.query_one("#option-summary", Static).update(option_summary(self.current_query()))

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_text = message
        widget = self.query_one("#status", Static)
        widget.set_class(error, "error")
        widget.update(message)

    def _set_field(self, selector: str, value: str) -> None:
        self.query_one(selector, Input).value = value

    def _checked(self, catalog: tuple[Code, ...], prefix: str) -> frozenset[str]:
        return frozenset(
            item.code
            for item in catalog
            if self.query_one(f"#{prefix}-{item.code}", Checkbox).value
        )


def option_summary(query: LicenseQuery) -> str:
    case = "title case" if query.title_case else "original capitalization"
    return (
        f"{_choice_summary(query.statuses, LICENSE_STATUSES, 'status', 'statuses')} · "
        f"{_choice_summary(query.classes, OPERATOR_CLASSES, 'class', 'classes')} · "
        f"{case}"
    )


def _choice_summary(
    selected: frozenset[str],
    catalog: tuple[Code, ...],
    singular: str,
    plural: str,
) -> str:
    codes = {item.code for item in catalog}
    if not selected:
        return f"every {singular}"
    if selected == codes:
        return f"all {plural}"
    return ", ".join(item.title for item in catalog if item.code in selected)

