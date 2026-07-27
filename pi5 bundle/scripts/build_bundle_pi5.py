#!/usr/bin/env python3
"""
build_bundle_pi5.py — monta pi5_bundle.py a partir dos módulos-fonte.

Estrutura idêntica a build_bundle.py (bundle do Pi Zero): ferramenta de
build de uso único/reexecutável, não faz parte do runtime do robô.
Consolida os ~102 arquivos do lado Pi5 (Fases 0-2 compartilhadas + 4-8)
em um único arquivo .py, na ordem correta de dependência.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Ordem de dependência
# ---------------------------------------------------------------------------
ORDERED_FILES = [
    # --- Fase 0: software/shared/ (idêntico ao bundle do Pi Zero) ---
    "software/shared/utils/time_utils.py",
    "software/shared/utils/id_generator.py",
    "software/shared/utils/math_utils.py",
    "software/shared/constants/physical.py",
    "software/shared/constants/timing.py",
    "software/shared/constants/communication.py",
    "software/shared/enums/robot_state.py",
    "software/shared/enums/sub_states.py",
    "software/shared/enums/victim.py",
    "software/shared/enums/message_types.py",
    "software/shared/enums/sensor_types.py",
    "software/shared/enums/actuator_types.py",
    "software/shared/exceptions/base.py",
    "software/shared/exceptions/communication_exceptions.py",
    "software/shared/exceptions/sensor_exceptions.py",
    "software/shared/exceptions/actuator_exceptions.py",
    "software/shared/exceptions/state_machine_exceptions.py",
    "software/shared/exceptions/safety_exceptions.py",
    "software/shared/models/sensor_models.py",
    "software/shared/models/motion_models.py",
    "software/shared/models/victim_models.py",
    "software/shared/models/robot_status_model.py",
    "software/shared/interfaces/sensor_interface.py",
    "software/shared/interfaces/actuator_interface.py",
    "software/shared/interfaces/controller_interface.py",
    "software/shared/protocols/messaging_protocol.py",
    "software/shared/protocols/logging_protocol.py",
    "software/shared/protocols/state_machine_protocol.py",
    "software/shared/events/base_event.py",
    "software/shared/events/perception_events.py",
    "software/shared/events/system_events.py",
    "software/shared/messages/envelope.py",
    "software/shared/messages/commands.py",

    # --- Fase 1: communication/ (idêntico ao bundle do Pi Zero) ---
    "communication/protocol/checksum.py",
    "communication/protocol/framing.py",
    "communication/protocol/base_transport.py",
    "communication/protocol/topics.py",
    "communication/serializer/message_serializer.py",
    "communication/serializer/message_stream_decoder.py",
    "communication/message_bus/in_memory_bus.py",
    "communication/heartbeat/heartbeat_emitter.py",
    "communication/heartbeat/heartbeat_monitor.py",
    "communication/uart/loopback_transport.py",
    "communication/uart/uart_transport.py",
    "communication/i2c/i2c_transport.py",
    "communication/spi/spi_transport.py",

    # --- Fase 2: logging, telemetry, diagnostics, watchdog ---
    "software/logging/log_level.py",
    "software/logging/log_entry.py",
    "software/logging/null_logger.py",
    "software/logging/console_logger.py",
    "software/logging/structured_logger.py",
    "software/logging/composite_logger.py",
    "software/logging/log_manager.py",
    "software/telemetry/telemetry_record.py",
    "software/telemetry/telemetry_buffer.py",
    "software/telemetry/telemetry_recorder.py",
    "software/telemetry/telemetry_exporter.py",
    "software/diagnostics/health_check.py",
    "software/diagnostics/self_test_report.py",
    "software/diagnostics/self_test.py",
    "software/diagnostics/builtin_checks.py",
    "software/diagnostics/diagnostics_reporter.py",
    "software/watchdog/safe_state_handler.py",
    "software/watchdog/watchdog.py",

    # --- Pi5Bridge (Fase 3, mas simétrico/reutilizado no Pi5) ---
    "firmware/raspberry_pi_zero/communication/pi5_bridge.py",

    # --- Fase 4: percepção (vision antes de line_following: qtr_processor usa Kalman1D) ---
    "software/vision/filters/filters.py",
    "software/vision/huskylens/huskylens_interpreter.py",
    "software/vision/huskylens/block_classifier.py",
    "software/vision/line_tracking/line_feature_detector.py",
    "software/vision/obstacle_detection/obstacle_classifier.py",
    "software/vision/victim_classification/victim_classifier.py",
    "software/vision/victim_detection/victim_detector.py",
    "software/vision/rescue_room/room_detector.py",
    "software/vision/calibration/vision_calibrator.py",
    "software/line_following/qtr8a/qtr_processor.py",
    "software/line_following/fusion/sensor_fusion.py",
    "software/line_following/pid/pid_tuner.py",
    "software/line_following/recovery/recovery_strategy.py",

    # --- Fase 5: máquina de estados (depende de vision.line_tracking.LineState) ---
    "software/state_machine/state_base.py",
    "software/state_machine/state_machine_events.py",
    "software/state_machine/event_dispatcher.py",
    "software/state_machine/states/boot_state.py",
    "software/state_machine/states/follow_line_state.py",
    "software/state_machine/states/enter_rescue_state.py",
    "software/state_machine/states/terminal_states.py",
    "software/state_machine/robot_hsm.py",

    # --- Fase 6: navegação ---
    "software/navigation/localization/odometry_estimator.py",
    "software/navigation/mapping/occupancy_grid.py",
    "software/navigation/path_planning/astar_planner.py",
    "software/navigation/trajectory/trajectory_follower.py",
    "software/navigation/obstacle_avoidance/local_obstacle_avoidance.py",
    "software/navigation/checkpoint/checkpoint_manager.py",

    # --- Fase 7: resgate ---
    "software/rescue/victim_manager/victim_manager.py",
    "software/rescue/storage/compartment_manager.py",
    "software/rescue/grabber/grabber_orchestrator.py",
    "software/rescue/deposit/deposit_coordinator.py",
    "software/rescue/rescue_strategy/rescue_strategy.py",

    # --- Fase 8: decision engine (depende de vision, line_following, navigation, rescue) ---
    "software/decision_engine/mission_manager.py",
    "software/decision_engine/obstacle_manager.py",
    "software/decision_engine/navigation_coordinator.py",
    "software/decision_engine/rescue_coordinator.py",
    "software/decision_engine/decision_engine.py",
]

MAIN_FILE = "firmware/raspberry_pi5/main.py"

# Nenhuma colisão de constante conhecida neste conjunto de arquivos
# (verificado via grep antes da montagem — ver PI5_BUNDLE_README.md).
DUPLICATE_CONSTANTS_TO_STRIP_FROM: dict[str, list[str]] = {}


def strip_internal_imports_and_typechecking(source: str) -> str:
    """Idêntica à versão usada em build_bundle.py (Pi Zero) — ver docstring lá."""
    lines = source.split("\n")
    out: list[str] = []
    i, n = 0, len(lines)

    internal_pattern = re.compile(
        r"^\s*(from|import)\s+(software|communication|firmware)([.\s]|$)"
    )
    relative_pattern = re.compile(r"^\s*from\s+\.+(\w|\s|$)")

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if stripped == "from __future__ import annotations":
            i += 1
            continue

        if stripped == "if TYPE_CHECKING:":
            base_indent = len(line) - len(line.lstrip())
            i += 1
            while i < n:
                nxt = lines[i]
                if nxt.strip() == "":
                    i += 1
                    continue
                nxt_indent = len(nxt) - len(nxt.lstrip())
                if nxt_indent > base_indent:
                    i += 1
                    continue
                break
            continue

        if internal_pattern.match(line) or relative_pattern.match(line):
            if "(" in line and ")" not in line:
                i += 1
                while i < n and ")" not in lines[i]:
                    i += 1
                i += 1
                continue
            else:
                i += 1
                continue

        out.append(line)
        i += 1

    return "\n".join(out)


def strip_lines_matching(source: str, patterns: list[str]) -> str:
    compiled = [re.compile(p) for p in patterns]
    return "\n".join(
        line for line in source.split("\n")
        if not any(p.match(line) for p in compiled)
    )


def adapt_main_py(source: str) -> str:
    return strip_internal_imports_and_typechecking(source)


def build() -> str:
    bodies: list[str] = []

    for rel_path in ORDERED_FILES:
        path = ROOT / rel_path
        text = path.read_text(encoding="utf-8")

        cleaned = strip_internal_imports_and_typechecking(text)

        if rel_path in DUPLICATE_CONSTANTS_TO_STRIP_FROM:
            cleaned = strip_lines_matching(cleaned, DUPLICATE_CONSTANTS_TO_STRIP_FROM[rel_path])

        header = f"\n\n# {'=' * 76}\n# ORIGEM: {rel_path}\n# {'=' * 76}\n"
        bodies.append(header + cleaned)

    main_text = (ROOT / MAIN_FILE).read_text(encoding="utf-8")
    main_cleaned = adapt_main_py(main_text)
    bodies.append(f"\n\n# {'=' * 76}\n# ORIGEM: {MAIN_FILE}\n# {'=' * 76}\n" + main_cleaned)

    preamble = '''"""
