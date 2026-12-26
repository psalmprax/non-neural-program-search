"""Opt-in scoring adapter for actual SCIENTIA-X problem and expression contracts.

Preserves the production score's multiply (not exponentiation), fsum, division,
invalid handling and candidate order. Unsupported programs use the existing
production scorer. No proposer default or admission policy changes.
"""
import math
from .artcog_liveness import evaluate_live
from .proposers import _training_mse

def score_programs(problem,programs,*,chunk_size=64,force_live=False,statistics_out=None):
    if type(chunk_size) is not int or chunk_size<1: raise ValueError('invalid chunk size')
    programs=tuple(programs);scores=[]
    if not force_live and (len(problem.train_x)<32 or len(programs)<32):
        if statistics_out is not None: statistics_out['route']='scalar'
        return tuple(_training_mse(problem,p) for p in programs)
    if statistics_out is not None: statistics_out['route']='chunked_live'
    for i in range(0,len(programs),chunk_size):
        chunk=programs[i:i+chunk_size]
        try: cols=evaluate_live(chunk,problem.train_x)
        except ValueError:
            scores.extend(_training_mse(problem,p) for p in chunk);continue
        for col in cols:
            if any(type(x) is not float for x in col):scores.append(None);continue
            errors=[(x-y) for x,y in zip(col,problem.train_y)]
            try:mse=math.fsum(x*x for x in errors)/len(errors) if errors else math.inf
            except (ArithmeticError,ValueError):mse=math.inf
            scores.append(mse if math.isfinite(mse) else None)
    return tuple(scores)
