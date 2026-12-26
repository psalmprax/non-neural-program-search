"""The full-suite plan must neither drop resource-sensitive tests nor mask failure."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


def _runner():
    path = Path(__file__).resolve().parents[1] / 'scripts' / 'run_isolated_suite.py'
    spec = spec_from_file_location('isolated_suite_plan', path)
    module = module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_isolated_suite_plan_keeps_resource_tests_and_propagates_failure():
    runner = _runner()
    commands = []
    def fake_run(command, cwd):
        assert cwd == runner.ROOT
        commands.append(command)
        failed = 'src/test_holdout_tiers.py' in command
        return SimpleNamespace(returncode=int(failed))
    with patch.object(runner.subprocess, 'run', fake_run):
        assert runner.main() is True
    groups = commands[:-1]
    module = 'src/test_holdout_tiers.py'
    assert sum(module in cmd for cmd in groups) == 1
    assert '--ignore='+module in commands[-1]
    paths = [arg for cmd in groups for arg in cmd if arg.endswith('.py') and arg.startswith(('src/', 'tests/'))]
    assert len(set(paths)) == len(paths)
    assert set(paths) == {arg.split('=', 1)[1] for arg in commands[-1] if arg.startswith('--ignore=')}
    assert {'src/', 'tests/'} <= set(commands[-1])
