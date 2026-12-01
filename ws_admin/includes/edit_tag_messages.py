"""Tag & Category Admin Messages (`ws_admin/includes/edit_tag_messages.py`)."""
TAG_MESSAGES = {
    "category": {1: "Category added.", 2: "Category deleted.", 3: "Category updated."},
    "post_tag": {1: "Tag added.", 2: "Tag deleted.", 3: "Tag updated."},
}


def get_tag_message(taxonomy: str, code: int) -> str:
    return TAG_MESSAGES.get(taxonomy, {}).get(code, "")
