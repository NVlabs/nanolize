"""Apply the shot cameras in scene order."""
import importlib


def apply():
    importlib.import_module("camera_s5").apply(['S5'])
    importlib.import_module("camera_s1_s4").apply(['S1', 'S4'])
