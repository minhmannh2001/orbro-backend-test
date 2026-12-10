"""JpegSplitter turns arbitrary chunks of an image2pipe stream into whole JPEGs."""
from backend.jpeg import JpegSplitter

A = b"\xff\xd8" + b"image-a\xff\x00data" + b"\xff\xd9"
B = b"\xff\xd8" + b"image-b" + b"\xff\xd9"


def feed_all(chunks):
    splitter = JpegSplitter()
    return [img for chunk in chunks for img in splitter.feed(chunk)]


def test_image_cut_across_many_chunks_comes_out_whole():
    stream = A + B
    for size in (1, 2, 3, 5):  # also cuts inside the SOI and EOI markers
        chunks = [stream[i:i + size] for i in range(0, len(stream), size)]
        assert feed_all(chunks) == [A, B], size


def test_many_images_in_one_chunk_come_out_in_order():
    assert feed_all([A + B + A]) == [A, B, A]


def test_garbage_before_soi_is_dropped():
    assert feed_all([b"junk\xff\x12", b"more" + A]) == [A]


def test_unfinished_image_is_held_until_its_eoi_arrives():
    splitter = JpegSplitter()
    assert splitter.feed(A[:-1]) == []
    assert splitter.feed(A[-1:]) == [A]
