"""Lab driver and fault report logic that can be checked without Docker."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import labenv  # noqa: E402
import run_faults  # noqa: E402


class FakeLab(labenv.ComposeLab):
    """ComposeLab with a recorded shell instead of a Docker host."""

    def __init__(self):
        super().__init__()
        self.scripts = []
        self.rows = [
            {
                "name": "lab-a-1",
                "service": "a-1",
                "node": "node1",
                "running": True,
                "pid": 11,
                "ips": ["10.0.0.1"],
            },
            {
                "name": "lab-c-1",
                "service": "c-1",
                "node": "node2",
                "running": True,
                "pid": 22,
                "ips": ["10.0.0.2"],
            },
            {
                "name": "lab-b-2",
                "service": "b-2",
                "node": "node3",
                "running": True,
                "pid": 33,
                "ips": ["10.0.0.3"],
            },
            {"name": "lab-c-2", "service": "c-2", "node": "node3", "running": False, "pid": 0, "ips": []},
        ]

    def containers(self):
        return self.rows

    def sh(self, script, *, root=False, check=True):
        self.scripts.append((script, root))
        return SimpleNamespace(returncode=0, stdout="", stderr="")


def test_windows_paths_map_to_wsl_mounts():
    assert (
        labenv.posix_path(r"D:\LoadBalance\deploy\compose.lab.yaml")
        == "/mnt/d/LoadBalance/deploy/compose.lab.yaml"
    )
    assert labenv.posix_path("/srv/lab/compose.yaml") == "/srv/lab/compose.yaml"


def test_partition_blocks_both_directions_only_inside_one_side():
    lab = FakeLab()
    lab.partition(["node3"], ["node1", "node2"])
    script, root = lab.scripts[-1]
    assert root
    # Only the running node3 container gets rules, one pair per peer address.
    assert script.count("nsenter -t 33 -n") == 1 and "nsenter -t 11" not in script and "-t 0 " not in script
    for ip in ("10.0.0.1", "10.0.0.2"):
        assert f"iptables -I INPUT -s {ip} -j DROP" in script
        assert f"iptables -I OUTPUT -d {ip} -j DROP" in script
    assert "10.0.0.3" not in script


@pytest.mark.parametrize("sides", [([], ["node1"]), (["node1"], ["node1"]), (["node1"], ["node9"])])
def test_partition_rejects_empty_overlapping_or_unknown_groups(sides):
    with pytest.raises(ValueError):
        FakeLab().partition(*sides)


def test_degrade_and_heal_target_running_containers():
    lab = FakeLab()
    lab.degrade("node3", delay_ms=100, loss_percent=5)
    script, root = lab.scripts[-1]
    assert root and "netem delay 100ms loss 5.0%" in script and script.count("nsenter") == 1
    with pytest.raises(ValueError):
        lab.degrade("node3")
    lab.heal()
    script, _ = lab.scripts[-1]
    assert script.count("iptables -F INPUT") == 3 and "tc qdisc del dev eth0 root" in script


def test_stop_node_stops_every_container_of_that_node():
    lab = FakeLab()
    lab.stop_node("node3")
    assert lab.scripts[-1][0] == "docker stop -t 0 lab-b-2 lab-c-2"
    with pytest.raises(ValueError):
        lab.stop("missing")


def write_trace(directory, name, expect, failing, *, code="UNAVAILABLE", mode="xds"):
    """60 s at 10 RPS; fault from 10 s to 40 s; `failing` is the [start, end) error interval."""
    rows = []
    for index in range(600):
        at = index / 10
        ok = not failing[0] <= at < failing[1]
        row = {
            "index": index,
            "scheduled_s": at,
            "code": "OK" if ok else code,
            "latency_ms": 12.0,
            "schedule_lag_ms": 0,
        }
        if ok:
            row["instances"] = ["a-1", "b-1", "c-1"]
        rows.append(row)
    (directory / f"{name}.jsonl").write_text("\n".join(map(json.dumps, rows)) + "\n", encoding="utf-8")
    events = {"fault": name.rsplit("-", 2)[0], "mode": mode, "expect": expect}
    events |= {"fault_dispatch_s": 10.0, "restore_dispatch_s": 40.0}
    (directory / f"{name}.events.json").write_text(json.dumps(events), encoding="utf-8")


def test_report_measures_interruption_and_applies_each_expectation(tmp_path):
    write_trace(tmp_path, "backend-stop-xds-r1", "continue", (12, 14))
    write_trace(tmp_path, "backend-stop-xds-r2", "continue", (0, 0))
    write_trace(tmp_path, "quorum-loss-xds-r1", "fail-closed", (25, 43))
    write_trace(tmp_path, "node1-down-xds-r1", "continue", (12, 40))
    text = run_faults.report(tmp_path)
    summary = {(row["fault"], row["mode"]): row for row in json.loads((tmp_path / "report.json").read_text())}

    stop = summary[("backend-stop", "xds")]
    assert stop["verdict"] == "đạt"
    assert sorted(run["interruption_s"] for run in stop["runs"]) == [0, pytest.approx(2.0)]
    assert stop["runs"][0]["instances_serving_in_fault"] == ["a-1", "b-1", "c-1"]

    quorum = summary[("quorum-loss", "xds")]
    assert quorum["verdict"] == "đạt"
    assert quorum["runs"][0]["error_codes_in_fault"] == {"UNAVAILABLE": 150}
    assert quorum["runs"][0]["recovery_after_restore_s"] == pytest.approx(3.0)

    # Errors that last until the fault is lifted never converged while it was active.
    assert summary[("node1-down", "xds")]["verdict"].startswith("KHÔNG ĐẠT")
    assert "Dừng một backend (b-2)" in text and (tmp_path / "report.md").exists()


def test_fail_closed_fails_when_callers_keep_serving(tmp_path):
    write_trace(tmp_path, "quorum-loss-xds-r1", "fail-closed", (0, 0))
    run_faults.report(tmp_path)
    assert json.loads((tmp_path / "report.json").read_text())[0]["verdict"].startswith("KHÔNG ĐẠT")


import run_load  # noqa: E402


def write_load_cell(directory, name, rate, *, ok_fraction=1.0, latency=20.0, b2_share=0.5, variant="xds"):
    """30 s at `rate` RPS; a fraction of requests fail with UNAVAILABLE."""
    count, fail_every = int(rate * 30), (round(1 / (1 - ok_fraction)) if ok_fraction < 1 else 0)
    rows = []
    for index in range(count):
        failed = bool(fail_every) and index % fail_every == 0
        row = {
            "index": index,
            "scheduled_s": index / rate,
            "code": "UNAVAILABLE" if failed else "OK",
            "latency_ms": latency,
            "schedule_lag_ms": 0,
            "completed_s": index / rate,
        }
        if not failed:
            row["instances"] = ["a-1", "b-2" if index % 100 < b2_share * 100 else "b-1", "c-1"]
        rows.append(row)
    (directory / f"{name}.jsonl").write_text("\n".join(map(json.dumps, rows)) + "\n", encoding="utf-8")
    (directory / f"{name}.json").write_text(json.dumps({"parameters": {"duration": 30}}), encoding="utf-8")
    meta = {"variant": variant, "scenario": "even", "rate": rate, "repetition": 1}
    (directory / f"{name}.meta.json").write_text(json.dumps(meta), encoding="utf-8")


def test_load_report_applies_pass_criteria_and_finds_saturation(tmp_path):
    write_load_cell(tmp_path, "even-xds-rps50-r1", 50)
    write_load_cell(tmp_path, "even-xds-rps100-r1", 100, b2_share=0.2)
    write_load_cell(tmp_path, "even-xds-rps200-r1", 200, ok_fraction=0.9)
    write_load_cell(tmp_path, "even-xds-rps400-r1", 400, latency=5000.0)
    run_load.report(tmp_path)
    runs = {run["rate"]: run for run in json.loads((tmp_path / "report.json").read_text())}
    assert runs[50]["passed"] and runs[100]["passed"]
    assert runs[100]["share_b2_percent"] == pytest.approx(20, abs=1)
    assert not runs[200]["passed"] and runs[200]["error_percent"] == pytest.approx(10, abs=1)
    assert not runs[400]["passed"]  # P99 over the limit even with no errors
    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "| even | xds | 100 |" in text and "| even | xds | 100 |" in text
    last = [line for line in text.splitlines() if line.startswith("| even | xds | 100 ")]
    assert last and "| 100 |" in text.split("Mức tải cao nhất còn đạt")[1]


def test_load_report_skips_unreadable_cell(tmp_path):
    write_load_cell(tmp_path, "even-xds-rps50-r1", 50)
    (tmp_path / "even-xds-rps50-r1.jsonl").write_text("not json\n", encoding="utf-8")
    assert "không hoàn tất" in run_load.report(tmp_path)


def test_rl_variants_fill_caller_and_controlplane_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(labenv, "ENVOY_GENERATED", tmp_path / "envoy.yaml")
    calls = []

    class Recording(FakeLab):
        def compose(self, *args, env=None):
            calls.append((args, env or {}))
            return ""

    lab = Recording()
    lab.up_variant("xds-rl")
    env = calls[-1][1]
    assert env["LAB_CALLER_EXPERIMENTAL_RL_SERVICE"] == "service-b"
    assert env["LAB_CALLER_EXPERIMENTAL_RL_LATENCY"] == "rpc"
    assert env["LAB_CP_EXPERIMENTAL_RL_POLICY"] == "shape-q"
    assert env["LAB_CP_EXPERIMENTAL_RL_MODEL"] == labenv.RL_MODEL
    assert env["LAB_CP_EXPERIMENTAL_RL_BETA"] == ""
    lab.up_variant("xds-beta")
    env = calls[-1][1]
    assert env["LAB_CP_EXPERIMENTAL_RL_POLICY"] == "shape-fixed" and env["LAB_CP_EXPERIMENTAL_RL_MODEL"] == ""
    assert env["LAB_CP_EXPERIMENTAL_RL_BETA"] == labenv.FIXED_BETA
    lab.up_variant("xds")
    assert all(value == "" for key, value in calls[-1][1].items() if "_RL_" in key)
    with pytest.raises(ValueError):
        lab.up("static", rl="shape-q")


def test_compose_file_wires_each_controlplane_to_the_caller_on_its_node():
    text = (SCRIPTS.parent / "deploy/compose.lab.yaml").read_text(encoding="utf-8")
    for node, caller, plane in (("node1", "a-1", "controlplane-1"), ("node2", "a-2", "controlplane-2")):
        caller_block = text.split(f"\n  {caller}:\n", 1)[1].split("depends_on", 1)[0]
        plane_block = text.split(f"\n  {plane}:\n", 1)[1].split("depends_on", 1)[0]
        assert f"- rl-{node}:/rl\n" in caller_block
        assert f"- rl-{node}:/rl:ro" in plane_block and "*cp-rl" in plane_block
    assert (SCRIPTS.parent / "configs/shape-model.json").is_file()
    assert "../configs/shape-model.json:/config/shape-model.json:ro" in text


def test_every_instance_of_the_shared_topology_runs_in_the_compose_lab():
    import yaml

    compose = yaml.safe_load((SCRIPTS.parent / "deploy/compose.lab.yaml").read_text(encoding="utf-8"))
    topology = json.loads((SCRIPTS.parent / "configs/topology.compose.json").read_text(encoding="utf-8"))
    for service in topology["services"].values():
        for instance in service["instances"]:
            assert instance in compose["services"], instance
    nodes = {}
    for name, service in compose["services"].items():
        nodes.setdefault(service["labels"]["lab.node"], []).append(name)
    b_nodes = [node for node, names in nodes.items() if any(n.startswith("b-") for n in names)]
    assert sorted(b_nodes) == ["node1", "node2", "node3"]  # one B instance per node
    assert run_faults.INSTANCES == 7


def test_slow_b2_delays_one_instance_and_partitions_cover_every_other_node():
    calls = []
    lab = SimpleNamespace(
        nodes={"node1": {}, "node2": {}, "node3": {}, "node4": {}},
        heal=lambda: calls.append(("heal",)),
        degrade=lambda node, **kw: calls.append(("degrade", node, kw)),
        degrade_instance=lambda instance, **kw: calls.append(("degrade_instance", instance, kw)),
        partition=lambda a, b: calls.append(("partition", a, b)),
    )
    run_load.prepare(lab, "slow-b2", 50)
    assert calls == [("heal",), ("degrade_instance", "b-2", {"delay_ms": 50})]
    calls.clear()
    run_faults.SCENARIOS["partition-node3"].inject(lab)
    assert calls == [("partition", ["node3"], ["node1", "node2", "node4"])]
    # The single-host lab keeps its three logical nodes and its own instance count.
    assert labenv.lab_nodes(FakeLab()) == ["node1", "node2", "node3"]
    assert labenv.lab_instances(FakeLab()) == run_faults.INSTANCES


def test_slow_b2_b3_delays_two_replicas():
    calls = []
    lab = SimpleNamespace(
        heal=lambda: calls.append(("heal",)),
        degrade_instance=lambda instance, **kw: calls.append((instance, kw["delay_ms"])),
    )
    run_load.prepare(lab, "slow-b2-b3", 50)
    assert calls == [("heal",), ("b-2", 50), ("b-3", 50)]


def test_cpu_b2_caps_b2_cpu():
    calls = []
    lab = SimpleNamespace(
        heal=lambda: calls.append(("heal",)),
        limit_cpu=lambda instance, **kw: calls.append((instance, kw["cpus"])),
    )
    run_load.prepare(lab, "cpu-b2", 50, 0.5)
    assert calls == [("heal",), ("b-2", 0.5)]
    assert "cpu-b2" in run_load.SCENARIOS and "cpu-b2" not in run_load.DEFAULT_SCENARIOS
