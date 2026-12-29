"""deploy/deploy.sh with a folder as the server. ssh, scp and docker are stand-ins, so nothing
leaves this computer, and it runs in a copy of the project, so it never sees the real .env."""

import os
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest

PROJECT = Path(__file__).parents[2]
STAND_INS = {
    "ssh": 'shift; exec sh -c "$*"',
    "scp": 'cp "$1" "${2#*:}"',
    "docker": 'echo "$IMAGE $OWNER $*" >> "$DOCKER_LOG"',
    "chown": 'echo "$*" > owner.txt',
}


class Site:
    def __init__(self, folder: Path):
        self.repo, self.server = folder / "repo", folder / "server"
        self.database = self.repo / "backend/data/app.db"
        self.log = folder / "docker.log"
        self.log.touch()
        self.commands = folder / "commands"
        self.commands.mkdir()
        for name, script in STAND_INS.items():
            self.stand_in(name, script)
        self.env = {
            "PATH": f"{self.commands}:{os.environ['PATH']}",
            "APP_NAME": "OpenFactorZoo",
            "VPS_HOST": "nobody@made-up.invalid",
            "VPS_DIR": str(self.server),
            "DOCKER_LOG": str(self.log),
            "GIT_CONFIG_GLOBAL": "/dev/null",
            **{f"GIT_{who}_NAME": "Made up" for who in ("AUTHOR", "COMMITTER")},
            **{f"GIT_{who}_EMAIL": "test@example.com" for who in ("AUTHOR", "COMMITTER")},
        }
        shutil.copytree(PROJECT / "deploy", self.repo / "deploy")
        shutil.copy(PROJECT / ".gitignore", self.repo)
        self.git("init", "--quiet")

    def stand_in(self, name: str, script: str) -> None:
        (self.commands / name).write_text(f"#!/bin/sh\n{script}\n")
        (self.commands / name).chmod(0o755)

    def git(self, *args: str) -> str:
        done = subprocess.run(
            ["git", *args], cwd=self.repo, env=self.env, check=True, capture_output=True, text=True
        )
        return done.stdout.strip()

    def commit(self, text: str) -> str:
        """Change the code, and give the image name that a deploy of it should have."""
        (self.repo / "code.txt").write_text(text)
        self.git("add", ".")
        self.git("commit", "--quiet", "--message", text)
        return f"openfactorzoo:{self.git('rev-parse', '--short', 'HEAD')}"

    def save_results(self, *slugs: str) -> None:
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self.database.unlink(missing_ok=True)
        conn = sqlite3.connect(self.database)
        conn.execute("CREATE TABLE results (slug TEXT)")
        conn.executemany("INSERT INTO results VALUES (?)", [(s,) for s in slugs])
        conn.commit()
        conn.close()

    def deploy(self, *args: str) -> subprocess.CompletedProcess:
        script = self.repo / "deploy/deploy.sh"
        return subprocess.run([script, *args], env=self.env, capture_output=True, text=True)

    def deployed(self, *args: str) -> str:
        """Deploy, and give the image that was started."""
        done = self.deploy(*args)
        assert done.returncode == 0, done.stderr
        image, self.owner, command = self.log.read_text().splitlines()[-1].split(maxsplit=2)
        assert command == "compose up -d"
        return image

    def results(self) -> list[str]:
        """What the website would show."""
        conn = sqlite3.connect(self.server / "OpenFactorZoo-staging/data/app.db")
        slugs = [slug for (slug,) in conn.execute("SELECT slug FROM results")]
        conn.close()
        return slugs


@pytest.fixture
def site(tmp_path):
    site = Site(tmp_path)
    site.save_results("Mom12m")
    return site


def test_a_deploy_sends_a_lowercase_image_and_the_results(site):
    image = site.commit("first")
    assert site.deployed("vps", "staging") == image
    assert site.results() == ["Mom12m"]
    folder = site.server / "OpenFactorZoo-staging"
    assert sorted(p.name for p in folder.rglob("*")) == [
        "CURRENT_IMAGE",
        "app.db",
        "data",
        "docker-compose.yml",
    ]


def test_deploying_the_same_commit_again_updates_the_data_and_keeps_the_rollback(site):
    first = site.commit("first")
    site.deployed("vps", "staging")
    second = site.commit("second")
    site.deployed("vps", "staging")
    site.save_results("Mom12m", "SP")
    assert site.deployed("vps", "staging") == second
    assert site.results() == ["Mom12m", "SP"]
    assert site.deployed("vps", "rollback", "staging") == first
    assert site.results() == ["Mom12m", "SP"]  # a rollback only changes the code
    assert site.deployed("vps", "rollback", "staging") == second


def test_uncommitted_changes_can_be_rolled_back(site):
    committed = site.commit("first")
    site.deployed("vps", "staging")
    (site.repo / "code.txt").write_text("not committed")
    changed = site.deployed("vps", "staging")
    assert changed.startswith(f"{committed}-")
    assert site.deployed("vps", "rollback", "staging") == committed


def test_the_website_runs_as_the_owner_of_its_data(site):
    site.commit("first")
    site.deployed("vps", "staging")
    assert site.owner == f"{os.getuid()}:{os.getgid()}"
    folder = site.server / "OpenFactorZoo-staging"
    assert not (folder / "owner.txt").exists()
    # Someone who deploys as root owns the data, so give it away before the website starts.
    site.stand_in("id", "echo 0")
    site.commit("second")
    for args in ("vps staging", "vps rollback staging"):
        site.deployed(*args.split())
        assert (folder / "owner.txt").read_text() == "-R 1000:1000 data\n"
        (folder / "owner.txt").unlink()


def test_a_rollback_needs_an_earlier_image(site):
    image = site.commit("first")
    site.deployed("vps", "staging")
    assert site.deploy("vps", "rollback", "staging").returncode != 0
    assert (site.server / "OpenFactorZoo-staging/CURRENT_IMAGE").read_text().strip() == image


def nothing_happened(site: Site) -> bool:
    return not site.log.read_text() and not site.server.exists()


@pytest.mark.parametrize(
    "args",
    [
        "",
        "vps",
        "staging",
        "vps prod",
        "vps Staging",
        "vps staging --dryrun",
        "vps staging staging",
        "vps rollback",
        "vps rollback prod",
        "vps staging rollback",
        "heroku staging",
    ],
)
def test_anything_misspelt_is_refused(site, args):
    site.commit("first")
    done = site.deploy(*args.split())
    assert done.returncode != 0 and "Usage: " in done.stderr
    assert nothing_happened(site)


@pytest.mark.parametrize(
    "args",
    [
        "vps staging --dry-run",
        "vps --dry-run staging",
        "--dry-run vps staging",
        "vps rollback staging --dry-run",
        "vps rollback --dry-run staging",
    ],
)
def test_a_dry_run_changes_nothing_wherever_the_flag_is(site, args):
    site.commit("first")
    done = site.deploy(*args.split())
    assert done.returncode == 0, done.stderr
    assert "compose up -d" in done.stdout
    assert nothing_happened(site)


@pytest.mark.parametrize("database", ["missing", "empty", "no results"])
def test_a_deploy_needs_results(site, database):
    site.commit("first")
    if database == "no results":
        site.save_results()
    else:
        site.database.unlink()
    if database == "empty":
        site.database.touch()
    done = site.deploy("vps", "staging")
    assert done.returncode != 0 and "make refresh" in done.stderr
    assert nothing_happened(site)
    assert site.database.exists() == (database != "missing")
