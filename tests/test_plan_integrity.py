"""End-to-end regressions for the saved plan audit. All model replies are scripted."""
import time

import pytest

from app import graph, pipeline
from app.models import Bom, Constraints, ProductSpec, Review, SpecAnswer, Wiring, spec_constraints
from app.validator import validate_bom
from app.wiring_validator import validate_wiring
from evals.run_evals import check_case
from tests.test_devices import lora_pair, lora_wires
from tests.test_graph import CAT, GOOD_BOM, bom_args, call, tool, tool_wiring
from tests.test_plain_circuits import parts
from tests.test_review import APPROVE, REVISE, review, run


def test_empty_plain_circuit_is_not_a_question_only_draft():
    bom = parts(bat="battery_9v", r="resistor:680", led="led_5mm")
    assert [e.code for e in validate_wiring(bom, Wiring()).errors] == ["EMPTY_WIRING"]
    assert validate_wiring(Bom(components=[], clarifying_questions=["Which board?"]), Wiring()).ok


@pytest.mark.parametrize("pin,code", [("GPIO999", "FIRMWARE_UNKNOWN_PIN"), ("GPIO33", "FIRMWARE_UNWIRED_PIN")])
def test_pin_map_checks_the_board_and_the_connections(pin, code):
    bom = Bom.model_validate(GOOD_BOM)
    wiring = graph.parse_wiring(tool_wiring(bom))
    assert validate_wiring(bom, wiring).ok
    wiring.firmware_pin_map["REED_WAKE_PIN"] = pin
    assert [e.code for e in validate_wiring(bom, wiring).errors] == [code]


def test_pin_map_uses_device_identity():
    wires = lora_wires("lora_tx", "board_tx") + lora_wires("lora_rx", "board_rx")
    wiring = Wiring(connections=wires, firmware_pin_map={"TX_RST": "GPIO999", "[Receiver] RST": "GPIO14"})
    issues = validate_wiring(lora_pair(), wiring).errors
    assert len(issues) == 1 and issues[0].message.startswith("[Transmitter]")


def test_major_issue_blocks_validation_and_old_snapshot_scoring():
    result = run(tool(call(GOOD_BOM)), tool(call(REVISE, "submit_review")), rounds=0)
    assert [i.code for i in result.validation["bom"].errors] == ["REVIEW_UNRESOLVED"]
    result.validation["bom"].errors.clear()  # older snapshot
    assert check_case({}, result, CAT) == ["bom_review: unresolved major issue"]


@pytest.mark.parametrize("ids", [["ghost"], []])
def test_coverage_requires_real_bom_parts(ids):
    verdict = review(coverage=[dict(feature="Battery", status="covered", instance_ids=ids)])
    result = run(tool(call(GOOD_BOM)), tool(call(verdict, "submit_review")), rounds=0)
    assert result.reviews["bom"].coverage[0].status == "missing"
    assert not result.validation["bom"].ok


def test_confirmed_answers_reach_both_wiring_steps_and_form_still_wins():
    spec = graph.apply_answers(ProductSpec(link=["wifi"], answers=[
        SpecAnswer(question="Wireless?", answer="Bluetooth"),
        SpecAnswer(question="Güç kaynağı?", answer="Pil"),
        SpecAnswer(question="Uçuş süresi?", answer="30 dk"),
        SpecAnswer(question="Where?", answer="ambient_marker"),
    ]))
    state = dict(spec=spec.model_dump(), bom=GOOD_BOM, wiring={})
    assert graph._constraints(state) == Constraints(wireless="ble", battery_powered=True, runtime_minutes=30)
    assert spec_constraints(Constraints(wireless="lora"), spec).wireless == "lora"
    for prompt in (graph._wiring_conversation, graph._wiring_review_conversation):
        assert "ambient_marker" in prompt(state, graph.Deps(CAT))[1]


def test_explicit_changes_in_free_text_and_unrelated_intervals():
    spec = graph.apply_answers(ProductSpec(link=["wifi"], answers=[
        SpecAnswer(question="Bağlantı?", answer="Wi-Fi yok, Bluetooth kullan"),
        SpecAnswer(question="Tek uçuşta ne kadar süre?", answer="Uçuş süresi 30 dk tek seferde 1-2 km"),
        SpecAnswer(question="Örnekleme süresi?", answer="5 dakika"),
    ]))
    assert spec.runtime_minutes == 30 and spec.link == ["ble"]


def test_unassigned_device_pin_does_not_disappear_during_split():
    result = validate_wiring(lora_pair(), Wiring(firmware_pin_map={"CS": "GPIO999"}))
    assert "FIRMWARE_UNKNOWN_DEVICE" in {i.code for i in result.errors}


def test_runtime_compares_one_continuous_run_and_excludes_spare_packs():
    bom = parts(board="esp32_devkitc", bat="battery_18650")
    assert validate_bom(bom, constraints=Constraints(runtime_minutes=60)).ok
    target = Constraints(runtime_minutes=2000)
    assert "RUNTIME_SHORTFALL" in {i.code for i in validate_bom(bom, constraints=target).errors}
    bom.components[1].quantity = 2
    assert "RUNTIME_UNVERIFIED" in {i.code for i in validate_bom(bom, constraints=target).errors}


def parts_issue():
    verdict = review("revise", ("major", "Add a display."))
    verdict["issues"][0]["fix_in"] = "bom"
    return verdict


def test_missing_part_reopens_bom_and_discards_old_wiring_history():
    fixed = bom_args("bme280", "ssd1306_oled")
    first, second = (tool_wiring(Bom.model_validate(b)) for b in (GOOD_BOM, fixed))
    wiring = tool(call(first, "submit_wiring"), call(second, "submit_wiring"))
    reviews = tool(*(call(v, "submit_review") for v in (APPROVE, parts_issue(), APPROVE, APPROVE)))
    result = run(tool(call(GOOD_BOM), call(fixed)), reviews, wiring_chat=wiring)
    assert result.validation["wiring"].ok and result.reviews["wiring"].rounds == 1
    assert len(wiring.chat.seen[1]) == 2 and "ssd1306_oled" in wiring.chat.seen[1][1].content
    assert result.meta.steps["wiring"].calls == 2


def test_reopen_is_bounded_and_does_not_override_edited_bom():
    state = dict(bom=GOOD_BOM, wiring={}, wiring_ok=True, bom_messages=[object()])
    for locked in ("bom_reopened", "bom_edited"):
        deps = graph.Deps(catalog=CAT, bom_llm=tool(), wiring_llm=tool(),
                          review_llm=tool(call(parts_issue(), "submit_review")))
        out = graph.reviewer("wiring", deps)({**state, locked: True})
        assert "bom_feedback" not in out and out["wiring_feedback"]


def test_unknown_part_coverage_is_idempotent_on_reload():
    verdict = Review.model_validate(review(coverage=[dict(feature="Display", status="covered", instance_ids=["x"])]))
    result = pipeline.build_response(Bom.model_validate(GOOD_BOM), Wiring(), {}, Constraints(), CAT,
                                     time.perf_counter(), reviews={"bom": verdict})
    assert len(result.reviews["bom"].check_coverage(result.bom).issues) == 1
    assert verdict.coverage[0].status == "covered"
