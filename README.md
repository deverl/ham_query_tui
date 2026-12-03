# Ham Query TUI

Terminal search for the license database created by Ham Radio Lookup. Searches run on this Mac. The program does not download FCC or RadioID files and it does not build the database.

Search fields are call sign, first name, last name, city, and state. Call sign and state match the whole value. Name and city match from the start. Results still include the street, ZIP, operator class, license status, FRN, region, and DMR ID.

## Run

```sh
cd ham_query_tui
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/ham-query-tui
```

SQLite is the default. It reads:

```text
~/Library/Application Support/Ham Radio Query/licenses.sqlite
```

Create that file in Ham Radio Lookup before the first search. MySQL and PostgreSQL use the same connection defaults as the Mac app. Install the driver for the one you use:

```sh
.venv/bin/pip install -e '.[mysql]'
.venv/bin/pip install -e '.[postgres]'
```

## Configuration

Copy `config.example.toml` to `./ham_query_tui.toml` or `~/.config/ham_query_tui/config.toml`. Command-line switches override the file.

```sh
ham-query-tui --engine mysql --host 127.0.0.1 --port 3306 --database fcc --username fccuser
ham-query-tui --license-site qrz --no-title-case --status A,E --class E,G
ham-query-tui --call W1AW --class any
```

Run `ham-query-tui --help` for every switch. A license with no operator class, such as some club stations, is included only when no class boxes are checked. `--class any` does that.

## Keys

| Key | Action |
| --- | --- |
| Enter | Search from a field. On a result, search that call sign. |
| ctrl+s | Search |
| ctrl+p | Show or hide status, class, and title case |
| ctrl+f | Filter the rows already shown |
| ctrl+y | Copy the highlighted row |
| ctrl+e | Export the rows on screen. End still moves to the end of a field. |
| ctrl+o | Open the highlighted license in the configured site |
| ctrl+r | Clear the form and the results |
| ctrl+q | Quit |

Click a column header to sort. A second click reverses it.
