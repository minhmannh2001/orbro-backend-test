"""Splits a byte stream of concatenated JPEGs (ffmpeg image2pipe) into whole images."""

SOI, EOI = b"\xff\xd8", b"\xff\xd9"


class JpegSplitter:
    def __init__(self):
        self._buf = bytearray()

    def feed(self, chunk: bytes) -> list[bytes]:
        """Add any chunk of the stream; return the images it completed, in order."""
        self._buf += chunk
        images = []
        while True:
            start = self._buf.find(SOI)
            if start == -1:  # nothing that could become an image: keep a trailing 0xFF in case SOI was split
                del self._buf[:-1]
                return images
            end = self._buf.find(EOI, start + 2)
            if end == -1:
                del self._buf[:start]
                return images
            images.append(bytes(self._buf[start:end + 2]))
            del self._buf[:end + 2]
