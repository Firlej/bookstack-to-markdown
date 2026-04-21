from bookstack_to_markdown.rewrite import normalize_bookstack_image_path


def test_normalize_scaled_variant_with_two_numbers() -> None:
    assert (
        normalize_bookstack_image_path("https://x/uploads/images/gallery/2024-01/scaled-840-0/a.png")
        == "https://x/uploads/images/gallery/2024-01/a.png"
    )


def test_normalize_scaled_variant_with_trailing_dash() -> None:
    assert (
        normalize_bookstack_image_path("https://x/uploads/images/gallery/2024-01/scaled-1680-/a.png")
        == "https://x/uploads/images/gallery/2024-01/a.png"
    )

