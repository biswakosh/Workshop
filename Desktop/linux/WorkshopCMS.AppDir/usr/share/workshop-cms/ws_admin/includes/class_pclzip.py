"""PclZip Archive Compatibility (`ws_admin/includes/class_pclzip.py`)."""
import zipfile
from pathlib import Path


class PclZip:
    def __init__(self, zipname: str | Path) -> None:
        self.zipname = str(zipname)

    def extract(self, path: str = ".") -> bool:
        if Path(self.zipname).is_file():
            with zipfile.ZipFile(self.zipname, "r") as zf:
                zf.extractall(path)
            return True
        return False

    def create(self, filelist: list[str]) -> bool:
        with zipfile.ZipFile(self.zipname, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in filelist:
                if Path(f).is_file():
                    zf.write(f, Path(f).name)
        return True
