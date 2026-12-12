"""Crea (o cambia) el tema privado de ntfy para los avisos y lo guarda fuera del repositorio.

El repositorio es público: si el tema estuviera ahí, cualquiera podría leer tus avisos o mandarte avisos falsos.
Uso: doble clic en windows/cambiar_tema_ntfy.bat  (o: python -m copytrading.tema_ntfy)
"""
from __future__ import annotations

import secrets
from pathlib import Path

from .notify import TOPIC_FILE, send_ntfy


def new_topic() -> str:
    return "alertas-" + secrets.token_hex(8)          # 16 letras al azar: imposible de adivinar


def save(topic: str, path: Path = TOPIC_FILE) -> None:
    path.write_text(topic + "\n", encoding="utf-8")


def main() -> None:
    topic = new_topic()
    print("\nTu tema NUEVO de ntfy es:\n\n    " + topic + "\n")
    print("1) En la app ntfy del celular: + (suscribirse) → escribe ese tema → Suscribirse.")
    print("2) Borra en la app el tema viejo (el que empezaba por 'juan-ruta'): ya no es privado.")
    input("\nCuando estés suscrito, presiona Enter para enviar un aviso de prueba...")
    save(topic)
    try:
        send_ntfy("✅ Tema nuevo listo", "Los avisos de la escucha llegan aquí.", "PRUEBA", topic)
        print("Aviso de prueba enviado. Si te llegó, todo está bien.")
    except Exception as exc:                          # sin internet: el tema ya quedó guardado
        print(f"No se pudo enviar la prueba ({exc}); el tema quedó guardado igual.")
    print(f"Guardado en {TOPIC_FILE} (este archivo no se sube a ningún lado).")


if __name__ == "__main__":
    main()
