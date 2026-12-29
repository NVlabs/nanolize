"""Apply the shot cameras in scene order."""
import importlib


def apply():
    importlib.import_module("camera_s1_s5").apply(['S1', 'S5'])
    importlib.import_module("camera_s2_s4").apply(['S2', 'S4'])
