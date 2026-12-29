"""Sanitising rules shared by the evidence collectors."""
import re
from pathlib import Path

A = Path(__file__).resolve().parents[1]
user = Path.home().name
SUBSTITUTIONS = [
    (re.compile(re.escape(str(A)).replace(r"\\", r"(?:\\\\|\\|/)"), re.I), "<audit>"),
    (re.compile(r"(?:[A-Z]:|/c)(?:\\\\|\\|/)Users(?:\\\\|\\|/)" + re.escape(user), re.I), "<home>"),
    (re.compile(r"\b" + re.escape(user) + r"\b", re.I), "<user>"),
    (re.compile(r"(?:(?:[A-Z]:)?[^\s\"']*?)OneDrive(?:\\\\|\\|/)Desktop(?:\\\\|\\|/)New folder", re.I), "<workspace>"),
    # passwords of throwaway test roles, whole or shortened by the assertion diff
    (re.compile(r"PASSWORD '[^']*'"), "PASSWORD '<throwaway>'"),
    (re.compile(r"\b[0-9a-f]{6,47}\.\.\.[0-9a-f]{6,47}\b"), "<throwaway-secret>"),
    (re.compile(r"\b[0-9a-f]{48}\b"), "<throwaway-secret>"),
]
