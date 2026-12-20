# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The copy a product report holds of a picture (nanolize.product_evidence.picture): one still PNG picture, and
nothing a file carries beside it.

Every file is written here chunk by chunk: the picture the comparison writes (product_visual._picture), plain
pictures of every colour type, files that carry a text wherever a chunk has room for one, headers that name no
picture a report holds, an animation, picture data that are more or less than the rows the header names.
"""
import hashlib
import struct
import unittest
import zlib
from unittest import mock

import test_product_evidence as records
from nanolize import product_evidence as evidence
from nanolize import product_visual

SIGN = b"\x89PNG\r\n\x1a\n"
TEXT = b"PRIVATE_TEXT /srv/private/render --token=abc"  # what no file brings into a report
SAMPLES = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}  # the samples of a pixel, by the colour type of the header
# The colour types of the PNG standard and the bit depths it allows each.
ALLOWED = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
SIDE = 16384  # the longest side of a picture a report holds, in pixels, as the guide says it
INFLATER = zlib.decompressobj


def chunk(kind, data=b""):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def header(width=4, height=2, depth=8, colour=2, compression=0, filtering=0, interlace=0):
    return chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, colour, compression, filtering, interlace))


def lines(width=4, height=2, depth=8, colour=2, filters=(0,)):
    """The rows of a picture as a PNG file holds them before they are compressed: of each row the byte that names
    its filter (``filters`` in turn) and then the bytes of its pixels, which are different in every row."""
    size = (width * SAMPLES.get(colour, 1) * depth + 7) // 8
    return b"".join(bytes([filters[row % len(filters)]]) + bytes((row * 31 + place * 7 + 5) % 256 for place in range(size))
                    for row in range(height))


def data(packed):
    return chunk(b"IDAT", packed)


def stream(raw, **how):
    """``raw`` compressed in another way than zlib.compress does it (the arguments of zlib.compressobj)."""
    made = zlib.compressobj(**how)
    return made.compress(raw) + made.flush()


def png(head=None, before=b"", picture=None, after=b"", end=None):
    """A PNG file: the signature, the header ``head``, the chunks ``before``, the picture data ``picture``, the
    chunks ``after`` and the end. What is not given is that of a picture of 4 by 2 pixels of 8-bit RGB."""
    return (SIGN + (header() if head is None else head) + before + (data(zlib.compress(lines())) if picture is None else picture)
            + after + (chunk(b"IEND") if end is None else end))


def of(width, height, depth, colour, before=b"", **more):
    """A PNG file of a picture of that size and kind, with the rows ``lines`` makes of it."""
    return png(header(width, height, depth, colour), before, data(zlib.compress(lines(width, height, depth, colour))), **more)


def palette(colours):
    return chunk(b"PLTE", bytes(place % 256 for place in range(3 * colours)))


def chunks(raw):
    """The chunks of the PNG file ``raw`` as [(type, data)]: the tests' own reader, which checks nothing."""
    found, at = [], len(SIGN)
    while at < len(raw):
        length, kind = struct.unpack_from(">I4s", raw, at)
        found.append((kind, raw[at + 8:at + 8 + length]))
        at += 12 + length
    return found


def rows(raw):
    """The rows a PNG file's picture data inflate to."""
    return zlib.decompress(b"".join(body for kind, body in chunks(raw) if kind == b"IDAT"))


PLAIN = png()
# The chunks a PNG file may hold beside its picture, each in the shape the standard gives it.
BESIDE = {b"gAMA": struct.pack(">I", 45455), b"cHRM": struct.pack(">8I", 31270, 32900, 64000, 33000, 30000, 60000, 15000, 6000),
          b"sRGB": b"\0", b"sBIT": bytes([8, 8, 8]), b"pHYs": struct.pack(">IIB", 2835, 2835, 1), b"cICP": bytes([1, 13, 0, 1]),
          b"bKGD": bytes(6), b"hIST": bytes(2), b"sPLT": b"names\0\x08" + bytes(6), b"tIME": bytes(7), b"eXIf": b"MM\0*",
          b"iCCP": b"profile\0\0" + zlib.compress(TEXT), b"tEXt": b"Comment\0" + TEXT, b"zTXt": b"Software\0\0" + zlib.compress(TEXT),
          b"iTXt": b"Title\0\0\0\0\0" + TEXT, b"prVt": TEXT}


