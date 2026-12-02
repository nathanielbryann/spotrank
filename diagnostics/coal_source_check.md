# Coal source check · 2026-12-02 21:23 UTC

## 1. Yahoo Finance from the runner
```
Traceback (most recent call last):
  File "/home/runner/work/spotrank/spotrank/scripts/coal_source_check.py", line 163, in <module>
    main()
  File "/home/runner/work/spotrank/spotrank/scripts/coal_source_check.py", line 80, in main
    y, m = m_plus(dt.date(y, m, 1), 1)
                  ^^^^^^^^^^^^^^^^
ValueError: month must be in 1..12

```
