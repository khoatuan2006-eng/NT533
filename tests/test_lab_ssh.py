"""Three-VM driver: the commands it would send, checked without touching any VM."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import labenv  # noqa: E402
import labenv_ssh  # noqa: E402

DESCRIPTION = json.loads((ROOT / "configs/lab.cloud.json").read_text(encoding="utf-8"))


class FakeSsh(labenv_ssh.SshLab):
    def __init__(self):
        super().__init__(DESCRIPTION)
        self.sent = []
        self.replies = {}

    def ssh(self, node, script, *, check=True):
        self.sent.append((node, script))
        return SimpleNamespace(returncode=0, stdout=self.replies.get(node, ""), stderr="")


def test_lab_names_map_to_the_right_vm_and_compose_service():
    lab = FakeSsh()
    lab.stop("b-2", "consul-1")
    sent = dict(lab.sent)
    assert sent["node3"].endswith("stop -t 0 b-2") and sent["node1"].endswith("stop -t 0 consul")
    lab.sent.clear()
    lab.stop_node("node1")
    assert [node for node, _ in lab.sent] == ["node1"] and lab.sent[0][1].endswith("stop -t 0")
    with pytest.raises(ValueError):
        lab.stop("envoy-3")
    with pytest.raises(ValueError):
        lab.stop_node("node9")


def test_partition_rules_go_on_the_side_that_stays_reachable():
    lab = FakeSsh()
    # Isolating node3: rules must not be installed on node3, which sits behind the jump node.
    lab.partition(["node3"], ["node1", "node2"])
    assert [node for node, _ in lab.sent] == ["node1", "node2"]
    for _, script in lab.sent:
        assert "-s 192.168.1.217 -j DROP" in script and "-d 192.168.1.217 -j DROP" in script
        assert "192.168.1.238" not in script and "192.168.1.172" not in script
        assert "-I FORWARD -j LABFAULT" in script and f"sleep {labenv_ssh.FAULT_TTL_S}" in script
    lab.sent.clear()
    # Isolating the jump node itself: only it can be reached, and it blocks both peers.
    lab.partition(["node1"], ["node2", "node3"])
    assert [node for node, _ in lab.sent] == ["node1"]
    assert "192.168.1.172" in lab.sent[0][1] and "192.168.1.217" in lab.sent[0][1]
    with pytest.raises(ValueError):
        lab.partition(["node1"], ["node1"])


def test_degrade_only_touches_traffic_to_lab_peers_and_expires():
    lab = FakeSsh()
    lab.degrade("node3", delay_ms=100)
    node, script = lab.sent[0]
    assert node == "node3" and "netem delay 100ms" in script
    assert "match ip dst 192.168.1.238/32" in script and "match ip dst 192.168.1.172/32" in script
    assert "priomap 0 0 0 0" in script and "sleep" in script and "$dev" in script
    with pytest.raises(ValueError):
        lab.degrade("node3")


def test_heal_starts_with_the_jump_node():
    lab = FakeSsh()
    lab.heal()
    assert [node for node, _ in lab.sent] == ["node1", "node2", "node3"]
    assert all("iptables -F LABFAULT" in script and "tc qdisc del" in script for _, script in lab.sent)


def test_variant_writes_mode_override_and_ingress_policy():
    lab = FakeSsh()
    lab.up_variant("static-lr-ingress")
    sent = dict(lab.sent)
    assert (
        '"DISCOVERY_MODE": "static"' in sent["node1"]
        and '"STATIC_LB_POLICY": "least_request"' in sent["node1"]
    )
    assert "lb_policy: LEAST_REQUEST" in sent["node2"] and "ingress" in sent["node2"]
    assert "envoy.yaml" not in sent["node3"]
    with pytest.raises(ValueError):
        lab.up("xds", build=True)
    with pytest.raises(RuntimeError):
        lab.down()


def test_containers_and_leader_are_read_from_compose_output():
    lab = FakeSsh()
    lab.replies = {
        "node1": '[{"Service":"consul","State":"running"},{"Service":"a-1","State":"exited"}]',
        "node2": '{"Service":"consul","State":"running"}\n{"Service":"c-1","State":"running"}',
        "node3": "",
    }
    rows = {row["service"]: row for row in lab.containers()}
    assert rows["consul-1"]["running"] and not rows["a-1"]["running"] and rows["c-1"]["running"]
    assert not rows["b-2"]["running"] and rows["b-2"]["ips"] == ["192.168.1.217"]
    lab.replies = {"node1": "Node ID Address State Voter\nlb-node2 x 192.168.1.172:8300 leader true\n"}
    assert lab.consul_leader() == "consul-2"


def test_make_lab_selects_driver(tmp_path):
    assert isinstance(labenv.make_lab(), labenv.ComposeLab)
    assert isinstance(labenv.make_lab(env=ROOT / "configs/lab.cloud.json"), labenv_ssh.SshLab)
    bad = tmp_path / "bad.json"
    bad.write_text('{"driver": "k8s"}', encoding="utf-8")
    with pytest.raises(ValueError):
        labenv.make_lab(env=bad)


class LockingSsh(labenv_ssh.SshLab):
    """Fake VM shell that keeps the lock directory's state like the real one."""

    def __init__(self):
        super().__init__(DESCRIPTION)
        self.owner = None
        self.sent = []

    def ssh(self, node, script, *, check=True):
        self.sent.append((node, script))
        out = ""
        if script.startswith("if mkdir"):
            if self.owner is None:
                self.owner = script.split("printf %s ", 1)[1].split(" > ", 1)[0].strip("'")
                out = "ACQUIRED"
            else:
                out = self.owner
        elif script.startswith("cat "):
            out = self.owner or ""
        elif script.startswith('[ "$(cat'):
            if self.owner and self.owner in script:
                self.owner = None
        elif script.startswith("rm -rf"):
            self.owner = None
        return SimpleNamespace(returncode=0, stdout=out, stderr="")


