"""Behavior 1: the charge sheet is complete, and its facts are numbered."""

import re
from pathlib import Path

import pytest

from run_helpers import CASE_PATH, case_background, case_facts, make_client, run_case
from tribunal.charge_sheet import ChargeSheetError, load_charge_sheet

LABELS = {"defendant": "Defendant", "act": "What happened", "question": "Question"}
PARTS = [*LABELS, "fact"]
FACT_SECTION = r"(?<=## Agreed factual record\n\n).*?(?=\n\n## )"


def replace_part(text: str, part: str, is_blank: bool) -> str:
    """Remove one part of the charge sheet, or keep it with no text."""
    if part == "fact":
        new_text = "- " if is_blank else ""
        changed = re.sub(FACT_SECTION, new_text, text, flags=re.DOTALL)
    else:
        label = f"- **{LABELS[part]}:**"
        new_text = f"{label}\n" if is_blank else ""
        line = rf"^{re.escape(label)}.*\n"
        changed = re.sub(line, new_text, text, flags=re.MULTILINE)

    assert changed != text
    return changed


def write_case(tmp_path: Path, parts: list[str], is_blank: bool) -> Path:
    text = CASE_PATH.read_text(encoding="utf-8")
    for part in parts:
        text = replace_part(text, part, is_blank)

    case_path = tmp_path / "charge_sheet.md"
    case_path.write_text(text, encoding="utf-8")
    return case_path


def test_real_case_has_eight_facts() -> None:
    facts = load_charge_sheet(CASE_PATH).facts
    assert list(facts) == ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"]


def test_facts_keep_order_and_text() -> None:
    sheet = load_charge_sheet(CASE_PATH)
    assert list(sheet.facts.values()) == case_facts()
    assert sheet.background == case_background()


@pytest.mark.parametrize("is_blank", [False, True])
@pytest.mark.parametrize("part", PARTS)
def test_missing_part_is_named(tmp_path: Path, part: str, is_blank: bool) -> None:
    case_path = write_case(tmp_path, [part], is_blank)
    with pytest.raises(ChargeSheetError) as error:
        load_charge_sheet(case_path)
    assert error.value.missing == [part]


def test_all_missing_parts_are_named(tmp_path: Path) -> None:
    case_path = write_case(tmp_path, PARTS, is_blank=False)
    with pytest.raises(ChargeSheetError) as error:
        load_charge_sheet(case_path)
    assert sorted(error.value.missing) == sorted(PARTS)


def test_incomplete_case_makes_no_call(tmp_path: Path) -> None:
    case_path = write_case(tmp_path, ["question"], is_blank=False)
    client = make_client()
    with pytest.raises(ChargeSheetError):
        run_case(tmp_path, client, case_path=case_path)
    assert client.calls == []
