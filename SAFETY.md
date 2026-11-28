# Safety
- A canonical digest in a separate owner manifest plus an exact sender gates mutations. A plausible sender or a high classification score alone is insufficient.
- No network tools; no sending mail, deleting events, or writing to a real calendar. Audit lines use input ordinal, not free-text message content.
- The conflict check and insert run in the same SQLite transaction. Busy/error conditions are held rather than bypassed.
- The STOP file is checked before work and during cancellable waiting, and again before writes/commit. An event already committed is not reversed. There is a narrow filesystem-check-to-commit race; SQLite's low timeout is not a cancellation guarantee for a stalled OS.
- Live monitoring writes JSONL and stdout, including tool result and zero external cost.
