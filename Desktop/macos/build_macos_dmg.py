#!/usr/bin/env python3
"""
Build a self-contained, mountable macOS `.dmg` Disk Image (`Desktop/macos/Workshop-CMS-6.9.0-macOS.dmg`)
containing:
- `Workshop CMS.app` (standalone bundle with embedded runtime, `workshop_icon.icns`, and executable `WorkshopCMS`)
- `Applications` symlink (`-> /Applications`) for drag-and-drop install
- `Install Workshop CMS.command` installer script

When run on macOS (`hdiutil` present), builds a UDIF compressed `.dmg`.
When run on Linux/cross-host without `hdiutil`/`genisoimage`, builds a spec-compliant
ISO-9660 + Joliet (UCS-2BE) + Rock Ridge (`RRIP` PX/NM/SL) disk image directly in pure Python
so macOS Finder & `hdiutil attach` mount it cleanly with executable bits and symlinks preserved.
"""

from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

MACOS_DIR = Path(__file__).resolve().parent
ROOT_DIR = MACOS_DIR.parent.parent
APP_VERSION = "6.9.0"
SECTOR_SIZE = 2048


def _align_up(val: int, align: int) -> int:
    return (val + align - 1) & ~(align - 1)


def generate_icns(png_path: Path, icns_path: Path) -> Path | None:
    """Wrap a PNG icon inside a valid Apple `.icns` container (`ic08` / `ic09`)."""
    if not png_path.is_file():
        return None
    png_bytes = png_path.read_bytes()
    if len(png_bytes) < 24 or png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    # Apple ICNS uses 'ic08' (256x256 PNG) or 'ic09' (512x512 PNG) chunk tags
    chunk = b"ic09" + struct.pack(">I", 8 + len(png_bytes)) + png_bytes
    header = b"icns" + struct.pack(">I", 8 + len(chunk))
    icns_path.write_bytes(header + chunk)
    return icns_path


def _copy_clean_runtime(dest_app: Path) -> None:
    dest_app.mkdir(parents=True, exist_ok=True)
    excluded_top = {"Desktop", "node_modules", ".git", "__pycache__"}
    base_ignore = shutil.ignore_patterns(
        "__pycache__",
        "*.pyc",
        "*.pyo",
        "*.db",
        "*.db-wal",
        "*.db-shm",
        "*.sqlite",
        "*.sqlite3",
        ".env",
        ".env.*",
        "*.log",
        "node_modules",
    )

    def _filtered_ignore(directory: str, names: list[str]) -> set[str]:
        ignored = set(base_ignore(directory, names))
        rel = Path(directory).resolve()
        if rel == (ROOT_DIR / "Tunnel").resolve():
            ignored.update({"logs", "bin"})
        if rel == (ROOT_DIR / "ws-content").resolve():
            ignored.update({"cache", "tmp", "sessions", "backups", "db-config.json", "db-profiles.json"})
        return ignored

    for item in ROOT_DIR.iterdir():
        if item.name in excluded_top or item.name.startswith("."):
            continue
        dst = dest_app / item.name
        if item.is_dir():
            shutil.copytree(item, dst, dirs_exist_ok=True, ignore=_filtered_ignore)
        elif item.is_file():
            if item.suffix in {".db", ".sqlite", ".sqlite3", ".log"} or item.name.startswith(".env"):
                continue
            shutil.copy2(item, dst)

    (dest_app / "Desktop").mkdir(exist_ok=True)
    shutil.copy2(ROOT_DIR / "Desktop" / "workshop_desktop.py", dest_app / "Desktop" / "workshop_desktop.py")


