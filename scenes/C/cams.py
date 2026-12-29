"""Apply the shot cameras in scene order."""
import importlib


def apply():
    importlib.import_module("camera_s2_s3").apply(['S2', 'S3'])
    importlib.import_module("camera_s4").apply(['S4'])
    importlib.import_module("camera_s1").apply(['S1'])