class Inflater:
    """zlib's inflater, which notes of each call how many bytes it was allowed to give and how many it gave."""

    def __init__(self, calls):
        self.own, self.calls = INFLATER(), calls

    def decompress(self, packed, max_length=0):
        made = self.own.decompress(packed, max_length)
        self.calls.append((max_length, len(made)))
        return made

    def __getattr__(self, name):
        return getattr(self.own, name)


def watched(raw):
    """(the copy of ``raw``, [(the bytes a call of the inflater was allowed to give, the bytes it gave)])."""
    calls = []
    with mock.patch.object(zlib, "decompressobj", lambda: Inflater(calls)):
        return evidence.picture(raw), calls


class CopyTests(unittest.TestCase):
    def test_the_copy_of_a_picture_the_comparison_wrote_is_that_file_and_shows_its_pixels(self):
        width, height = 7, 5
        levels = [bytes((80 * channel + 16 * row + 3 * column) % 256 for row in range(height) for column in range(width))
                  for channel in range(3)]  # of red, green and blue
        red, green, blue = (b"".join(struct.pack("<H", product_visual.LEVEL * level) for level in plane) for plane in levels)
        raw = product_visual._picture(width, height, green, blue, red)
        made = evidence.picture(raw)
        self.assertEqual(made, raw)
        self.assertEqual([kind for kind, _ in chunks(made)], [b"IHDR", b"IDAT", b"IEND"])
        self.assertEqual(chunks(made)[0][1], struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        # The rows of the copy are the pixels the comparison gave its writer: red, green and blue of each, row by row.
        self.assertEqual(rows(made), b"".join(
            b"\0" + bytes(levels[channel][row * width + column] for column in range(width) for channel in range(3))
            for row in range(height)))

    def test_a_plain_picture_of_every_colour_type_and_bit_depth_is_copied_as_it_is(self):
        for colour, depths in ALLOWED.items():
            for depth in depths:
                colours = palette(1 << depth) if colour == 3 else b""
                raw = png(header(5, 6, depth, colour), colours, data(zlib.compress(lines(5, 6, depth, colour, filters=(0, 1, 2, 3, 4)))))
                made = evidence.picture(raw)
                self.assertEqual(made, raw, (colour, depth))
                self.assertEqual(rows(made), lines(5, 6, depth, colour, filters=(0, 1, 2, 3, 4)), (colour, depth))
        # The widest and the highest picture a report holds.
        self.assertEqual(evidence.MAX_SIDE, SIDE)
        for width, height in ((SIDE, 1), (1, SIDE), (SIDE, 3)):
            raw = of(width, height, 1, 0)
            self.assertEqual(evidence.picture(raw), raw, (width, height))

    def test_a_header_that_names_no_picture_a_report_holds_is_refused(self):
        # Each file holds the rows its header would name if the header were taken: nothing but the header is wrong.
        def named(*facts, size=None):
            width, height, depth, colour = facts[:4]
            packed = zlib.compress(lines(width, height, depth, colour)) if size is None else zlib.compress(bytes(size))
            return png(header(*facts), palette(2) if colour == 3 else b"", data(packed))

        self.assertEqual(evidence.picture(named(1, 1, 8, 2)), named(1, 1, 8, 2))
        for name, raw in (
                ("no pixels", named(0, 0, 8, 2)), ("no width", named(0, 2, 8, 2)), ("no height", named(4, 0, 8, 2)),
                ("wider than a report holds", named(SIDE + 1, 1, 1, 0)), ("higher than a report holds", named(1, SIDE + 1, 1, 0)),
                ("the largest numbers a header holds", named(2 ** 31 - 1, 2 ** 31 - 1, 8, 2, size=26)),
                ("a size above them", named(2 ** 32 - 1, 1, 8, 2, size=26)),
                ("a bit depth and a colour type there are not", named(4, 2, 3, 9, size=26)),
                *(("colour type %d" % colour, named(4, 2, 8, colour, size=2 * (1 + 4 * samples)))
                  for colour, samples in ((1, 1), (5, 1), (7, 4), (8, 1), (255, 1))),
                *(("%d bits of colour type %d" % (depth, colour), named(4, 2, depth, colour))
                  for colour in ALLOWED for depth in (0, 1, 2, 3, 4, 5, 8, 12, 16, 32) if depth not in ALLOWED[colour]),
                ("another compression", named(1, 1, 8, 2, 1)), ("another filter method", named(1, 1, 8, 2, 0, 1)),
                # (One pixel is stored the same way with interlacing and without.)
                ("interlaced", named(1, 1, 8, 2, 0, 0, 1)), ("interlaced in no known way", named(1, 1, 8, 2, 0, 0, 7)),
                ("a header of 12 bytes", png(chunk(b"IHDR", struct.pack(">IIBBBB", 4, 2, 8, 2, 0, 0)))),
                ("a header of 14 bytes", png(chunk(b"IHDR", struct.pack(">IIBBBBBB", 4, 2, 8, 2, 0, 0, 0, 0)))),
                ("no header", png(b"")), ("two headers", png(header() + header())), ("a header behind the picture data", png(after=header())),
                ("the header behind another chunk", png(chunk(b"gAMA", BESIDE[b"gAMA"]) + header()))):
            self.assertIsNone(evidence.picture(raw), name)

    def test_no_chunk_beside_the_picture_is_in_a_copy(self):
        # Whatever its type, its length and what it holds; before the picture data, behind them, and both.
        for kind, body in (*BESIDE.items(), (b"gAMA", TEXT), (b"pHYs", TEXT * 24000), (b"sRGB", TEXT), (b"cHRM", TEXT), (b"sBIT", TEXT),
                           (b"cICP", TEXT), (b"PLTE", TEXT), (b"PLTE", TEXT + b"!"), (b"PLTE", bytes(12)), (b"gAMA", b"")):
            for raw in (png(before=chunk(kind, body)), png(after=chunk(kind, body)), png(before=chunk(kind, body), after=chunk(kind, body))):
                made = evidence.picture(raw)
                self.assertEqual(made, PLAIN, (kind, body[:20]))
                self.assertNotIn(TEXT, made, kind)
        loud = b"".join(chunk(kind, body) for kind, body in BESIDE.items())
        self.assertEqual(evidence.picture(png(before=loud + chunk(b"gAMA", TEXT) * 200, after=loud)), PLAIN)
        # A picture with an alpha channel has no transparency beside it, and a grey one no palette.
        for colour, body in ((4, bytes(4)), (6, bytes(8)), (4, TEXT), (6, TEXT)):
            self.assertEqual(evidence.picture(of(4, 2, 8, colour, chunk(b"tRNS", body))), of(4, 2, 8, colour), colour)
        for colour in (0, 4, 6):
            self.assertEqual(evidence.picture(of(4, 2, 8, colour, palette(4))), of(4, 2, 8, colour), colour)
        # The palette and the transparency of a picture that has them stay, and nothing else does.
        for colour, own in ((3, palette(4) + chunk(b"tRNS", bytes(4))), (0, chunk(b"tRNS", bytes(2))), (2, chunk(b"tRNS", bytes(6)))):
            made = evidence.picture(of(4, 2, 8, colour, loud + own + loud, after=loud))
            self.assertEqual(made, of(4, 2, 8, colour, own), colour)
            self.assertNotIn(TEXT, made)

    def test_a_palette_is_the_one_of_a_palette_picture_before_its_picture_data(self):
        for depth, colours in ((8, 1), (8, 4), (8, 256), (4, 16), (2, 4), (1, 2), (1, 1)):
            raw = of(4, 2, depth, 3, palette(colours))
            self.assertEqual(evidence.picture(raw), raw, (depth, colours))
        for name, depth, own in (
                ("no palette", 8, b""), ("two palettes", 8, palette(4) + palette(4)), ("a palette of no colour", 8, chunk(b"PLTE")),
                ("a palette of no colour before one of four", 8, chunk(b"PLTE") + palette(4)),
                ("a palette of four bytes", 8, chunk(b"PLTE", bytes(4))), ("a palette that is the text", 8, chunk(b"PLTE", TEXT)),
                ("more colours than 8 bits name", 8, palette(257)), ("more colours than 4 bits name", 4, palette(17)),
                ("more colours than one bit names", 1, palette(3))):
            self.assertIsNone(evidence.picture(of(4, 2, depth, 3, own)), name)
        self.assertIsNone(evidence.picture(of(4, 2, 8, 3, after=palette(4))), "a palette behind the picture data")
        self.assertIsNone(evidence.picture(of(4, 2, 8, 3, palette(4), after=palette(4))), "a second palette behind the picture data")

    def test_a_transparency_has_the_size_its_colour_type_gives_it(self):
        def clear(*samples):
            return chunk(b"tRNS", struct.pack(">%dH" % len(samples), *samples))

        for depth, colour, own in ((8, 0, clear(255)), (16, 0, clear(65535)), (1, 0, clear(1)), (8, 2, clear(255, 0, 255)),
                                   (16, 2, clear(65535, 256, 0)), (8, 3, palette(4) + chunk(b"tRNS", b"\x80")),
                                   (8, 3, palette(4) + chunk(b"tRNS", bytes(4))), (1, 3, palette(2) + chunk(b"tRNS", bytes(2)))):
            raw = of(4, 2, depth, colour, own)
            self.assertEqual(evidence.picture(raw), raw, (depth, colour, own))
        for name, depth, colour, own in (
                ("one byte of a grey picture", 8, 0, chunk(b"tRNS", b"\0")), ("three samples of a grey picture", 8, 0, clear(0, 0, 0)),
                ("a sample 8 bits do not hold", 8, 0, clear(256)), ("a sample one bit does not hold", 1, 0, clear(2)),
                ("one sample of an RGB picture", 8, 2, clear(0)), ("four samples of an RGB picture", 8, 2, clear(0, 0, 0, 0)),
                ("a sample of an RGB picture that 8 bits do not hold", 8, 2, clear(0, 0, 256)),
                ("the text", 8, 2, chunk(b"tRNS", TEXT)), ("six bytes of the text", 8, 2, chunk(b"tRNS", TEXT[:6])),
                ("no byte of a palette picture", 8, 3, palette(4) + chunk(b"tRNS")),
                ("more bytes than the palette has colours", 8, 3, palette(4) + chunk(b"tRNS", bytes(5))),
                ("before the palette", 8, 3, chunk(b"tRNS", bytes(4)) + palette(4)),
                ("twice", 8, 2, clear(0, 0, 0) + clear(0, 0, 0)), ("twice in a palette picture", 8, 3, palette(4) + chunk(b"tRNS", b"\0") * 2)):
            self.assertIsNone(evidence.picture(of(4, 2, depth, colour, own)), name)
        for colour, own in ((0, clear(0)), (2, clear(0, 0, 0))):
            self.assertIsNone(evidence.picture(of(4, 2, 8, colour, after=own)), "behind the picture data")
            self.assertIsNone(evidence.picture(of(4, 2, 8, colour, own, after=own)), "a second one behind the picture data")
        self.assertIsNone(evidence.picture(of(4, 2, 8, 3, palette(4), after=chunk(b"tRNS", b"\0"))), "behind the picture data")

    def test_the_picture_data_are_one_stream_of_exactly_the_rows_the_header_names(self):
        whole = lines()  # two rows of thirteen bytes
        right = zlib.compress(whole)
        for name, packed in (
                ("the text and no stream", TEXT), ("the text behind the stream's end", right + TEXT),
                ("one byte behind the stream's end", right + b"\0"), ("no byte", b""),
                ("two streams", zlib.compress(whole[:13]) + zlib.compress(whole[13:])),
                ("a second stream of nothing", right + zlib.compress(b"")),
                ("a stream without its last byte", right[:-1]), ("a stream without its checksum", right[:-4]),
                ("half a stream", right[:8]), ("a stream with another checksum", right[:-1] + bytes([right[-1] ^ 1])),
                ("a byte fewer than the rows", zlib.compress(whole[:-1])), ("a byte more than the rows", zlib.compress(whole + b"\0")),
                ("a row fewer", zlib.compress(whole[:13])), ("a row more", zlib.compress(whole + whole[:13])), ("no rows", zlib.compress(b"")),
                ("a megabyte where the rows are 26 bytes", zlib.compress(bytes(1 << 20))),
                ("a stream without the header of zlib", stream(whole, wbits=-15)), ("a gzip stream", stream(whole, wbits=31)),
                ("a stream that needs a dictionary", stream(whole, zdict=whole)),
                ("a filter there is not", zlib.compress(lines(filters=(5,)))), ("in the second row", zlib.compress(lines(filters=(0, 5)))),
                ("the last filter a byte names", zlib.compress(lines(filters=(4, 255))))):
            self.assertIsNone(evidence.picture(png(picture=data(packed))), name)
        for kind in range(5):
            raw = png(picture=data(zlib.compress(lines(filters=(kind,)))))
            self.assertEqual(evidence.picture(raw), raw, kind)
        for level in (0, 1, 9):  # the stream stays the file's own, however it was compressed
            raw = png(picture=data(zlib.compress(whole, level)))
            self.assertEqual(evidence.picture(raw), raw, level)

    def test_picture_data_in_several_chunks_are_one_chunk_of_the_copy(self):
        packed = zlib.compress(lines(64, 64))
        cut = (packed[:1], b"", packed[1:40], packed[40:], b"")
        made = evidence.picture(png(header(64, 64), picture=b"".join(data(piece) for piece in cut)))
        self.assertEqual(made, of(64, 64, 8, 2))
        self.assertEqual(rows(made), lines(64, 64))
        self.assertIsNone(evidence.picture(png(picture=data(zlib.compress(lines())) + data(TEXT))), "a second chunk that is the text")
        self.assertIsNone(evidence.picture(png(picture=b"")), "no picture data")
        self.assertIsNone(evidence.picture(png(picture=data(b"") + data(b""))), "picture data of no byte")
        # Chunks of picture data follow one another: nothing stands between two of them.
        for kind in (b"tEXt", b"gAMA", b"prVt", b"PLTE", b"tRNS"):
            apart = png(header(64, 64), picture=data(packed[:40]) + chunk(kind, BESIDE.get(kind, bytes(6))) + data(packed[40:]))
            self.assertIsNone(evidence.picture(apart), kind)

    def test_a_file_never_makes_its_reader_inflate_more_than_its_header_names(self):
        much = zlib.compress(bytes(16 << 20), 9)  # 16 MiB in 16 KB
        # 26 bytes of rows: one byte more is asked for, to see that the stream goes on, and no further.
        made, calls = watched(png(picture=data(much)))
        self.assertIsNone(made)
        self.assertEqual(calls, [(27, 27)])
        # A header that names more than a report holds: nothing is inflated at all.
        for width, height in ((60000, 60000), (2 ** 31 - 1, 2 ** 31 - 1), (SIDE + 1, SIDE)):
            self.assertEqual(watched(png(header(width, height, 8, 0), picture=data(much))), (None, []), (width, height))
        # The largest picture a header may name (2 GiB of rows) over 26 bytes: a piece is asked for, 26 bytes are given.
        self.assertEqual(watched(png(header(SIDE, SIDE, 16, 6))), (None, [(evidence.MAX_PICTURE_BYTES, 26)]))
        # The rows of a picture are inflated a piece at a time, never as a whole: here 193 bytes a row, 64 rows.
        raw, size = of(64, 64, 8, 2), 64 * 193
        for piece in (1000, 193, 100, size - 1, size, size + 1, size + 2, 1):
            with mock.patch.object(evidence, "MAX_PICTURE_BYTES", piece):
                made, calls = watched(raw)
            self.assertEqual(made, raw, piece)
            self.assertTrue(all(0 < allowed <= piece and given <= allowed for allowed, given in calls), (piece, calls[:3]))
            self.assertEqual(sum(given for _, given in calls), size, piece)
        made, calls = watched(raw)
        self.assertEqual((made, calls), (raw, [(size + 1, size)]))
        # A filter there is not is found in whatever piece its row begins.
        wrong = bytearray(lines(64, 64))
        wrong[40 * 193] = 5
        for piece in (1000, 193, 1 << 20):
            with mock.patch.object(evidence, "MAX_PICTURE_BYTES", piece):
                self.assertIsNone(evidence.picture(png(header(64, 64), picture=data(zlib.compress(bytes(wrong))))), piece)

    def test_the_end_is_empty_and_the_last_chunk_and_every_checksum_holds(self):
        for name, raw in (
                ("an end that holds the text", png(end=chunk(b"IEND", TEXT))), ("an end that holds a byte", png(end=chunk(b"IEND", b"\0"))),
                ("no end", png(end=b"")), ("two ends", png(end=chunk(b"IEND") * 2)), ("a chunk behind the end", PLAIN + chunk(b"tEXt", TEXT)),
                ("picture data behind the end", png(picture=b"") + data(zlib.compress(lines())) + chunk(b"IEND")),
                ("a byte behind the end", PLAIN + b"\0"), ("the text behind the end", PLAIN + TEXT), ("a second picture", PLAIN + PLAIN)):
            self.assertIsNone(evidence.picture(raw), name)
        # The checksum of every chunk is read, of one the copy leaves out as much as of one it holds.
        loud = of(4, 2, 8, 3, chunk(b"tEXt", TEXT) + palette(4) + chunk(b"tRNS", bytes(4)))
        self.assertEqual([kind for kind, _ in chunks(loud)], [b"IHDR", b"tEXt", b"PLTE", b"tRNS", b"IDAT", b"IEND"])
        at = len(SIGN)
        for kind, body in chunks(loud):
            at += 12 + len(body)
            wrong = bytearray(loud)
            wrong[at - 1] ^= 1
            self.assertIsNone(evidence.picture(bytes(wrong)), kind)
        self.assertEqual(at, len(loud))

    def test_an_animation_is_refused_and_not_cut_to_its_first_picture(self):
        control = chunk(b"fcTL", struct.pack(">IIIIIHHBB", 0, 4, 2, 0, 0, 1, 1, 0, 0))
        second = chunk(b"fdAT", struct.pack(">I", 2) + zlib.compress(lines()))
        moving = png(before=chunk(b"acTL", struct.pack(">II", 2, 0)) + control, after=control + second)
        self.assertIsNone(evidence.picture(moving))
        for name, part in (("acTL", chunk(b"acTL", struct.pack(">II", 2, 0))), ("fcTL", control), ("fdAT", second), ("an empty acTL", chunk(b"acTL"))):
            self.assertIsNone(evidence.picture(png(before=part)), name)
            self.assertIsNone(evidence.picture(png(after=part)), name)

    def test_what_is_refused_is_none_and_nothing_is_raised(self):
        loud = of(4, 2, 8, 3, chunk(b"tEXt", TEXT) + palette(4) + chunk(b"tRNS", bytes(4)))
        self.assertEqual(evidence.picture(loud), of(4, 2, 8, 3, palette(4) + chunk(b"tRNS", bytes(4))))
        # A file that is cut anywhere, and one of which any one byte is another, is no picture.
        for raw in (PLAIN, loud):
            for size in range(len(raw)):
                self.assertIsNone(evidence.picture(raw[:size]), size)
            for place in range(len(raw)):
                wrong = bytearray(raw)
                wrong[place] ^= 0x20
                self.assertIsNone(evidence.picture(bytes(wrong)), place)
        # Whatever a chunk holds under a checksum that is right, the answer is a picture's bytes or None.
        answers = set()
        for place in range(13):
            for value in (0, 1, 2, 3, 4, 6, 7, 9, 16, 64, 128, 255):
                named = bytearray(struct.pack(">IIBBBBB", 4, 2, 8, 2, 0, 0, 0))
                named[place] = value
                answers.add(type(evidence.picture(png(chunk(b"IHDR", bytes(named)), palette(4) + chunk(b"tRNS", bytes(6))))))
        packed = zlib.compress(lines())
        for place in range(len(packed)):
            for value in (0, 1, 0x55, 0xff):
                answers.add(type(evidence.picture(png(picture=data(packed[:place] + bytes([value]) + packed[place + 1:])))))
        for size in range(16):
            for kind in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"):
                answers.add(type(evidence.picture(SIGN + chunk(kind, bytes(size)))))
                answers.add(type(evidence.picture(png(header(4, 2, 8, 3), chunk(kind, bytes(size))))))
        self.assertEqual(answers, {bytes, type(None)})


class ReportTests(records.Job):
    def test_a_frame_with_a_file_that_is_no_picture_a_report_holds_is_counted_and_not_shown(self):
        # The file has the digest the row recorded, so the report reads it. Each of them is left out as "unreadable".
        moving = png(before=chunk(b"acTL", struct.pack(">II", 1, 0)))
        for name, raw in (("an animation", moving), ("interlaced", png(header(4, 2, 8, 2, 0, 0, 1))), ("no pixels", png(header(0, 0))),
                          ("an end that holds the text", png(end=chunk(b"IEND", TEXT))),
                          ("the text behind the stream", png(picture=data(zlib.compress(lines()) + TEXT))),
                          ("a megabyte where the rows are 26 bytes", png(picture=data(zlib.compress(bytes(1 << 20)))))):
            entry = self.pictures(17)
            (self.directory / "film" / records.FOLDER / "frame-17-candidate.png").write_bytes(raw)
            entry["sha256"][1] = hashlib.sha256(raw).hexdigest()
            shown = self.only(self.record(records.measured(evidence=[entry])))
            self.assertEqual((shown["frames"], shown["left_out"]), ([], {"changed": 0, "unreadable": 1, "too_large": 0}), name)
        # A file that carries a text beside its picture is shown, and the report's copy holds the picture alone.
        loud = png(before=b"".join(chunk(kind, body) for kind, body in BESIDE.items()), after=chunk(b"gAMA", TEXT))
        entry = self.pictures(17)
        (self.directory / "film" / records.FOLDER / "frame-17-candidate.png").write_bytes(loud)
        entry["sha256"][1] = hashlib.sha256(loud).hexdigest()
        record = self.record(records.measured(evidence=[entry]))
        shown = evidence.shown(record)
        self.assertEqual(len(self.only(record)["frames"]), 1)
        evidence.place(shown, record, self.site)
        self.assertEqual((self.site / "evidence" / "film" / records.FOLDER / "frame-17-candidate.png").read_bytes(), PLAIN)
        for path in self.site.rglob("*.png"):
            self.assertNotIn(TEXT, path.read_bytes(), path.name)


if __name__ == "__main__":
    unittest.main()
