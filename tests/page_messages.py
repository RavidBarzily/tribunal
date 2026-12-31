"""The fixed texts that the page must show."""

RUNNING = "A trial is running."
RUNNING_STEPS = (
    "The four advocates argue first. Then the three judges rule."
    " This page reloads itself every 10 seconds."
)

NOT_STARTED = "No trial was started: "
BUSY = f"{NOT_STARTED}a trial is already running."
BAD_ADDRESS = f"{NOT_STARTED}the visitor address is not valid."
DAILY_LIMIT = (
    f"{NOT_STARTED}the limit is 2 trials per day for one address."
    " It resets at 00:00 UTC."
)
QUOTA_USED = (
    f"{NOT_STARTED}the daily quota of free requests is used up. It resets at 00:00 UTC."
)
QUOTA_LOW = (
    f"{NOT_STARTED}too few free requests are left for a full trial."
    " The quota resets at 00:00 UTC."
)
QUOTA_UNKNOWN = f"{NOT_STARTED}the number of free requests left cannot be read."

TRIAL_FAILED = "The trial failed."
JUDGE_FAILED = "This trial is incomplete, so no verdict and no ruling is shown."
ADVOCATE_FAILED = (
    "This trial is incomplete, so no verdict, no ruling and no argument is shown."
)

LAST_COMPLETE = "Last complete trial"
SEPARATE = "This is a separate trial from the failed one above."
SEPARATE_RUNNING = "This is a separate trial from the running one above."
NOT_RELIABLE = (
    "The newest stored trial cannot be shown reliably, so another one is shown."
)

READ_FAILED = "The database cannot be read."
NOT_SAVED = "This trial was not saved in the database."
PREVIEW = "This is a preview. Its answers are made up."
