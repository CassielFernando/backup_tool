"""Backup logic — scans source, copies matching files to dated destination folder."""

import shutil
from datetime import date
from pathlib import Path

from profiles import Profile


def run_backup(
    source: str,
    profile: Profile,
    log_callback=None,
    progress_callback=None,
    stop_flag: list | None = None,
) -> dict:
    src = Path(source)
    dest_root = Path(profile.destination)
    folder_name = f"{profile.name} {date.today().strftime('%Y-%m-%d')}"
    dest = dest_root / folder_name
    dest.mkdir(parents=True, exist_ok=True)

    def log(msg: str) -> None:
        if log_callback:
            log_callback(msg)

    def stopped() -> bool:
        return bool(stop_flag)

    # Collect matching files
    exts = set(profile.extensions)
    all_files = [
        f for f in src.rglob("*")
        if f.is_file() and (not exts or f.suffix.lower() in exts)
    ]

    log(f"Pasta destino: {dest}")
    log(f"Filtro: {profile.extensions_display}")
    log(f"Arquivos encontrados: {len(all_files)}")
    log("")

    copied = skipped = errors = 0

    for i, src_file in enumerate(all_files):
        if stopped():
            log("⏹ Backup interrompido.")
            break

        if progress_callback:
            progress_callback(i, len(all_files), src_file.name)

        # Preserve relative subfolder structure
        try:
            rel = src_file.relative_to(src)
        except ValueError:
            rel = Path(src_file.name)

        dest_file = dest / rel
        dest_file.parent.mkdir(parents=True, exist_ok=True)

        # Skip if same name + same size already in destination
        if dest_file.exists() and dest_file.stat().st_size == src_file.stat().st_size:
            log(f"  ↷  {rel}  (já existe)")
            skipped += 1
            continue

        try:
            shutil.copy2(src_file, dest_file)
            log(f"  ✓  {rel}")
            copied += 1
        except Exception as exc:
            log(f"  ✗  {rel}  — {exc}")
            errors += 1

    if progress_callback:
        progress_callback(len(all_files), len(all_files), "Concluído")

    return {
        "copied": copied,
        "skipped": skipped,
        "errors": errors,
        "total": len(all_files),
        "destination": str(dest),
    }
