"""Match tests between base and PR."""
from typing import Dict, Tuple, List
from .models import TestCase


def match(old: List[TestCase], new: List[TestCase]) -> Tuple[List[Tuple[TestCase, TestCase]], List[TestCase], List[TestCase]]:
    old_map: Dict[str, TestCase] = {f"{t.file}::{t.class_name}::{t.name}": t for t in old}
    new_map: Dict[str, TestCase] = {f"{t.file}::{t.class_name}::{t.name}": t for t in new}
    paired = []
    for key, t in old_map.items():
        if key in new_map:
            paired.append((t, new_map[key]))
    removed = [t for t in old if f"{t.file}::{t.class_name}::{t.name}" not in new_map]
    added = [t for t in new if f"{t.file}::{t.class_name}::{t.name}" not in old_map]
    return paired, removed, added
