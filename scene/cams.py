"""Attach the calibrated onboard camera."""
import importlib


def apply():
    importlib.import_module("cams_c3").apply(['S1'])
