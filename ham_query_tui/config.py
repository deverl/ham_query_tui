"""Configuration from a TOML file and command-line switches.

Search text is a command-line convenience for the first screen. Connection
settings, the license site, title case, and the default status and class
filters live in the file or the switches.
"""

from __future__ import annotations

import argparse
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

from ham_query_tui.codes import ALL_CLASS_CODES, ALL_STATUS_CODES
from ham_query_tui.links import SITES

DEFAULT_SQLITE_PATH = (
    Path.home() / "Library" / "Application Support" / "Ham Radio Query" / "licenses.sqlite"
)
CONFIG_NAME = "ham_query_tui.toml"
USER_CONFIG = Path.home() / ".config" / "ham_query_tui" / "config.toml"

TOP_LEVEL_KEYS = {
    "engine",
    "sqlite_path",
    "license_site",
    "title_case",
    "statuses",
    "classes",
    "mysql",
    "postgres",
}
SERVER_KEYS = {"host", "port", "database", "username", "password"}


class ConfigError(Exception):
    """The config file or the command line cannot be used."""


@dataclass(frozen=True)
class ServerSettings:
    host: str
    port: int
    database: str
    username: str
    password: str

    def normalized(self) -> ServerSettings:
        return replace(
            self,
            host=self.host.strip(),
            database=self.database.strip(),
            username=self.username.strip(),
        )

    def __repr__(self) -> str:
        return (
            f"ServerSettings(host={self.host!r}, port={self.port!r}, "
            f"database={self.database!r}, username={self.username!r}, password='***')"
        )


MYSQL_DEFAULTS = ServerSettings("127.0.0.1", 3306, "fcc", "fccuser", "fccuser")
POSTGRES_DEFAULTS = ServerSettings("127.0.0.1", 5432, "fcc", "fccuser", "fccuser")


@dataclass(frozen=True)
class AppConfig:
    engine: str
    sqlite_path: Path
    mysql: ServerSettings
    postgres: ServerSettings
    license_site: str
    title_case: bool
    statuses: frozenset[str]
    classes: frozenset[str]
    call_sign: str = ""
    first_name: str = ""
    last_name: str = ""
    city: str = ""
    state: str = ""
    config_path: Path | None = None

    @property
    def server(self) -> ServerSettings:
        return self.postgres if self.engine == "postgres" else self.mysql

    @property
    def location_label(self) -> str:
        if self.engine == "sqlite":
            return str(self.sqlite_path)
        server = self.server
        product = "PostgreSQL" if self.engine == "postgres" else "MySQL"
        return f"{product} {server.username}@{server.host}:{server.port}/{server.database}"


def build_config(argv: list[str] | None = None, *, discover: bool = True) -> AppConfig:
    args = make_parser().parse_args(argv)
    path = resolve_config_path(args.config, discover=discover)
    loaded: dict[str, object] = {}
    base = Path.cwd()
    if path is not None:
        loaded = _read_toml(path)
        base = path.parent
    return _merge(loaded, args, base=base, config_path=path)


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ham-query-tui",
        description="Search the Ham Radio Lookup license database from the terminal.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    parser.add_argument(
        "--config",
        metavar="PATH",
        help=f"TOML config file. Without this, {CONFIG_NAME} in the current directory "
        f"or {USER_CONFIG} is used when it exists.",
    )
    parser.add_argument("--engine", choices=("sqlite", "mysql", "postgres", "postgresql"))
    parser.add_argument("--sqlite-path", metavar="PATH")
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--database", "--db", dest="database")
    parser.add_argument("--username", "--user", dest="username")
    parser.add_argument("--password")
    parser.add_argument("--license-site", choices=tuple(SITES))
    parser.add_argument("--title-case", dest="title_case", action="store_true")
    parser.add_argument("--no-title-case", dest="title_case", action="store_false")
    parser.set_defaults(title_case=None)
    parser.add_argument(
        "--status",
        help="Statuses to include: a comma-separated list of A,C,E,L,P,T,X, or all, or any.",
    )
    parser.add_argument(
        "--class",
        dest="operator_class",
        help="Operator classes to include: a comma-separated list of A,E,G,N,P,T, or all, or any.",
    )
    parser.add_argument("--call", dest="call_sign", help="Fill the call sign field and search.")
    parser.add_argument("--first", dest="first_name", help="Fill the first name field and search.")
    parser.add_argument("--last", dest="last_name", help="Fill the last name field and search.")
    parser.add_argument("--city", help="Fill the city field and search.")
    parser.add_argument("--state", help="Fill the state field and search.")
    return parser


