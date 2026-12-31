# Contributing

1. Open an issue describing the failure scenario.
2. Add a test that reproduces it.
3. Keep runtime dependencies at zero.
4. Separate documented Orbistats behaviour from design choices, with a source link.
5. Run `python -m unittest discover -s tests -t . -v`.
