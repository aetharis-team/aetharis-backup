#!/usr/bin/env python3
"""Aetharis dev launcher -- single command to start the full stack."""

from __future__ import annotations

import getpass
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_PYTHON = ROOT / ".venv" / "bin" / "python3"
VENV_PIP = ROOT / ".venv" / "bin" / "pip"
VENV_ALEMBIC = ROOT / ".venv" / "bin" / "alembic"
FRONTEND_DIR = ROOT / "frontend"


# -- helpers -----------------------------------------------------------------

def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    """Run a command, forwarding stdout/stderr."""
    return subprocess.run(cmd, **kwargs)


def check(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    """Run a command and raise on failure."""
    return subprocess.run(cmd, check=True, **kwargs)


def which(name: str) -> bool:
    return shutil.which(name) is not None


def print_step(msg: str) -> None:
    print(f"\n--- {msg}")


def abort(msg: str) -> None:
    print(f"[ERREUR] {msg}", file=sys.stderr)
    sys.exit(1)


# -- steps -------------------------------------------------------------------

def check_prerequisites() -> None:
    """Verify required tools are installed."""
    print_step("Verification des prerequis")

    missing: list[str] = []
    for tool in ("docker", "npm"):
        if not which(tool):
            missing.append(tool)

    # docker compose (v2 plugin)
    result = run(
        ["docker", "compose", "version"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        missing.append("docker compose (plugin v2)")

    # python3 >= 3.12
    if not which("python3"):
        missing.append("python3")
    else:
        result = run(["python3", "--version"], capture_output=True, text=True)
        version_str = result.stdout.strip().split()[-1]  # "Python 3.12.x"
        parts = version_str.split(".")
        major, minor = int(parts[0]), int(parts[1])
        if (major, minor) < (3, 12):
            abort(f"Python >= 3.12 requis (trouve : {version_str})")

    if missing:
        abort("Outils manquants : " + ", ".join(missing))

    print("[OK] Tous les prerequis sont presents")


def setup_env() -> None:
    """Copy .env.example to .env if it doesn't exist."""
    print_step("Configuration .env")
    env_file = ROOT / ".env"
    example = ROOT / ".env.example"

    if env_file.exists():
        print("[OK] .env existe deja")
    else:
        if not example.exists():
            abort(".env.example introuvable")
        shutil.copy(example, env_file)
        print("[OK] .env cree depuis .env.example")


def start_docker() -> None:
    """Start docker compose services and wait for postgres readiness."""
    print_step("Demarrage Docker (postgres + redis)")
    check(["docker", "compose", "up", "-d"], cwd=ROOT)

    print("     Attente de PostgreSQL...", end="", flush=True)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        result = run(
            ["docker", "compose", "exec", "postgres", "pg_isready", "-U", "aetharis"],
            capture_output=True,
            cwd=ROOT,
        )
        if result.returncode == 0:
            print(" ok")
            print("[OK] Docker operationnel")
            return
        print(".", end="", flush=True)
        time.sleep(1)

    abort("PostgreSQL n'est pas pret apres 30s")


def setup_venv() -> None:
    """Create venv and install backend deps."""
    print_step("Environnement virtuel Python")

    if not VENV_PYTHON.exists():
        print("     Creation de .venv...")
        check([sys.executable, "-m", "venv", str(ROOT / ".venv")])

    print("     Installation des dependances backend...")
    check([str(VENV_PIP), "install", "-e", ".[dev]", "-q"], cwd=ROOT)
    print("[OK] Venv pret")


def run_migrations() -> None:
    """Run alembic migrations."""
    print_step("Migrations de la base de donnees")
    check([str(VENV_ALEMBIC), "upgrade", "head"], cwd=ROOT)
    print("[OK] Migrations appliquees")


def install_frontend() -> None:
    """Install frontend npm dependencies."""
    print_step("Dependances frontend")
    check(["npm", "install"], cwd=FRONTEND_DIR)
    print("[OK] Dependances frontend installees")


def maybe_create_user() -> None:
    """Optionally seed a user into the database."""
    print_step("Creation d'un utilisateur")
    answer = input("     Creer un utilisateur ? [o/N] ").strip().lower()
    if answer != "o":
        print("     (passe)")
        return

    email = input("     Email : ").strip()
    if not email:
        print("[WARN] Email vide, abandon")
        return

    password = getpass.getpass("     Mot de passe : ")
    if not password:
        print("[WARN] Mot de passe vide, abandon")
        return

    print("     Role : 1=user  2=premium  3=admin")
    role_choice = input("     Choix [1] : ").strip()
    role_map = {"1": "user", "2": "premium", "3": "admin", "": "user"}
    role = role_map.get(role_choice)
    if role is None:
        print("[WARN] Choix invalide, utilisation de 'user'")
        role = "user"

    seed_script = """\
import asyncio, os
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.exc import IntegrityError
from backend.core.models import User
from backend.core.security import hash_password
from backend.core.config import get_settings

async def seed():
    settings = get_settings()
    engine = create_async_engine(settings.database_url)
    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with Session() as session:
        user = User(
            email=os.environ["SEED_EMAIL"],
            hashed_password=hash_password(os.environ["SEED_PASSWORD"]),
            role=os.environ["SEED_ROLE"],
        )
        session.add(user)
        try:
            await session.commit()
            print(f"[OK] Utilisateur cree : {user.email} ({user.role})")
        except IntegrityError:
            print(f"[WARN] Email deja existant : {user.email}")
    await engine.dispose()

asyncio.run(seed())
"""

    env = {**os.environ, "SEED_EMAIL": email, "SEED_PASSWORD": password, "SEED_ROLE": role}
    result = run([str(VENV_PYTHON), "-c", seed_script], cwd=ROOT, env=env)
    if result.returncode != 0:
        print("[WARN] Echec de la creation utilisateur")


def start_services() -> None:
    """Start backend and frontend, wait for Ctrl+C."""
    print_step("Demarrage des services")

    backend = subprocess.Popen(
        [
            str(VENV_PYTHON), "-m", "uvicorn",
            "backend.main:app",
            "--reload",
            "--host", "0.0.0.0",
            "--port", "8000",
        ],
        cwd=ROOT,
    )

    frontend = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=FRONTEND_DIR,
    )

    print()
    print("[OK] Backend  : http://localhost:8000")
    print("[OK] Frontend : http://localhost:5173")
    print("[OK] API docs : http://localhost:8000/docs")
    print("     Ctrl+C pour arreter")
    print()

    def shutdown(_sig, _frame):
        print("\n     Arret en cours...")
        backend.terminate()
        frontend.terminate()
        backend.wait(timeout=10)
        frontend.wait(timeout=10)
        print("[OK] Services arretes")
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # Block until a child exits (or signal arrives)
    try:
        while True:
            # Check if either process died unexpectedly
            if backend.poll() is not None:
                print("[WARN] Le backend s'est arrete de maniere inattendue")
                frontend.terminate()
                frontend.wait(timeout=10)
                sys.exit(1)
            if frontend.poll() is not None:
                print("[WARN] Le frontend s'est arrete de maniere inattendue")
                backend.terminate()
                backend.wait(timeout=10)
                sys.exit(1)
            time.sleep(1)
    except KeyboardInterrupt:
        shutdown(None, None)


# -- main --------------------------------------------------------------------

def main() -> None:
    print("=== Aetharis Dev Launcher ===")
    os.chdir(ROOT)

    check_prerequisites()
    setup_env()
    start_docker()
    setup_venv()
    run_migrations()
    install_frontend()
    maybe_create_user()
    start_services()


if __name__ == "__main__":
    main()