def resolve_config_path(explicit: str | None, *, discover: bool) -> Path | None:
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise ConfigError(f"Config file not found: {path}")
        return path
    if not discover:
        return None
    for candidate in (Path.cwd() / CONFIG_NAME, USER_CONFIG):
        if candidate.is_file():
            return candidate
    return None


def _read_toml(path: Path) -> dict[str, object]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"Could not read {path}: {exc.strerror}") from exc
    try:
        loaded = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Could not parse {path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise ConfigError(f"{path} must be a TOML table.")
    unknown = sorted(set(loaded) - TOP_LEVEL_KEYS)
    if unknown:
        raise ConfigError(f"Unknown setting {unknown[0]!r} in {path}.")
    return loaded


def _merge(
    loaded: dict[str, object],
    args: argparse.Namespace,
    *,
    base: Path,
    config_path: Path | None,
) -> AppConfig:
    engine = _engine(args.engine if args.engine else loaded.get("engine", "sqlite"))
    if args.sqlite_path:
        sqlite_path = _path(args.sqlite_path, Path.cwd())
    elif "sqlite_path" in loaded:
        raw_path = loaded["sqlite_path"]
        if not isinstance(raw_path, str):
            raise ConfigError("sqlite_path must be a string.")
        sqlite_path = _path(raw_path, base)
    else:
        sqlite_path = DEFAULT_SQLITE_PATH

    mysql = _server("mysql", loaded.get("mysql"), MYSQL_DEFAULTS)
    postgres = _server("postgres", loaded.get("postgres"), POSTGRES_DEFAULTS)
    if engine == "sqlite":
        if any(value is not None for value in (args.host, args.port, args.database, args.username, args.password)):
            raise ConfigError("Host, port, database, username, and password apply to MySQL and PostgreSQL.")
    else:
        target = mysql if engine == "mysql" else postgres
        target = _override_server(target, args)
        if engine == "mysql":
            mysql = target
        else:
            postgres = target

    site = str(args.license_site or loaded.get("license_site") or "fcc").lower()
    if site not in SITES:
        raise ConfigError(f"License site must be one of: {', '.join(SITES)}.")

    if args.title_case is None:
        title_case = loaded.get("title_case", True)
        if not isinstance(title_case, bool):
            raise ConfigError("title_case must be true or false.")
    else:
        title_case = args.title_case

    statuses = _codes("status", args.status, loaded.get("statuses", ["A"]), ALL_STATUS_CODES)
    classes = _codes(
        "class",
        args.operator_class,
        loaded.get("classes", sorted(ALL_CLASS_CODES)),
        ALL_CLASS_CODES,
    )
    return AppConfig(
        engine=engine,
        sqlite_path=sqlite_path,
        mysql=mysql,
        postgres=postgres,
        license_site=site,
        title_case=title_case,
        statuses=statuses,
        classes=classes,
        call_sign=_optional_text(args.call_sign),
        first_name=_optional_text(args.first_name),
        last_name=_optional_text(args.last_name),
        city=_optional_text(args.city),
        state=_optional_text(args.state),
        config_path=config_path,
    )


def _engine(value: object) -> str:
    if not isinstance(value, str):
        raise ConfigError("engine must be sqlite, mysql, or postgres.")
    engine = value.strip().lower()
    if engine == "postgresql":
        engine = "postgres"
    if engine not in {"sqlite", "mysql", "postgres"}:
        raise ConfigError("engine must be sqlite, mysql, or postgres.")
    return engine


def _server(name: str, value: object, fallback: ServerSettings) -> ServerSettings:
    if value is None:
        return fallback
    if not isinstance(value, dict):
        raise ConfigError(f"[{name}] must be a table.")
    unknown = sorted(set(value) - SERVER_KEYS)
    if unknown:
        raise ConfigError(f"Unknown setting {unknown[0]!r} in [{name}].")
    host = _text(value.get("host", fallback.host), f"{name}.host")
    port = _port(value.get("port", fallback.port), f"{name}.port")
    database = _text(value.get("database", fallback.database), f"{name}.database")
    username = _text(value.get("username", fallback.username), f"{name}.username")
    password = _text(value.get("password", fallback.password), f"{name}.password")
    return ServerSettings(host, port, database, username, password).normalized()


def _override_server(settings: ServerSettings, args: argparse.Namespace) -> ServerSettings:
    updated = settings
    if args.host is not None:
        updated = replace(updated, host=args.host.strip())
    if args.port is not None:
        updated = replace(updated, port=_port(args.port, "port"))
    if args.database is not None:
        updated = replace(updated, database=args.database.strip())
    if args.username is not None:
        updated = replace(updated, username=args.username.strip())
    if args.password is not None:
        updated = replace(updated, password=args.password)
    return updated.normalized()


def _codes(
    label: str,
    switch: str | None,
    stored: object,
    allowed: frozenset[str],
) -> frozenset[str]:
    if switch is not None:
        return _parse_code_switch(label, switch, allowed)
    if stored is None:
        return frozenset()
    if not isinstance(stored, list) or not all(isinstance(item, str) for item in stored):
        name = "statuses" if label == "status" else "classes"
        raise ConfigError(f"{name} must be a list of codes.")
    return _validate_codes(label, [str(item) for item in stored], allowed)


def _parse_code_switch(label: str, switch: str, allowed: frozenset[str]) -> frozenset[str]:
    text = switch.strip().lower()
    if text == "any":
        return frozenset()
    if text == "all":
        return allowed
    parts = [part.strip().upper() for part in switch.split(",") if part.strip()]
    return _validate_codes(label, parts, allowed)


def _validate_codes(label: str, codes: list[str], allowed: frozenset[str]) -> frozenset[str]:
    normalized = [code.strip().upper() for code in codes if code.strip()]
    unknown = [code for code in normalized if code not in allowed]
    if unknown:
        choices = ", ".join(sorted(allowed))
        raise ConfigError(f"Unknown {label} {unknown[0]!r}. Choose from {choices}, all, or any.")
    return frozenset(normalized)


def _text(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise ConfigError(f"{label} must be a string.")
    return value


def _port(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{label} must be a number from 1 to 65535.")
    if not 1 <= value <= 65535:
        raise ConfigError(f"{label} must be a number from 1 to 65535.")
    return value


def _path(value: str, base: Path) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = base / path
    return path


def _optional_text(value: str | None) -> str:
    return "" if value is None else value.strip()


_EPILOG = """
keys:
  Enter        search from a field, or search the highlighted call sign
  ctrl+s       search
  ctrl+p       show or hide status, class, and title case
  ctrl+f       filter the rows already shown
  ctrl+y       copy the highlighted row
  ctrl+e       export the rows on screen (End still works while typing)
  ctrl+o       open the highlighted license
  ctrl+r       clear the form and the results
  ctrl+q       quit

Call sign and state match the whole value. First name, last name, and city
match from the start. A status or class list with nothing selected matches
every value. The default is Active licenses and every operator class.

The license file is created by Ham Radio Lookup. This program only searches it.
SQLite is the default, at:
  ~/Library/Application Support/Ham Radio Query/licenses.sqlite
""".strip()