def test_lock_is_exclusive_and_released_by_its_owner():
    first, second = LockingSsh(), LockingSsh()
    with first.lock("run_faults"):
        assert first.lock_holder() and "run_faults" in first.lock_holder()
        second.owner = first.owner  # same VM, as seen by a teammate
        with pytest.raises(labenv_ssh.LabBusy, match="run_faults"):
            with second.lock("run_load"):
                pass
        with pytest.raises(labenv_ssh.LabBusy):
            second.ensure_free()
    assert first.lock_holder() is None
    # Every lock command goes to the jump node, the one always reachable.
    assert {node for node, _ in first.sent} == {"node1"}


def test_lock_is_released_when_the_run_fails_and_unlock_clears_a_stale_lock():
    lab = LockingSsh()
    with pytest.raises(RuntimeError):
        with lab.lock("run_load"):
            raise RuntimeError("boom")
    assert lab.lock_holder() is None
    lab.owner = "someone@pc stale"
    lab.unlock()
    assert lab.lock_holder() is None


def test_rl_variant_runs_the_controller_only_where_caller_and_controlplane_share_a_vm():
    lab = FakeSsh()
    caller, plane = labenv.rl_environment("shape-q")
    for node in ("node1", "node2"):
        override = lab._mode_override(lab.nodes[node], "xds", "round_robin", "shape-q", caller, plane)
        services = override["services"]
        caller_name = next(name for name in services if name.startswith("a-"))
        assert services[caller_name]["environment"]["EXPERIMENTAL_RL_LATENCY"] == "rpc"
        assert services[caller_name]["volumes"] == ["rl-telemetry:/rl"]
        assert services["controlplane"]["environment"]["EXPERIMENTAL_RL_MODEL"] == labenv.RL_MODEL
        assert "rl-telemetry:/rl:ro" in services["controlplane"]["volumes"]
        assert override["volumes"] == {"rl-telemetry": {}}
    # node3 has neither caller nor control plane: nothing to wire.
    assert lab._mode_override(lab.nodes["node3"], "xds", "round_robin", "shape-q", caller, plane) == {
        "services": {}
    }
    # Back to plain xds: the override carries no controller, so Compose recreates without it.
    plain = lab._mode_override(lab.nodes["node1"], "xds", "round_robin", "", *labenv.rl_environment(""))
    assert set(plain["services"]) == {"a-1"} and "volumes" not in plain
    lab.up_variant("xds-beta")
    node1 = dict(lab.sent)["node1"]
    assert '"EXPERIMENTAL_RL_POLICY": "shape-fixed"' in node1 and '"EXPERIMENTAL_RL_BETA": "2"' in node1
    with pytest.raises(ValueError):
        lab.up("static", rl="shape-fixed")


