# Broken on purpose

SPEC.md section 6 asks to break the code once per criterion and see at least
one test fail. Each mistake below was made alone, in a fresh copy of commit
b474cba outside the project. All 301 tests ran each time, on Python 3.11.7.
The unchanged copy passed all 301.

"Failed" counts test cases. One test can have several cases.

## One mistake per criterion: all caught

| Criterion | The mistake | Failed | Tests that failed |
| --- | --- | --- | --- |
| A1 | `validation.py`: an advocate's `doubt` is not checked for text | 9 | `test_advocate_empty_field`, `test_blank_field`, `test_advocate_text_type`, `test_note_favors_no_verdict` |
| A2 | `validation.py`: at least 3 points instead of exactly 3 | 1 | `test_advocate_point_count` |
| A3 | `validation.py`: a closing of 121 words is accepted | 3 | `test_closing_limit`, `test_note_names_broken_rule`, `test_note_favors_no_verdict` |
| J1 | `validation.py`: any verdict that contains JUSTIFIED is accepted | 8 | `test_other_verdicts`, `test_note_favors_no_verdict`, `test_no_verdict_leaks` |
| J2 | `validation.py`: a judge's `doubt` is not checked for text | 9 | `test_judge_empty_field`, `test_blank_field`, `test_judge_text_type`, `test_note_favors_no_verdict` |
| J3 | `validation.py`: one reason is enough | 3 | `test_reason_count`, `test_note_favors_no_verdict` |
| R1 | `report_parts.py`: a run is COMPLETE when only the advocates succeed | 11 | `test_failed_judge_is_incomplete`, `test_screen_after_judge_fails`, `test_hidden_verdicts_are_marked`, `test_fails_after_three_attempts`, `test_no_verdict_leaks` |
| R2 | `screen.py`: a line "Majority: NOT JUSTIFIED" is added | 6 | `test_no_combined_verdict`, `test_no_extra_verdict`, `test_answers_carry_right_name` |
| R3 | `run.py`: `protocol.md` is written only for a COMPLETE run | 20 | `test_both_files_exist` and 10 others that read the protocol of a failed run |
| R4 | `agent_run.py`: four attempts instead of three | 33 | `test_fails_after_three_attempts`, `test_unavailable_uses_an_attempt` and 11 others |
| R5, judges | `agent_run.py`: a judge receives the rulings already given | 19 | `test_judge_never_sees_ruling`, `test_agent_input_is_exact`, `test_new_run_starts_from_zero` and 3 tests of the retry note |
| R5, advocates | `agent_run.py`: an advocate receives the arguments already given | 18 | `test_advocate_never_sees_argument`, `test_agent_input_is_exact`, `test_new_run_starts_from_zero` and 4 tests of the retry note |
| R6 | `agent_run.py`: the key is not removed from an error text | 1 | `test_key_not_in_output` |

A2 and R6 each depend on a single test.

`test_call_limit` did not fail for R4. Its agents all succeed on the third
attempt, so it never reaches a fourth. Other tests caught the mistake.

## Mistakes that no test catches

These nine were added to look for gaps. All 301 tests still passed each time.

| Area | The mistake |
| --- | --- |
| R2 | The screen says "Most judges found the killing wrong." The test knows a list of words, so other wording passes |
| R6 | `__main__.py` writes the key to the log. The key test does not run this file |
| Argument order | The defense comes before the prosecution |
| Unexpected errors | An unexpected error in one agent stops the whole run |
| Real client | A network error does not become `ModelUnavailable`, so the backup is not used |
| Real client | A missing cost is recorded as 0 instead of null |
| Real client | The network timeout is 5 seconds instead of 300 |
| Real client | Hidden reasoning is on instead of off |
| Start command | The screen is never printed |

The tests replace the real client with a fake one, and only look up
`__main__.py` without running it. So a mistake in either file is not caught.

These are samples. Passing them does not prove that no other gap exists.
