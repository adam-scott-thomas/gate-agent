"""Tests for pluggable mode sources."""

import os
from pathlib import Path

from gate_agent.mode_sources import (
    from_static, from_env, from_file, from_callback, escalating,
)


class TestStaticSource:
    def test_returns_fixed_value(self):
        source = from_static(0.5)
        assert source() == 0.5
        assert source() == 0.5

    def test_zero(self):
        assert from_static(0.0)() == 0.0

    def test_max(self):
        assert from_static(1.0)() == 1.0


class TestEnvSource:
    def test_reads_env_var(self, monkeypatch):
        monkeypatch.setenv("GATE_MODE", "0.7")
        source = from_env()
        assert source() == 0.7

    def test_default_when_unset(self, monkeypatch):
        monkeypatch.delenv("GATE_MODE", raising=False)
        source = from_env(default=0.2)
        assert source() == 0.2

    def test_clamps_high(self, monkeypatch):
        monkeypatch.setenv("GATE_MODE", "5.0")
        source = from_env()
        assert source() == 1.0

    def test_clamps_low(self, monkeypatch):
        monkeypatch.setenv("GATE_MODE", "-1.0")
        source = from_env()
        assert source() == 0.0

    def test_invalid_returns_default(self, monkeypatch):
        monkeypatch.setenv("GATE_MODE", "not_a_number")
        source = from_env(default=0.3)
        assert source() == 0.3

    def test_custom_var_name(self, monkeypatch):
        monkeypatch.setenv("MY_MODE", "0.8")
        source = from_env(var="MY_MODE")
        assert source() == 0.8


class TestFileSource:
    def test_reads_from_file(self, tmp_path):
        f = tmp_path / "mode.txt"
        f.write_text("0.6")
        source = from_file(f)
        assert source() == 0.6

    def test_updates_on_change(self, tmp_path):
        f = tmp_path / "mode.txt"
        f.write_text("0.2")
        source = from_file(f)
        assert source() == 0.2
        f.write_text("0.9")
        assert source() == 0.9

    def test_missing_file_returns_default(self, tmp_path):
        source = from_file(tmp_path / "nope.txt", default=0.1)
        assert source() == 0.1

    def test_clamps(self, tmp_path):
        f = tmp_path / "mode.txt"
        f.write_text("99")
        assert from_file(f)() == 1.0


class TestCallbackSource:
    def test_wraps_callable(self):
        counter = {"n": 0}
        def my_fn():
            counter["n"] += 1
            return counter["n"] * 0.1
        source = from_callback(my_fn)
        assert source() == 0.1
        assert source() == 0.2


class TestEscalatingSource:
    def test_increases(self):
        source = escalating(start=0.0, step=0.25)
        assert source() == 0.0
        assert source() == 0.25
        assert source() == 0.5
        assert source() == 0.75

    def test_caps_at_max(self):
        source = escalating(start=0.8, step=0.5, cap=1.0)
        assert source() == 0.8
        assert source() == 1.0
        assert source() == 1.0