def test_degrade_instance_delays_only_that_instance_port_on_both_paths():
    lab = FakeSsh()
    lab.degrade_instance("b-2", delay_ms=50)
    node, script = lab.sent[0]
    # b-2 answers from port 50202 on node3; callers elsewhere use the NIC, a caller on node3 loopback.
    assert node == "node3" and "netem delay 50ms" in script
    assert script.count("match ip sport 50202 0xffff") == 2
    assert 'dev "$dev" root handle 1: prio' in script and "dev lo root handle 1: prio" in script
    assert f"sleep {labenv_ssh.FAULT_TTL_S}" in script and "tc qdisc del dev lo root" in script
    with pytest.raises(ValueError):
        lab.degrade_instance("b-9", delay_ms=50)
    with pytest.raises(ValueError):
        lab.degrade_instance("b-2", delay_ms=0)


def test_heal_also_clears_loopback_delay():
    lab = FakeSsh()
    lab.heal()
    assert all("tc qdisc del dev lo root" in script for _, script in lab.sent)


def test_node_helpers_follow_the_lab_description():
    four = json.loads(json.dumps(DESCRIPTION))
    four["nodes"]["node4"] = {
        "ssh": "198.51.100.4",
        "ip": "192.168.1.250",
        "services": {"a-4": "a-4", "c-3": "c-3"},
    }
    lab = labenv_ssh.SshLab(four)
    assert labenv.lab_nodes(lab) == ["node1", "node2", "node3", "node4"]
    assert labenv.others(lab, "node3") == ["node1", "node2", "node4"]
    assert labenv.lab_instances(lab) == labenv.lab_instances(FakeSsh()) + 2
    with pytest.raises(ValueError):
        labenv.others(lab, "node9")


def test_heal_and_new_faults_cancel_earlier_self_removal_timers():
    # A fault removes itself after FAULT_TTL_S. Runs of a suite are shorter than that, so a timer
    # from an earlier run must not survive into a later run and strip that run's fault midway.
    lab = FakeSsh()
    lab.degrade_instance("b-2", delay_ms=50)
    lab.degrade("node3", delay_ms=100)
    lab.partition(["node3"], ["node1", "node2"])
    for _, script in lab.sent:
        cancel = script.index(labenv_ssh.CANCEL_TIMERS)
        assert cancel < script.index("sudo ")
        assert f": {labenv_ssh.TTL_MARK}; sleep {labenv_ssh.FAULT_TTL_S}" in script
        assert cancel < script.index(labenv_ssh.TTL_MARK + ";")
    lab.sent.clear()
    lab.heal()
    assert all(script.startswith(labenv_ssh.CANCEL_TIMERS) for _, script in lab.sent)


def test_limit_cpu_caps_one_container_and_heal_lifts_every_cap():
    lab = FakeSsh()
    lab.limit_cpu("b-2", cpus=0.5)
    node, script = lab.sent[0]
    assert node == "node3" and "docker update --cpus 0.5" in script and script.endswith("ps -q b-2)")
    with pytest.raises(ValueError):
        lab.limit_cpu("b-9", cpus=0.5)
    with pytest.raises(ValueError):
        lab.limit_cpu("b-2", cpus=0)
    lab.sent.clear()
    lab.heal()
    # A cap is lifted by raising it to the whole VM; containers never capped are skipped.
    assert all("docker update --cpus $(nproc)" in script for _, script in lab.sent)
    assert all("label=com.docker.compose.project=" in script for _, script in lab.sent)
