"""Apply the shot cameras in scene order."""
import importlib


def apply():
    importlib.import_module("camera_s1").apply(['S1'])
    importlib.import_module("camera_s2_s3_s4_s5").apply(['S2', 'S3', 'S4', 'S5'])
