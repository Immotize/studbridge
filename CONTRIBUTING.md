# Contributing

Thanks for helping. Small, focused pull requests are easiest to review.

## Good first contributions

- Run `roblox/place-pieces.luau` on your own project and report what happened, with your Studio version.
- Try the tools on macOS or Linux, or another Blender version.
- Add a check for something that bit you on import.

## Working on the code

```
blender -b --factory-startup --python-exit-code 3 -P tests/run_tests.py
```

- Add or update a test with every behaviour change.
- Never modify the user's scene: work on copies (`core.TemporaryCopies`).
- Keep the Blender add-on free of third-party Python packages.

## Reporting a bug

Include your Blender and Studio versions, what you did, what you expected, and the smallest
`.blend` that shows the problem. Only share files you have the right to share.