pi5_bundle.py — SÍNTESE em arquivo único de tudo que roda no Raspberry Pi 5.

===============================================================================
ARQUIVO GERADO — não editar diretamente
===============================================================================
Este arquivo consolida, em ordem de dependência, os módulos das Fases
0-2 (compartilhadas com o Pi Zero) e 4-8 (deliberativas, exclusivas do
Pi5) do projeto OBR Rescue Robot 2026:

  Fase 0 — software/shared/            (contratos, tipos, exceções)
  Fase 1 — communication/               (protocolo UART, barramento, heartbeat)
  Fase 2 — software/logging|telemetry|diagnostics|watchdog/
  Fase 3*— Pi5Bridge (reutilizado — classe simétrica apesar do nome/pasta)
  Fase 4 — software/vision/, software/line_following/  (percepção)
  Fase 5 — software/state_machine/      (HFSM — Harel statecharts)
  Fase 6 — software/navigation/         (odometria, A*, Pure Pursuit, VFH-lite)
  Fase 7 — software/rescue/             (captura, armazenamento, depósito)
  Fase 8 — software/decision_engine/    (fachada de topo — Facade pattern)

Gerado por scripts/build_bundle_pi5.py a partir dos arquivos-fonte
modulares, que permanecem a ÚNICA fonte de verdade para desenvolvimento
e manutenção. Este bundle existe para simplificar o deploy de campo —
ver PI5_BUNDLE_README.md para instruções de uso.

Cada seção preserva o import externo original do arquivo-fonte em seu
próprio local (Python tolera reimportação do mesmo módulo sem custo —
cache em sys.modules), evitando os riscos de "hoisting" para um bloco
único no topo.
===============================================================================
"""
from __future__ import annotations

'''

    return preamble + "\n".join(bodies)


if __name__ == "__main__":
    result = build()
    out_path = ROOT / "pi5_bundle.py"
    out_path.write_text(result, encoding="utf-8")
    n_lines = result.count("\n")
    print(f"Bundle gerado: {out_path} ({n_lines} linhas)")
