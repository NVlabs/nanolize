"""The camera of each shot, as chosen by blind comparison among the proposals (written by the scheduler)."""
import importlib


def apply():
    importlib.import_module("cams_c1").apply(['S2', 'S3', 'S5'])
    importlib.import_module("cams_c3").apply(['S1', 'S4', 'S6'])
