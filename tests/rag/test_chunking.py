from rag.chunking import split_text, stable_chunk_id


def test_chunk_id_stable():
    text = "这是一个测试文本。" * 120
    c1 = split_text(text, chunk_size=120, overlap=20)
    c2 = split_text(text, chunk_size=120, overlap=20)
    ids1 = [stable_chunk_id("dbd_data/a.txt", i) for i, _ in enumerate(c1)]
    ids2 = [stable_chunk_id("dbd_data/a.txt", i) for i, _ in enumerate(c2)]
    assert ids1 == ids2
