"""Transfer a local Docker PostgreSQL DB without replacing an existing DB.

Uses container credentials internally; never reads or prints .env.
Run from the repository root with Python 3.10+ and Docker Desktop running.
"""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess
import sys


def docker(*args, **kwargs):
    return subprocess.run(["docker", *args], check=True, **kwargs)


def find_container(explicit):
    if explicit:
        return explicit
    result = docker(
        "ps", "--filter", "label=com.docker.compose.project=industry-radar",
        "--filter", "label=com.docker.compose.service=db", "--format", "{{.ID}}",
        capture_output=True, text=True,
    )
    containers = result.stdout.split()
    if len(containers) != 1:
        raise ValueError("Expected one running DB container; pass --container explicitly.")
    return containers[0]


def backup(container, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation and binary pipes avoid overwrite and PowerShell encoding.
    with destination.open("xb") as output:
        try:
            docker(
                "exec", container, "sh", "-c",
                'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" '
                '--format=custom --no-owner --no-acl',
                stdout=output,
            )
        except BaseException:
            output.close()
            destination.unlink()
            raise
    print(f"Backup saved: {destination.resolve()} ({destination.stat().st_size} bytes)")


def restore(container, source, database):
    if not re.fullmatch(r"radar_import_[a-z0-9_]{1,40}", database):
        raise ValueError("New DB name must be radar_import_ followed by 1-40 a-z/0-9/_.")
    # Validate archive structure before creating a DB. Restore only trusted dumps.
    with source.open("rb") as archive:
        docker("exec", "-i", container, "pg_restore", "--list",
               stdin=archive, stdout=subprocess.DEVNULL)
    # createdb fails if the target exists. No --clean, dropdb, or overwrite path.
    docker(
        "exec", container, "sh", "-c",
        'exec createdb -U "$POSTGRES_USER" --template=template0 "$1"',
        "transfer", database,
    )
    try:
        with source.open("rb") as archive:
            docker(
                "exec", "-i", container, "sh", "-c",
                'exec pg_restore -U "$POSTGRES_USER" -d "$1" '
                '--single-transaction --exit-on-error --no-owner --no-acl',
                "transfer", database, stdin=archive,
            )
    except BaseException:
        print(f"Restore failed. New DB {database} was retained for inspection; "
              "existing databases were not replaced.", file=sys.stderr)
        raise
    print(f"Restored into new DB: {database}. Verify it before changing DB_NAME.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", help="Running PostgreSQL container name or ID")
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("backup")
    export.add_argument("--output", type=Path, default=Path("temp/backups") / (
        "industry-radar-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        + ".dump"))
    load = commands.add_parser("restore")
    load.add_argument("archive", type=Path)
    load.add_argument("--database", required=True, help="New radar_import_* DB only")
    verify = commands.add_parser("verify", help="Read archive listing without modifying DB")
    verify.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        container = find_container(args.container)
        if args.command == "backup":
            backup(container, args.output)
        elif args.command == "restore":
            restore(container, args.archive, args.database)
        else:
            with args.archive.open("rb") as archive:
                docker("exec", "-i", container, "pg_restore", "--list",
                       stdin=archive, stdout=subprocess.DEVNULL)
            print("Archive listing OK; full restore still needs verification.")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Transfer stopped: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
