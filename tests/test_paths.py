from pathlib import Path

from bookstack_to_markdown.paths import ensure_unique_path, safe_name


def test_safe_name_strips_invalid_chars() -> None:
    assert safe_name('a/b:c*d?e"f<g>h|i') == "a_b_c_d_e_f_g_h_i"


def test_ensure_unique_path(tmp_path: Path) -> None:
    p = tmp_path / "x.md"
    p.write_text("a", encoding="utf-8")
    p2 = ensure_unique_path(p)
    assert p2 != p
    assert p2.name.startswith("x__")

