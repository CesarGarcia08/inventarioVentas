"""Crea un usuario desde la terminal (la única forma de crear un administrador).

Uso, desde backend/:
    uv run python -m app.crear_usuario --nombre "Ana Pérez" --email ana@percha.test \
        --rol administrador

La contraseña se pide por teclado y no se muestra ni se guarda en el historial de la terminal.
"""

import argparse
import getpass
import sys
from collections.abc import Sequence

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_engine
from app.models import Rol
from app.services.usuarios import crear_usuario


def main(argumentos: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Crea un usuario de Percha.")
    parser.add_argument("--nombre", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--rol", required=True, choices=[rol.value for rol in Rol])
    datos = parser.parse_args(argumentos)

    password = getpass.getpass("Contraseña: ")
    if password != getpass.getpass("Repite la contraseña: "):
        print("Las contraseñas no coinciden.", file=sys.stderr)
        return 1

    try:
        with Session(get_engine()) as sesion:
            usuario = crear_usuario(sesion, datos.nombre, datos.email, datos.rol, password)
            print(f"Usuario creado: id {usuario.id}, {usuario.email}, rol {usuario.rol}.")
    except ValueError as error:
        print(f"No se creó el usuario: {error}", file=sys.stderr)
        return 1
    except SQLAlchemyError:
        # Sin detalles: el mensaje original puede incluir la URL de la base.
        print(
            "No se pudo usar la base de datos. Revisa DATABASE_URL y las migraciones.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