def _stage_macos_volume(stage_dir: Path) -> Path:
    """Populate a clean staging directory with self-contained `Workshop CMS.app`, `Applications` symlink, and installer."""
    src_app = MACOS_DIR / "Workshop CMS.app"
    dst_app = stage_dir / "Workshop CMS.app"
    shutil.copytree(src_app, dst_app, symlinks=True)

    icon_png = ROOT_DIR / "public" / "assets" / "aistudio" / "workshop_ms_8a71a585.png"
    res_dir = dst_app / "Contents" / "Resources"
    res_dir.mkdir(parents=True, exist_ok=True)
    if icon_png.is_file():
        shutil.copy2(icon_png, res_dir / "workshop_icon.png")
        generate_icns(icon_png, res_dir / "workshop_icon.icns")

    # Ensure Info.plist points to workshop_icon.icns cleanly
    plist_path = dst_app / "Contents" / "Info.plist"
    plist_txt = plist_path.read_text(encoding="utf-8")
    plist_txt = plist_txt.replace("<string>workshop_icon.png</string>", "<string>workshop_icon.icns</string>")
    plist_path.write_text(plist_txt, encoding="utf-8")

    os.chmod(dst_app / "Contents" / "MacOS" / "WorkshopCMS", 0o755)
    _copy_clean_runtime(res_dir / "app")

    # Drag-to-Applications symlink
    apps_link = stage_dir / "Applications"
    if apps_link.exists() or apps_link.is_symlink():
        apps_link.unlink()
    apps_link.symlink_to("/Applications")

    # Standalone one-click installer command on the mounted volume
    inst_cmd = stage_dir / "Install Workshop CMS.command"
    inst_cmd.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        'VOL_DIR="$(cd "$(dirname "$0")" && pwd)"\n'
        'TARGET_APP="/Applications/Workshop CMS.app"\n'
        'rm -rf "$TARGET_APP"\n'
        'cp -R "$VOL_DIR/Workshop CMS.app" "$TARGET_APP"\n'
        'chmod +x "$TARGET_APP/Contents/MacOS/WorkshopCMS"\n'
        'echo "Installed Workshop CMS to $TARGET_APP"\n'
        'open "$TARGET_APP"\n',
        encoding="utf-8",
    )
    os.chmod(inst_cmd, 0o755)
    return stage_dir


# ---------------- Pure-Python ISO-9660 + Joliet + Rock Ridge Builder ---------------- #

@dataclass
class _Node:
    name: str
    is_dir: bool
    mode: int
    data: bytes = b""
    symlink_target: str = ""
    children: list[_Node] = field(default_factory=list)
    parent: _Node | None = None
    iso_name: str = ""
    joliet_name: bytes = b""
    lba: int = 0
    size: int = 0
    joliet_lba: int = 0
    joliet_size: int = 0
    dir_idx: int = 0
    file_lba: int = 0


def _collect_tree(stage_dir: Path) -> _Node:
    def _walk(p: Path, name: str, parent: _Node | None) -> _Node:
        if p.is_symlink():
            target = os.readlink(p)
            return _Node(name=name, is_dir=False, mode=0o120777, symlink_target=target, parent=parent)
        if p.is_dir():
            node = _Node(name=name, is_dir=True, mode=0o040755, parent=parent)
            for child in sorted(p.iterdir(), key=lambda c: c.name):
                node.children.append(_walk(child, child.name, node))
            return node
        st_mode = p.stat().st_mode
        perm = 0o755 if (st_mode & 0o111) else 0o644
        return _Node(name=name, is_dir=False, mode=0o100000 | perm, data=p.read_bytes(), parent=parent)

    return _walk(stage_dir, "", None)


def _both16(v: int) -> bytes:
    return struct.pack("<HH", v & 0xFFFF, v & 0xFFFF)[0:2] + struct.pack(">H", v & 0xFFFF)


def _both32(v: int) -> bytes:
    return struct.pack("<I", v & 0xFFFFFFFF) + struct.pack(">I", v & 0xFFFFFFFF)


def _sanitize_iso_name(name: str, is_dir: bool, used: set[str], idx: int) -> str:
    clean = re.sub(r"[^A-Z0-9_]", "_", name.upper())
    if is_dir:
        cand = (clean[:8] or f"DIR_{idx:03d}")
        n = 1
        while cand in used:
            suffix = f"_{n}"
            cand = (clean[: max(1, 8 - len(suffix))] + suffix)[:8]
            n += 1
        used.add(cand)
        return cand

    if "." in name:
        stem_raw, ext_raw = name.rsplit(".", 1)
        stem = re.sub(r"[^A-Z0-9_]", "_", stem_raw.upper())[:8] or f"F{idx:04d}"
        ext = re.sub(r"[^A-Z0-9_]", "_", ext_raw.upper())[:3]
    else:
        stem = clean[:8] or f"F{idx:04d}"
        ext = ""

    def _fmt(s: str, e: str) -> str:
        return f"{s}.{e};1" if e else f"{s};1"

    cand = _fmt(stem, ext)
    n = 1
    while cand in used:
        tag = f"_{n}"
        cand = _fmt((stem[: max(1, 8 - len(tag))] + tag), ext)
        n += 1
    used.add(cand)
    return cand


