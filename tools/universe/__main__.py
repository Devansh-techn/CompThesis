"""All six steps in order:  COMPTHESIS_DAY=2026-12-23 python -m tools.universe"""
from . import build, fetch, lists, market, prices, values

for step in (lists, fetch, prices, market, build, values):
    print(f"\n{step.__name__.split('.')[-1]}: {step.__doc__.splitlines()[0]}", flush=True)
    step.main()
