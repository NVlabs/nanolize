"""The camera of each shot, as chosen by blind comparison among the proposals (written by the scheduler)."""
import importlib


def apply():
    importlib.import_module("cams_c2").apply(['S1', 'S4', 'S5'])
