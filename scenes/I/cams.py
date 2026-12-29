"""Apply the shot cameras in scene order."""
import importlib


def apply():
    importlib.import_module("camera_s3").apply(['S3'])
    importlib.import_module("camera_s1").apply(['S1'])
