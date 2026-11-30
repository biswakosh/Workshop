"""
Workshop Taxonomy APIs (`ws_includes/taxonomy.py`).
Python equivalent of WordPress `wp-includes/taxonomy.php`.
"""

from typing import Any, Optional
import ws_config
from ws_includes.class_ws_term import WS_Term
from ws_includes.db import wsdb
from ws_includes.formatting import slugify
from ws_includes.hooks import do_action
from ws_includes.query import create_or_get_term, get_terms as _query_get_terms

_registered_taxonomies: dict[str, dict[str, Any]] = {
    "category": {"label": "Categories", "object_type": ["post"], "hierarchical": True, "public": True},
    "post_tag": {"label": "Tags", "object_type": ["post"], "hierarchical": False, "public": True},
    "nav_menu": {"label": "Navigation Menus", "object_type": ["nav_menu_item"], "hierarchical": False, "public": False},
}


def register_taxonomy(taxonomy: str, object_type: list[str] | str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    """Create or modify a taxonomy object."""
    types = [object_type] if isinstance(object_type, str) else list(object_type)
    data = {"label": taxonomy.title(), "object_type": types, "hierarchical": False, "public": True}
    if args:
        data.update(args)
    _registered_taxonomies[taxonomy] = data
    return data


def taxonomy_exists(taxonomy: str) -> bool:
    """Determine whether any given taxonomy is registered."""
    return taxonomy in _registered_taxonomies


def get_taxonomy(taxonomy: str) -> Optional[dict[str, Any]]:
    """Retrieve taxonomy object."""
    return _registered_taxonomies.get(taxonomy)


def get_taxonomies(args: dict[str, Any] | None = None, output: str = "names") -> list[str] | dict[str, Any]:
    """Retrieve a list of registered taxonomy names or objects."""
    if output == "objects":
        return dict(_registered_taxonomies)
    return list(_registered_taxonomies.keys())


def get_term(term: int | str | WS_Term | dict[str, Any], taxonomy: str = "", output: str = "OBJECT", filter: str = "raw") -> Optional[Any]:
    """Get all Term data from database by Term ID or term object."""
    if isinstance(term, WS_Term):
        t_obj = term
    elif isinstance(term, dict):
        t_obj = WS_Term(term)
    elif str(term).isdigit():
        t_obj = WS_Term.get_instance(int(term), taxonomy)
    elif isinstance(term, str):
        # lookup by slug
        p = ws_config.WS_TABLE_PREFIX
        row = wsdb.get_row(
            f"""
            SELECT t.*, tt.term_taxonomy_id, tt.taxonomy, tt.description, tt.parent, tt.count
            FROM {p}terms t
            JOIN {p}term_taxonomy tt ON t.term_id = tt.term_id
            WHERE t.slug = ? AND (tt.taxonomy = ? OR ? = '')
            """,
            (term, taxonomy, taxonomy),
        )
        t_obj = WS_Term(row) if row else None
    else:
        return None

    if not t_obj:
        return None
    if output == "ARRAY_A":
        return t_obj.to_dict()
    return t_obj


def get_terms(args: dict[str, Any] | str | None = None) -> list[WS_Term]:
    """Retrieve terms in given taxonomies or query."""
    if isinstance(args, str):
        tax = args
        params: dict[str, Any] = {"taxonomy": tax}
    else:
        params = dict(args or {})
        tax = str(params.get("taxonomy", "category"))

    raw_terms = _query_get_terms(tax)
    return [WS_Term(t) for t in raw_terms]


def get_the_terms(post: int | Any, taxonomy: str) -> list[WS_Term]:
    """Retrieve the terms of the taxonomy that are attached to the post."""
    from ws_includes.query import get_post_terms
    pid = int(getattr(post, "ID", post) if hasattr(post, "ID") else (post["ID"] if isinstance(post, dict) else post))
    raw = get_post_terms(pid, taxonomy)
    return [WS_Term(r) for r in raw]


def wp_get_object_terms(object_ids: int | list[int], taxonomies: str | list[str], args: dict[str, Any] | None = None) -> list[WS_Term]:
    """Retrieve the terms associated with the given object(s) in the supplied taxonomies."""
    from ws_includes.query import get_post_terms
    ids = [object_ids] if isinstance(object_ids, int) else object_ids
    taxes = [taxonomies] if isinstance(taxonomies, str) else taxonomies
    res: list[WS_Term] = []
    for oid in ids:
        for t in taxes:
            res.extend([WS_Term(x) for x in get_post_terms(oid, t)])
    return res


def wp_set_object_terms(object_id: int, terms: int | str | list[Any], taxonomy: str, append: bool = False) -> list[int]:
    """Create Term and Taxonomy Relationships."""
    from ws_includes.query import set_post_terms
    if not isinstance(terms, list):
        terms = [terms]
    term_ids: list[int] = []
    for item in terms:
        if str(item).isdigit():
            term_ids.append(int(item))
        elif isinstance(item, str) and item.strip():
            term_ids.append(create_or_get_term(item.strip(), taxonomy))
    set_post_terms(object_id, term_ids, taxonomy)
    return term_ids


def wp_insert_term(term: str, taxonomy: str, args: dict[str, Any] | None = None) -> dict[str, int]:
    """Add a new term to the database."""
    params = dict(args or {})
    desc = str(params.get("description", ""))
    tid = create_or_get_term(term, taxonomy, desc)
    return {"term_id": tid, "term_taxonomy_id": tid}


def is_term(term: int | str, taxonomy: str = "", parent: int = 0) -> bool:
    """Check if term exists."""
    t = get_term(term, taxonomy)
    return t is not None


term_exists = is_term
