import argparse
import getpass
import sys

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.exceptions import AppError
from app.models import User
from app.services.auth import create_user


def _read_password(password_stdin: bool) -> str:
    if password_stdin:
        password = sys.stdin.readline().rstrip("\n")
        if not password:
            raise AppError(
                "empty_password",
                "La contraseña no puede estar vacía.",
                status_code=422,
            )
        return password

    password = getpass.getpass("Contraseña: ")
    confirmation = getpass.getpass("Confirmar contraseña: ")
    if password != confirmation:
        raise AppError(
            "password_mismatch",
            "Las contraseñas no coinciden.",
            status_code=422,
        )
    return password


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Crea el usuario administrador inicial del sistema."
    )
    parser.add_argument("--username", required=True, help="Nombre de usuario administrador.")
    parser.add_argument(
        "--password-stdin",
        action="store_true",
        help="Lee la contraseña desde la entrada estándar (para automatización).",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        password = _read_password(args.password_stdin)
        with SessionLocal() as db:
            if db.scalar(select(User.id).limit(1)) is not None:
                print(
                    "Error: ya existe un usuario administrador. El sistema solo admite uno.",
                    file=sys.stderr,
                )
                return 1
            create_user(db, args.username, password)
    except AppError as exc:
        print(f"Error: {exc.message}", file=sys.stderr)
        for detail in exc.details or []:
            print(f"- {detail.get('message', detail)}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error inesperado: {exc}", file=sys.stderr)
        return 1

    print("Usuario administrador creado correctamente.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
