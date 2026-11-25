"""Entry-point scripts import this module first. It makes ../results the working directory, so every
script reads and writes its result files there, whatever directory it is started from."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
os.makedirs(RESULTS, exist_ok=True)
os.chdir(RESULTS)