def _assign_names(node: _Node) -> None:
    if not node.is_dir:
        return
    used_iso: set[str] = set()
    used_joliet: set[bytes] = set()
    for i, ch in enumerate(node.children):
        ch.iso_name = _sanitize_iso_name(ch.name, ch.is_dir, used_iso, i + 1)
        jname = ch.name[:64]
        jb = jname.encode("utf-16-be")
        n = 1
        while jb in used_joliet:
            alt = f"{ch.name[:56]}_{n}"
            jb = alt.encode("utf-16-be")
            n += 1
        used_joliet.add(jb)
        ch.joliet_name = jb
        _assign_names(ch)


def _rr_px(mode: int, nlink: int) -> bytes:
    # IEEE P1282 (RRIP 1.12) PX entry: 44 bytes
    return (
        b"PX"
        + bytes([44, 1])
        + _both32(mode)
        + _both32(nlink)
        + _both32(0)  # uid
        + _both32(0)  # gid
        + _both32(0)  # serial
    )


def _rr_nm(name: str) -> bytes:
    raw = name.encode("utf-8")[:200]
    return b"NM" + bytes([5 + len(raw), 1, 0]) + raw


def _rr_sl(target: str) -> bytes:
    comps = bytearray()
    if target.startswith("/"):
        comps.extend(b"\x08\x00")  # ROOT component flag
        parts = [p for p in target.split("/") if p]
    else:
        parts = [p for p in target.split("/") if p]
    for p in parts:
        pb = p.encode("utf-8")
        comps.append(0)
        comps.append(len(pb))
        comps.extend(pb)
    return b"SL" + bytes([5 + len(comps), 1, 0]) + bytes(comps)


def _make_dir_record(
    extent_lba: int,
    data_len: int,
    is_dir: bool,
    file_id: bytes,
    sys_use: bytes = b"",
    now_tuple: tuple[int, int, int, int, int, int] = (2026, 12, 2, 10, 0, 0),
) -> bytes:
    y, m, d, hh, mm, ss = now_tuple
    dt = bytes([max(0, y - 1900), m, d, hh, mm, ss, 0])
    pad = b"\x00" if (len(file_id) % 2 == 0) else b""
    rec = (
        bytes([0, 0])
        + _both32(extent_lba)
        + _both32(data_len)
        + dt
        + bytes([0x02 if is_dir else 0x00, 0, 0])
        + _both16(1)
        + bytes([len(file_id)])
        + file_id
        + pad
        + sys_use
    )
    if len(rec) & 1:
        rec += b"\x00"
    if len(rec) > 254:
        raise ValueError(f"ISO directory record exceeded 254 bytes ({len(rec)}) for {file_id!r}")
    out = bytearray(rec)
    out[0] = len(out)
    return bytes(out)


def _pack_dir_entries(records: list[bytes]) -> bytes:
    buf = bytearray()
    for rec in records:
        rem = SECTOR_SIZE - (len(buf) % SECTOR_SIZE)
        if rem < len(rec) and (len(buf) % SECTOR_SIZE) != 0:
            buf.extend(b"\x00" * rem)
        buf.extend(rec)
    rem = len(buf) % SECTOR_SIZE
    if rem:
        buf.extend(b"\x00" * (SECTOR_SIZE - rem))
    if not buf:
        buf.extend(b"\x00" * SECTOR_SIZE)
    return bytes(buf)


