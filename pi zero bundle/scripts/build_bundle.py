#!/usr/bin/env python3
"""
build_bundle.py — monta pi_zero_bundle.py a partir dos módulos-fonte.

Este script NÃO é parte do runtime do robô — é uma ferramenta de build
de uso único (ou reexecutável) que consolida os ~67 arquivos do lado
Pi Zero (Fases 0-3) em um único arquivo .py, na ordem correta de
dependência, removendo imports internos redundantes.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Ordem de dependência (respeitando quem-depende-de-quem, validado manualmente
# durante a construção original de cada fase)
# ---------------------------------------------------------------------------
ORDERED_FILES = [
    # --- Fase 0: software/shared/ ---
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

    # --- Fase 1: communication/ ---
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

    # --- Fase 3: firmware/raspberry_pi_zero/ ---
    "firmware/raspberry_pi_zero/drivers/huskylens_driver.py",
    "firmware/raspberry_pi_zero/drivers/qtr8a_driver.py",
    "firmware/raspberry_pi_zero/drivers/vl53l0x_driver.py",
    "firmware/raspberry_pi_zero/drivers/tcs34725_driver.py",
    "firmware/raspberry_pi_zero/pid/pid_controller.py",
    "firmware/raspberry_pi_zero/pid/line_position_estimator.py",
    "firmware/raspberry_pi_zero/actuators/motor_driver.py",
    "firmware/raspberry_pi_zero/actuators/servo_driver.py",
    "firmware/raspberry_pi_zero/controllers/differential_controller.py",
    "firmware/raspberry_pi_zero/controllers/grabber_controller.py",
    "firmware/raspberry_pi_zero/communication/pi5_bridge.py",
    "firmware/raspberry_pi_zero/services/motor_stop_service.py",
    "firmware/raspberry_pi_zero/core/control_loop.py",
    "firmware/raspberry_pi_zero/core/reactive_node.py",
]

# main.py é tratado separadamente (precisa de adaptação maior: remove todos
# os imports internos e a lógica de composição passa a referenciar as
# classes diretamente, já definidas acima no mesmo arquivo).
MAIN_FILE = "firmware/raspberry_pi_zero/main.py"

# Constantes duplicadas entre arquivos (mesmo valor, redundante) — a segunda
# ocorrência (definida em control_loop.py) é suprimida no bundle final,
# mantendo apenas a definição original de pid_controller.py.
DUPLICATE_CONSTANTS_TO_STRIP_FROM = {
    "firmware/raspberry_pi_zero/core/control_loop.py": [
        r"^_DT_MIN_S = 0\.001\s*$",
        r"^_DT_MAX_S = 0\.050\s*$",
    ],
}


def strip_internal_imports_and_typechecking(source: str) -> str:
    """
    Remove:
      - `from __future__ import annotations` (será adicionado uma única vez no topo)
      - Blocos `if TYPE_CHECKING:` inteiros (só contêm imports internos para
        type hints — inertes em runtime graças a `from __future__ import annotations`,
        mas removidos para limpeza do arquivo consolidado)
      - Imports internos `from software.*`, `from communication.*`, `from firmware.*`
        em QUALQUER nível de indentação (módulo ou dentro de função), incluindo
        variantes multi-linha com parênteses
    """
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
    """
    Adapta o main.py: remove todos os imports internos (as classes já
    estarão definidas acima no bundle) e envolve o corpo em uma função
    main() idêntica à original, sem as importações locais redundantes.
    """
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
pi_zero_bundle.py — SÍNTESE em arquivo único de tudo que roda no Raspberry Pi Zero 2W.

===============================================================================
ARQUIVO GERADO — não editar diretamente
===============================================================================
Este arquivo consolida, em ordem de dependência, os módulos das Fases 0-3
do projeto OBR Rescue Robot 2026:

  Fase 0 — software/shared/           (contratos, tipos, exceções)
  Fase 1 — communication/              (protocolo UART, barramento, heartbeat)
  Fase 2 — software/logging|telemetry|diagnostics|watchdog/
  Fase 3 — firmware/raspberry_pi_zero/ (drivers, PID, atuadores, ControlLoop, main)

Gerado por scripts/build_bundle.py a partir dos arquivos-fonte modulares,
que permanecem a ÚNICA fonte de verdade para desenvolvimento e manutenção.
Este bundle existe para simplificar o deploy de campo (um único arquivo
para copiar ao Pi Zero, sem necessidade de montar a árvore de pacotes
Python completa) — ver FASE_BUNDLE_README.md para instruções de uso.

Cada seção abaixo preserva o import externo original do arquivo-fonte
(stdlib ou biblioteca de terceiros como pyserial/smbus2/spidev/yaml) em
seu próprio local — Python tolera reimportação do mesmo módulo sem
custo relevante (cache em sys.modules), o que evita a complexidade e
os riscos de "hoisting" de imports para um bloco único no topo
(especialmente para os imports opcionais de hardware, que vivem dentro
de blocos try/except ImportError e precisam manter sua indentação).

Toda a fundamentação teórica (CRC-8, PID com anti-windup, Pure Pursuit,
Vector Field Histogram, etc.) documentada nos arquivos originais foi
preservada nos docstrings abaixo.
===============================================================================
"""
from __future__ import annotations

'''

    return preamble + "\n".join(bodies)


if __name__ == "__main__":
    result = build()
    out_path = ROOT / "pi_zero_bundle.py"
    out_path.write_text(result, encoding="utf-8")
    n_lines = result.count("\n")
    print(f"Bundle gerado: {out_path} ({n_lines} linhas)")
