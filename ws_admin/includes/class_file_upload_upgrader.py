"""Workshop File Upload Upgrader (`ws_admin/includes/class_file_upload_upgrader.py`)."""
from pathlib import Path


class File_Upload_Upgrader:
    def __init__(self, form_field: str = "package", url_holder: str = "package_url") -> None:
        self.filename = ""
        self.package = ""


WP_File_Upload_Upgrader = File_Upload_Upgrader
