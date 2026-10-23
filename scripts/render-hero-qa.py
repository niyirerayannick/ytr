from pathlib import Path
exec(Path('scripts/render-recurring-qa.py').read_text())
out = Path('test-results/hero-fixtures')
out.mkdir(parents=True, exist_ok=True)
for state in ('live', 'upcoming', 'starting_soon', 'finished'):
    out.joinpath(state + '.html').write_bytes(Path(f'test-results/recurring-fixtures/{state}-home.html').read_bytes())
