from ham_query_tui.links import license_url
from ham_query_tui.records import LicenseRecord, copy_text, csv_text
from ham_query_tui.timing import result_summary, timing_label
from ham_query_tui.titlecase import apply_title_case


def _sample() -> LicenseRecord:
    return LicenseRecord(
        call_sign="WD6BQX",
        first_name="Arthur",
        last_name="Aronsen",
        street_address="1501 Jordan Ln",
        city="Emmett",
        state="ID",
        zip="83617",
        operator_class="G",
        license_status="A",
        frn="0002436145",
        region_code="7",
        dmr_id="",
        system_id="1001",
    )


def test_title_case_matches_the_mac_app():
    assert apply_title_case("ARTHUR") == "Arthur"
    assert apply_title_case("ARONSEN") == "Aronsen"
    assert apply_title_case("1501 Jordan Ln") == "1501 Jordan Ln"
    assert apply_title_case("9734 BILL BURNS RD") == "9734 Bill Burns Rd"
    assert apply_title_case("1033 S CHEROKEE AVE") == "1033 S Cherokee Ave"
    assert apply_title_case("PO BOX 12") == "PO Box 12"
    assert apply_title_case("EMMETT") == "Emmett"
    assert apply_title_case("THE END OF THE ROAD") == "The End of the Road"
    assert apply_title_case("O'BRIEN") == "O'Brien"


def test_filter_matches_any_column_and_the_spelled_out_class():
    record = _sample()
    assert record.matches("jordan")
    assert record.matches("GENERAL")
    assert record.matches("83617")
    assert record.matches("active")
    assert not record.matches("boise")
    assert "General" in record.columns()
    assert "Active" in record.columns()


def test_copy_and_csv_use_the_full_names():
    text = copy_text([_sample()])
    assert text.startswith("Call Sign\tFirst Name\t")
    assert "\tGeneral\tActive\t" in text
    csv = csv_text([_sample()])
    assert csv.startswith("Call Sign,First Name,")
    assert "General,Active," in csv
    assert csv.endswith("\n")


def test_csv_quotes_commas():
    record = _sample()
    quoted = LicenseRecord(
        call_sign=record.call_sign,
        first_name=record.first_name,
        last_name='Smith, "Jr"',
        street_address=record.street_address,
        city=record.city,
        state=record.state,
        zip=record.zip,
        operator_class=record.operator_class,
        license_status=record.license_status,
        frn=record.frn,
        region_code=record.region_code,
        dmr_id=record.dmr_id,
        system_id=record.system_id,
    )
    assert '"Smith, ""Jr"""' in csv_text([quoted])


def test_status_line_includes_query_time():
    assert timing_label(1) == "1 second"
    assert timing_label(10) == "10 seconds"
    assert timing_label(0.0004) == "< 1 ms"
    assert result_summary(total=1, shown=1, seconds=0.048, filtered=False) == (
        "Found 1 matching record in 48 ms"
    )
    assert result_summary(total=3, shown=3, seconds=1.24, filtered=False) == (
        "Found 3 matching records in 1.2 seconds"
    )
    assert result_summary(total=3, shown=1, seconds=1.24, filtered=True) == (
        "Showing 1 of 3 records in 1.2 seconds"
    )


def test_license_link_builds_the_chosen_page():
    assert license_url("qrz", " w1aw ", "780866") == "https://www.qrz.com/db/W1AW"
    assert license_url("radioid", "W1AW", "780866") == (
        "https://radioid.net/database/search?callsign=W1AW"
    )
    assert license_url("fcc", "W1AW", " 780866 ") == (
        "https://wireless2.fcc.gov/UlsApp/UlsSearch/license.jsp?licKey=780866"
    )
    assert license_url("fcc", "W1AW", "") is None
    assert license_url("fcc", "W1AW", "780866;drop") is None
    assert license_url("qrz", "W1 AW", "780866") is None
