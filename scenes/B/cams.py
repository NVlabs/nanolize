"""Apply the shot cameras in scene order."""
import importlib


def apply():
    importlib.import_module("camera_s2").apply(['S2'])
    importlib.import_module("camera_s1_s4").apply(['S1', 'S4'])
    importlib.import_module("camera_s3").apply(['S3'])
