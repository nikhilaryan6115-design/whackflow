from src.embedder import cosine_similarity


def test_cosine_similarity_identical() -> None:
    assert round(cosine_similarity([1.0, 2.0], [1.0, 2.0]), 4) == 1.0
