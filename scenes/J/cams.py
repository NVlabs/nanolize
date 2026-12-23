"""The camera of each shot, as chosen by blind comparison among the proposals (written by the scheduler)."""
import importlib


def apply():
    importlib.import_module("cams_c1").apply(['S4'])
    importlib.import_module("cams_c2").apply(['S3'])
    importlib.import_module("cams_c3").apply(['S2', 'S5'])
