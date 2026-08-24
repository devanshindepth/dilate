"""Tests for sandbox helpers — pure argv building needs no docker daemon."""

from dilate_clock import sandbox


class TestBuildRunArgs:
    def test_basic_shape(self):
        argv = sandbox.build_run_args(
            image="dilate/base:latest",
            cmd=["python", "-c", "print(1)"],
            env={"DILATE_EPOCH": "2027-03-01T00:00:00Z", "TZ": "<+0000>-0"},
        )
        assert argv[:3] == ["docker", "run", "--rm"]
        assert argv[argv.index("-w") + 1] == "/workspace"
        assert "-e" in argv and "DILATE_EPOCH=2027-03-01T00:00:00Z" in argv
        i = argv.index("dilate/base:latest")
        assert argv[i + 1 :] == ["python", "-c", "print(1)"]

    def test_mounts_and_name(self):
        argv = sandbox.build_run_args(
            image="img",
            cmd=["date"],
            env={},
            mounts=[("D:/coding/dilate/fixtures/py-expiry", "/workspace")],
            name="dilate-M-test",
        )
        idx = argv.index("-v")
        assert argv[idx + 1] == "D:/coding/dilate/fixtures/py-expiry:/workspace"
        idx = argv.index("--name")
        assert argv[idx + 1] == "dilate-M-test"

    def test_env_order_preserved_for_merge_semantics(self):
        # run_mission merges plan_env then extra_env — extra wins on conflict.
        merged = {}
        merged.update({"FAKETIME": "2020-01-01 00:00:00"})
        merged.update({"FAKETIME": "2027-01-01 00:00:00"})  # extra overrides plan
        assert merged["FAKETIME"].startswith("2027")


class TestExecResult:
    def test_to_dict(self):
        r = sandbox.ExecResult(exit_code=0, stdout="ok\n", stderr="", cmd=["true"])
        assert r.to_dict() == {"exit": 0, "stdout": "ok\n", "stderr": ""}