def build_iso_dmg(stage_dir: Path, dmg_out: Path) -> Path:
    root = _collect_tree(stage_dir)
    _assign_names(root)

    # Breadth-first list of directories (ISO-9660 Path Table order)
    dirs: list[_Node] = []
    files: list[_Node] = []
    queue: list[_Node] = [root]
    while queue:
        cur = queue.pop(0)
        cur.dir_idx = len(dirs) + 1
        dirs.append(cur)
        for ch in cur.children:
            if ch.is_dir:
                queue.append(ch)
            elif not ch.symlink_target:
                files.append(ch)

    # Compute Rock Ridge System Use fields per node
    def _su_for_node(n: _Node) -> bytes:
        su = _rr_px(n.mode, 2 if n.is_dir else 1) + _rr_nm(n.name)
        if n.symlink_target:
            su += _rr_sl(n.symlink_target)
        return su

    def _build_iso_dir_bytes(d: _Node) -> bytes:
        parent = d.parent or d
        sp = b"SP\x07\x01\xbe\xef\x00" if d is root else b""
        rr_dot = _rr_px(d.mode, 2) + sp
        rr_dotdot = _rr_px(parent.mode, 2)
        recs = [
            _make_dir_record(d.lba, d.size, True, b"\x00", rr_dot),
            _make_dir_record(parent.lba, parent.size, True, b"\x01", rr_dotdot),
        ]
        for ch in sorted(d.children, key=lambda c: c.iso_name):
            recs.append(
                _make_dir_record(
                    ch.lba if ch.is_dir else ch.file_lba,
                    ch.size if ch.is_dir else len(ch.data),
                    ch.is_dir,
                    ch.iso_name.encode("ascii"),
                    _su_for_node(ch),
                )
            )
        return _pack_dir_entries(recs)

    def _build_joliet_dir_bytes(d: _Node) -> bytes:
        parent = d.parent or d
        recs = [
            _make_dir_record(d.joliet_lba, d.joliet_size, True, b"\x00"),
            _make_dir_record(parent.joliet_lba, parent.joliet_size, True, b"\x01"),
        ]
        for ch in sorted(d.children, key=lambda c: c.joliet_name):
            recs.append(
                _make_dir_record(
                    ch.joliet_lba if ch.is_dir else ch.file_lba,
                    ch.joliet_size if ch.is_dir else len(ch.data),
                    ch.is_dir,
                    ch.joliet_name,
                )
            )
        return _pack_dir_entries(recs)

    def _build_path_tables(is_joliet: bool) -> tuple[bytes, bytes]:
        l_tbl = bytearray()
        m_tbl = bytearray()
        for d in dirs:
            p_idx = d.parent.dir_idx if d.parent else 1
            lba = d.joliet_lba if is_joliet else d.lba
            if d is root:
                name_b = b"\x00"
            elif is_joliet:
                name_b = d.joliet_name
            else:
                name_b = d.iso_name.encode("ascii")
            pad = b"\x00" if (len(name_b) & 1) else b""
            l_tbl.extend(struct.pack("<BBIH", len(name_b), 0, lba, p_idx) + name_b + pad)
            m_tbl.extend(struct.pack(">BBIH", len(name_b), 0, lba, p_idx) + name_b + pad)
        return bytes(l_tbl), bytes(m_tbl)

    # First pass for directory sizes
    for d in dirs:
        d.size = len(_build_iso_dir_bytes(d))
        d.joliet_size = len(_build_joliet_dir_bytes(d))

    # Reserve LBAs: 0..15 sys, 16 PVD, 17 SVD, 18 VDST
    cur_lba = 19
    iso_pt_l, iso_pt_m = _build_path_tables(False)
    iso_pt_sectors = _align_up(len(iso_pt_l), SECTOR_SIZE) // SECTOR_SIZE
    iso_pt_l_lba = cur_lba
    cur_lba += iso_pt_sectors
    iso_pt_m_lba = cur_lba
    cur_lba += iso_pt_sectors

    jol_pt_l, jol_pt_m = _build_path_tables(True)
    jol_pt_sectors = _align_up(len(jol_pt_l), SECTOR_SIZE) // SECTOR_SIZE
    jol_pt_l_lba = cur_lba
    cur_lba += jol_pt_sectors
    jol_pt_m_lba = cur_lba
    cur_lba += jol_pt_sectors

    # Assign directory LBAs (iterate twice in case sector counts settle identically)
    dir_start_lba = cur_lba
    for _ in range(2):
        c = dir_start_lba
        for d in dirs:
            d.lba = c
            c += d.size // SECTOR_SIZE
        for d in dirs:
            d.joliet_lba = c
            c += d.joliet_size // SECTOR_SIZE
        for d in dirs:
            d.size = len(_build_iso_dir_bytes(d))
            d.joliet_size = len(_build_joliet_dir_bytes(d))
    cur_lba = dirs[-1].joliet_lba + (dirs[-1].joliet_size // SECTOR_SIZE)

    # Rebuild final path tables with real directory LBAs
    iso_pt_l, iso_pt_m = _build_path_tables(False)
    jol_pt_l, jol_pt_m = _build_path_tables(True)

    # Assign file extents
    for f in files:
        if f.data:
            f.file_lba = cur_lba
            cur_lba += _align_up(len(f.data), SECTOR_SIZE) // SECTOR_SIZE
        else:
            f.file_lba = 0

    total_sectors = cur_lba

    def _pvd(is_joliet: bool) -> bytes:
        vd = bytearray(SECTOR_SIZE)
        vd[0] = 2 if is_joliet else 1
        vd[1:6] = b"CD001"
        vd[6] = 1
        sys_id = b"APPLE COMPUTER, INC.".ljust(32, b" ")
        vol_id = "Workshop CMS".encode("utf-16-be")[:32].ljust(32, b"\x00") if is_joliet else b"WORKSHOP_CMS".ljust(32, b" ")
        vd[8:40] = sys_id[:32]
        vd[40:72] = vol_id
        vd[80:88] = _both32(total_sectors)
        if is_joliet:
            vd[88:91] = b"%/E"  # UCS-2 Level 3 Joliet
        vd[120:124] = _both16(1)
        vd[124:128] = _both16(1)
        vd[128:132] = _both16(SECTOR_SIZE)
        pt_len = len(jol_pt_l) if is_joliet else len(iso_pt_l)
        pt_l_lba = jol_pt_l_lba if is_joliet else iso_pt_l_lba
        pt_m_lba = jol_pt_m_lba if is_joliet else iso_pt_m_lba
        vd[132:140] = _both32(pt_len)
        struct.pack_into("<I", vd, 140, pt_l_lba)
        struct.pack_into(">I", vd, 148, pt_m_lba)
        root_rec = _make_dir_record(
            root.joliet_lba if is_joliet else root.lba,
            root.joliet_size if is_joliet else root.size,
            True,
            b"\x00",
        )
        vd[156 : 156 + len(root_rec)] = root_rec
        pub = b"DELOWAR HOSSEN".ljust(128, b" ")
        app = b"WORKSHOP CMS DESKTOP 6.9.0".ljust(128, b" ")
        vd[318:446] = pub
        vd[574:702] = app
        ts = b"2026120210000000\x00"
        vd[813:830] = ts
        vd[830:847] = ts
        vd[881] = 1
        return bytes(vd)

    vdst = bytearray(SECTOR_SIZE)
    vdst[0] = 255
    vdst[1:6] = b"CD001"
    vdst[6] = 1

    with open(dmg_out, "wb") as out:
        # 16 system sectors
        out.write(b"\x00" * (16 * SECTOR_SIZE))
        out.write(_pvd(False))
        out.write(_pvd(True))
        out.write(vdst)

        def _write_padded(blob: bytes) -> None:
            out.write(blob)
            rem = len(blob) % SECTOR_SIZE
            if rem:
                out.write(b"\x00" * (SECTOR_SIZE - rem))

        _write_padded(iso_pt_l)
        _write_padded(iso_pt_m)
        _write_padded(jol_pt_l)
        _write_padded(jol_pt_m)

        for d in dirs:
            out.write(_build_iso_dir_bytes(d))
        for d in dirs:
            out.write(_build_joliet_dir_bytes(d))
        for f in files:
            if f.data:
                _write_padded(f.data)

    return dmg_out


def main() -> int:
    dmg_out = MACOS_DIR / f"Workshop-CMS-{APP_VERSION}-macOS.dmg"
    with tempfile.TemporaryDirectory() as td:
        stage = Path(td) / "stage"
        stage.mkdir(parents=True)
        _stage_macos_volume(stage)

        hdiutil = shutil.which("hdiutil")
        geniso = shutil.which("genisoimage") or shutil.which("mkisofs")
        if hdiutil:
            subprocess.run(
                [hdiutil, "create", "-volname", "Workshop CMS", "-srcfolder", str(stage), "-ov", "-format", "UDZO", str(dmg_out)],
                check=True,
            )
        elif geniso:
            subprocess.run(
                [geniso, "-V", "Workshop CMS", "-R", "-J", "-quiet", "-o", str(dmg_out), str(stage)],
                check=True,
            )
        else:
            build_iso_dmg(stage, dmg_out)

    print(f"Built macOS .dmg     : {dmg_out} ({dmg_out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
