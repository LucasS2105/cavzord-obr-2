"""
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



# ============================================================================
# ORIGEM: software/shared/utils/time_utils.py
# ============================================================================
"""
Funções de tempo.

Usa-se time.monotonic() (e não time.time()) para qualquer medição de
intervalo/timeout, pois o relógio monotônico não sofre saltos por
ajuste de NTP/RTC - requisito básico para watchdogs e laços de
controle confiáveis.
"""
import time


def monotonic_timestamp_ms() -> int:
    """Timestamp monotônico em milissegundos - usar para deltas de tempo."""
    return int(time.monotonic() * 1000)


def wall_clock_timestamp_ms() -> int:
    """Timestamp de relógio de parede em milissegundos - usar apenas para logs/telemetria."""
    return int(time.time() * 1000)



# ============================================================================
# ORIGEM: software/shared/utils/id_generator.py
# ============================================================================
"""Geração de identificadores únicos para mensagens, eventos e vítimas."""
import uuid


def generate_id(prefix: str = "") -> str:
    """
    Gera um identificador curto e único.

    Trunca o UUID4 para 12 caracteres hexadecimais: suficiente para
    evitar colisões práticas no escopo de uma única execução de
    missão, mantendo as mensagens de log/telemetria legíveis.
    """
    suffix = uuid.uuid4().hex[:12]
    return f"{prefix}-{suffix}" if prefix else suffix



# ============================================================================
# ORIGEM: software/shared/utils/math_utils.py
# ============================================================================
"""Funções matemáticas auxiliares, puras e sem estado."""
import math


def clamp(value: float, min_value: float, max_value: float) -> float:
    """Restringe ``value`` ao intervalo [min_value, max_value]."""
    return max(min_value, min(value, max_value))


def lerp(a: float, b: float, t: float) -> float:
    """Interpolação linear entre ``a`` e ``b``, com t tipicamente em [0, 1]."""
    return a + (b - a) * t


def normalize_angle_rad(angle_rad: float) -> float:
    """Normaliza um ângulo para o intervalo (-pi, pi] - útil em odometria/pose."""
    angle = math.fmod(angle_rad + math.pi, 2 * math.pi)
    if angle < 0:
        angle += 2 * math.pi
    return angle - math.pi



# ============================================================================
# ORIGEM: software/shared/constants/physical.py
# ============================================================================
"""
Constantes físicas e dimensionais do robô.

ATENÇÃO: os valores abaixo são placeholders de referência (ordem de
grandeza típica para robôs de Resgate Nível 2). Como o hardware já
foi finalizado, estes valores DEVEM ser substituídos pelos valores
reais medidos/calibrados na bancada antes da Fase 3 (firmware
reativo), via config/robot.yaml - este módulo expõe apenas os nomes
e tipos que o restante do software deve referenciar, evitando
"números mágicos" espalhados pelo código (boa prática de
manutenibilidade).
"""

# --- Geometria do chassi -----------------------------------------------
WHEEL_DIAMETER_MM: float = 60.0          # diâmetro efetivo da esteira/roda motriz
TRACK_GAUGE_MM: float = 150.0            # distância entre os centros das esteiras (eixo de giro diferencial)
ROBOT_LENGTH_MM: float = 220.0
ROBOT_WIDTH_MM: float = 180.0
ROBOT_HEIGHT_MM: float = 160.0

# --- Limites cinemáticos -------------------------------------------------
MAX_LINEAR_SPEED_MM_S: float = 450.0
MAX_ANGULAR_SPEED_RAD_S: float = 4.5

# --- Garra de resgate -----------------------------------------------------
GRABBER_MAX_PAYLOAD_G: float = 50.0
GRABBER_ELEVATION_RANGE_DEG: tuple[float, float] = (0.0, 120.0)
GRABBER_CLAW_RANGE_DEG: tuple[float, float] = (0.0, 90.0)

# --- Arena (conforme regulamento OBR - Resgate Nível 2) -------------------
LINE_WIDTH_MM: float = 19.0              # largura padrão da linha-guia
ARENA_TILE_SIZE_MM: float = 300.0



# ============================================================================
# ORIGEM: software/shared/constants/timing.py
# ============================================================================
"""
Constantes temporais do sistema.

Fundamentação: em uma arquitetura distribuída com um laço de
controle determinístico (Pi Zero) e um laço deliberativo mais lento
(Pi5), a literatura de sistemas de tempo real recomenda definir
explicitamente as frequências de cada camada e a margem de
tolerância de cada watchdog - caso contrário, jitter de comunicação
é facilmente confundido com falha de hardware durante a depuração.
"""

# --- Frequência dos laços de controle -------------------------------------
CONTROL_LOOP_FREQUENCY_HZ: float = 100.0          # laço PID no Pi Zero (camada reativa)
CONTROL_LOOP_PERIOD_MS: float = 1000.0 / CONTROL_LOOP_FREQUENCY_HZ
DECISION_LOOP_FREQUENCY_HZ: float = 20.0          # laço do Decision Engine no Pi5 (camada deliberativa)
VISION_LOOP_FREQUENCY_HZ: float = 15.0            # taxa de leitura/inferência da HuskyLens

# --- Watchdog e segurança --------------------------------------------------
WATCHDOG_TIMEOUT_MS: int = 500       # tempo máximo sem heartbeat antes do fail-safe
EMERGENCY_STOP_REACTION_MS: int = 50 # tempo máximo entre detecção de falha e parada dos motores

# --- Comunicação ------------------------------------------------------------
HEARTBEAT_INTERVAL_MS: int = 100
COMMUNICATION_TIMEOUT_MS: int = 300
COMMUNICATION_MAX_RETRIES: int = 3

# --- Inicialização (fluxo BOOT -> WAIT START BUTTON) -----------------------
SELF_TEST_TIMEOUT_MS: int = 5000
CALIBRATION_TIMEOUT_MS: int = 10000



# ============================================================================
# ORIGEM: software/shared/constants/communication.py
# ============================================================================
"""
Constantes do protocolo de comunicação Pi5 <-> Pi Zero (UART).

Estes valores definem apenas o "vocabulário" do protocolo; a
implementação do framing, checksum e serialização pertence à Fase 1
(communication/protocol, communication/serializer). Mantê-los aqui
evita duplicação entre o serializer e qualquer módulo que precise
referenciá-los (ex.: diagnostics, testes de integração).
"""

UART_BAUD_RATE: int = 115200
UART_PORT_PI5: str = "/dev/ttyAMA0"
UART_PORT_PI_ZERO: str = "/dev/serial0"

FRAME_START_BYTE: int = 0x7E
FRAME_END_BYTE: int = 0x7F
FRAME_ESCAPE_BYTE: int = 0x7D

PROTOCOL_VERSION: int = 1

# Revisado na Fase 1 a partir de medicao real: o envelope JSON de um
# Message simples (sem payload) ja ocupa ~170 bytes (message_id,
# timestamp_ms, origin, destination, priority, command); com um
# payload tipico de poucos campos numericos, chega a ~220-260 bytes.
# O valor original de 64 bytes (placeholder da Fase 0) era
# insuficiente e so foi detectado pelo teste de integracao end-to-end
# do serializer - exatamente o tipo de defeito que a integracao
# bottom-up deve expor o quanto antes. 512 bytes deixa margem
# confortavel sem comprometer a taxa de quadros a 100 Hz em 115200 bps.
MAX_PAYLOAD_SIZE_BYTES: int = 512



# ============================================================================
# ORIGEM: software/shared/enums/robot_state.py
# ============================================================================
"""
Estados principais da máquina de estados hierárquica (HFSM) global.

Corresponde 1:1 ao fluxo descrito no documento "Máquina de Estados":
BOOT -> INITIALIZATION -> SELF_TEST -> CALIBRATION -> WAIT_START_BUTTON
-> FOLLOW_LINE -> ENTER_RESCUE -> FOLLOW_EXIT -> FINISH -> STOP.

EMERGENCY_STOP é um estado adicional, não listado no fluxograma
original, mas necessário pela exigência regulamentar de autonomia
total (sem intervenção humana): qualquer falha não recuperável deve
levar a um estado seguro e determinístico, nunca a um comportamento
indefinido.
"""
from enum import Enum, auto


class RobotState(Enum):
    BOOT = auto()
    INITIALIZATION = auto()
    SELF_TEST = auto()
    CALIBRATION = auto()
    WAIT_START_BUTTON = auto()
    FOLLOW_LINE = auto()
    ENTER_RESCUE = auto()
    FOLLOW_EXIT = auto()
    FINISH = auto()
    STOP = auto()
    EMERGENCY_STOP = auto()



# ============================================================================
# ORIGEM: software/shared/enums/sub_states.py
# ============================================================================
"""
Substados aninhados dos estados compostos FOLLOW_LINE e ENTER_RESCUE.

Modelar estes substados como enumerações próprias (em vez de
strings livres) é o que permite implementar a máquina de estados da
Fase 5 como um statechart hierárquico (Harel, 1987) com verificação
estática de transições válidas, em vez de um conjunto de strings
sujeito a erros de digitação.
"""
from enum import Enum, auto


class FollowLineSubState(Enum):
    NOMINAL = auto()        # seguimento de linha em regime permanente
    CURVE = auto()
    GAP = auto()
    RAMP = auto()
    BUMP = auto()
    INTERSECTION = auto()
    DEAD_END = auto()
    OBSTACLE = auto()
    SILVER_LINE = auto()    # entrada da sala de resgate
    RED_LINE = auto()       # fim de percurso


class RescueSubState(Enum):
    MAP_ROOM = auto()
    FIND_VICTIMS = auto()
    PICK_VICTIM = auto()
    STORE_VICTIM = auto()
    FIND_NEXT = auto()
    DEPOSIT = auto()
    EXIT_ROOM = auto()



# ============================================================================
# ORIGEM: software/shared/enums/victim.py
# ============================================================================
"""Classificação e ciclo de vida das vítimas resgatadas."""
from enum import Enum, auto


class VictimType(Enum):
    LIVE = "prateada"   # compartimento de vítimas vivas
    DEAD = "preta"       # compartimento de vítimas mortas


class VictimStatus(Enum):
    DETECTED = auto()
    CONFIRMED = auto()
    CAPTURED = auto()
    STORED = auto()
    DEPOSITED = auto()



# ============================================================================
# ORIGEM: software/shared/enums/message_types.py
# ============================================================================
"""
Vocabulário do barramento de mensagens (Message Bus / Event Bus).

MessagePriority segue a convenção comum em sistemas de tempo real
(quanto menor o valor inteiro, maior a prioridade), compatível com
filas de prioridade (heapq) que o message_bus da Fase 1 poderá usar
internamente.
"""
from enum import Enum, IntEnum, auto


class MessagePriority(IntEnum):
    CRITICAL = 0   # ex.: parada de emergência, watchdog
    HIGH = 1       # ex.: comandos de atuação em tempo real
    NORMAL = 2     # ex.: telemetria, eventos de percepção
    LOW = 3        # ex.: logs, diagnósticos não urgentes


class MessageOrigin(Enum):
    PI5 = "raspberry_pi_5"
    PI_ZERO = "raspberry_pi_zero_2w"


class CommandType(Enum):
    MOVE = auto()
    SET_MOTOR_SPEED = auto()
    SET_SERVO_ANGLE = auto()
    GRABBER_OPEN = auto()
    GRABBER_CLOSE = auto()
    GRABBER_ELEVATE = auto()
    GRABBER_LOWER = auto()
    SET_PID_GAINS = auto()
    STOP_ALL = auto()
    REQUEST_STATUS = auto()
    HEARTBEAT = auto()
    SENSOR_TELEMETRY = auto()   # Pi Zero -> Pi5: posição de linha, distância, marcação de cor, odometria



# ============================================================================
# ORIGEM: software/shared/enums/sensor_types.py
# ============================================================================
"""Identificadores de sensores e categorias de leitura semântica."""
from enum import Enum, auto


class SensorID(Enum):
    HUSKYLENS = "huskylens"
    QTR8A = "qtr8a"
    VL53L0X = "vl53l0x"
    TCS34725 = "tcs34725"


class ObstacleType(Enum):
    NONE = auto()
    WALL = auto()
    BLOCK = auto()
    RAMP_EDGE = auto()
    UNKNOWN = auto()


class LineColorMarker(Enum):
    NONE = auto()
    BLACK = auto()    # faixa preta - saída do percurso/encerramento
    SILVER = auto()   # faixa prateada - entrada da sala de resgate
    RED = auto()       # faixa vermelha - término do percurso
    GREEN = auto()     # marcação verde



# ============================================================================
# ORIGEM: software/shared/enums/actuator_types.py
# ============================================================================
"""Identificadores de canais de atuadores e estados da garra."""
from enum import Enum, auto


class MotorChannel(Enum):
    LEFT = "left_track"
    RIGHT = "right_track"


class ServoChannel(Enum):
    GRABBER_ELEVATION = "elevation"
    GRABBER_HORIZONTAL = "horizontal"
    GRABBER_CLAW_LEFT = "claw_left"
    GRABBER_CLAW_RIGHT = "claw_right"


class GrabberState(Enum):
    IDLE = auto()
    OPENING = auto()
    CLOSING = auto()
    ELEVATING = auto()
    LOWERING = auto()
    TRANSPORTING = auto()
    RELEASING = auto()



# ============================================================================
# ORIGEM: software/shared/exceptions/base.py
# ============================================================================
"""Exceção raiz do sistema."""
from typing import Any


class RobotException(Exception):
    """
    Exceção base de todo o projeto.

    Carrega um dicionário de contexto opcional para que o logging
    (Fase 2) possa registrar a falha de forma estruturada, sem
    necessidade de parsear a mensagem de texto.
    """

    def __init__(self, message: str, context: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.context = context or {}

    def __str__(self) -> str:
        if self.context:
            return f"{self.message} | contexto={self.context}"
        return self.message



# ============================================================================
# ORIGEM: software/shared/exceptions/communication_exceptions.py
# ============================================================================
"""Exceções relativas ao barramento UART Pi5 <-> Pi Zero."""


class CommunicationException(RobotException):
    """Falha genérica de comunicação entre os dois SBCs."""


class FrameCorruptedException(CommunicationException):
    """Quadro recebido falhou na verificação de checksum/framing."""


class CommunicationTimeoutException(CommunicationException):
    """Nenhuma resposta recebida dentro de COMMUNICATION_TIMEOUT_MS."""


class HeartbeatLostException(CommunicationException):
    """Heartbeat não recebido dentro do prazo - ver WATCHDOG_TIMEOUT_MS."""



# ============================================================================
# ORIGEM: software/shared/exceptions/sensor_exceptions.py
# ============================================================================
"""Exceções relativas à leitura e calibração de sensores."""


class SensorException(RobotException):
    """Falha genérica de sensor."""


class SensorTimeoutException(SensorException):
    """Sensor não respondeu dentro do prazo esperado."""


class SensorCalibrationException(SensorException):
    """Falha durante a rotina de calibração (ver Fase de Calibração)."""


class SensorReadingInvalidException(SensorException):
    """Leitura fora da faixa fisicamente plausível (provável ruído/falha)."""



# ============================================================================
# ORIGEM: software/shared/exceptions/actuator_exceptions.py
# ============================================================================
"""Exceções relativas a motores e servos."""


class ActuatorException(RobotException):
    """Falha genérica de atuador."""


class ActuatorTimeoutException(ActuatorException):
    """Atuador não confirmou execução do comando a tempo."""


class ActuatorOutOfRangeException(ActuatorException):
    """Comando solicitado excede os limites físicos do atuador."""



# ============================================================================
# ORIGEM: software/shared/exceptions/state_machine_exceptions.py
# ============================================================================
"""Exceções relativas à máquina de estados hierárquica."""


class StateMachineException(RobotException):
    """Falha genérica da máquina de estados."""


class InvalidTransitionException(StateMachineException):
    """Transição solicitada não é válida a partir do estado atual."""



# ============================================================================
# ORIGEM: software/shared/exceptions/safety_exceptions.py
# ============================================================================
"""
Exceções de segurança operacional.

Estas exceções devem, em última instância, ser tratadas pelo
watchdog (Fase 2) levando o robô ao estado RobotState.EMERGENCY_STOP
- nunca devem ser silenciosamente ignoradas, dado o requisito
regulamentar de autonomia total sem intervenção humana.
"""


class SafetyException(RobotException):
    """Falha genérica de segurança operacional."""


class WatchdogTimeoutException(SafetyException):
    """O watchdog não recebeu sinal de vida dentro do prazo configurado."""


class EmergencyStopException(SafetyException):
    """Condição que exige parada de emergência imediata dos atuadores."""



# ============================================================================
# ORIGEM: software/shared/models/sensor_models.py
# ============================================================================
"""
Modelos de leitura de sensores.

Cada classe representa a saída JÁ ESTRUTURADA de um driver (ver
software.shared.interfaces.sensor_interface). O dado bruto (bytes do
UART/I2C) nunca deve atravessar a fronteira do driver - apenas estas
estruturas tipadas, o que torna a fusão sensorial (Fase 4) e os
testes unitários independentes do hardware físico.
"""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HuskyLensBlock:
    """Bloco/ID reconhecido pela HuskyLens (linha, vítima ou marcação)."""
    block_id: int
    x_center: int
    y_center: int
    width: int
    height: int
    timestamp_ms: int


@dataclass(frozen=True, slots=True)
class DistanceReading:
    """Leitura do sensor ToF VL53L0X."""
    distance_mm: float
    timestamp_ms: int
    is_valid: bool = True


@dataclass(frozen=True, slots=True)
class ColorReading:
    """Leitura RGB+Clear do sensor TCS34725."""
    red: int
    green: int
    blue: int
    clear: int
    timestamp_ms: int


@dataclass(frozen=True, slots=True)
class LineSensorArray:
    """Leitura do array óptico QTR-8A (8 canais analógicos)."""
    channel_values: tuple[int, ...]   # 8 valores, tipicamente 0-1023 ou normalizados 0-1
    timestamp_ms: int

    def __post_init__(self) -> None:
        if len(self.channel_values) != 8:
            raise ValueError(
                f"QTR-8A deve ter 8 canais, recebido {len(self.channel_values)}"
            )



# ============================================================================
# ORIGEM: software/shared/models/motion_models.py
# ============================================================================
"""Modelos de pose, velocidade e trajetória (usados por navigation/ e PID)."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Pose2D:
    """Pose no plano: posição (x, y) em mm e orientação theta em radianos."""
    x_mm: float
    y_mm: float
    theta_rad: float


@dataclass(frozen=True, slots=True)
class Velocity:
    """Velocidade de corpo rígido no modelo de acionamento diferencial."""
    linear_mm_s: float
    angular_rad_s: float


@dataclass(frozen=True, slots=True)
class Waypoint:
    """Ponto de passagem usado pelo path_planning (Fase 6)."""
    pose: Pose2D
    label: str = ""



# ============================================================================
# ORIGEM: software/shared/models/victim_models.py
# ============================================================================
"""Modelo de registro de vítima ao longo do seu ciclo de vida."""
from dataclasses import dataclass, field
from typing import Optional



@dataclass(slots=True)
class VictimRecord:
    """
    Registro mutável de uma vítima detectada.

    Diferente dos modelos de leitura sensorial (imutáveis), este
    modelo é mutável de propósito: representa uma entidade com
    identidade e ciclo de vida (detectada -> confirmada -> capturada
    -> armazenada -> depositada), atualizada pelo victim_manager
    (Fase 7) conforme o resgate avança.
    """
    victim_id: str
    victim_type: VictimType
    status: VictimStatus
    detected_at_ms: int
    position: Optional[Pose2D] = None
    history: list[VictimStatus] = field(default_factory=list)

    def advance_status(self, new_status: VictimStatus) -> None:
        """Avança o status da vítima, preservando o histórico de transições."""
        self.history.append(self.status)
        self.status = new_status



# ============================================================================
# ORIGEM: software/shared/models/robot_status_model.py
# ============================================================================
"""Snapshot consolidado do estado do robô, usado por telemetry/diagnostics."""
from dataclasses import dataclass, field
from typing import Optional



@dataclass(slots=True)
class RobotStatusSnapshot:
    """Fotografia do estado do robô em um instante - payload típico de telemetria."""
    state: RobotState
    sub_state_name: Optional[str]
    battery_voltage: float
    uptime_ms: int
    last_heartbeat_ms: int
    active_errors: list[str] = field(default_factory=list)



# ============================================================================
# ORIGEM: software/shared/interfaces/sensor_interface.py
# ============================================================================
"""Interface base para drivers de sensores (firmware/raspberry_pi_zero/drivers)."""
from abc import ABC, abstractmethod
from typing import Any



class ISensorDriver(ABC):
    """
    Contrato que todo driver de sensor concreto deve respeitar.

    A separação entre ``read()`` (operação de alta frequência, deve
    ser rápida e não-bloqueante sempre que possível) e
    ``calibrate()`` (operação de baixa frequência, executada apenas
    na fase CALIBRATION) é deliberada: mistura-las dificultaria
    garantir o tempo de ciclo do laço de controle (Fase 3).
    """

    @property
    @abstractmethod
    def sensor_id(self) -> SensorID:
        """Identificador único do sensor."""

    @abstractmethod
    def read(self) -> Any:
        """Realiza uma leitura e retorna um modelo de software.shared.models."""

    @abstractmethod
    def calibrate(self) -> None:
        """Executa a rotina de calibração do sensor."""

    @abstractmethod
    def is_healthy(self) -> bool:
        """Indica se o sensor está respondendo dentro dos parâmetros esperados."""



# ============================================================================
# ORIGEM: software/shared/interfaces/actuator_interface.py
# ============================================================================
"""Interface base para drivers de atuadores (motores e servos)."""
from abc import ABC, abstractmethod
from typing import Any


class IActuatorDriver(ABC):
    """
    Contrato que todo driver de atuador concreto deve respeitar.

    ``stop()`` é obrigatório e deve ser idempotente e seguro para
    chamada a qualquer momento - é o método invocado pelo watchdog
    (Fase 2) em caso de EmergencyStopException.
    """

    @abstractmethod
    def execute(self, command: Any) -> None:
        """Executa um comando (ex.: MoveCommand, ServoCommand) sobre o atuador."""

    @abstractmethod
    def stop(self) -> None:
        """Leva o atuador a um estado seguro e parado, de forma idempotente."""

    @abstractmethod
    def get_status(self) -> Any:
        """Retorna o estado atual do atuador."""



# ============================================================================
# ORIGEM: software/shared/interfaces/controller_interface.py
# ============================================================================
"""Interface base para controladores de malha fechada (ex.: PID)."""
from abc import ABC, abstractmethod


class IController(ABC):
    """
    Contrato genérico de controlador.

    Modelado de forma agnóstica ao tipo de controlador (PID,
    feed-forward, etc.) para que software/line_following/pid possa
    ser substituído ou estendido (ex.: PID com anti-windup, ou um
    controlador feed-forward + PID) sem alterar quem o consome.
    """

    @abstractmethod
    def compute(self, setpoint: float, measured_value: float, dt_s: float) -> float:
        """Calcula o sinal de controle a partir do erro (setpoint - measured_value)."""

    @abstractmethod
    def reset(self) -> None:
        """Zera o estado interno do controlador (ex.: termo integral acumulado)."""



# ============================================================================
# ORIGEM: software/shared/protocols/messaging_protocol.py
# ============================================================================
"""
Contrato estrutural do barramento de mensagens (Publish-Subscribe).

A implementação concreta (communication/message_bus, Fase 1) pode
usar fila em memória, multiprocessing.Queue ou até um broker externo
- qualquer módulo que dependa apenas de IMessageBus não precisa
saber qual. Este é o padrão Publish-Subscribe clássico, que
desacopla temporal e espacialmente produtores e consumidores de
eventos (ex.: o driver de visão publica VictimDetectedEvent sem
saber quem, no Decision Engine, está inscrito para reagir a ele).
"""
from typing import Any, Callable, Protocol

EventCallback = Callable[[Any], None]


class IPublisher(Protocol):
    def publish(self, topic: str, event: Any) -> None:
        ...


class ISubscriber(Protocol):
    def subscribe(self, topic: str, callback: EventCallback) -> None:
        ...

    def unsubscribe(self, topic: str, callback: EventCallback) -> None:
        ...


class IMessageBus(IPublisher, ISubscriber, Protocol):
    """União dos papéis de publicador e assinante - contrato completo do barramento."""



# ============================================================================
# ORIGEM: software/shared/protocols/logging_protocol.py
# ============================================================================
"""
Contrato estrutural de logging.

Definir este contrato em shared/ (em vez de importar diretamente de
software/logging) evita dependência circular: módulos de baixo
nível (drivers, controllers) podem receber um ILogger por injeção de
dependência sem importar o pacote de logging completo.
"""
from typing import Any, Protocol


class ILogger(Protocol):
    def debug(self, message: str, **context: Any) -> None: ...
    def info(self, message: str, **context: Any) -> None: ...
    def warning(self, message: str, **context: Any) -> None: ...
    def error(self, message: str, **context: Any) -> None: ...
    def critical(self, message: str, **context: Any) -> None: ...



# ============================================================================
# ORIGEM: software/shared/protocols/state_machine_protocol.py
# ============================================================================
"""Contrato estrutural mínimo de uma máquina de estados hierárquica."""
from typing import Any, Protocol



class IStateMachine(Protocol):
    @property
    def current_state(self) -> RobotState: ...

    def handle_event(self, event: Any) -> None:
        """Processa um evento do barramento, podendo disparar uma transição."""
        ...

    def can_transition_to(self, target_state: RobotState) -> bool:
        """Verifica se a transição para ``target_state`` é válida a partir do estado atual."""
        ...



# ============================================================================
# ORIGEM: software/shared/events/base_event.py
# ============================================================================
"""
Classe base de evento.

Todo evento carrega event_id (rastreabilidade ponta-a-ponta entre
logs do Pi5 e do Pi Zero), timestamp_ms (relógio monotônico) e
source (qual módulo o publicou) - os três campos mínimos exigidos
pelo módulo de logging (Fase 2) para reconstrução de causalidade
durante a análise pós-competição.
"""
from dataclasses import dataclass, field



@dataclass(frozen=True, slots=True)
class Event:
    source: str
    event_id: str = field(default_factory=lambda: generate_id("evt"))
    timestamp_ms: int = field(default_factory=monotonic_timestamp_ms)



# ============================================================================
# ORIGEM: software/shared/events/perception_events.py
# ============================================================================
"""Eventos publicados pela camada de percepção (software/vision, line_following)."""
from dataclasses import dataclass



@dataclass(frozen=True, slots=True)
class LineLostEvent(Event):
    """Disparado quando nem HuskyLens nem QTR-8A detectam a linha-guia."""


@dataclass(frozen=True, slots=True)
class ObstacleDetectedEvent(Event):
    distance_mm: float = 0.0
    obstacle_type: ObstacleType = ObstacleType.UNKNOWN


@dataclass(frozen=True, slots=True)
class VictimDetectedEvent(Event):
    victim_type: VictimType = VictimType.LIVE
    position: Pose2D | None = None


@dataclass(frozen=True, slots=True)
class ColorMarkerDetectedEvent(Event):
    marker: LineColorMarker = LineColorMarker.NONE



# ============================================================================
# ORIGEM: software/shared/events/system_events.py
# ============================================================================
"""Eventos de controle de sistema (máquina de estados, comunicação, watchdog)."""
from dataclasses import dataclass



@dataclass(frozen=True, slots=True)
class StateChangedEvent(Event):
    previous_state: RobotState = RobotState.BOOT
    new_state: RobotState = RobotState.BOOT


@dataclass(frozen=True, slots=True)
class HeartbeatEvent(Event):
    origin: MessageOrigin = MessageOrigin.PI5


@dataclass(frozen=True, slots=True)
class WatchdogTriggeredEvent(Event):
    reason: str = ""


@dataclass(frozen=True, slots=True)
class CalibrationCompletedEvent(Event):
    module: str = ""
    success: bool = True



# ============================================================================
# ORIGEM: software/shared/messages/envelope.py
# ============================================================================
"""Envelope genérico de mensagem trocada entre Pi5 e Pi Zero."""
from dataclasses import dataclass, field
from typing import Any



@dataclass(slots=True)
class Message:
    """
    Envelope de mensagem do barramento Pi5 <-> Pi Zero.

    O campo ``payload`` é deliberadamente um dict genérico (e não um
    Command tipado) nesta camada de transporte: a tipagem específica
    do comando (ex.: MoveCommand) é responsabilidade de quem monta e
    de quem consome a mensagem - o envelope em si só precisa ser
    serializável (JSON-compatível) para atravessar o UART.
    """
    origin: MessageOrigin
    destination: MessageOrigin
    command: CommandType
    payload: dict[str, Any] = field(default_factory=dict)
    priority: MessagePriority = MessagePriority.NORMAL
    message_id: str = field(default_factory=lambda: generate_id("msg"))
    timestamp_ms: int = field(default_factory=wall_clock_timestamp_ms)

    def to_dict(self) -> dict[str, Any]:
        """Serializa para um dicionário JSON-compatível (consumido pelo serializer da Fase 1)."""
        return {
            "message_id": self.message_id,
            "timestamp_ms": self.timestamp_ms,
            "origin": self.origin.value,
            "destination": self.destination.value,
            "priority": int(self.priority),
            "command": self.command.name,
            "payload": self.payload,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Message":
        """Reconstrói um Message a partir do dicionário gerado por to_dict()."""
        return cls(
            origin=MessageOrigin(data["origin"]),
            destination=MessageOrigin(data["destination"]),
            command=CommandType[data["command"]],
            payload=data.get("payload", {}),
            priority=MessagePriority(data["priority"]),
            message_id=data["message_id"],
            timestamp_ms=data["timestamp_ms"],
        )



# ============================================================================
# ORIGEM: software/shared/messages/commands.py
# ============================================================================
"""
Comandos tipados de alto nível.

Estas dataclasses representam a INTENÇÃO de um comando, de forma
fortemente tipada; ao serem enviadas via barramento, são convertidas
para o payload (dict) do Message envelope através de
dataclasses.asdict(). Mantê-las tipadas evita que o Decision Engine
monte payloads "à mão" com chaves de dict propensas a erro de
digitação.
"""
from dataclasses import dataclass



@dataclass(frozen=True, slots=True)
class MoveCommand:
    """Comando de alto nível de movimento (cinemática de corpo rígido)."""
    linear_velocity_mm_s: float
    angular_velocity_rad_s: float


@dataclass(frozen=True, slots=True)
class MotorSpeedCommand:
    """Comando de baixo nível, direto a um canal de motor específico."""
    channel: MotorChannel
    speed_percent: float   # -100.0 (ré máxima) a 100.0 (frente máxima)


@dataclass(frozen=True, slots=True)
class ServoCommand:
    channel: ServoChannel
    angle_degrees: float


@dataclass(frozen=True, slots=True)
class GrabberCommand:
    action: GrabberState


@dataclass(frozen=True, slots=True)
class PidGainsCommand:
    """Atualização de ganhos do PID em tempo de execução (calibração rápida em competição)."""
    kp: float
    ki: float
    kd: float



# ============================================================================
# ORIGEM: communication/protocol/checksum.py
# ============================================================================
"""
Implementação de CRC-8 para verificação de integridade de quadros.

O polinômio selecionado é o CRC-8/CCITT (x^8 + x^4 + x^3 + x^2 + x^0,
representação: 0x07), sem reflexão de bits, valor inicial 0x00.

Motivação da escolha:
  1. Simplidade de hardware e software: opera LSB-to-MSB sem transposição
     de bits, tornando a tabela de lookup trivialmente verificável;
  2. Desempenho determinístico: a tabela precomputada de 256 entradas
     garante custo O(n) com constante mínima, compatível com o período
     de 10 ms do laço de controle a 100 Hz;
  3. Adequação ao payload: para blocos de até ~135 bytes, a distância de
     Hamming efetiva é d=4 (detecta todos os erros de 3 bits e todos os
     erros de burst de até 4 bits consecutivos).

Referência: Koopman, P. & Chakravarty, T. (2004). "Cyclic Redundancy Code
(CRC) Polynomial Selection For Embedded Networks". DSN 2004, pp. 145-154.

A tabela é gerada uma única vez na importação do módulo (eager init) e
compartilhada por todas as chamadas subsequentes — padrão Flyweight (GoF).
"""

_POLY: int = 0x07
_TABLE: list[int] = []

# Geração da tabela de lookup para CRC-8/CCITT
for _byte in range(256):
    _crc = _byte
    for _ in range(8):
        _crc = ((_crc << 1) ^ _POLY) & 0xFF if (_crc & 0x80) else (_crc << 1) & 0xFF
    _TABLE.append(_crc)

# Torna a tabela imutável após construção
_TABLE_IMMUTABLE: tuple[int, ...] = tuple(_TABLE)
del _TABLE, _byte, _crc  # remove variáveis temporárias do namespace


def compute_crc8(data: bytes) -> int:
    """
    Calcula o CRC-8/CCITT de um bloco de bytes.

    Args:
        data: Sequência de bytes sobre a qual o CRC será calculado.

    Returns:
        Valor CRC-8 no intervalo [0, 255].
    """
    crc: int = 0x00
    for byte in data:
        crc = _TABLE_IMMUTABLE[crc ^ byte]
    return crc


def verify_crc8(data: bytes, expected_crc: int) -> bool:
    """
    Verifica se o CRC calculado sobre ``data`` corresponde a ``expected_crc``.

    Returns:
        True se o CRC bate; False caso contrário (quadro corrompido).
    """
    return compute_crc8(data) == expected_crc



# ============================================================================
# ORIGEM: communication/protocol/framing.py
# ============================================================================
"""
Enquadramento HDLC-like com byte stuffing para comunicação UART.

Fundamentação teórica
---------------------
O protocolo HDLC (High-Level Data Link Control, ISO 13239) define um
mecanismo de delimitação de quadros baseado em bytes especiais de flag
(0x7E) e um algoritmo de transparência de dados (byte stuffing) que
garante que os flags nunca apareçam no conteúdo do quadro. A variante
aqui implementada segue a abordagem da RFC 1662 (PPP over HDLC-like
Framing), substituindo o bit-stuffing original do HDLC por byte-stuffing,
mais simples de implementar em software embarcado sem suporte a
aceleração de hardware para HDLC.

Formato do quadro no fio (wire format)
---------------------------------------
  ┌───────────┬────────────────────────────────────────────────┬─────────────┐
  │ START (1B)│ CONTEÚDO STUFFED = CRC8(1B)|LEN_HI(1B)|LEN_LO(1B)|PAYLOAD │ END (1B) │
  └───────────┴────────────────────────────────────────────────┴─────────────┘
  0x7E                                                                       0x7F

Byte stuffing
-------------
  Se qualquer byte do CONTEÚDO ∈ {0x7E, 0x7F, 0x7D}, ele é substituído por:
    [0x7D, byte XOR 0x20]
  Na recepção, ao encontrar 0x7D, o próximo byte é desescapado (XOR 0x20).

  O XOR com 0x20 é idêntico à especificação RFC 1662 e garante que os
  bytes escapados nunca colidam com os bytes especiais de flag.

CRC sobre o quê
---------------
  CRC8 = compute_crc8(LEN_HI || LEN_LO || PAYLOAD)
  O campo CRC8 protege tamanho + payload; o byte de CRC em si não está
  incluído no cálculo (pré-condição: se o CRC fosse calculado sobre si
  mesmo, o digest mudaria — impossível referencialmente).

FrameDecoder — máquina de estados
----------------------------------
  O decodificador é uma FSM de três estados (Harel, 1987):
    IDLE            → aguarda START_BYTE (0x7E)
    IN_FRAME        → acumula bytes; trata END_BYTE e ESCAPE_BYTE
    ESCAPE_PENDING  → próximo byte deve ser desescapado (XOR 0x20)

  O estado IDLE é o estado seguro: qualquer dado espúrio antes do
  START_BYTE é descartado silenciosamente, sem levantar exceção —
  comportamento essencial em uma linha UART que pode ter dados residuais
  após um reset ou perda de sincronismo.
"""

from enum import Enum, auto


# Importação tardia para evitar dependência circular entre protocol e exceptions
# (exceptions importa base.py que não depende de framing, mas o import relativo
#  atravessa o pacote communication que pode ser inicializado parcialmente)


# ---------------------------------------------------------------------------
# Codificador (lado de envio) — função pura, sem estado
# ---------------------------------------------------------------------------

def _stuff_bytes(data: bytes) -> bytes:
    """
    Aplica byte stuffing ao bloco ``data``.

    Complexidade temporal: O(n) no caso médio, O(2n) no pior caso
    (todos os bytes necessitam escape).
    """
    out = bytearray()
    for byte in data:
        if byte in (FRAME_START_BYTE, FRAME_END_BYTE, FRAME_ESCAPE_BYTE):
            out.append(FRAME_ESCAPE_BYTE)
            out.append(byte ^ 0x20)
        else:
            out.append(byte)
    return bytes(out)


def encode_frame(payload: bytes) -> bytes:
    """
    Encapsula ``payload`` em um quadro HDLC-like completo.

    Args:
        payload: Bytes brutos do payload (ex.: JSON serializado de um Message).

    Returns:
        Bytes prontos para transmissão no fio (incluindo START e END).
    """
    length = len(payload)
    len_hi = (length >> 8) & 0xFF
    len_lo = length & 0xFF
    header = bytes([len_hi, len_lo])
    crc = compute_crc8(header + payload)
    raw_content = bytes([crc, len_hi, len_lo]) + payload
    return bytes([FRAME_START_BYTE]) + _stuff_bytes(raw_content) + bytes([FRAME_END_BYTE])


# ---------------------------------------------------------------------------
# Decodificador stateful (lado de recepção)
# ---------------------------------------------------------------------------

class _DecoderState(Enum):
    IDLE = auto()
    IN_FRAME = auto()
    ESCAPE_PENDING = auto()


class FrameDecoder:
    """
    Decodificador de quadros HDLC-like com estado persistente entre chamadas.

    A natureza stateful é fundamental: bytes do UART chegam em chunks
    arbitrários (ex.: 1 byte por vez, ou 64 bytes por read()), sem garantia
    de alinhamento com as fronteiras dos quadros. O decodificador acumula
    bytes entre chamadas a ``feed()`` até que um quadro completo seja
    detectado.

    Thread-safety: uma instância NÃO é thread-safe por design — cada thread
    de recepção deve ter sua própria instância, ou o acesso deve ser
    serializado externamente.
    """

    __slots__ = ("_state", "_buffer")

    def __init__(self) -> None:
        self._state: _DecoderState = _DecoderState.IDLE
        self._buffer: bytearray = bytearray()

    def reset(self) -> None:
        """Reinicia o estado interno — útil após detecção de erro de sincronismo."""
        self._state = _DecoderState.IDLE
        self._buffer.clear()

    def feed(self, data: bytes) -> list[bytes]:
        """
        Processa um bloco de bytes brutos e retorna os payloads decodificados.

        Args:
            data: Bytes recebidos do transporte (pode ser parcial ou conter
                  múltiplos quadros).

        Returns:
            Lista de payloads (bytes) de quadros completos e válidos encontrados
            em ``data``. A lista estará vazia se nenhum quadro completo foi
            detectado ainda.

        Raises:
            FrameCorruptedException: Se um quadro completo for detectado mas
                falhar na verificação de CRC ou de tamanho.
        """
        results: list[bytes] = []
        for byte in data:
            result = self._process_byte(byte)
            if result is not None:
                results.append(result)
        return results

    def _process_byte(self, byte: int) -> bytes | None:
        """Processa um único byte na FSM. Retorna payload decodificado ou None."""
        if self._state is _DecoderState.IDLE:
            if byte == FRAME_START_BYTE:
                self._buffer = bytearray()
                self._state = _DecoderState.IN_FRAME

        elif self._state is _DecoderState.IN_FRAME:
            if byte == FRAME_START_BYTE:
                # Reinício de quadro: descarta o quadro incompleto anterior
                self._buffer = bytearray()
            elif byte == FRAME_END_BYTE:
                raw = bytes(self._buffer)
                self._buffer = bytearray()
                self._state = _DecoderState.IDLE
                return self._validate_and_extract(raw)
            elif byte == FRAME_ESCAPE_BYTE:
                self._state = _DecoderState.ESCAPE_PENDING
            else:
                self._buffer.append(byte)

        elif self._state is _DecoderState.ESCAPE_PENDING:
            self._buffer.append(byte ^ 0x20)
            self._state = _DecoderState.IN_FRAME

        return None

    def _validate_and_extract(self, raw: bytes) -> bytes:
        """
        Valida CRC e tamanho e extrai o payload de um buffer de quadro bruto.

        Raises:
            FrameCorruptedException: Se CRC ou tamanho forem inválidos.
        """
        if len(raw) < 3:
            raise FrameCorruptedException(
                "Quadro muito curto para conter cabeçalho (CRC+LEN)",
                context={"bytes_recebidos": len(raw)},
            )

        stored_crc: int = raw[0]
        length: int = (raw[1] << 8) | raw[2]
        payload: bytes = raw[3:]

        if len(payload) != length:
            raise FrameCorruptedException(
                "Comprimento declarado diverge do payload real",
                context={"declarado": length, "real": len(payload)},
            )

        computed_crc = compute_crc8(raw[1:3] + payload)
        if computed_crc != stored_crc:
            raise FrameCorruptedException(
                "Falha na verificação de CRC-8",
                context={"esperado": f"0x{stored_crc:02X}", "calculado": f"0x{computed_crc:02X}"},
            )

        return payload



# ============================================================================
# ORIGEM: communication/protocol/base_transport.py
# ============================================================================
"""
Interface abstrata para transportes físicos de comunicação.

Distinção de propósito
----------------------
Esta ABC define o CONTRATO DE TRANSPORTE, não o protocolo de mensagens.
Um transporte é responsável apenas por mover blocos de bytes brutos de
um ponto A para um ponto B com garantias de:
  - delimitação de mensagem (um send → um receive, sem fragmentação visível
    para o chamador);
  - ordering FIFO (a ordem de envio é preservada na recepção).

O enquadramento (framing, checksum) é tratado INTERNAMENTE pelo transporte
concreto, de modo que o chamador opera sempre com payloads decodificados.
Esta decisão de design segue o princípio de Separação de Interesses (SoC):
os módulos de nível superior (serializer, message_bus) nunca precisam
conhecer os bytes de flag ou o CRC — apenas os dados que fazem sentido
para a aplicação.

Implementações concretas previstas
------------------------------------
  - UARTTransport  → comunicação Pi5 ↔ Pi Zero (link principal)
  - LoopbackTransport → testes de integração sem hardware
  - I2CTransport   → sensores I²C (VL53L0X, TCS34725, HuskyLens)
  - SPITransport   → periféricos SPI (uso futuro)
"""

from abc import ABC, abstractmethod


class ITransport(ABC):
    """
    Contrato de transporte orientado a mensagens.

    Cada chamada a ``send(payload)`` corresponde a exatamente uma mensagem
    delimitada que pode ser recuperada por uma única chamada a ``receive()``,
    independente da camada física subjacente (byte-stream no caso do UART).
    """

    @abstractmethod
    def connect(self) -> None:
        """
        Abre a conexão com o dispositivo físico.

        Deve ser idempotente: chamar connect() em uma conexão já aberta
        não deve levantar exceção nem produzir efeitos colaterais.
        """

    @abstractmethod
    def disconnect(self) -> None:
        """
        Encerra a conexão de forma ordenada.

        Deve ser idempotente e segura para chamada em qualquer estado,
        inclusive dentro do handler de EmergencyStopException.
        """

    @property
    @abstractmethod
    def is_connected(self) -> bool:
        """True se a conexão física está ativa e operacional."""

    @abstractmethod
    def send(self, payload: bytes) -> None:
        """
        Transmite ``payload`` como uma mensagem atômica.

        O transporte aplica framing internamente (encode_frame). O chamador
        NÃO deve pré-enquadrar os dados.

        Args:
            payload: Bytes brutos da mensagem (ex.: JSON serializado).

        Raises:
            CommunicationException: Se o transporte não estiver conectado ou
                a transmissão falhar.
        """

    @abstractmethod
    def receive(self, timeout_ms: int = 1000) -> bytes | None:
        """
        Aguarda e retorna o payload de uma mensagem.

        O transporte remove o framing internamente (FrameDecoder). O payload
        retornado é o conteúdo bruto sem flags nem CRC.

        Args:
            timeout_ms: Tempo máximo de espera em milissegundos. Zero significa
                retorno imediato (non-blocking).

        Returns:
            Bytes do payload se uma mensagem completa estiver disponível;
            None se o timeout expirar sem dados.

        Raises:
            FrameCorruptedException: Se o quadro recebido falhar no CRC.
            CommunicationException: Se o transporte não estiver conectado.
        """



# ============================================================================
# ORIGEM: communication/protocol/topics.py
# ============================================================================
"""
Registro centralizado de tópicos do barramento de mensagens.

Fundamentação
-------------
Em um sistema Publish-Subscribe (Eugster et al., 2003), os tópicos são o
mecanismo de filtragem que desacopla produtores de consumidores. Mantê-los
como constantes de string em um único módulo (em vez de strings literais
espalhadas pelo código) provê:

  1. Verificação estática: IDEs e linters detectam referências inválidas a
     atributos da classe Topics antes da execução;
  2. Refatoração segura: renomear Topics.HEARTBEAT atualiza todas as
     referências; alterar a string literal em um lugar quebraria apenas as
     subscrições que usavam aquela string;
  3. Discoverability: um desenvolvedor que queira conhecer todos os eventos
     do sistema tem um único ponto de referência.

Convenção de nomenclatura
--------------------------
  Os tópicos são strings em snake_case minúsculo, pois são comparados
  via igualdade de string no InMemoryMessageBus. Usar a constante em vez
  da string diretamente elimina erros de digitação (ex.: "heartbeet").
"""


class Topics:
    """Namespace de constantes de tópicos do barramento interno."""

    # --- Comunicação e saúde do sistema ---
    HEARTBEAT: str = "heartbeat"
    SENSOR_TELEMETRY: str = "sensor_telemetry"
    WATCHDOG_TRIGGERED: str = "watchdog_triggered"
    SYSTEM_ERROR: str = "system_error"

    # --- Ciclo de vida da missão ---
    STATE_CHANGE: str = "state_change"
    CALIBRATION: str = "calibration"
    MISSION_START: str = "mission_start"
    MISSION_ABORT: str = "mission_abort"

    # --- Percepção ---
    LINE_LOST: str = "line_lost"
    OBSTACLE_DETECTED: str = "obstacle_detected"
    VICTIM_DETECTED: str = "victim_detected"
    COLOR_MARKER_DETECTED: str = "color_marker_detected"
    SENSOR_READING: str = "sensor_reading"

    # --- Atuação (comandos Pi5 → Pi Zero) ---
    MOTOR_COMMAND: str = "motor_command"
    SERVO_COMMAND: str = "servo_command"
    GRABBER_COMMAND: str = "grabber_command"
    PID_GAINS_UPDATE: str = "pid_gains_update"
    EMERGENCY_STOP: str = "emergency_stop"

    # --- Telemetria e diagnósticos ---
    TELEMETRY: str = "telemetry"
    DIAGNOSTICS: str = "diagnostics"



# ============================================================================
# ORIGEM: communication/serializer/message_serializer.py
# ============================================================================
"""
Serialização e deserialização de mensagens (Message ↔ bytes JSON).

Escolha de JSON como formato de serialização
---------------------------------------------
JSON (RFC 8259) foi selecionado em detrimento de formatos binários
(MessagePack, Protocol Buffers, CBOR) pelos seguintes motivos:

  1. Legibilidade humana: fundamental durante depuração em bancada e
     análise pós-competição dos logs de telemetria (basta abrir o log);
  2. Sem geração de código: Protobuf e similares exigem um compilador e
     arquivos .proto — adicionar um campo à mensagem requer regenerar
     stubs, inviável durante ajustes rápidos em competição;
  3. Suporte nativo em Python: ``json`` é módulo da biblioteca padrão,
     sem dependências externas a instalar no Pi Zero;
  4. Tamanho aceitável: o payload JSON típico de um Message (~226 bytes)
     cabe confortavelmente em um quadro UART a 115200 bps em <20 ms,
     muito abaixo do período de ciclo de controle (10 ms).

O trade-off de desempenho (JSON vs. MessagePack: ~2-4× mais lento na
serialização) é irrelevante no contexto do laço de comunicação a 20 Hz
entre Pi5 e Pi Zero — a serialização consome <<1% do tempo de CPU.

Codificação de caracteres
--------------------------
UTF-8 é mandatório (RFC 8259, seção 8.1). O campo ``ensure_ascii=True``
(default) garante que a representação JSON seja 7-bit ASCII pura, evitando
problemas de interpretação de codificação nos dois extremos da UART.
"""

import json



class MessageSerializer:
    """
    Converte Message ↔ bytes JSON de forma bidirecional.

    Stateless por design: pode ser compartilhada por múltiplos threads sem
    necessidade de locking.
    """

    __slots__ = ()

    def serialize(self, message: Message) -> bytes:
        """
        Serializa um ``Message`` para bytes JSON.

        Args:
            message: Instância de Message a serializar.

        Returns:
            Bytes UTF-8 da representação JSON do envelope.

        Raises:
            CommunicationException: Se a serialização falhar (ex.: payload
                contém tipos não-serializáveis em JSON).
        """
        try:
            return json.dumps(message.to_dict(), ensure_ascii=True, separators=(",", ":")).encode(
                "ascii"
            )
        except (TypeError, ValueError) as exc:
            raise CommunicationException(
                "Falha ao serializar Message para JSON",
                context={"command": message.command.name, "erro": str(exc)},
            ) from exc

    def deserialize(self, data: bytes) -> Message:
        """
        Reconstrói um ``Message`` a partir de bytes JSON.

        Args:
            data: Bytes UTF-8/ASCII contendo JSON de um envelope de Message.

        Returns:
            Instância de Message reconstruída.

        Raises:
            CommunicationException: Se os bytes não forem JSON válido ou o
                dicionário não corresponder ao esquema de Message.
        """
        try:
            d = json.loads(data.decode("ascii"))
            return Message.from_dict(d)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CommunicationException(
                "Bytes recebidos não são JSON UTF-8/ASCII válido",
                context={"primeiros_bytes": data[:32].hex(), "erro": str(exc)},
            ) from exc
        except (KeyError, ValueError) as exc:
            raise CommunicationException(
                "JSON recebido não corresponde ao esquema de Message",
                context={"erro": str(exc)},
            ) from exc



# ============================================================================
# ORIGEM: communication/serializer/message_stream_decoder.py
# ============================================================================
"""
Decodificador de fluxo de bytes brutos para Message.

Composição por cadeia de responsabilidade
-----------------------------------------
MessageStreamDecoder combina FrameDecoder e MessageSerializer em uma
única fachada (padrão Facade, GoF), seguindo o princípio da Cadeia de
Responsabilidade (Chain of Responsibility):

  bytes brutos → FrameDecoder → payload bytes → MessageSerializer → Message

Esta composição é particularmente útil em dois contextos:
  1. Análise forense de dumps de UART (capturado com um analisador lógico
     ou um tee de bytes) — o caller alimenta os bytes capturados e recebe
     Messages já reconstruídas;
  2. Testes unitários do pipeline completo sem precisar instanciar um
     UARTTransport real.

Statefulness
------------
O FrameDecoder interno é stateful (persiste entre chamadas a feed()).
A instância de MessageStreamDecoder deve, portanto, ter escopo de vida
equivalente à sessão de comunicação — não deve ser criada por chamada.
"""



class MessageStreamDecoder:
    """
    Pipeline stateful: bytes brutos → lista de Messages.

    Uso típico:
        decoder = MessageStreamDecoder()
        # Em um loop de recepção:
        messages = decoder.feed(raw_bytes_from_uart)
        for msg in messages:
            process(msg)
    """

    __slots__ = ("_frame_decoder", "_serializer", "_error_count")

    def __init__(self) -> None:
        self._frame_decoder = FrameDecoder()
        self._serializer = MessageSerializer()
        self._error_count: int = 0

    @property
    def error_count(self) -> int:
        """Número acumulado de erros de framing/deserialização desde a criação."""
        return self._error_count

    def feed(self, data: bytes) -> list[Message]:
        """
        Processa bytes brutos e retorna todas as Messages completamente
        decodificadas encontradas em ``data``.

        Frames corrompidos são descartados (com incremento de ``error_count``);
        o decodificador prossegue buscando o próximo START_BYTE, o que
        garante recuperação automática após perda de sincronismo — padrão
        conhecido como "resync on error" em protocolos de comunicação serial.

        Args:
            data: Chunk de bytes recebido do transporte (tamanho arbitrário).

        Returns:
            Lista (possivelmente vazia) de Messages completamente decodificadas.
        """
        messages: list[Message] = []
        try:
            payloads = self._frame_decoder.feed(data)
        except FrameCorruptedException:
            self._error_count += 1
            return messages

        for payload in payloads:
            try:
                msg = self._serializer.deserialize(payload)
                messages.append(msg)
            except CommunicationException:
                self._error_count += 1

        return messages

    def reset(self) -> None:
        """Reinicia o estado interno (FrameDecoder + contador de erros)."""
        self._frame_decoder.reset()
        self._error_count = 0



# ============================================================================
# ORIGEM: communication/message_bus/in_memory_bus.py
# ============================================================================
"""
Barramento de mensagens em memória — implementação do padrão Publish-Subscribe.

Fundamentação teórica
---------------------
O padrão Publish-Subscribe (Pub/Sub) é uma forma de comunicação assíncrona
entre componentes desacoplados (Eugster et al., 2003, "The Many Faces of
Publish/Subscribe"). As propriedades de desacoplamento são:

  1. Desacoplamento espacial: publicadores e assinantes não se referenciam
     diretamente — um módulo de visão que detecta uma vítima publica em
     Topics.VICTIM_DETECTED sem saber quais módulos (rescue, decision_engine)
     estão inscritos;
  2. Desacoplamento temporal: publicador e assinante não precisam estar
     "vivos" simultaneamente (em sistemas com fila persistente); nesta
     implementação em memória, o desacoplamento temporal não se aplica, mas
     o desacoplamento espacial e de sincronismo (assíncrono) são preservados;
  3. Desacoplamento de sincronismo: o publicador não aguarda o retorno dos
     assinantes — todos os callbacks são invocados na thread do publicador,
     mas o publicador não conhece o tempo de processamento deles.

Thread-safety
--------------
A implementação usa threading.RLock (reentrante) em vez de threading.Lock
pelos seguintes motivos:
  1. Um callback de assinante pode, no seu corpo, publicar um novo evento
     no mesmo bus (ex.: StateChangedEvent disparando um HeartbeatEvent).
     Com Lock simples, isso causaria deadlock; RLock permite reentrada na
     mesma thread;
  2. O snapshot da lista de callbacks é feito DENTRO do lock, mas os
     callbacks são invocados FORA do lock — evita que um callback lento
     bloqueie outros publicadores em threads diferentes.

Limitações conhecidas desta implementação
------------------------------------------
  - Callbacks lentos bloqueiam a thread publicadora (sem fila assíncrona);
    para o laço de controle, callbacks devem ser O(1) ou delegados a threads;
  - Sem persistência: eventos publicados antes de uma subscrição são perdidos
    (fire-and-forget); adequado para o contexto da aplicação (telemetria
    em tempo real), não adequado para garantias de entrega at-least-once.

Referência: Eugster, P.T. et al. (2003). "The Many Faces of Publish/Subscribe".
ACM Computing Surveys, 35(2), 114-131.
"""

import threading
from collections import defaultdict
from typing import Any, Callable


EventCallback = Callable[[Any], None]


class InMemoryMessageBus:
    """
    Barramento Pub/Sub em memória, thread-safe.

    Ciclo de vida esperado: uma instância por nó (Pi5 ou Pi Zero),
    compartilhada por todos os módulos do mesmo processo.
    """

    def __init__(self) -> None:
        # defaultdict evita verificação manual de key-exists antes de append
        self._subscribers: dict[str, list[EventCallback]] = defaultdict(list)
        # RLock: suporta reentrada na mesma thread (callback → publish → callback)
        self._lock = threading.RLock()

    def subscribe(self, topic: str, callback: EventCallback) -> None:
        """
        Registra ``callback`` para receber eventos publicados em ``topic``.

        É idempotente: registrar o mesmo callback no mesmo tópico mais de
        uma vez não duplica as invocações.

        Args:
            topic: Nome do tópico (use constantes de Topics para evitar typos).
            callback: Callable(evento) invocado na thread do publicador.
        """
        with self._lock:
            if callback not in self._subscribers[topic]:
                self._subscribers[topic].append(callback)

    def unsubscribe(self, topic: str, callback: EventCallback) -> None:
        """
        Remove ``callback`` do tópico.

        É seguro chamar mesmo que o callback não esteja registrado.
        """
        with self._lock:
            try:
                self._subscribers[topic].remove(callback)
            except ValueError:
                pass

    def publish(self, topic: str, event: Any) -> None:
        """
        Publica ``event`` em ``topic``, notificando todos os assinantes.

        Os callbacks são invocados sequencialmente na thread chamadora.
        Exceções em callbacks individuais são silenciadas para garantir
        que um assinante com bug não impeça outros de receber o evento
        (princípio do isolamento de falhas entre subsistemas). Na Fase 2
        (logging), estas exceções serão registradas em vez de silenciadas.

        Args:
            topic: Nome do tópico.
            event: Objeto de evento (normalmente subclasse de Event).
        """
        with self._lock:
            callbacks = list(self._subscribers[topic])  # snapshot atômico

        # Callbacks invocados FORA do lock para evitar deadlock com RLock
        for callback in callbacks:
            try:
                callback(event)
            except Exception:
                # Fase 2: logger.error("Exceção em callback de assinante", topic=topic, exc=exc)
                pass

    def topic_has_subscribers(self, topic: str) -> bool:
        """Retorna True se houver ao menos um assinante registrado em ``topic``."""
        with self._lock:
            return bool(self._subscribers.get(topic))

    def clear(self, topic: str | None = None) -> None:
        """
        Remove assinantes.

        Args:
            topic: Se fornecido, limpa apenas este tópico; se None, limpa todos.
        """
        with self._lock:
            if topic is None:
                self._subscribers.clear()
            else:
                self._subscribers[topic].clear()

    def subscriber_count(self, topic: str) -> int:
        """Retorna o número de assinantes registrados em ``topic``."""
        with self._lock:
            return len(self._subscribers.get(topic, []))



# ============================================================================
# ORIGEM: communication/heartbeat/heartbeat_emitter.py
# ============================================================================
"""
Emissor de heartbeat periódico para detecção de vida entre os SBCs.

Fundamentação: protocolo de heartbeat
--------------------------------------
O mecanismo de heartbeat é uma forma de detecção de falha por timeout
(failure detector) classificado por Chandra & Toueg (1996) como um
detector de falha não-confiável da classe ◇S (eventually strong):
  - Completeness: se um processo falha, eventualmente o monitor detectará;
  - Accuracy: pode haver falsos-positivos transitórios (jitter de rede/UART).

Para sistemas de robótica autônoma, um heartbeat a 10 Hz (100 ms) com
watchdog a 500 ms oferece:
  - Margem de 5 heartbeats ausentes antes de acionar o fail-safe;
  - Reação ao fail-safe em ≤ 500 ms após falha real → com EMERGENCY_STOP_REACTION_MS
    (50 ms), o tempo total desde falha até motores parados é ≤ 550 ms;
  - Taxa de geração de tráfego: ~200 bytes/s (bem abaixo da capacidade
    de 115200 bps do UART ≈ 11520 bytes/s).

Implementação com threading.Event
-----------------------------------
O padrão ``while not stop_event.wait(interval_s)`` é preferível a
``time.sleep(interval_s)`` porque:
  1. ``Event.wait()`` retorna imediatamente quando o evento é setado,
     ao contrário de ``sleep()`` que dorme até o fim do intervalo;
  2. Permite que ``stop()`` retorne em no máximo ``interval_s`` segundos,
     em vez de aguardar o ``sleep()`` expirar.

Referência: Chandra, T.D. & Toueg, S. (1996). "Unreliable failure detectors
for reliable distributed systems". JACM, 43(2), 225-267.
"""

import threading
from typing import TYPE_CHECKING


class HeartbeatEmitter:
    """
    Publica HeartbeatEvent no barramento de mensagens em intervalos regulares.

    A thread interna é marcada como daemon=True: é encerrada automaticamente
    quando a thread principal termina, sem necessidade de stop() explícito
    em cenários de shutdown abrupto (ex.: KeyboardInterrupt em competição).
    """

    __slots__ = (
        "_bus",
        "_origin",
        "_interval_s",
        "_stop_event",
        "_thread",
        "_send_fn",
    )

    def __init__(
        self,
        bus: "IMessageBus",
        origin: MessageOrigin,
        interval_ms: int = 100,
        send_fn=None,
    ) -> None:
        """
        Args:
            bus: Barramento de mensagens onde os HeartbeatEvents serão publicados
                (usado apenas quando ``send_fn`` é None — ver nota abaixo).
            origin: Identifica qual SBC está emitindo (PI5 ou PI_ZERO).
            interval_ms: Intervalo entre heartbeats em milissegundos.
            send_fn: Callable[[Message], None] opcional que envia o heartbeat
                através do transporte físico (tipicamente Pi5Bridge.send_to_pi5).

        Nota de correção arquitetural
        -------------------------------
        Quando ``send_fn`` é fornecido, o heartbeat é serializado como uma
        Message(command=CommandType.HEARTBEAT) e transmitido pela rede,
        NÃO publicado no barramento local. Esta distinção é essencial:
        publicar localmente em Topics.HEARTBEAT faria o HeartbeatMonitor
        do MESMO nó (que deveria vigiar a chegada do heartbeat REMOTO)
        resetar seu contador com o próprio pulso local — mascarando
        silenciosamente uma queda real de comunicação com o outro SBC,
        pois o nó sempre "ouviria" seu próprio heartbeat mesmo com o
        enlace físico rompido.

        Quando ``send_fn`` é None (comportamento legado, usado em testes
        de integração de processo único — Fase 1), o heartbeat é publicado
        localmente, preservando a compatibilidade com testes existentes
        que simulam os dois heartbeats no mesmo barramento em memória.
        """
        self._bus = bus
        self._origin = origin
        self._interval_s: float = interval_ms / 1000.0
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._send_fn = send_fn

    def start(self) -> None:
        """Inicia a thread de emissão de heartbeat. Idempotente."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            daemon=True,
            name=f"HeartbeatEmitter-{self._origin.name}",
        )
        self._thread.start()

    def stop(self) -> None:
        """
        Para a emissão de heartbeat e aguarda a thread encerrar.

        Garante que a thread termine em no máximo interval_ms + margem antes
        de retornar, permitindo desligamento ordenado.
        """
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=self._interval_s * 3)
            self._thread = None

    @property
    def is_running(self) -> bool:
        """True se a thread de emissão está ativa."""
        return self._thread is not None and self._thread.is_alive()

    def _run(self) -> None:
        """Loop principal da thread de emissão."""
        while not self._stop_event.wait(self._interval_s):
            if self._send_fn is not None:
                self._send_over_network()
            else:
                event = HeartbeatEvent(
                    source=f"heartbeat.emitter.{self._origin.name.lower()}",
                    origin=self._origin,
                )
                self._bus.publish(Topics.HEARTBEAT, event)

    def _send_over_network(self) -> None:
        """Constrói e envia um Message(HEARTBEAT) através do transporte físico."""

        destination = (
            MessageOrigin.PI5 if self._origin == MessageOrigin.PI_ZERO
            else MessageOrigin.PI_ZERO
        )
        msg = Message(
            origin=self._origin,
            destination=destination,
            command=CommandType.HEARTBEAT,
            priority=MessagePriority.CRITICAL,
        )
        self._send_fn(msg)



# ============================================================================
# ORIGEM: communication/heartbeat/heartbeat_monitor.py
# ============================================================================
"""
Monitor de heartbeat — detector de falha por timeout (watchdog).

Relação com o regulamento OBR
------------------------------
O regulamento de Resgate Nível 2 exige autonomia total. Qualquer falha
de comunicação entre Pi5 (camada deliberativa) e Pi Zero (camada reativa)
deve resultar em PARADA SEGURA, não em comportamento indefinido. O
HeartbeatMonitor implementa esta garantia ao disparar WatchdogTriggeredEvent
quando o período de silêncio do Pi5 excede WATCHDOG_TIMEOUT_MS, sinalizando
para o watchdog (Fase 2) que deve acionar EmergencyStopException.

Padrão de detecção de timeout
------------------------------
A thread de monitoramento usa polling a 0.5 × timeout_ms:
  - frequência de polling = 2 / timeout_s → detecta timeout em no máximo
    1.5 × timeout_ms após a última mensagem (pior caso: acabou de checar
    e o período de silêncio recomeça);
  - Após disparar o watchdog, o last_heartbeat_ms é resetado para o
    momento atual para evitar flood de WatchdogTriggeredEvent (rate limiting
    intrínseco de 1 evento por timeout_ms no pior caso).

Concorrência
------------
O campo ``_last_heartbeat_ms`` é atualizado tanto pela callback do barramento
(thread do publicador) quanto pela leitura na thread de monitoramento.
Em CPython, a leitura/escrita de um inteiro é atômica no nível do bytecode
(GIL protege operações simples); porém, para corretude em implementações
alternativas de Python (PyPy, Jython), usamos threading.Lock explícito.
"""

import threading
from typing import TYPE_CHECKING


class HeartbeatMonitor:
    """
    Monitora a chegada de HeartbeatEvent no barramento e dispara
    WatchdogTriggeredEvent caso o intervalo exceda ``timeout_ms``.
    """

    __slots__ = (
        "_bus",
        "_timeout_ms",
        "_last_heartbeat_ms",
        "_lock",
        "_stop_event",
        "_thread",
    )

    def __init__(self, bus: "IMessageBus", timeout_ms: int = 500) -> None:
        """
        Args:
            bus: Barramento de mensagens a monitorar.
            timeout_ms: Tempo máximo tolerado sem heartbeat antes do watchdog.
        """
        self._bus = bus
        self._timeout_ms = timeout_ms
        self._last_heartbeat_ms: int = monotonic_timestamp_ms()
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Inicia o monitoramento. Idempotente."""
        with self._lock:
            self._last_heartbeat_ms = monotonic_timestamp_ms()
        self._bus.subscribe(Topics.HEARTBEAT, self._on_heartbeat)
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            daemon=True,
            name="HeartbeatMonitor",
        )
        self._thread.start()

    def stop(self) -> None:
        """Para o monitoramento e cancela a subscrição no barramento."""
        self._bus.unsubscribe(Topics.HEARTBEAT, self._on_heartbeat)
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=(self._timeout_ms / 1000.0) * 3)
            self._thread = None

    def notify_heartbeat(self) -> None:
        """
        Registra recebimento externo de heartbeat (ex.: via transport UART,
        sem passar pelo barramento interno).

        Permite integrar o monitor com uma camada de transporte que recebe
        heartbeats do outro SBC sem publicá-los localmente no bus.
        """
        with self._lock:
            self._last_heartbeat_ms = monotonic_timestamp_ms()

    @property
    def time_since_last_heartbeat_ms(self) -> int:
        """Millisegundos decorridos desde o último heartbeat."""
        with self._lock:
            return monotonic_timestamp_ms() - self._last_heartbeat_ms

    def _on_heartbeat(self, event: HeartbeatEvent) -> None:
        """Callback invocado pelo barramento ao receber um HeartbeatEvent."""
        with self._lock:
            self._last_heartbeat_ms = monotonic_timestamp_ms()

    def _run(self) -> None:
        """Loop de monitoramento: verifica timeout a cada timeout_ms / 2."""
        check_interval_s: float = self._timeout_ms / 2000.0
        while not self._stop_event.wait(check_interval_s):
            elapsed_ms = self.time_since_last_heartbeat_ms
            if elapsed_ms > self._timeout_ms:
                event = WatchdogTriggeredEvent(
                    source="heartbeat.monitor",
                    reason=(
                        f"Heartbeat ausente há {elapsed_ms} ms "
                        f"(limite configurado: {self._timeout_ms} ms)"
                    ),
                )
                self._bus.publish(Topics.WATCHDOG_TRIGGERED, event)
                # Rate limiting: reseta o contador para evitar flood de eventos
                with self._lock:
                    self._last_heartbeat_ms = monotonic_timestamp_ms()



# ============================================================================
# ORIGEM: communication/uart/loopback_transport.py
# ============================================================================
"""
Transporte de loopback em memória — substituto do UART para testes sem hardware.

Padrão de projeto: Test Double / Proxy
---------------------------------------
O LoopbackTransport é um Test Double da categoria Stub/Fake (Meszaros, 2007):
não é um Mock (não verifica interações), mas uma implementação funcional
completa que substitui o UARTTransport em ambientes sem hardware. A
semântica é idêntica ao UART real:
  - Framing/deframing interno via encode_frame / FrameDecoder;
  - Interface send(payload)/receive() com tipos idênticos;
  - Blocking receive() com timeout idêntico ao UART.

Diferença crítica do UART: o LoopbackTransport é SÍNCRONO (o send() de
A torna o dado disponível imediatamente em B, sem propagação assíncrona
via thread). Isso é DESEJÁVEL para testes determinísticos — não há race
conditions dependentes de scheduler de threads.

Criação de par (factory method)
---------------------------------
O classmethod ``create_pair()`` implementa o padrão Factory Method e é
a única forma recomendada de instanciar LoopbackTransports, pois garante
o cruzamento correto das filas (o que A envia, B recebe, e vice-versa)
sem expor a estrutura interna de filas.

    pi5, pi_zero = LoopbackTransport.create_pair()
    pi5.connect()
    pi_zero.connect()
    pi5.send(b"payload")
    assert pi_zero.receive() == b"payload"

Referência: Meszaros, G. (2007). xUnit Test Patterns. Addison-Wesley.
"""

import queue



class LoopbackTransport(ITransport):
    """
    Transporte bidirecional em memória para testes de integração
    determinísticos e independentes de hardware.
    """

    __slots__ = ("_tx_queue", "_rx_queue", "_decoder", "_connected")

    def __init__(self) -> None:
        self._tx_queue: queue.Queue[bytes] = queue.Queue()
        self._rx_queue: queue.Queue[bytes] = queue.Queue()
        self._decoder = FrameDecoder()
        self._connected: bool = False

    @classmethod
    def create_pair(cls) -> tuple["LoopbackTransport", "LoopbackTransport"]:
        """
        Cria dois transportes mutuamente conectados.

        O que a instância A envia, a instância B recebe — e vice-versa —
        através do cruzamento de filas:
            A._tx_queue == B._rx_queue
            B._tx_queue == A._rx_queue

        Returns:
            Par (a, b) de LoopbackTransports já configurados para comunicação
            bidirecional. Ainda requer connect() em ambos antes do uso.
        """
        a = cls()
        b = cls()
        b._rx_queue = a._tx_queue
        a._rx_queue = b._tx_queue
        return a, b

    def connect(self) -> None:
        """Marca o transporte como conectado. Idempotente."""
        self._connected = True

    def disconnect(self) -> None:
        """Desconecta e limpa o buffer de recepção."""
        self._connected = False

    @property
    def is_connected(self) -> bool:
        return self._connected

    def send(self, payload: bytes) -> None:
        """
        Enquadra ``payload`` e coloca o quadro na fila de transmissão,
        que é a fila de recepção do par.

        Args:
            payload: Bytes brutos do payload (sem framing).

        Raises:
            CommunicationException: Se o transporte não estiver conectado.
        """
        if not self._connected:
            raise CommunicationException(
                "LoopbackTransport: tentativa de envio sem conexão ativa"
            )
        frame = encode_frame(payload)
        self._tx_queue.put(frame)

    def receive(self, timeout_ms: int = 1000) -> bytes | None:
        """
        Aguarda e retorna o payload de uma mensagem.

        Retira um quadro completo da fila de recepção, decodifica o framing
        e retorna o payload bruto.

        Args:
            timeout_ms: Tempo máximo de espera. Zero = não bloqueante.

        Returns:
            Payload decodificado, ou None se o timeout expirar.
        """
        if not self._connected:
            raise CommunicationException(
                "LoopbackTransport: tentativa de recepção sem conexão ativa"
            )
        try:
            timeout_s = timeout_ms / 1000.0 if timeout_ms > 0 else None
            frame = self._rx_queue.get(timeout=timeout_s)
        except queue.Empty:
            return None

        # Decodifica o quadro usando um FrameDecoder fresco para este quadro
        # (o LoopbackTransport sempre recebe quadros completos — sem fragmentação)
        decoder = FrameDecoder()
        payloads = decoder.feed(frame)
        return payloads[0] if payloads else None



# ============================================================================
# ORIGEM: communication/uart/uart_transport.py
# ============================================================================
"""
Transporte UART para comunicação Pi5 ↔ Pi Zero 2W.

Configuração do hardware no Raspberry Pi
------------------------------------------
Para usar este transporte em producção, é necessário:
  Pi 5  → habilitar /dev/ttyAMA0 via ``raspi-config`` → Interface Options
           → Serial Port → disable shell over serial, enable hardware;
  Pi Zero 2W → habilitar /dev/serial0 (alias para /dev/ttyS0 ou ttyAMA0
               dependendo da revisão); adicionar ``enable_uart=1`` em /boot/config.txt.

Arquitetura do UARTTransport
------------------------------
O transporte tem dois planos de operação:

  1. Plano de transmissão (thread chamadora de send()):
     payload → encode_frame() → serial.write() — síncrono e simples.

  2. Plano de recepção (thread daemon de background):
     serial.read(chunk) → FrameDecoder.feed() → payloads em _rx_queue.
     A thread lê em chunks de até CHUNK_SIZE bytes para balancear latência
     (chunks menores → menor latência) e overhead de syscall (chunks maiores
     → menos chamadas read()). O valor de 128 bytes é um compromisso:
     a 115200 bps, 128 bytes chegam em ~11 ms, muito abaixo do período de
     ciclo de controle de 10 ms apenas quando combinados com timeout=0.01s
     no pyserial (retorno imediato se menos que 128 bytes disponíveis).

Thread-safety de send() vs. receive()
---------------------------------------
  - send() é chamado pela thread do Decision Engine / Pi5 → serial.write()
    é thread-safe no pyserial (lock interno);
  - receive() lê de _rx_queue (thread-safe por ser Queue);
  - FrameDecoder na thread de background tem acesso exclusivo → sem lock.
"""

import queue
import threading


try:
    import serial as _pyserial  # type: ignore[import-untyped]
    _PYSERIAL_AVAILABLE = True
except ImportError:
    _PYSERIAL_AVAILABLE = False

_CHUNK_SIZE = 128  # bytes por leitura na thread de background


class UARTTransport(ITransport):
    """
    Transporte UART baseado em pyserial com thread de recepção em background.

    Uso:
        transport = UARTTransport(port="/dev/ttyAMA0", baud_rate=115200)
        transport.connect()
        transport.send(b"payload")
        data = transport.receive(timeout_ms=300)
        transport.disconnect()
    """

    __slots__ = (
        "_port",
        "_baud_rate",
        "_serial",
        "_rx_queue",
        "_decoder",
        "_rx_thread",
        "_stop_rx",
    )

    def __init__(self, port: str, baud_rate: int = 115200) -> None:
        if not _PYSERIAL_AVAILABLE:
            raise CommunicationException(
                "pyserial não está instalado. Execute: pip install pyserial",
                context={"porta": port},
            )
        self._port = port
        self._baud_rate = baud_rate
        self._serial: "_pyserial.Serial | None" = None
        self._rx_queue: queue.Queue[bytes] = queue.Queue()
        self._decoder = FrameDecoder()
        self._rx_thread: threading.Thread | None = None
        self._stop_rx = threading.Event()

    def connect(self) -> None:
        """
        Abre a porta serial e inicia a thread de recepção.

        Raises:
            CommunicationException: Se a porta não puder ser aberta.
        """
        if self._serial is not None and self._serial.is_open:
            return
        try:
            self._serial = _pyserial.Serial(
                port=self._port,
                baudrate=self._baud_rate,
                timeout=0.01,     # 10 ms: retorno rápido para polling não-bloqueante
                write_timeout=1.0,
            )
        except Exception as exc:
            raise CommunicationException(
                f"Falha ao abrir porta UART '{self._port}'",
                context={"baud_rate": self._baud_rate, "erro": str(exc)},
            ) from exc

        self._decoder.reset()
        self._stop_rx.clear()
        self._rx_thread = threading.Thread(
            target=self._receive_loop,
            daemon=True,
            name=f"UARTReceiver-{self._port}",
        )
        self._rx_thread.start()

    def disconnect(self) -> None:
        """Encerra a thread de recepção e fecha a porta serial."""
        self._stop_rx.set()
        if self._rx_thread is not None:
            self._rx_thread.join(timeout=1.0)
            self._rx_thread = None
        if self._serial is not None and self._serial.is_open:
            self._serial.close()
        self._serial = None

    @property
    def is_connected(self) -> bool:
        return self._serial is not None and self._serial.is_open

    def send(self, payload: bytes) -> None:
        """
        Enquadra e transmite ``payload`` via UART.

        Args:
            payload: Bytes brutos (sem framing).

        Raises:
            CommunicationException: Se a porta não estiver aberta ou a
                escrita falhar.
        """
        if not self.is_connected:
            raise CommunicationException("UARTTransport: porta serial não está aberta")
        frame = encode_frame(payload)
        try:
            self._serial.write(frame)  # type: ignore[union-attr]
        except Exception as exc:
            raise CommunicationException(
                "Falha na escrita na porta UART",
                context={"porta": self._port, "erro": str(exc)},
            ) from exc

    def receive(self, timeout_ms: int = 1000) -> bytes | None:
        """
        Retorna o próximo payload completo decodificado.

        Args:
            timeout_ms: Tempo máximo de espera em ms.

        Returns:
            Payload decodificado, ou None se timeout.
        """
        try:
            return self._rx_queue.get(timeout=timeout_ms / 1000.0)
        except queue.Empty:
            return None

    def _receive_loop(self) -> None:
        """
        Thread de background: lê bytes da serial e alimenta o FrameDecoder.

        Payloads completos são enfileirados em _rx_queue para consumo
        pela thread chamadora de receive(). Frames corrompidos são
        descartados com reset do decoder (resync on error).
        """
        while not self._stop_rx.is_set():
            try:
                if self._serial is None or not self._serial.is_open:
                    break
                chunk = self._serial.read(_CHUNK_SIZE)
                if not chunk:
                    continue
                try:
                    payloads = self._decoder.feed(chunk)
                    for payload in payloads:
                        self._rx_queue.put(payload)
                except FrameCorruptedException:
                    # Fase 2: logger.warning("Frame corrompido descartado")
                    self._decoder.reset()
            except Exception:
                # Protege a thread de crashes por erros de I/O transientes
                break



# ============================================================================
# ORIGEM: communication/i2c/i2c_transport.py
# ============================================================================
"""
Transporte I²C — camada de abstração para sensores e periféricos I²C.

Papel no sistema
-----------------
Diferente do UARTTransport (link principal Pi5 ↔ Pi Zero), o I2CTransport
não implementa o protocolo de mensagens completo (framing + heartbeat).
Ele provê uma interface uniforme (ITransport) para comunicação com sensores
I²C (VL53L0X a 0x29, TCS34725 a 0x29 em bus diferente, HuskyLens a 0x32),
permitindo que os drivers de sensor (Fase 3) sejam escritos contra esta
interface sem depender diretamente do smbus2.

Fundamentos do protocolo I²C
------------------------------
I²C (Inter-Integrated Circuit, Philips 1982) é um protocolo síncrono de
dois fios (SDA + SCL) com arquitetura mestre-escravo. No contexto deste
projeto:
  - Pi Zero 2W é o mestre;
  - VL53L0X, TCS34725 e HuskyLens são escravos com endereços de 7 bits.
  Os registradores dos sensores são acessados por leitura/escrita de blocos
  de bytes no endereço I²C do dispositivo.

Nota sobre ``send()`` / ``receive()`` nesta classe
----------------------------------------------------
Como sensores I²C não têm o conceito de "mensagem delimitada" (ao contrário
do UART), os métodos send()/receive() aqui EXIGEM que ``payload`` carregue
o endereço de registrador no primeiro byte (convenção common nos datasheets
de sensores I²C). A interpretação é:
  send(payload):   payload[0] = registrador; payload[1:] = dados a escrever
  receive(n):      lê n bytes do sensor (retornados como bytes)
A variante read_register() oferece uma API mais legível para os drivers.
"""


try:
    import smbus2 as _smbus2  # type: ignore[import-untyped]
    _SMBUS2_AVAILABLE = True
except ImportError:
    _SMBUS2_AVAILABLE = False


class I2CTransport(ITransport):
    """
    Transporte I²C para um único dispositivo escravo em endereço fixo.

    Uma instância por dispositivo escravo. Exemplo:
        vl53l0x = I2CTransport(bus_number=1, device_address=0x29)
        vl53l0x.connect()
        distance_raw = vl53l0x.read_register(0x14, n_bytes=2)
    """

    __slots__ = ("_bus_number", "_device_address", "_bus")

    def __init__(self, bus_number: int = 1, device_address: int = 0x29) -> None:
        if not _SMBUS2_AVAILABLE:
            raise CommunicationException(
                "smbus2 não instalado. Execute: pip install smbus2",
                context={"bus": bus_number, "address": hex(device_address)},
            )
        self._bus_number = bus_number
        self._device_address = device_address
        self._bus: "_smbus2.SMBus | None" = None

    def connect(self) -> None:
        if self._bus is not None:
            return
        try:
            self._bus = _smbus2.SMBus(self._bus_number)
        except Exception as exc:
            raise CommunicationException(
                f"Falha ao abrir barramento I²C {self._bus_number}",
                context={"erro": str(exc)},
            ) from exc

    def disconnect(self) -> None:
        if self._bus is not None:
            self._bus.close()
            self._bus = None

    @property
    def is_connected(self) -> bool:
        return self._bus is not None

    def send(self, payload: bytes) -> None:
        """
        Escreve ``payload`` no dispositivo.
        payload[0] = endereço do registrador; payload[1:] = dados.
        """
        if not self.is_connected:
            raise CommunicationException("I2CTransport não conectado")
        try:
            self._bus.write_i2c_block_data(  # type: ignore[union-attr]
                self._device_address, payload[0], list(payload[1:])
            )
        except Exception as exc:
            raise CommunicationException(
                "Erro na escrita I²C",
                context={"address": hex(self._device_address), "erro": str(exc)},
            ) from exc

    def receive(self, timeout_ms: int = 1000) -> bytes | None:
        """
        Leitura genérica — retorna None por padrão. Use read_register() nos drivers.
        """
        return None

    def read_register(self, register: int, n_bytes: int = 1) -> bytes:
        """
        Lê ``n_bytes`` a partir do registrador ``register`` do dispositivo.

        Args:
            register: Endereço de registrador (1 byte, 0x00-0xFF).
            n_bytes:  Quantidade de bytes a ler.

        Returns:
            Bytes lidos.
        """
        if not self.is_connected:
            raise CommunicationException("I2CTransport não conectado")
        try:
            data = self._bus.read_i2c_block_data(  # type: ignore[union-attr]
                self._device_address, register, n_bytes
            )
            return bytes(data)
        except Exception as exc:
            raise CommunicationException(
                "Erro na leitura I²C",
                context={
                    "address": hex(self._device_address),
                    "register": hex(register),
                    "n_bytes": n_bytes,
                    "erro": str(exc),
                },
            ) from exc



# ============================================================================
# ORIGEM: communication/spi/spi_transport.py
# ============================================================================
"""
Transporte SPI — ponto de extensão para periféricos SPI.

Papel no sistema
-----------------
SPI (Serial Peripheral Interface, Motorola 1979) é um protocolo síncrono
full-duplex de 4 fios (MOSI, MISO, SCLK, CS) tipicamente mais rápido que
I²C (até dezenas de MHz contra 400 kHz do I²C Fast Mode), porém exige uma
linha CS (Chip Select) dedicada por escravo. No projeto atual, nenhum sensor
da lista (HuskyLens, QTR-8A, VL53L0X, TCS34725) usa SPI — todos são I²C ou
UART. Este módulo é incluído por completude arquitetural e para atender
expansões futuras (ex.: módulo de rádio, display SPI, memória flash externa).

Diferença semântica em relação ao ITransport
---------------------------------------------
SPI é inerentemente full-duplex: cada operação de escrita (MOSI) produz
simultaneamente uma leitura (MISO). Forçar a interface send()/receive()
do ITransport em SPI seria artificialmente restritivo. Por isso,
SPITransport expõe o método transfer() que reflete fielmente a semântica
do protocolo, sem simular a abstração de "mensagem delimitada".
"""


try:
    import spidev as _spidev  # type: ignore[import-untyped]
    _SPIDEV_AVAILABLE = True
except ImportError:
    _SPIDEV_AVAILABLE = False


class SPITransport:
    """
    Abstração de transporte SPI via spidev.

    Uso:
        spi = SPITransport(bus=0, device=0, max_speed_hz=500_000)
        spi.open()
        resposta = spi.transfer([0x01, 0x02, 0x03])
        spi.close()
    """

    __slots__ = ("_bus", "_device", "_max_speed_hz", "_spi")

    def __init__(self, bus: int = 0, device: int = 0, max_speed_hz: int = 500_000) -> None:
        if not _SPIDEV_AVAILABLE:
            raise CommunicationException(
                "spidev não instalado. Execute: pip install spidev",
                context={"bus": bus, "device": device},
            )
        self._bus = bus
        self._device = device
        self._max_speed_hz = max_speed_hz
        self._spi: "_spidev.SpiDev | None" = None

    def open(self) -> None:
        """Abre o dispositivo SPI."""
        if self._spi is not None:
            return
        try:
            spi = _spidev.SpiDev()
            spi.open(self._bus, self._device)
            spi.max_speed_hz = self._max_speed_hz
            self._spi = spi
        except Exception as exc:
            raise CommunicationException(
                f"Falha ao abrir SPI bus={self._bus} device={self._device}",
                context={"erro": str(exc)},
            ) from exc

    def close(self) -> None:
        """Fecha o dispositivo SPI."""
        if self._spi is not None:
            self._spi.close()
            self._spi = None

    @property
    def is_open(self) -> bool:
        return self._spi is not None

    def transfer(self, data: list[int]) -> list[int]:
        """
        Executa uma transferência SPI full-duplex.

        Cada byte em ``data`` é enviado via MOSI e o byte MISO correspondente
        é capturado simultaneamente. O tamanho da resposta é sempre igual ao
        tamanho de ``data``.

        Args:
            data: Lista de bytes a enviar (valores 0-255).

        Returns:
            Lista de bytes recebidos via MISO.
        """
        if not self.is_open:
            raise CommunicationException("SPITransport não está aberto")
        try:
            return self._spi.xfer2(data)  # type: ignore[union-attr]
        except Exception as exc:
            raise CommunicationException(
                "Erro na transferência SPI",
                context={"n_bytes": len(data), "erro": str(exc)},
            ) from exc



# ============================================================================
# ORIGEM: software/logging/log_level.py
# ============================================================================
"""
Enumeração de níveis de severidade do log.

Fundamentação: a hierarquia de níveis segue a convenção RFC 5424 (Syslog),
adaptada para o contexto de robótica:
  DEBUG    → informações detalhadas de depuração, emitidas somente em bancada;
  INFO     → eventos normais do ciclo de vida (mudança de estado, início de módulo);
  WARNING  → anomalia não-crítica, sistema ainda opera nominalmente;
  ERROR    → falha recuperável, ação de contingência foi executada;
  CRITICAL → falha irrecuperável, watchdog deve ser acionado.

Usar IntEnum (em vez de Enum) permite comparações de severidade com operadores
relacionais (<, >=, etc.) sem conversão explícita — essencial para o filtro de
nível mínimo nos loggers.
"""

from enum import IntEnum


class LogLevel(IntEnum):
    DEBUG    = 10
    INFO     = 20
    WARNING  = 30
    ERROR    = 40
    CRITICAL = 50

    @classmethod
    def from_string(cls, name: str) -> "LogLevel":
        """Converte string case-insensitive para LogLevel."""
        try:
            return cls[name.upper()]
        except KeyError:
            valid = ", ".join(m.name for m in cls)
            raise ValueError(f"Nível de log inválido: '{name}'. Válidos: {valid}")



# ============================================================================
# ORIGEM: software/logging/log_entry.py
# ============================================================================
"""
Estrutura imutável de uma entrada de log.

Formato de saída: NDJSON (Newline Delimited JSON / JSON-Lines, conforme
jsonlines.org). Cada entrada ocupa exatamente uma linha no arquivo de log,
tornando-o:
  - processável por ferramentas de linha de comando (grep, jq, awk);
  - carregável de forma incremental pelo log_viewer sem ler o arquivo inteiro;
  - compatível com sistemas de agregação de logs (ELK Stack, Splunk, etc.)
    se o projeto for escalado além da competição.

Dois timestamps são mantidos deliberadamente:
  timestamp_ms: relógio de parede (wall clock, time.time()) → usado para
    correlação com eventos externos e exibição ao operador;
  monotonic_ms: relógio monotônico (time.monotonic()) → usado para medir
    intervalos e detectar regressões de desempenho entre execuções.
"""

import json
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class LogEntry:
    """Registro imutável de um evento de log."""

    timestamp_ms: int                          # wall clock em ms (para exibição)
    monotonic_ms: int                          # monotônico em ms (para deltas)
    level: str                                 # "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"
    module: str                                # ex.: "navigation", "vision.huskylens"
    message: str                               # mensagem legível por humanos
    context: dict[str, Any] = field(default_factory=dict)

    def to_json_line(self) -> str:
        """
        Serializa para uma linha JSON sem quebra de linha no final.

        Chaves abreviadas (ts, mono, lvl, mod, msg, ctx) reduzem o tamanho
        do arquivo em ~35% em relação a nomes completos, importante dado que
        logs de alta frequência (100 Hz) podem gerar megabytes por minuto.
        """
        return json.dumps(
            {
                "ts":   self.timestamp_ms,
                "mono": self.monotonic_ms,
                "lvl":  self.level,
                "mod":  self.module,
                "msg":  self.message,
                "ctx":  self.context,
            },
            ensure_ascii=True,
            separators=(",", ":"),
        )

    @classmethod
    def from_json_line(cls, line: str) -> "LogEntry":
        """Reconstrói um LogEntry a partir de uma linha NDJSON."""
        d = json.loads(line.strip())
        return cls(
            timestamp_ms=d["ts"],
            monotonic_ms=d.get("mono", 0),
            level=d["lvl"],
            module=d["mod"],
            message=d["msg"],
            context=d.get("ctx", {}),
        )



# ============================================================================
# ORIGEM: software/logging/null_logger.py
# ============================================================================
"""
NullLogger — Test Double do tipo Null Object (Woolf, 1997).

O padrão Null Object substitui a verificação explícita de None por um
objeto que implementa a interface completa sem produzir efeitos colaterais.
Aplicado ao logging, permite que qualquer módulo receba um logger por
injeção de dependência sem precisar verificar ``if logger is not None``
antes de cada chamada.

Usos no projeto:
  1. Testes unitários: módulos como PID, vision e navigation recebem
     NullLogger para não poluir a saída dos testes nem criar arquivos;
  2. Pi Zero (camada reativa): o laço de controle a 100 Hz não pode
     tolerar latência de I/O; NullLogger é o logger default dos módulos
     de tempo real, substituído por um AsyncLogger em produção se necessário;
  3. Inicialização: antes do LogManager estar configurado, módulos podem
     operar com NullLogger e migrar para StructuredLogger após CALIBRATION.

Referência: Woolf, B. (1997). "Null Object". Pattern Languages of Program
Design 3, Addison-Wesley.
"""

from typing import Any


class NullLogger:
    """Implementa ILogger sem produzir nenhum efeito colateral."""

    __slots__ = ()

    def debug   (self, message: str, **context: Any) -> None: pass
    def info    (self, message: str, **context: Any) -> None: pass
    def warning (self, message: str, **context: Any) -> None: pass
    def error   (self, message: str, **context: Any) -> None: pass
    def critical(self, message: str, **context: Any) -> None: pass



# ============================================================================
# ORIGEM: software/logging/console_logger.py
# ============================================================================
"""
ConsoleLogger — logger colorizado para desenvolvimento e depuração em bancada.

Usa sequências de escape ANSI (ISO/IEC 6429) para diferenciação visual dos
níveis de severidade. Em ambientes sem suporte a ANSI (ex.: redirecionamento
de stdout para arquivo, terminais Windows sem VT100), as cores são suprimidas
automaticamente via detecção de ``sys.stdout.isatty()``.

Thread-safety: ``print()`` é atômico no nível de chamada em CPython (GIL
garante que uma única chamada não será intercalada), mas saídas de threads
diferentes podem se intercalar na ordem de linhas. Isso é aceitável para
uso em desenvolvimento/depuração; para produção, usar StructuredLogger.

Formato: [NÍVEL   ] <monotônico ms> <módulo>: <mensagem>  {contexto}
Exemplo: [INFO    ] 306311 navigation: seguindo linha  {posicao: 0.02}
"""

import sys
import threading
from typing import Any


_ANSI: dict[str, str] = {
    "DEBUG":    "\033[36m",    # ciano
    "INFO":     "\033[32m",    # verde
    "WARNING":  "\033[33m",    # amarelo
    "ERROR":    "\033[31m",    # vermelho
    "CRITICAL": "\033[1;31m",  # vermelho intenso + negrito
}
_RESET = "\033[0m"


class ConsoleLogger:
    """
    Escreve entradas de log coloridas no stdout (modo síncrono).

    Adequado para desenvolvimento, bancada e execuções de teste interativas.
    NÃO deve ser usado no Pi Zero em produção por conta do custo de I/O.
    """

    __slots__ = ("_module", "_level", "_use_color", "_lock")

    def __init__(
        self,
        module: str,
        level: LogLevel | str = LogLevel.DEBUG,
        use_color: bool | None = None,
    ) -> None:
        self._module = module
        self._level = LogLevel.from_string(level) if isinstance(level, str) else level
        # Auto-detecta suporte a cores pelo terminal
        self._use_color = sys.stdout.isatty() if use_color is None else use_color
        self._lock = threading.Lock()

    def _log(self, level: LogLevel, message: str, context: dict[str, Any]) -> None:
        if level < self._level:
            return
        entry = LogEntry(
            timestamp_ms=wall_clock_timestamp_ms(),
            monotonic_ms=monotonic_timestamp_ms(),
            level=level.name,
            module=self._module,
            message=message,
            context=context,
        )
        color  = _ANSI[level.name] if self._use_color else ""
        reset  = _RESET if self._use_color else ""
        ctx_str = f"  {context}" if context else ""
        line = (
            f"{color}[{level.name:<8}]{reset} "
            f"{entry.monotonic_ms} "
            f"{self._module}: {message}{ctx_str}"
        )
        with self._lock:
            print(line, flush=True)

    def debug   (self, message: str, **ctx: Any) -> None: self._log(LogLevel.DEBUG,    message, ctx)
    def info    (self, message: str, **ctx: Any) -> None: self._log(LogLevel.INFO,     message, ctx)
    def warning (self, message: str, **ctx: Any) -> None: self._log(LogLevel.WARNING,  message, ctx)
    def error   (self, message: str, **ctx: Any) -> None: self._log(LogLevel.ERROR,    message, ctx)
    def critical(self, message: str, **ctx: Any) -> None: self._log(LogLevel.CRITICAL, message, ctx)



# ============================================================================
# ORIGEM: software/logging/structured_logger.py
# ============================================================================
"""
StructuredLogger — implementação de referência de ILogger com saída NDJSON.

Arquitetura de I/O
-------------------
O logger usa escrita SÍNCRONA com buffering de linha (``buffering=1`` no
``open()``), que garante que cada entrada de log seja descarregada para o
sistema operacional imediatamente após a escrita — sem necessidade de
``flush()`` manual. O custo de performance é aceitável no contexto do Pi5
(laço deliberativo a 20 Hz), onde o logging não pertence ao caminho crítico
do controle.

Para o Pi Zero (laço reativo a 100 Hz), o NullLogger é recomendado;
para telemetria de alta frequência, o TelemetryRecorder (Fase 2) é a
ferramenta apropriada.

Rotação de arquivos
--------------------
A rotação é implementada sem dependência de ``logging.handlers``:
  - Verificação de tamanho após cada escrita (stat() → st_size);
  - Rotação: renomeia module.log → module.log.1 → ... → module.log.N;
  - O arquivo mais antigo (module.log.{backup_count}) é descartado.

Esta abordagem permite compreensão e auditoria completas do mecanismo, sem
depender do comportamento específico da biblioteca padrão (que difere entre
CPython e PyPy em alguns cenários de rotação concorrente).

Thread-safety
-------------
Um único ``threading.Lock`` por instância protege o par (write + rotate),
tornando a operação atômica: não é possível que dois threads escrevam
simultaneamente ou que um thread escreva enquanto outro executa a rotação.
"""

import threading
from pathlib import Path
from typing import Any



class StructuredLogger:
    """
    Logger que grava entradas NDJSON em arquivo, com nível mínimo configurável
    e rotação automática por tamanho.

    Ciclo de vida:
        logger = StructuredLogger("navigation", Path("logs/navigation/navigation.log"))
        logger.info("linha detectada", posicao=0.02, timestamp=306311)
        logger.close()   # libera o handle de arquivo

    Como context manager:
        with StructuredLogger(...) as logger:
            logger.info("módulo iniciado")
    """

    __slots__ = (
        "_module",
        "_log_path",
        "_level",
        "_max_size_bytes",
        "_backup_count",
        "_lock",
        "_file",
    )

    def __init__(
        self,
        module: str,
        log_path: Path,
        level: LogLevel | str = LogLevel.INFO,
        max_size_bytes: int = 10 * 1024 * 1024,   # 10 MB
        backup_count: int = 5,
    ) -> None:
        self._module = module
        self._log_path = Path(log_path)
        self._level = LogLevel.from_string(level) if isinstance(level, str) else level
        self._max_size_bytes = max_size_bytes
        self._backup_count = backup_count
        self._lock = threading.Lock()

        # Garante que o diretório existe antes de abrir o arquivo
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        # buffering=1 → line-buffered (flush automático após \n)
        self._file = self._log_path.open("a", encoding="utf-8", buffering=1)

    # ------------------------------------------------------------------
    # Interface ILogger (software.shared.protocols.logging_protocol)
    # ------------------------------------------------------------------

    def debug   (self, message: str, **ctx: Any) -> None: self._log(LogLevel.DEBUG,    message, ctx)
    def info    (self, message: str, **ctx: Any) -> None: self._log(LogLevel.INFO,     message, ctx)
    def warning (self, message: str, **ctx: Any) -> None: self._log(LogLevel.WARNING,  message, ctx)
    def error   (self, message: str, **ctx: Any) -> None: self._log(LogLevel.ERROR,    message, ctx)
    def critical(self, message: str, **ctx: Any) -> None: self._log(LogLevel.CRITICAL, message, ctx)

    # ------------------------------------------------------------------
    # API adicional
    # ------------------------------------------------------------------

    @property
    def module(self) -> str:
        return self._module

    @property
    def level(self) -> LogLevel:
        return self._level

    def set_level(self, level: LogLevel | str) -> None:
        """Ajusta o nível mínimo em tempo de execução (útil em competição)."""
        with self._lock:
            self._level = LogLevel.from_string(level) if isinstance(level, str) else level

    def close(self) -> None:
        """Fecha o handle de arquivo. Idempotente."""
        with self._lock:
            if self._file and not self._file.closed:
                self._file.flush()
                self._file.close()

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _log(self, level: LogLevel, message: str, context: dict[str, Any]) -> None:
        if level < self._level:
            return
        entry = LogEntry(
            timestamp_ms=wall_clock_timestamp_ms(),
            monotonic_ms=monotonic_timestamp_ms(),
            level=level.name,
            module=self._module,
            message=message,
            context=context,
        )
        line = entry.to_json_line() + "\n"
        with self._lock:
            if self._file.closed:
                return
            self._file.write(line)
            self._rotate_if_needed()

    def _rotate_if_needed(self) -> None:
        """Verifica tamanho e aciona rotação se necessário. Deve ser chamado dentro do lock."""
        try:
            if self._log_path.stat().st_size >= self._max_size_bytes:
                self._rotate()
        except OSError:
            pass  # Falha silenciosa; logging não deve derrubar o sistema

    def _rotate(self) -> None:
        """
        Executa rotação de arquivos dentro do lock.

        Antes: module.log  module.log.1  ...  module.log.{N-1}
        Depois: (novo) module.log  module.log.1  ...  module.log.N
        O arquivo module.log.{backup_count} é descartado.
        """
        self._file.close()

        # Descarta o backup mais antigo
        oldest = Path(f"{self._log_path}.{self._backup_count}")
        if oldest.exists():
            oldest.unlink()

        # Desloca backups existentes: i → i+1 (do mais novo para o mais antigo)
        for i in range(self._backup_count - 1, 0, -1):
            src = Path(f"{self._log_path}.{i}")
            if src.exists():
                src.rename(Path(f"{self._log_path}.{i + 1}"))

        # Rotaciona o log atual → .1
        if self._log_path.exists():
            self._log_path.rename(Path(f"{self._log_path}.1"))

        # Abre novo arquivo corrente
        self._file = self._log_path.open("a", encoding="utf-8", buffering=1)

    # ------------------------------------------------------------------
    # Suporte a context manager
    # ------------------------------------------------------------------

    def __enter__(self) -> "StructuredLogger":
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def __del__(self) -> None:
        self.close()



# ============================================================================
# ORIGEM: software/logging/composite_logger.py
# ============================================================================
"""
CompositeLogger — padrão Composite (GoF) aplicado ao sistema de logging.

Fundamentação: o padrão Composite (Gamma et al., 1994) permite tratar
objetos individuais e composições desses objetos de forma uniforme. Aqui,
um CompositeLogger e um StructuredLogger são ambos tratados como ILogger
pelo código cliente, permitindo:

  1. Fan-out simultâneo: escrever para arquivo E console simultaneamente
     durante desenvolvimento sem alterar o código do módulo que loga;
  2. Log routing hierárquico: o módulo 'navigation' pode ter um
     StructuredLogger (arquivo) + ConsoleLogger (desenvolvimento) +
     TelemetryLogger (futura extensão que publica no barramento);
  3. Testabilidade: substituir o CompositeLogger por um NullLogger em
     testes unitários muda o comportamento sem alterar o código testado.

Isolamento de falhas: uma exceção em um dos loggers filhos é silenciada,
garantindo que a falha de escrita em arquivo (ex.: disco cheio) não impeça
a saída no console — princípio do "melhor esforço" (best-effort) para
instrumentação de observabilidade.

Referência: Gamma, E. et al. (1994). Design Patterns. Addison-Wesley, p. 163.
"""

from typing import Any


class CompositeLogger:
    """
    Encaminha chamadas de log para múltiplos loggers registrados.

    Qualquer objeto que implemente ILogger (incluindo outros
    CompositeLoggers) pode ser adicionado à composição.
    """

    __slots__ = ("_loggers",)

    def __init__(self, *loggers: Any) -> None:
        """
        Args:
            *loggers: Zero ou mais implementações de ILogger a compor.
        """
        self._loggers: list[Any] = list(loggers)

    def add(self, logger: Any) -> "CompositeLogger":
        """Adiciona um logger à composição. Retorna self para encadeamento."""
        self._loggers.append(logger)
        return self

    def remove(self, logger: Any) -> None:
        """Remove um logger da composição. Seguro se não estiver presente."""
        try:
            self._loggers.remove(logger)
        except ValueError:
            pass

    def _fanout(self, method: str, message: str, ctx: dict[str, Any]) -> None:
        for lg in self._loggers:
            try:
                getattr(lg, method)(message, **ctx)
            except Exception:
                pass  # isolamento: falha de um logger não afeta os outros

    def debug   (self, message: str, **ctx: Any) -> None: self._fanout("debug",    message, ctx)
    def info    (self, message: str, **ctx: Any) -> None: self._fanout("info",     message, ctx)
    def warning (self, message: str, **ctx: Any) -> None: self._fanout("warning",  message, ctx)
    def error   (self, message: str, **ctx: Any) -> None: self._fanout("error",    message, ctx)
    def critical(self, message: str, **ctx: Any) -> None: self._fanout("critical", message, ctx)



# ============================================================================
# ORIGEM: software/logging/log_manager.py
# ============================================================================
"""
LogManager — fábrica de loggers orientada a configuração.

Padrão: Abstract Factory + Registry (GoF)
------------------------------------------
O LogManager combina dois padrões:
  - Abstract Factory: cria famílias de loggers (arquivo, console, null) sem
    expor as classes concretas ao código cliente;
  - Registry (também: Service Locator em contexto de IoC): mantém um
    dicionário de instâncias indexadas por módulo, garantindo que cada
    módulo receba sempre a mesma instância (singleton-per-module).

Configuração por ``config/logging.yaml``
-----------------------------------------
A separação entre código e configuração (12-Factor App, fator III)
permite ajustar nível de log e destinos em competição sem recompilar
ou alterar o código — requisito prático crítico: durante o debug de
campo, o operador muda ``log_level: DEBUG`` no YAML, reinicia, e
obtém rastreabilidade completa sem modificar nenhum .py.

Módulos não listados em ``modules:`` recebem um logger no subdiretório
padrão ``{log_dir}/{module}/{module}.log``, garantindo que novos módulos
adicionados nas fases seguintes funcionem imediatamente sem editar o YAML.

Ciclo de vida recomendado
--------------------------
    manager = LogManager.from_config(Path("config/logging.yaml"))
    nav_logger = manager.get_logger("navigation")
    pid_logger = manager.get_logger("pid")
    ...
    manager.close_all()   # no shutdown ordenado
"""

import threading
from pathlib import Path
from typing import Any

import yaml



class LogManager:
    """
    Fábrica e registro de loggers configurados por YAML.

    Thread-safe: o dicionário interno é protegido por RLock para suportar
    criação concorrente de loggers por múltiplos módulos na inicialização.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        self._config = config
        self._default_level = LogLevel.from_string(config.get("log_level", "INFO"))
        self._log_dir = Path(config.get("log_dir", "logs/"))

        rot = config.get("rotation", {})
        self._max_bytes = int(rot.get("max_size_mb", 10)) * 1024 * 1024
        self._backup_count = int(rot.get("backup_count", 5))

        # Mapeamento módulo → diretório personalizado (do YAML)
        self._module_dirs: dict[str, str] = config.get("modules", {})

        self._loggers: dict[str, Any] = {}
        self._lock = threading.RLock()

    # ------------------------------------------------------------------
    # Factory methods
    # ------------------------------------------------------------------

    @classmethod
    def from_config(cls, config_path: Path) -> "LogManager":
        """
        Cria um LogManager a partir de um arquivo YAML.

        Args:
            config_path: Caminho para ``config/logging.yaml``.

        Returns:
            LogManager configurado e pronto para uso.
        """
        with config_path.open(encoding="utf-8") as fh:
            config = yaml.safe_load(fh)
        return cls(config)

    @classmethod
    def with_defaults(cls, log_dir: str = "logs/", level: str = "INFO") -> "LogManager":
        """Cria um LogManager com configuração mínima (sem YAML) — útil em testes."""
        return cls({"log_level": level, "log_dir": log_dir, "modules": {}})

    # ------------------------------------------------------------------
    # API principal
    # ------------------------------------------------------------------

    def get_logger(self, module: str) -> StructuredLogger:
        """
        Retorna (ou cria) o StructuredLogger dedicado a ``module``.

        O primeiro acesso cria o logger e o arquivo de log; acessos
        subsequentes retornam a instância cacheada (singleton-per-module).
        """
        with self._lock:
            if module not in self._loggers:
                self._loggers[module] = self._create_structured(module)
            return self._loggers[module]

    def get_console_logger(self, module: str, level: LogLevel | None = None) -> ConsoleLogger:
        """Retorna um ConsoleLogger para uso em desenvolvimento/bancada."""
        return ConsoleLogger(module=module, level=level or self._default_level)

    def get_null_logger(self) -> NullLogger:
        """Retorna um NullLogger compartilhado (stateless, sempre seguro)."""
        return NullLogger()

    def get_composite_logger(self, module: str) -> CompositeLogger:
        """
        Retorna um CompositeLogger combinando arquivo + console.

        Útil durante desenvolvimento quando se quer tanto persistência
        em arquivo quanto visibilidade imediata no terminal.
        """
        return CompositeLogger(
            self.get_logger(module),
            self.get_console_logger(module),
        )

    def set_global_level(self, level: LogLevel | str) -> None:
        """Ajusta o nível de todos os loggers em cache — para debug em campo."""
        lvl = LogLevel.from_string(level) if isinstance(level, str) else level
        with self._lock:
            for logger in self._loggers.values():
                if hasattr(logger, "set_level"):
                    logger.set_level(lvl)

    def close_all(self) -> None:
        """Fecha todos os handles de arquivo. Deve ser chamado no shutdown."""
        with self._lock:
            for logger in self._loggers.values():
                if hasattr(logger, "close"):
                    try:
                        logger.close()
                    except Exception:
                        pass
            self._loggers.clear()

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _log_path_for(self, module: str) -> Path:
        """Determina o caminho do arquivo de log para um módulo."""
        if module in self._module_dirs:
            base = Path(self._module_dirs[module])
        else:
            base = self._log_dir / module
        return base / f"{module}.log"

    def _create_structured(self, module: str) -> StructuredLogger:
        return StructuredLogger(
            module=module,
            log_path=self._log_path_for(module),
            level=self._default_level,
            max_size_bytes=self._max_bytes,
            backup_count=self._backup_count,
        )



# ============================================================================
# ORIGEM: software/telemetry/telemetry_record.py
# ============================================================================
"""
TelemetryRecord — unidade atômica de dado de telemetria.

Distinção fundamental entre Log e Telemetria
---------------------------------------------
  Log:       dado textual, qualitativo, orientado a evento discreto;
             ex.: "linha perdida em t=5432 ms"
  Telemetria: série temporal numérica, quantitativa, amostrada a taxa
             constante; ex.: posição_erro=0.02 @ 100 Hz

Esta distinção justifica a existência de dois subsistemas separados:
  - software.logging produz dados para diagnóstico e depuração;
  - software.telemetry produz dados para análise de desempenho, tuning
    de PID e otimização pós-competição via tools/telemetry_viewer.

Convenção de unidades
----------------------
O campo ``unit`` segue o sistema SI (mm, mm/s, rad, rad/s, %, V, A, Hz),
com exceção de ângulos de servo (deg, por alinhamento com a API de hardware)
e percentuais de duty cycle (%). A uniformidade de unidades é essencial
para que os gráficos do telemetry_viewer não exijam configuração manual
de escala por série.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TelemetryRecord:
    """Amostra única de uma métrica de telemetria."""

    timestamp_ms: int    # relógio monotônico em ms — base para eixo X do gráfico
    module: str          # ex.: "pid", "vision", "navigation"
    metric: str          # ex.: "line_position_error", "motor_left_speed"
    value: float         # valor numérico (int convertido a float para uniformidade)
    unit: str = ""       # "mm", "mm/s", "deg", "%", "V", "" para adimensional

    def to_dict(self) -> dict:
        """Serialização para exportação NDJSON no TelemetryExporter."""
        return {
            "ts":     self.timestamp_ms,
            "mod":    self.module,
            "metric": self.metric,
            "val":    self.value,
            "unit":   self.unit,
        }



# ============================================================================
# ORIGEM: software/telemetry/telemetry_buffer.py
# ============================================================================
"""
TelemetryBuffer — buffer circular thread-safe para séries temporais.

Escolha de implementação: collections.deque com maxlen
--------------------------------------------------------
``collections.deque(maxlen=N)`` provê:
  - O(1) amortizado para append() e pop() em ambas as extremidades;
  - Evicção automática do elemento mais antigo quando a capacidade é
    atingida (semântica de buffer circular FIFO — Ring Buffer, conforme
    Knuth, TAOCP Vol. 1, §2.2.2);
  - Menos overhead de alocação que list + slice periódico.

A escolha de N=1000 no default acomoda 10 segundos de telemetria a 100 Hz,
suficiente para análise de comportamento em uma tentativa completa de
transposição de obstáculo ou rampa, sem consumo excessivo de memória RAM
(~180 KB para TelemetryRecord com valores float64).

Thread-safety
-------------
Embora ``deque`` seja thread-safe para operações individuais em CPython
(GIL protege append/pop), as operações compostas (verificar tamanho + ler
slice) NÃO são atômicas. O Lock explícito garante corretude em todas as
implementações de Python e em operações compostas.
"""

import threading
from collections import deque



class TelemetryBuffer:
    """
    Buffer circular thread-safe para armazenamento de TelemetryRecords.

    Tamanho máximo (capacidade) é fixo na construção; registros mais
    antigos são descartados automaticamente quando a capacidade é atingida.
    """

    __slots__ = ("_buffer", "_lock", "_capacity")

    def __init__(self, capacity: int = 1000) -> None:
        self._capacity = capacity
        self._buffer: deque[TelemetryRecord] = deque(maxlen=capacity)
        self._lock = threading.Lock()

    def append(self, record: TelemetryRecord) -> None:
        """Adiciona um registro. Descarta o mais antigo se a capacidade for atingida."""
        with self._lock:
            self._buffer.append(record)

    def get_recent(self, n: int) -> list[TelemetryRecord]:
        """Retorna os ``n`` registros mais recentes (ou todos se n > tamanho)."""
        with self._lock:
            if n >= len(self._buffer):
                return list(self._buffer)
            return list(self._buffer)[-n:]

    def get_all(self) -> list[TelemetryRecord]:
        """Retorna cópia de todos os registros do buffer."""
        with self._lock:
            return list(self._buffer)

    def filter(self, module: str | None = None, metric: str | None = None) -> list[TelemetryRecord]:
        """Filtra registros por módulo e/ou métrica."""
        with self._lock:
            records = list(self._buffer)
        if module:
            records = [r for r in records if r.module == module]
        if metric:
            records = [r for r in records if r.metric == metric]
        return records

    def clear(self) -> None:
        """Esvazia o buffer."""
        with self._lock:
            self._buffer.clear()

    @property
    def size(self) -> int:
        """Número de registros atualmente no buffer."""
        with self._lock:
            return len(self._buffer)

    @property
    def capacity(self) -> int:
        """Capacidade máxima do buffer."""
        return self._capacity

    @property
    def is_full(self) -> bool:
        with self._lock:
            return len(self._buffer) == self._capacity



# ============================================================================
# ORIGEM: software/telemetry/telemetry_recorder.py
# ============================================================================
"""
TelemetryRecorder — ponto de entrada único para registro de métricas.

Papel arquitetural
-------------------
O TelemetryRecorder centraliza o registro de séries temporais, servindo
dois propósitos simultâneos:

  1. Armazenamento em buffer circular (TelemetryBuffer): permite que
     módulos de análise (pid_tuner, telemetry_viewer) consultem os N
     registros mais recentes sem I/O de arquivo;
  2. Publicação no barramento (Topics.TELEMETRY): permite que qualquer
     módulo subscrito ao tópico reaja em tempo real — ex.: o exporter
     persiste em arquivo; um futuro módulo de alertas poderia disparar
     um evento ao detectar motor_speed fora da faixa esperada.

Esta dualidade (buffer + pub/sub) segue o padrão Observer combinado com
o padrão Repository: o TelemetryRecorder age como repositório local de
métricas E como sujeito observável.

API de uso típico
------------------
    recorder.record("pid",       "line_position_error", error,    unit="mm")
    recorder.record("motors",    "left_speed",          speed_l,  unit="mm/s")
    recorder.record("motors",    "right_speed",         speed_r,  unit="mm/s")
    recorder.record("vl53l0x",   "distance",            dist_mm,  unit="mm")
    recorder.record("tcs34725",  "red_channel",         r_val)

Frequência de registro
-----------------------
O recorder é O(1) por chamada (append ao deque + publish ao bus).
A 100 Hz e com 5 métricas por ciclo, o throughput é 500 registros/s —
confortavelmente dentro das capacidades do Pi Zero 2W sem impactar o PID.
"""

from typing import Any, TYPE_CHECKING


class TelemetryRecorder:
    """
    Registra TelemetryRecords no buffer e publica no barramento.

    Stateful mas thread-safe: pode ser chamado de múltiplas threads
    (ex.: thread do PID controller e thread do vision module).
    """

    __slots__ = ("_bus", "_logger", "_buffer")

    def __init__(
        self,
        bus: "IMessageBus",
        logger: "ILogger",
        buffer_capacity: int = 1000,
    ) -> None:
        self._bus = bus
        self._logger = logger
        self._buffer = TelemetryBuffer(buffer_capacity)

    # ------------------------------------------------------------------
    # API de registro
    # ------------------------------------------------------------------

    def record(
        self,
        module: str,
        metric: str,
        value: float | int,
        unit: str = "",
    ) -> None:
        """
        Registra uma amostra de métrica.

        Args:
            module: Nome do módulo fonte (ex.: "pid", "navigation").
            metric: Nome da métrica (ex.: "line_error", "left_motor_speed").
            value:  Valor numérico da amostra.
            unit:   Unidade SI ou convenção do projeto (ex.: "mm", "%", "deg").
        """
        rec = TelemetryRecord(
            timestamp_ms=monotonic_timestamp_ms(),
            module=module,
            metric=metric,
            value=float(value),
            unit=unit,
        )
        self._buffer.append(rec)
        self._bus.publish(Topics.TELEMETRY, rec)

    def record_many(self, module: str, readings: dict[str, tuple[float, str]]) -> None:
        """
        Registra múltiplas métricas do mesmo módulo em um único instante.

        Args:
            module:   Módulo fonte.
            readings: {metric_name: (value, unit)} — ex.:
                      {"left_speed": (300.0, "mm/s"), "right_speed": (298.5, "mm/s")}
        """
        for metric, (value, unit) in readings.items():
            self.record(module, metric, value, unit)

    # ------------------------------------------------------------------
    # API de consulta
    # ------------------------------------------------------------------

    def get_recent(self, n: int = 100) -> list[TelemetryRecord]:
        """Retorna os ``n`` registros mais recentes do buffer."""
        return self._buffer.get_recent(n)

    def get_by_metric(
        self,
        module: str,
        metric: str,
        n: int = 100,
    ) -> list[TelemetryRecord]:
        """Filtra registros por módulo e nome de métrica."""
        return self._buffer.filter(module=module, metric=metric)[-n:]

    def get_latest_value(self, module: str, metric: str) -> float | None:
        """Retorna o valor mais recente de uma métrica, ou None se não disponível."""
        records = self._buffer.filter(module=module, metric=metric)
        return records[-1].value if records else None

    @property
    def buffer_size(self) -> int:
        """Quantidade atual de registros no buffer."""
        return self._buffer.size

    def clear(self) -> None:
        """Esvazia o buffer (útil entre tentativas/execuções)."""
        self._buffer.clear()
        self._logger.info("Buffer de telemetria limpo", modulo="telemetry")



# ============================================================================
# ORIGEM: software/telemetry/telemetry_exporter.py
# ============================================================================
"""
TelemetryExporter — persistência de telemetria em arquivo NDJSON.

Dois modos de exportação
-------------------------
  1. Contínuo (streaming): subscribes to Topics.TELEMETRY and writes
     each record as it arrives — adequado para gravação em tempo real
     durante a execução da missão;
  2. Snapshot (one-shot): exporta os N registros mais recentes do buffer
     do TelemetryRecorder — adequado para análise pós-execução ou para
     salvar o estado antes de um reset.

Escolha de NDJSON para telemetria
-----------------------------------
O mesmo formato NDJSON do log permite que o tools/telemetry_viewer processe
o arquivo com a mesma infraestrutura do log_viewer:
  cat data/telemetry/session_001.jsonl | jq 'select(.mod=="pid")'
  cat data/telemetry/session_001.jsonl | jq '.val' | gnuplot -e "plot '-' with lines"

Flush explícito por linha garante que registros não fiquem perdidos em
buffer de I/O em caso de crash (importante para análise pós-falha).
"""

import json
import threading
from pathlib import Path
from typing import Any, TYPE_CHECKING


class TelemetryExporter:
    """
    Persiste TelemetryRecords em arquivo NDJSON.

    Uso no modo contínuo:
        exporter = TelemetryExporter(Path("data/telemetry/run_001.jsonl"), recorder, logger)
        exporter.start(bus)       # subscreve ao barramento
        # ... missão em execução ...
        exporter.stop(bus)        # fecha arquivo

    Uso no modo snapshot:
        exporter.export_snapshot(n=500)
    """

    __slots__ = ("_path", "_recorder", "_logger", "_file", "_lock", "_running")

    def __init__(
        self,
        export_path: Path,
        recorder: "TelemetryRecorder",
        logger: "ILogger",
    ) -> None:
        self._path = Path(export_path)
        self._recorder = recorder
        self._logger = logger
        self._file = None
        self._lock = threading.Lock()
        self._running = False

    def start(self, bus: "IMessageBus") -> None:
        """Inicia exportação contínua subscrevendo ao barramento de telemetria."""
        if self._running:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._file = self._path.open("a", encoding="utf-8", buffering=1)
        bus.subscribe(Topics.TELEMETRY, self._on_record)
        self._running = True
        self._logger.info("Exportação contínua de telemetria iniciada", path=str(self._path))

    def stop(self, bus: "IMessageBus") -> None:
        """Para a exportação contínua e fecha o arquivo."""
        if not self._running:
            return
        bus.unsubscribe(Topics.TELEMETRY, self._on_record)
        self._running = False
        with self._lock:
            if self._file and not self._file.closed:
                self._file.flush()
                self._file.close()
                self._file = None
        self._logger.info("Exportação de telemetria encerrada", path=str(self._path))

    def export_snapshot(self, n: int = 100) -> int:
        """
        Exporta os ``n`` registros mais recentes do buffer em modo one-shot.

        Returns:
            Número de registros exportados.
        """
        records = self._recorder.get_recent(n)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec.to_dict(), separators=(",", ":")) + "\n")
        self._logger.info(
            "Snapshot de telemetria exportado",
            path=str(self._path),
            registros=len(records),
        )
        return len(records)

    def _on_record(self, record: TelemetryRecord) -> None:
        """Callback do barramento — escreve um registro no arquivo."""
        line = json.dumps(record.to_dict(), separators=(",", ":")) + "\n"
        with self._lock:
            if self._file and not self._file.closed:
                self._file.write(line)



# ============================================================================
# ORIGEM: software/diagnostics/health_check.py
# ============================================================================
"""
Contratos e tipos de dados para verificações de saúde do sistema.

Padrão: Strategy + Template Method
------------------------------------
IHealthCheck define o contrato de uma verificação (Strategy): qualquer
objeto que implemente ``run() → HealthCheckResult`` pode ser registrado
no SelfTest, independente do que verifica ou como. Isso permite adicionar
verificações de hardware (Fase 3: sensores, motores) sem alterar o
orquestrador SelfTest.

O campo ``elapsed_ms`` em HealthCheckResult é intencional: verificações
que excedam um limiar de tempo (ex.: VL53L0X não respondendo em 100 ms)
indicam lentidão que pode degradar o laço de controle, não apenas falha
binária. Isso distingue "hardware com defeito" de "hardware lento".

Resultado tripartido vs. booleano
-----------------------------------
``passed: bool`` foi preferido a um enum PASS/WARN/FAIL por simplicidade:
  - O SelfTest usa ``all_passed`` para decidir se avança para CALIBRATION;
  - Verificações que deveriam gerar WARNING podem ser modeladas como
    HealthCheckResult(passed=True, message="WARN: ...") se não forem
    bloqueantes;
  - Na Fase 5 (state_machine), a transição SELF_TEST → CALIBRATION pode
    ser parametrizada com o limiar de falhas toleradas.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class HealthCheckResult:
    """Resultado de uma única verificação de saúde do sistema."""

    name: str                              # identificador da verificação
    passed: bool                           # True = aprovada
    message: str                           # descrição legível do resultado
    elapsed_ms: int                        # tempo decorrido na execução
    context: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        status = "PASS" if self.passed else "FAIL"
        return f"[{status}] {self.name} ({self.elapsed_ms} ms): {self.message}"


class IHealthCheck(ABC):
    """
    Contrato para verificações de saúde executadas durante o SELF_TEST.

    Cada verificação é atômica, idempotente e livre de efeitos colaterais
    duradouros — deve ser segura de executar múltiplas vezes sem alterar
    o estado do sistema.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Nome único da verificação (ex.: 'message_bus', 'logger_filesystem')."""

    @abstractmethod
    def run(self) -> HealthCheckResult:
        """
        Executa a verificação e retorna o resultado.

        Não deve levantar exceções: exceções internas devem ser capturadas
        e retornadas como HealthCheckResult(passed=False, message=str(exc)).
        """



# ============================================================================
# ORIGEM: software/diagnostics/self_test_report.py
# ============================================================================
"""
SelfTestReport — agregador imutável dos resultados de self-test.

Fundamentação: Relatório como Value Object (Evans, 2003 — DDD)
---------------------------------------------------------------
SelfTestReport é um Value Object: sua identidade é definida pelos
seus atributos (lista de resultados + timestamp), não por uma chave
de banco de dados ou referência de memória. Isso o torna:
  - Seguro para comparação por valor em testes (``assert report_a == report_b``);
  - Serializável de forma trivial (nenhum estado interno não-reproduzível);
  - Imutável após construção — uma vez que o self-test terminou, o relatório
    não pode ser retroativamente alterado, o que mantém a rastreabilidade
    auditável exigida para análise pós-competição.

Estrutura de decisão em BOOT
------------------------------
A propriedade ``all_passed`` é o predicado que a máquina de estados (Fase 5)
usará na transição SELF_TEST → CALIBRATION:
  - all_passed == True  → transição normal
  - all_passed == False → transição para EMERGENCY_STOP ou re-tentativa,
    dependendo da política configurada no robot.yaml

O campo ``failed_checks`` provê granularidade: distinção entre
"sensor VL53L0X ausente" (crítico) e "diretório de log não criado"
(não-crítico para operação) é responsabilidade das políticas da Fase 5,
não do relatório em si.

Referência: Evans, E. (2003). Domain-Driven Design. Addison-Wesley, cap. 5.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING


@dataclass(slots=True)
class SelfTestReport:
    """Relatório agregado dos resultados de todas as verificações de self-test."""

    results: list["HealthCheckResult"]
    timestamp_ms: int = field(default_factory=monotonic_timestamp_ms)
    wall_timestamp_ms: int = field(default_factory=wall_clock_timestamp_ms)

    # ------------------------------------------------------------------
    # Propriedades de agregação
    # ------------------------------------------------------------------

    @property
    def all_passed(self) -> bool:
        """True somente se TODAS as verificações foram aprovadas."""
        return all(r.passed for r in self.results)

    @property
    def pass_count(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def fail_count(self) -> int:
        return sum(1 for r in self.results if not r.passed)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def failed_checks(self) -> list["HealthCheckResult"]:
        """Lista das verificações reprovadas, em ordem de execução."""
        return [r for r in self.results if not r.passed]

    @property
    def total_elapsed_ms(self) -> int:
        """Soma do tempo de execução de todas as verificações."""
        return sum(r.elapsed_ms for r in self.results)

    # ------------------------------------------------------------------
    # Serialização
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        """Serialização completa para persistência JSON."""
        return {
            "timestamp_ms":       self.timestamp_ms,
            "wall_timestamp_ms":  self.wall_timestamp_ms,
            "all_passed":         self.all_passed,
            "pass_count":         self.pass_count,
            "fail_count":         self.fail_count,
            "total":              self.total,
            "total_elapsed_ms":   self.total_elapsed_ms,
            "results": [
                {
                    "name":       r.name,
                    "passed":     r.passed,
                    "message":    r.message,
                    "elapsed_ms": r.elapsed_ms,
                    "context":    r.context,
                }
                for r in self.results
            ],
        }

    def to_text_summary(self) -> str:
        """Resumo legível por humanos — exibido no display ou no log de BOOT."""
        lines = [
            "═" * 55,
            f"  SELF-TEST  {self.pass_count}/{self.total} aprovadas  "
            f"{'✓ OK' if self.all_passed else '✗ FALHA'}",
            "─" * 55,
        ]
        for r in self.results:
            mark = "  ✓" if r.passed else "  ✗"
            lines.append(f"{mark}  {r.name:<35} {r.elapsed_ms:>4} ms")
            if not r.passed:
                lines.append(f"     └─ {r.message}")
        lines += [
            "─" * 55,
            f"  Tempo total: {self.total_elapsed_ms} ms",
            "═" * 55,
        ]
        return "\n".join(lines)



# ============================================================================
# ORIGEM: software/diagnostics/self_test.py
# ============================================================================
"""
SelfTest — orquestrador de verificações de saúde do sistema.

Posição no fluxo de BOOT
--------------------------
Conforme o documento "Máquina de Estados" do projeto:

  BOOT → INITIALIZATION → SELF_TEST → CALIBRATION → WAIT_START_BUTTON

O SelfTest é executado exclusivamente na fase SELF_TEST. Ele recebe um
conjunto de IHealthCheck registrados durante INITIALIZATION e os executa
sequencialmente, produzindo um SelfTestReport. A máquina de estados (Fase 5)
decide, com base em ``report.all_passed``, se avança ou entra em EMERGENCY_STOP.

Sequencialidade intencional
-----------------------------
As verificações são executadas SEQUENCIALMENTE (não em paralelo) por três
razões:
  1. Dependência implícita de ordem: verificar o barramento de mensagens
     (MessageBusHealthCheck) antes de verificar a comunicação UART faz
     sentido — se o bus falha, a verificação UART perderia informação de
     causa raiz;
  2. Determinismo de temporização: execuções paralelas com timeout
     compartilhado criam condições de corrida difíceis de depurar em campo;
  3. Recursos limitados: Pi Zero 2W (512 MB RAM, 4 cores A53) — threads
     adicionais durante boot reduzem a previsibilidade do scheduler.

Timeout por verificação
------------------------
Cada verificação tem um timeout individual (``check_timeout_ms``). Se o
método ``run()`` não retornar dentro do prazo, o SelfTest registra o
resultado como FAIL com mensagem "timeout". Isso é implementado via
``concurrent.futures.ThreadPoolExecutor`` com ``future.result(timeout)``,
que isola a execução em thread dedicada e cancela via timeout sem bloquear
a thread principal.

Publicação de progresso no barramento
---------------------------------------
Cada resultado é publicado em Topics.DIAGNOSTICS imediatamente após a
execução da respectiva verificação — o display (conforme README do projeto)
pode exibir o progresso em tempo real durante o boot, sem aguardar o
relatório final completo.
"""

import concurrent.futures
from typing import TYPE_CHECKING


class SelfTest:
    """
    Orquestrador sequencial de IHealthCheck com timeout e publicação de progresso.

    Uso:
        self_test = SelfTest(bus, logger)
        self_test.register(MessageBusHealthCheck(bus))
        self_test.register(FilesystemHealthCheck(log_dir=Path("logs/")))
        report = self_test.run_all()
        if not report.all_passed:
            # Acionar EMERGENCY_STOP ou re-tentativa (decisão da FSM, Fase 5)
            pass
    """

    __slots__ = ("_bus", "_logger", "_checks")

    def __init__(self, bus: "IMessageBus", logger: "ILogger") -> None:
        self._bus = bus
        self._logger = logger
        self._checks: list[IHealthCheck] = []

    def register(self, check: IHealthCheck) -> "SelfTest":
        """
        Registra uma verificação de saúde. Retorna self para encadeamento.

        A ordem de registro define a ordem de execução — registrar verificações
        de dependências antes das que delas dependem.
        """
        self._checks.append(check)
        return self

    def register_many(self, *checks: IHealthCheck) -> "SelfTest":
        """Registra múltiplas verificações em uma única chamada."""
        for check in checks:
            self.register(check)
        return self

    def run_all(self, check_timeout_ms: int = 2000) -> SelfTestReport:
        """
        Executa todas as verificações registradas sequencialmente.

        Args:
            check_timeout_ms: Tempo máximo por verificação individual em ms.
                              Verificações que excederem o prazo são registradas
                              como FAIL com mensagem de timeout.

        Returns:
            SelfTestReport com resultados de todas as verificações.
        """
        self._logger.info(
            "Iniciando self-test",
            total_verificacoes=len(self._checks),
            timeout_por_verificacao_ms=check_timeout_ms,
        )
        results: list[HealthCheckResult] = []

        for check in self._checks:
            result = self._run_with_timeout(check, check_timeout_ms)
            results.append(result)

            # Publica resultado imediato no barramento → display/telemetry pode reagir
            self._bus.publish(Topics.DIAGNOSTICS, result)

            if result.passed:
                self._logger.info(f"✓ {check.name}", elapsed_ms=result.elapsed_ms)
            else:
                self._logger.error(
                    f"✗ {check.name}",
                    mensagem=result.message,
                    elapsed_ms=result.elapsed_ms,
                )

        report = SelfTestReport(results=results)
        self._logger.info(
            "Self-test concluído",
            aprovadas=report.pass_count,
            reprovadas=report.fail_count,
            total=report.total,
            all_passed=report.all_passed,
        )
        return report

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _run_with_timeout(
        self,
        check: IHealthCheck,
        timeout_ms: int,
    ) -> HealthCheckResult:
        """
        Executa ``check.run()`` em thread isolada com timeout.

        O uso de ThreadPoolExecutor (max_workers=1) garante que:
          - A thread principal nunca bloqueia indefinidamente;
          - O timeout é aplicado com precisão de ±10 ms (granularidade do
            scheduler do Linux em modo não-RT).
        """
        timeout_s = timeout_ms / 1000.0
        start_ms = monotonic_timestamp_ms()

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(check.run)
            try:
                return future.result(timeout=timeout_s)
            except concurrent.futures.TimeoutError:
                elapsed = monotonic_timestamp_ms() - start_ms
                return HealthCheckResult(
                    name=check.name,
                    passed=False,
                    message=f"Timeout: verificação não retornou em {timeout_ms} ms",
                    elapsed_ms=elapsed,
                )
            except Exception as exc:
                elapsed = monotonic_timestamp_ms() - start_ms
                return HealthCheckResult(
                    name=check.name,
                    passed=False,
                    message=f"Exceção não tratada: {type(exc).__name__}: {exc}",
                    elapsed_ms=elapsed,
                )



# ============================================================================
# ORIGEM: software/diagnostics/builtin_checks.py
# ============================================================================
"""
Verificações de saúde embutidas executadas durante o SELF_TEST.

Taxonomia de verificações por camada (Fase 2)
----------------------------------------------
As verificações são organizadas em ordem crescente de dependência —
uma verificação de nível N só faz sentido se as de nível N-1 passaram:

  Nível 1 — Infraestrutura de software (sem hardware):
    MessageBusHealthCheck   → o barramento Pub/Sub funciona?
    LoggerHealthCheck       → o logger consegue escrever?
    FilesystemHealthCheck   → os diretórios de log são criáveis e graváveis?

  Nível 2 — Comunicação (hardware virtual / loopback):
    CommunicationLoopbackHealthCheck → o pipeline frame/deframe é funcional?

  Nível 3 — Temporização:
    TimingHealthCheck → o relógio monotônico tem resolução suficiente?

Fases futuras acrescentarão:
  Nível 4 — Hardware (Fase 3):
    HuskyLensHealthCheck, QTR8AHealthCheck, VL53L0XHealthCheck, TCS34725HealthCheck
  Nível 5 — Comunicação real (Fase 3):
    UARTLoopbackHealthCheck → eco real no Pi Zero

A separação de verificações em níveis permite que a máquina de estados
(Fase 5) execute apenas o subconjunto necessário dependendo do contexto
(ex.: re-boot após queda de comunicação: pular verificações de nível 3+).
"""

import time
from pathlib import Path
from typing import Any, TYPE_CHECKING


# ---------------------------------------------------------------------------
# Nível 1 — Infraestrutura de software
# ---------------------------------------------------------------------------

class MessageBusHealthCheck(IHealthCheck):
    """
    Verifica se o InMemoryMessageBus consegue publicar e entregar um evento.

    Implementa um padrão de eco (self-subscribe → publish → verify receipt):
    a verificação se subscreve em um tópico de teste, publica um evento e
    confirma que o callback foi invocado — garantindo que todo o pipeline
    Pub/Sub (subscribe, publish, callback) está funcional.
    """

    def __init__(self, bus: "IMessageBus") -> None:
        self._bus = bus

    @property
    def name(self) -> str:
        return "message_bus.publish_subscribe"

    def run(self) -> HealthCheckResult:
        start = monotonic_timestamp_ms()
        received: list[Any] = []
        test_topic = "_health_check_test_"
        sentinel = object()

        def handler(event: Any) -> None:
            received.append(event)

        try:
            self._bus.subscribe(test_topic, handler)
            self._bus.publish(test_topic, sentinel)
            self._bus.unsubscribe(test_topic, handler)

            elapsed = monotonic_timestamp_ms() - start
            if received and received[0] is sentinel:
                return HealthCheckResult(
                    name=self.name, passed=True,
                    message="Publish/Subscribe funcional",
                    elapsed_ms=elapsed,
                )
            return HealthCheckResult(
                name=self.name, passed=False,
                message="Evento publicado não foi entregue ao callback",
                elapsed_ms=elapsed,
            )
        except Exception as exc:
            return HealthCheckResult(
                name=self.name, passed=False,
                message=f"Exceção: {exc}",
                elapsed_ms=monotonic_timestamp_ms() - start,
            )


class LoggerHealthCheck(IHealthCheck):
    """
    Verifica se o logger consegue executar todos os níveis sem exceção.

    Esta verificação NÃO verifica se a escrita em arquivo ocorreu
    (isso é responsabilidade de FilesystemHealthCheck); verifica apenas
    que a API do logger é funcional — útil para detectar configurações
    incorretas de nível ou callbacks com bugs.
    """

    def __init__(self, logger: "ILogger", module_name: str = "diagnostics") -> None:
        self._logger = logger
        self._module = module_name

    @property
    def name(self) -> str:
        return f"logger.{self._module}.api"

    def run(self) -> HealthCheckResult:
        start = monotonic_timestamp_ms()
        try:
            self._logger.debug   ("health_check: debug",    check=self.name)
            self._logger.info    ("health_check: info",     check=self.name)
            self._logger.warning ("health_check: warning",  check=self.name)
            self._logger.error   ("health_check: error",    check=self.name)
            self._logger.critical("health_check: critical", check=self.name)
            return HealthCheckResult(
                name=self.name, passed=True,
                message="Todos os níveis de log executados sem exceção",
                elapsed_ms=monotonic_timestamp_ms() - start,
            )
        except Exception as exc:
            return HealthCheckResult(
                name=self.name, passed=False,
                message=f"Exceção na API de log: {exc}",
                elapsed_ms=monotonic_timestamp_ms() - start,
            )


class FilesystemHealthCheck(IHealthCheck):
    """
    Verifica se o diretório de logs é criável, gravável e legível.

    Escreve um arquivo temporário (_health_check.tmp), lê de volta o
    conteúdo e remove o arquivo — confirma que o sistema de arquivos
    está montado com as permissões corretas. Crítico nos Pis porque:
      - SD cards podem ser montados como read-only após corrupção;
      - O diretório de logs pode não ter sido criado na primeira execução.
    """

    _SENTINEL = b"OBR_HEALTH_CHECK_2026"

    def __init__(self, log_dir: Path) -> None:
        self._log_dir = Path(log_dir)

    @property
    def name(self) -> str:
        return f"filesystem.{self._log_dir}"

    def run(self) -> HealthCheckResult:
        start = monotonic_timestamp_ms()
        tmp = self._log_dir / "_health_check.tmp"
        try:
            self._log_dir.mkdir(parents=True, exist_ok=True)

            tmp.write_bytes(self._SENTINEL)
            read_back = tmp.read_bytes()
            tmp.unlink()

            elapsed = monotonic_timestamp_ms() - start
            if read_back == self._SENTINEL:
                return HealthCheckResult(
                    name=self.name, passed=True,
                    message=f"Diretório '{self._log_dir}' gravável e legível",
                    elapsed_ms=elapsed,
                    context={"path": str(self._log_dir)},
                )
            return HealthCheckResult(
                name=self.name, passed=False,
                message="Conteúdo lido difere do escrito (possível corrupção de FS)",
                elapsed_ms=elapsed,
            )
        except Exception as exc:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
            return HealthCheckResult(
                name=self.name, passed=False,
                message=f"Falha de filesystem: {exc}",
                elapsed_ms=monotonic_timestamp_ms() - start,
                context={"path": str(self._log_dir)},
            )


# ---------------------------------------------------------------------------
# Nível 2 — Comunicação (loopback)
# ---------------------------------------------------------------------------

class CommunicationLoopbackHealthCheck(IHealthCheck):
    """
    Verifica o pipeline completo de comunicação via LoopbackTransport.

    Pipeline testado:
      Message → serialize → encode_frame → LoopbackTransport.send()
      → LoopbackTransport.receive() → decode_frame → deserialize → Message

    Confirma que framing, CRC, serialização e transporte operam
    corretamente de ponta a ponta, sem hardware físico.
    """

    @property
    def name(self) -> str:
        return "communication.loopback_roundtrip"

    def run(self) -> HealthCheckResult:
        start = monotonic_timestamp_ms()
        try:
            from dataclasses import asdict

            serializer = MessageSerializer()
            original = Message(
                origin=MessageOrigin.PI5,
                destination=MessageOrigin.PI_ZERO,
                command=CommandType.MOVE,
                payload=asdict(MoveCommand(200.0, 0.0)),
                priority=MessagePriority.HIGH,
            )

            a, b = LoopbackTransport.create_pair()
            a.connect()
            b.connect()
            a.send(serializer.serialize(original))
            raw = b.receive(timeout_ms=500)
            a.disconnect()
            b.disconnect()

            if raw is None:
                return HealthCheckResult(
                    name=self.name, passed=False,
                    message="Nenhum dado recebido no loopback dentro do timeout",
                    elapsed_ms=monotonic_timestamp_ms() - start,
                )

            restored = serializer.deserialize(raw)
            if restored.command != original.command or restored.message_id != original.message_id:
                return HealthCheckResult(
                    name=self.name, passed=False,
                    message="Mensagem recebida difere da enviada (corrupção no pipeline)",
                    elapsed_ms=monotonic_timestamp_ms() - start,
                )

            return HealthCheckResult(
                name=self.name, passed=True,
                message="Pipeline completo de comunicação verificado",
                elapsed_ms=monotonic_timestamp_ms() - start,
            )
        except Exception as exc:
            return HealthCheckResult(
                name=self.name, passed=False,
                message=f"Exceção no pipeline de comunicação: {exc}",
                elapsed_ms=monotonic_timestamp_ms() - start,
            )


# ---------------------------------------------------------------------------
# Nível 3 — Temporização
# ---------------------------------------------------------------------------

class TimingHealthCheck(IHealthCheck):
    """
    Verifica se o relógio monotônico tem resolução e precisão mínimas.

    O laço de controle a 100 Hz requer resolução de ao menos 1 ms
    (``time.monotonic_ns()`` garante resolução sub-ms em Linux/ARM).
    Este check detecta cenários onde a virtualização ou configuração
    anômala do kernel degradaria o scheduler abaixo do limiar mínimo.
    """

    MIN_RESOLUTION_US: int = 1000   # 1 ms em µs
    SAMPLE_ITERATIONS: int = 100

    @property
    def name(self) -> str:
        return "timing.monotonic_resolution"

    def run(self) -> HealthCheckResult:
        import time
        start = monotonic_timestamp_ms()
        deltas_ns: list[int] = []

        t0 = time.monotonic_ns()
        for _ in range(self.SAMPLE_ITERATIONS):
            t1 = time.monotonic_ns()
            delta = t1 - t0
            if delta > 0:
                deltas_ns.append(delta)
            t0 = t1

        elapsed = monotonic_timestamp_ms() - start
        if not deltas_ns:
            return HealthCheckResult(
                name=self.name, passed=False,
                message="Relógio monotônico não avançou em nenhuma iteração",
                elapsed_ms=elapsed,
            )

        min_ns = min(deltas_ns)
        avg_ns = sum(deltas_ns) / len(deltas_ns)
        min_us = min_ns / 1000

        if min_us > self.MIN_RESOLUTION_US:
            return HealthCheckResult(
                name=self.name, passed=False,
                message=(
                    f"Resolução do relógio insuficiente: min={min_us:.1f} µs "
                    f"(limite={self.MIN_RESOLUTION_US} µs)"
                ),
                elapsed_ms=elapsed,
                context={"min_us": round(min_us, 2), "avg_ns": round(avg_ns)},
            )

        return HealthCheckResult(
            name=self.name, passed=True,
            message=f"Resolução OK: min={min_us:.2f} µs, avg={avg_ns/1000:.2f} µs",
            elapsed_ms=elapsed,
            context={"min_us": round(min_us, 2), "avg_ns": round(avg_ns)},
        )



# ============================================================================
# ORIGEM: software/diagnostics/diagnostics_reporter.py
# ============================================================================
"""
DiagnosticsReporter — gerador de relatórios de diagnóstico em múltiplos formatos.

Padrão: Builder / Report Object
---------------------------------
O reporter não executa verificações (responsabilidade do SelfTest); apenas
transforma um SelfTestReport em representações alternativas:
  - Texto estruturado (para display no terminal ou no LCD do robô);
  - JSON persistido em arquivo (para análise pós-competição via log_viewer);
  - Publicação de resumo no barramento (para o módulo de telemetria).

A separação entre EXECUÇÃO (SelfTest) e APRESENTAÇÃO (DiagnosticsReporter)
segue o princípio Single Responsibility (SOLID-S): adicionar um novo formato
de saída (ex.: CSV para importação em Excel) não requer alteração do SelfTest,
e vice-versa.
"""

import json
from pathlib import Path
from typing import TYPE_CHECKING


class DiagnosticsReporter:
    """Formata e persiste relatórios de diagnóstico em múltiplos destinos."""

    __slots__ = ("_logger",)

    def __init__(self, logger: "ILogger") -> None:
        self._logger = logger

    def log_report(self, report: "SelfTestReport") -> None:
        """Registra o resumo do relatório no logger."""
        if report.all_passed:
            self._logger.info(
                "Self-test: todas as verificações aprovadas",
                aprovadas=report.pass_count,
                tempo_total_ms=report.total_elapsed_ms,
            )
        else:
            self._logger.error(
                "Self-test: verificações reprovadas",
                aprovadas=report.pass_count,
                reprovadas=report.fail_count,
                falhas=[r.name for r in report.failed_checks],
            )
            for r in report.failed_checks:
                self._logger.error(
                    f"FALHA: {r.name}",
                    mensagem=r.message,
                    elapsed_ms=r.elapsed_ms,
                )

    def save_to_file(self, report: "SelfTestReport", path: Path) -> None:
        """Persiste o relatório completo como JSON estruturado."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fh:
            json.dump(report.to_dict(), fh, indent=2, ensure_ascii=True)
        self._logger.info(
            "Relatório de diagnóstico salvo",
            path=str(path),
            all_passed=report.all_passed,
        )

    def publish_summary(self, report: "SelfTestReport", bus: "IMessageBus") -> None:
        """Publica um dicionário resumido no Topics.DIAGNOSTICS."""
        bus.publish(Topics.DIAGNOSTICS, {
            "type":       "self_test_summary",
            "all_passed": report.all_passed,
            "pass_count": report.pass_count,
            "fail_count": report.fail_count,
            "total":      report.total,
            "elapsed_ms": report.total_elapsed_ms,
        })



# ============================================================================
# ORIGEM: software/watchdog/safe_state_handler.py
# ============================================================================
"""
Handlers de estado seguro — acionados pelo Watchdog em emergência.

Padrão: Chain of Responsibility + Strategy
-------------------------------------------
ISafeStateHandler define o contrato (Strategy) de uma ação de segurança;
CompositeSafeStateHandler os encadeia (Chain of Responsibility). Isso
permite construir políticas de segurança compostas sem alterar o Watchdog:

    watchdog.register_handler(
        CompositeSafeStateHandler(
            LoggingSafeStateHandler(logger),          # sempre primeiro
            PublishEmergencyStopHandler(bus),         # notifica outros módulos
            CallableHandler(motor_driver.stop),        # Para 3: motores
        )
    )

Ordem de execução e tolerância a falhas
-----------------------------------------
Os handlers são executados em ordem de registro. Cada handler é executado
independentemente: uma falha em ``LoggingSafeStateHandler`` (ex.: disco cheio)
não impede a execução de ``CallableHandler`` (parar motores). Esta tolerância
a falhas é CRÍTICA: a ação mais importante (parar motores) não pode ser
bloqueada pela falha de uma ação secundária (escrever no log).

Fail-safe por design
---------------------
O comportamento de todos os handlers deve ser conservador (fail-safe):
em caso de dúvida, preferir a ação mais restritiva. Por exemplo, se o
handler não consegue determinar o estado atual dos motores, deve parar
todos igualmente, mesmo que isso interrompa uma manobra em andamento.
Isso alinha com o princípio de segurança aplicado ao regulamento OBR,
que exige comportamento determinístico e previsível do robô autônomo.
"""

from abc import ABC, abstractmethod
from typing import Callable, Any, TYPE_CHECKING

class ISafeStateHandler(ABC):
    """
    Contrato de ação de segurança acionada em emergência.

    Implementações DEVEM ser idempotentes: chamar handle() múltiplas vezes
    deve produzir o mesmo resultado seguro, sem erros na segunda chamada.
    """

    @abstractmethod
    def handle(self, reason: str) -> None:
        """
        Executa a ação de segurança.

        Args:
            reason: Descrição da causa da emergência, para logging/auditoria.
        """


class LoggingSafeStateHandler(ISafeStateHandler):
    """
    Registra o evento de emergência em nível CRITICAL via ILogger.

    Deve ser o PRIMEIRO handler registrado: garante que qualquer
    situação de emergência seja persistida antes que outras ações
    possam falhar silenciosamente.
    """

    __slots__ = ("_logger",)

    def __init__(self, logger: "ILogger") -> None:
        self._logger = logger

    def handle(self, reason: str) -> None:
        self._logger.critical(
            "═══ PARADA DE EMERGÊNCIA ACIONADA ═══",
            motivo=reason,
            acao="sistema em estado seguro",
        )


class PublishEmergencyStopHandler(ISafeStateHandler):
    """
    Publica Topics.EMERGENCY_STOP no barramento para notificar todos os módulos.

    Módulos subscritores (ex.: display, telemetry, navigation) podem
    reagir ao evento sem acoplamento direto ao Watchdog.
    """

    __slots__ = ("_bus",)

    def __init__(self, bus: "IMessageBus") -> None:
        self._bus = bus

    def handle(self, reason: str) -> None:
        event = WatchdogTriggeredEvent(source="watchdog.safe_state", reason=reason)
        self._bus.publish(Topics.EMERGENCY_STOP, event)


class CallableHandler(ISafeStateHandler):
    """
    Adapta qualquer callable(reason: str) → None para a interface ISafeStateHandler.

    Permite integrar funções existentes sem criar subclasses:
        watchdog.register_handler(CallableHandler(lambda r: motors.stop()))
        watchdog.register_handler(CallableHandler(grabber.release))
    """

    __slots__ = ("_callback",)

    def __init__(self, callback: Callable[[str], None]) -> None:
        self._callback = callback

    def handle(self, reason: str) -> None:
        self._callback(reason)


class CompositeSafeStateHandler(ISafeStateHandler):
    """
    Executa múltiplos handlers sequencialmente com isolamento de falhas.

    Cada handler é executado mesmo que os anteriores falhem. Exceções
    são suprimidas por design — a ausência de logging aqui é proposital:
    logar dentro do handler de emergência poderia causar recursão infinita
    se o log falhar.
    """

    __slots__ = ("_handlers",)

    def __init__(self, *handlers: ISafeStateHandler) -> None:
        self._handlers: list[ISafeStateHandler] = list(handlers)

    def add(self, handler: ISafeStateHandler) -> "CompositeSafeStateHandler":
        """Adiciona um handler ao final da cadeia. Retorna self para encadeamento."""
        self._handlers.append(handler)
        return self

    def handle(self, reason: str) -> None:
        for handler in self._handlers:
            try:
                handler.handle(reason)
            except Exception:
                pass  # isolamento: falha de um handler não bloqueia os seguintes



# ============================================================================
# ORIGEM: software/watchdog/watchdog.py
# ============================================================================
"""
Watchdog — guarda de segurança do sistema de controle autônomo.

Posição na arquitetura
-----------------------
O Watchdog é a última linha de defesa antes de um comportamento
indefinido do robô. Sua posição na pilha de chamadas reflete a
hierarquia de segurança:

  HeartbeatMonitor  → detecta ausência de heartbeat
        ↓ publica WatchdogTriggeredEvent em Topics.WATCHDOG_TRIGGERED
  Watchdog          → reage ao evento, chama handlers, publica EMERGENCY_STOP
        ↓ chama ISafeStateHandler registrados
  Motor drivers     → param imediatamente (Fase 3)
  Servos            → retornam à posição segura (Fase 3)

Fundamentos de segurança: Fail-Safe vs. Fail-Secure
------------------------------------------------------
O Watchdog implementa a estratégia Fail-Safe: em caso de falha, o
sistema vai para o estado mais restritivo possível (robô parado, motores
desligados). Isto contrasta com Fail-Secure (manter operação parcial),
que seria inadequado para um robô físico autônomo sem supervisão humana.

O regulamento OBR exige autonomia total — nenhuma intervenção humana
durante a tentativa. Um Fail-Safe bem implementado garante que:
  1. Uma falha de comunicação Pi5 → Pi Zero cause parada imediata,
     não comportamento errático (robô continua na última velocidade);
  2. Um bug no Decision Engine não cause dano físico ao robô ou à arena.

Thread-safety do Watchdog
---------------------------
O Watchdog pode ter ``trigger()`` chamado simultaneamente por:
  - A thread do HeartbeatMonitor (via callback do barramento);
  - O código da aplicação (trigger manual em situação de emergência detectada);
  - Outros módulos que publicam em Topics.WATCHDOG_TRIGGERED.

O ``threading.Lock`` protege o estado interno (_trigger_count, _armed,
_handlers) para que múltiplas chamadas simultâneas sejam idempotentes.

Referência: Laprie, J.C. (1992). "Dependability: Basic Concepts and
Terminology". Springer. — Define formalmente fail-safe, fail-secure
e os atributos de dependability (reliability, availability, safety).
"""

import threading
from typing import TYPE_CHECKING


class Watchdog:
    """
    Subscreve ao barramento, detecta WatchdogTriggeredEvent e aciona
    os handlers de estado seguro registrados.

    Ciclo de vida:
        watchdog = Watchdog(bus, logger)
        watchdog.register_handler(LoggingSafeStateHandler(logger))
        watchdog.register_handler(CallableHandler(motors.stop_all))
        watchdog.arm()          # início da missão
        # ... robô opera ...
        watchdog.disarm()       # fim da missão (shutdown ordenado)
    """

    __slots__ = (
        "_bus",
        "_logger",
        "_handlers",
        "_armed",
        "_trigger_count",
        "_lock",
    )

    def __init__(self, bus: "IMessageBus", logger: "ILogger") -> None:
        self._bus = bus
        self._logger = logger
        self._handlers: list[ISafeStateHandler] = []
        self._armed: bool = False
        self._trigger_count: int = 0
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Configuração
    # ------------------------------------------------------------------

    def register_handler(self, handler: ISafeStateHandler) -> "Watchdog":
        """
        Registra um handler de estado seguro.

        Returns:
            self — permite encadeamento fluente:
            watchdog.register_handler(h1).register_handler(h2)
        """
        with self._lock:
            self._handlers.append(handler)
        return self

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def arm(self) -> None:
        """
        Ativa o monitoramento. Idempotente.

        Deve ser chamado APÓS registrar todos os handlers e ANTES de
        iniciar a emissão de heartbeats — caso contrário, um falso
        WatchdogTriggeredEvent poderia ser disparado durante a inicialização.
        """
        with self._lock:
            if self._armed:
                return
            self._armed = True

        self._bus.subscribe(Topics.WATCHDOG_TRIGGERED, self._on_watchdog_triggered)
        self._logger.info(
            "Watchdog armado",
            handlers_registrados=len(self._handlers),
        )

    def disarm(self) -> None:
        """
        Desativa o monitoramento. Idempotente.

        Deve ser chamado durante o shutdown ordenado (estado STOP ou FINISH)
        para evitar disparos espúrios durante o desligamento dos subsistemas.
        """
        self._bus.unsubscribe(Topics.WATCHDOG_TRIGGERED, self._on_watchdog_triggered)
        with self._lock:
            self._armed = False
        self._logger.info("Watchdog desarmado")

    def trigger(self, reason: str = "acionamento manual") -> None:
        """
        Aciona o estado de segurança programaticamente.

        Útil para testes, para handlers de botão de emergência físico
        (a ser conectado ao GPIO na Fase 3) ou para o Decision Engine
        sinalizar uma condição irrecuperável detectada por software.

        Args:
            reason: Descrição da causa — registrada no log e repassada
                    a todos os handlers.
        """
        self._execute_safe_state(reason, source="watchdog.manual_trigger")

    # ------------------------------------------------------------------
    # Propriedades de inspeção
    # ------------------------------------------------------------------

    @property
    def is_armed(self) -> bool:
        with self._lock:
            return self._armed

    @property
    def trigger_count(self) -> int:
        """Número de vezes que o estado de segurança foi acionado."""
        with self._lock:
            return self._trigger_count

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _on_watchdog_triggered(self, event: WatchdogTriggeredEvent) -> None:
        """Callback do barramento — recebe WatchdogTriggeredEvent."""
        self._execute_safe_state(event.reason, source=event.source)

    def _execute_safe_state(self, reason: str, source: str) -> None:
        """
        Núcleo do Watchdog: incrementa contador, loga, publica EMERGENCY_STOP
        e chama todos os handlers registrados com isolamento de falhas.
        """
        with self._lock:
            self._trigger_count += 1
            count = self._trigger_count
            handlers = list(self._handlers)  # snapshot atômico

        self._logger.critical(
            "WATCHDOG ACIONADO — INICIANDO PARADA DE EMERGÊNCIA",
            motivo=reason,
            fonte=source,
            acionamento_numero=count,
        )

        # Publica Topics.EMERGENCY_STOP para notificar todos os módulos subscritores
        emergency_event = WatchdogTriggeredEvent(
            source="watchdog",
            reason=reason,
        )
        self._bus.publish(Topics.EMERGENCY_STOP, emergency_event)

        # Executa handlers com isolamento de falhas — um handler com bug
        # NÃO deve impedir os seguintes de executar (ex.: parar motores)
        for handler in handlers:
            try:
                handler.handle(reason)
            except Exception as exc:
                # NÃO usamos self._logger aqui para evitar recursão
                # caso o LoggingSafeStateHandler seja o que falhou
                print(f"[WATCHDOG][ERRO] Handler {type(handler).__name__} falhou: {exc}")



# ============================================================================
# ORIGEM: firmware/raspberry_pi_zero/communication/pi5_bridge.py
# ============================================================================
"""
Pi5Bridge — ponte de comunicação bidirecional Pi Zero ↔ Pi5.

Papel arquitetural na separação Pi5 / Pi Zero
----------------------------------------------
O Pi5Bridge é o único ponto de entrada de comandos externos no firmware
do Pi Zero. Todos os dados vindos do Pi5 passam por aqui antes de serem
despachados ao Message Bus local. Todos os dados saindo (telemetria,
estado de sensores, eventos) passam por aqui antes de serem transmitidos.

Esta separação estrita — sem acoplamento direto entre o Decision Engine
(Pi5) e os drivers de motor (Pi Zero) — materializa o padrão Mediator
(Gamma et al., 1994): o Pi5Bridge medeia a comunicação, evitando que
os módulos de percepção/controle do Pi Zero conheçam a existência do Pi5.

Protocolo de comunicação (herda da Fase 1)
-------------------------------------------
O transporte físico é o UARTTransport (produção) ou LoopbackTransport
(testes). Em ambos os casos, a serialização usa MessageSerializer (JSON)
e o enquadramento usa encode_frame / FrameDecoder (HDLC-like, CRC-8).
A Pi5Bridge abstrai completamente o transporte: o ControlLoop só chama
``bridge.send_to_pi5(message)`` e ``bridge.start()``.

Tópicos de despacho
---------------------
Cada comando recebido é publicado em um tópico derivado do CommandType:
  MOVE            → Topics.MOTOR_COMMAND
  SET_PID_GAINS   → Topics.PID_GAINS_UPDATE
  GRABBER_OPEN    → Topics.GRABBER_COMMAND
  STOP_ALL        → Topics.EMERGENCY_STOP
  HEARTBEAT       → Topics.HEARTBEAT

O ControlLoop e o GrabberController subscribem a esses tópicos,
desacoplando receptor (Pi5Bridge) de executores (drivers).

Thread model
-------------
A Pi5Bridge cria uma única thread de recepção (daemon). O envio
(send_to_pi5) é chamado pela thread do ControlLoop de forma síncrona.
thread-safety: MessageSerializer é stateless (thread-safe); o transport
usa lock interno para write(). O barramento usa RLock (Fase 1).

Referência: Gamma, E. et al. (1994). Design Patterns. Addison-Wesley.
"""

import threading
from typing import TYPE_CHECKING


# Mapeamento CommandType → tópico do barramento local
_COMMAND_TOPIC: dict[CommandType, str] = {
    CommandType.MOVE:              Topics.MOTOR_COMMAND,
    CommandType.SET_MOTOR_SPEED:   Topics.MOTOR_COMMAND,
    CommandType.SET_SERVO_ANGLE:   Topics.SERVO_COMMAND,
    CommandType.GRABBER_OPEN:      Topics.GRABBER_COMMAND,
    CommandType.GRABBER_CLOSE:     Topics.GRABBER_COMMAND,
    CommandType.GRABBER_ELEVATE:   Topics.GRABBER_COMMAND,
    CommandType.GRABBER_LOWER:     Topics.GRABBER_COMMAND,
    CommandType.SET_PID_GAINS:     Topics.PID_GAINS_UPDATE,
    CommandType.STOP_ALL:          Topics.EMERGENCY_STOP,
    CommandType.HEARTBEAT:         Topics.HEARTBEAT,
    CommandType.REQUEST_STATUS:    Topics.DIAGNOSTICS,
    CommandType.SENSOR_TELEMETRY:  Topics.SENSOR_TELEMETRY,
}


class Pi5Bridge:
    """
    Camada de transporte bidirecional entre o firmware do Pi Zero e o Pi5.

    Ciclo de vida:
        bridge = Pi5Bridge(transport, bus, logger)
        bridge.start()                  # abre UART, inicia thread de recepção
        bridge.send_to_pi5(msg)         # envio pelo ControlLoop
        bridge.stop()                   # shutdown ordenado
    """

    __slots__ = (
        "_transport", "_bus", "_logger",
        "_serializer", "_running", "_rx_thread",
        "_rx_count", "_tx_count", "_error_count",
    )

    def __init__(
        self,
        transport: "ITransport",
        bus: "IMessageBus",
        logger: "ILogger",
    ) -> None:
        self._transport  = transport
        self._bus        = bus
        self._logger     = logger
        self._serializer = MessageSerializer()
        self._running    = False
        self._rx_thread: threading.Thread | None = None
        self._rx_count   = 0
        self._tx_count   = 0
        self._error_count= 0

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Abre o transporte e inicia a thread de recepção. Idempotente."""
        if self._running:
            return
        self._transport.connect()
        self._running = True
        self._rx_thread = threading.Thread(
            target=self._receive_loop,
            daemon=True,
            name="Pi5Bridge-RX",
        )
        self._rx_thread.start()
        self._logger.info("Pi5Bridge iniciada", transporte=type(self._transport).__name__)

    def stop(self) -> None:
        """Encerra a thread de recepção e fecha o transporte."""
        self._running = False
        if self._rx_thread and self._rx_thread.is_alive():
            self._rx_thread.join(timeout=1.5)
        self._transport.disconnect()
        self._logger.info(
            "Pi5Bridge encerrada",
            mensagens_rx=self._rx_count,
            mensagens_tx=self._tx_count,
            erros=self._error_count,
        )

    # ------------------------------------------------------------------
    # Envio → Pi5
    # ------------------------------------------------------------------

    def send_to_pi5(self, message: Message) -> None:
        """
        Serializa e transmite uma mensagem ao Pi5.

        Thread-safe: pode ser chamado de qualquer thread.

        Args:
            message: Message já construído (origin=PI_ZERO, destination=PI5).
        """
        try:
            payload = self._serializer.serialize(message)
            self._transport.send(payload)
            self._tx_count += 1
        except CommunicationException as exc:
            self._error_count += 1
            self._logger.error(
                "Falha ao enviar mensagem ao Pi5",
                command=message.command.name,
                erro=str(exc),
            )

    # ------------------------------------------------------------------
    # Recepção ← Pi5 (thread dedicada)
    # ------------------------------------------------------------------

    def _receive_loop(self) -> None:
        """
        Loop de recepção: aguarda payload do transport e despacha ao barramento.

        O timeout de 100 ms garante que a thread verifica ``_running``
        a cada 100 ms — latência máxima de shutdown de 100 ms.
        """
        while self._running:
            try:
                raw = self._transport.receive(timeout_ms=100)
                if raw is None:
                    continue
                msg = self._serializer.deserialize(raw)
                self._rx_count += 1
                self._dispatch(msg)
            except CommunicationException as exc:
                self._error_count += 1
                self._logger.warning(
                    "Mensagem recebida do Pi5 inválida ou corrompida",
                    erro=str(exc),
                )
            except Exception as exc:
                self._error_count += 1
                self._logger.error("Erro inesperado na thread de recepção", erro=str(exc))

    def _dispatch(self, msg: Message) -> None:
        """
        Publica a mensagem no tópico correspondente ao CommandType.

        Comandos desconhecidos são descartados com aviso — extensibilidade
        sem quebra de compatibilidade: o Pi5 pode enviar comandos de versão
        futura sem crashar o firmware do Pi Zero.
        """
        topic = _COMMAND_TOPIC.get(msg.command)
        if topic is None:
            self._logger.warning(
                "Comando desconhecido recebido do Pi5 — descartado",
                command=msg.command.name,
            )
            return
        self._logger.debug(
            "Comando despachado ao barramento",
            command=msg.command.name,
            topic=topic,
        )
        self._bus.publish(topic, msg)

    # ------------------------------------------------------------------
    # Propriedades de diagnóstico
    # ------------------------------------------------------------------

    @property
    def rx_count(self) -> int:
        return self._rx_count

    @property
    def tx_count(self) -> int:
        return self._tx_count

    @property
    def error_count(self) -> int:
        return self._error_count

    @property
    def is_running(self) -> bool:
        return self._running



# ============================================================================
# ORIGEM: software/vision/filters/filters.py
# ============================================================================
"""
software.vision.filters — filtros de sinal para fusão sensorial.

Taxonomia dos filtros implementados
--------------------------------------
Este módulo implementa três classes de filtros paramétricos, ordenadas
crescentemente em complexidade computacional e fundamentação matemática:

  1. MovingAverage  — FIR (Finite Impulse Response) de ordem N
  2. ComplementaryFilter — fusão linear de dois sinais (IIR de 1ª ordem)
  3. Kalman1D       — estimação ótima por mínimos quadrados recursivos

Escolha de filtro por contexto de uso
---------------------------------------
  QTR-8A (ruído de quantização 10-bit):
    → Kalman1D (R=medição, Q=processo) para suavização de alta qualidade;
    → MovingAverage como alternativa computacionalmente trivial.

  Fusão QTR-8A + HuskyLens (sensores de frequências díspares):
    → ComplementaryFilter (alpha=0.85): α × QTR + (1−α) × HuskyLens.
    → Kalman1D com observação fundida como extensão futura.

  Estimativa de posição global (odometria + ToF):
    → Kalman1D com modelo de velocidade constante.

Notas de implementação
-----------------------
Todos os filtros são stateful (mantém estado entre chamadas) e thread-safe
por design de uso: uma instância por thread de controle. Para uso em
múltiplas threads, usar instâncias separadas ou proteger com Lock externo.

Referências:
  Kalman, R.E. (1960). A New Approach to Linear Filtering and Prediction
  Problems. Trans. ASME–J. Basic Engineering, 82(D), 35–45.
  Mahony, R. et al. (2008). Nonlinear Complementary Filters on the Special
  Orthogonal Group. IEEE Trans. Automatic Control, 53(5), 1203–1218.
  Proakis, J.G. & Manolakis, D.G. (1996). Digital Signal Processing.
  Prentice-Hall, 3ª ed., cap. 5 (filtros FIR) e cap. 6 (filtros IIR).
"""

from collections import deque



# ===========================================================================
# 1. Moving Average (FIR de ordem N)
# ===========================================================================

class MovingAverage:
    """
    Filtro de média móvel — FIR de ordem N com janela deslizante.

    Função de transferência no domínio Z:
      H(z) = (1/N) × Σ_{k=0}^{N-1} z^{-k}

    Características:
      - Zero de fase para resposta em frequência simétrica;
      - Atenuação de −20 dB/década para f > f_c;
      - Atraso de grupo constante = (N-1)/2 amostras.

    Aplicação no projeto: suavização de leituras VL53L0X e TCS34725
    (sensores de baixa frequência onde a latência do filtro é tolerável).
    """

    __slots__ = ("_window", "_sum")

    def __init__(self, window_size: int = 5, initial_value: float = 0.0) -> None:
        """
        Args:
            window_size:   Ordem do filtro (número de amostras na janela).
            initial_value: Pré-enchimento da janela (evita transitório inicial).
        """
        self._window: deque[float] = deque(
            [initial_value] * window_size, maxlen=window_size
        )
        self._sum: float = initial_value * window_size

    def update(self, value: float) -> float:
        """
        Insere nova amostra e retorna a média da janela atual.

        Complexidade: O(1) por update (mantém soma acumulada).
        """
        self._sum -= self._window[0]
        self._window.append(value)
        self._sum += value
        return self._sum / len(self._window)

    def reset(self, value: float = 0.0) -> None:
        """Reinicia a janela com um valor inicial."""
        size = self._window.maxlen
        self._window = deque([value] * size, maxlen=size)
        self._sum = value * size

    @property
    def value(self) -> float:
        """Valor filtrado atual sem inserir nova amostra."""
        return self._sum / len(self._window)


# ===========================================================================
# 2. Complementary Filter (IIR de 1ª ordem)
# ===========================================================================

class ComplementaryFilter:
    """
    Filtro complementar para fusão de dois sensores de frequências distintas.

    Fundamento matemático
    ----------------------
    O filtro complementar particiona o espectro de frequências entre dois
    sensores complementares (Mahony et al., 2008):

      x̂[k] = α × x_fast[k] + (1 − α) × x_slow[k]

    Equivalência com filtros de Butterworth de 1ª ordem:
      - O sinal x_fast passa por um filtro passa-alta: H_HP(z) = α/(1 − (1−α)z⁻¹)
      - O sinal x_slow passa por um filtro passa-baixa: H_LP(z) = (1−α)/(1 − (1−α)z⁻¹)
      - H_HP(z) + H_LP(z) = 1 (complementaridade: sem lacunas espectrais)

    Parâmetro alpha
    ----------------
    α = τ / (τ + Ts), onde:
      τ = constante de tempo do filtro passa-alta [s]
      Ts = período de amostragem [s]

    Para QTR-8A (Ts=10ms) com τ=85ms (confiança 85% nas últimas 85ms):
      α = 0.085 / (0.085 + 0.010) ≈ 0.89

    Aplicação principal: fusão QTR-8A (rápido, ruidoso) + HuskyLens (lento, suave).
    """

    __slots__ = ("_alpha", "_estimate", "_initialized")

    def __init__(self, alpha: float = 0.85, initial_value: float = 0.0) -> None:
        """
        Args:
            alpha:         Peso do sensor rápido ∈ (0, 1).
                           alpha=1.0 → apenas sensor rápido;
                           alpha=0.0 → apenas sensor lento.
            initial_value: Estimativa inicial (elimina transitório de cold-start).
        """
        self._alpha = clamp(alpha, 0.0, 1.0)
        self._estimate = initial_value
        self._initialized = False

    def update(self, fast: float, slow: float | None = None) -> float:
        """
        Atualiza a estimativa com nova medição.

        Args:
            fast: Leitura do sensor de alta frequência (ex.: QTR-8A).
            slow: Leitura do sensor de baixa frequência (ex.: HuskyLens).
                  Se None, o filtro opera apenas com o sensor rápido (α=1.0).

        Returns:
            Estimativa fundida x̂[k].
        """
        if not self._initialized:
            self._estimate = fast if slow is None else self._alpha * fast + (1 - self._alpha) * slow
            self._initialized = True
            return self._estimate

        if slow is None:
            # Degradação graciosa: sensor lento indisponível → usa apenas rápido
            self._estimate = fast
        else:
            self._estimate = self._alpha * fast + (1 - self._alpha) * slow

        return self._estimate

    def reset(self, value: float = 0.0) -> None:
        self._estimate = value
        self._initialized = False

    @property
    def estimate(self) -> float:
        return self._estimate

    @property
    def alpha(self) -> float:
        return self._alpha


# ===========================================================================
# 3. Kalman 1D (estimação ótima recursiva)
# ===========================================================================

class Kalman1D:
    """
    Filtro de Kalman escalar para estimação de posição 1D.

    Fundamentação: estimação ótima de mínimos quadrados
    ----------------------------------------------------
    O filtro de Kalman (Kalman, 1960) produz a estimativa de mínima variância
    dado um modelo dinâmico linear e ruídos gaussianos. Para o caso escalar:

    Modelo de processo (hipótese de posição estacionária):
      x[k|k-1] = x[k-1|k-1]       (predição)
      P[k|k-1] = P[k-1|k-1] + Q   (propagação da incerteza)

    Modelo de medição:
      z[k] = x[k] + v[k],  v[k] ~ N(0, R)

    Passo de correção (update):
      K[k] = P[k|k-1] / (P[k|k-1] + R)    (ganho de Kalman)
      x[k|k] = x[k|k-1] + K[k] × (z[k] − x[k|k-1])
      P[k|k] = (1 − K[k]) × P[k|k-1]

    Interpretação do ganho K
    -------------------------
    K ∈ [0, 1]:
      K → 1: alta incerteza do modelo (P >> R) → confia muito na medição
      K → 0: baixo ruído de medição (R >> P) → confia muito na predição

    Para seguimento de linha:
      Q = 0.01  (processo quase estático: linha se move devagar)
      R = 0.10  (medição QTR-8A ruidosa por quantização de 10 bits)
      → K steady-state ≈ 0.50 (equilíbrio entre predição e medição)

    Referência: Welch, G. & Bishop, G. (2006). "An Introduction to the
    Kalman Filter". UNC-Chapel Hill, TR 95-041.
    """

    __slots__ = ("_q", "_r", "_x", "_p")

    def __init__(
        self,
        process_noise: float = 0.01,
        measurement_noise: float = 0.10,
        initial_estimate: float = 0.0,
        initial_covariance: float = 1.0,
    ) -> None:
        """
        Args:
            process_noise:      Q — incerteza do modelo de processo.
                                Alto Q → filtro responde rápido às mudanças.
            measurement_noise:  R — variância do ruído de medição.
                                Alto R → filtro suaviza mais, resposta mais lenta.
            initial_estimate:   x̂[0|0] — estimativa inicial.
            initial_covariance: P[0|0] — incerteza inicial (1.0 = desconhecido).
        """
        self._q: float = process_noise
        self._r: float = measurement_noise
        self._x: float = initial_estimate
        self._p: float = initial_covariance

    def update(self, measurement: float) -> float:
        """
        Executa um ciclo completo Predict–Update do Kalman escalar.

        Args:
            measurement: Medição z[k] do sensor.

        Returns:
            Estimativa filtrada x̂[k|k].
        """
        # --- Predict ---
        p_pred = self._p + self._q          # P[k|k-1] = P[k-1|k-1] + Q

        # --- Update ---
        k = p_pred / (p_pred + self._r)     # K[k] ∈ [0, 1]
        self._x = self._x + k * (measurement - self._x)
        self._p = (1.0 - k) * p_pred

        return self._x

    def reset(self, value: float = 0.0, covariance: float = 1.0) -> None:
        """Reinicia o filtro."""
        self._x = value
        self._p = covariance

    @property
    def estimate(self) -> float:
        """Estimativa atual x̂[k|k]."""
        return self._x

    @property
    def covariance(self) -> float:
        """Covariância atual P[k|k] — medida de incerteza do estimador."""
        return self._p

    @property
    def kalman_gain_steady_state(self) -> float:
        """
        Ganho de Kalman em regime permanente (aproximação analítica):
          K_ss = (-Q + sqrt(Q² + 4QR)) / (2R)
        Útil para análise de desempenho sem simular o transitório.
        """
        import math
        discriminant = self._q ** 2 + 4 * self._q * self._r
        return (-self._q + math.sqrt(discriminant)) / (2 * self._r)



# ============================================================================
# ORIGEM: software/vision/huskylens/huskylens_interpreter.py
# ============================================================================
"""
software.vision.huskylens — camada de interpretação semântica dos dados da HuskyLens.

Papel na arquitetura de percepção
------------------------------------
O HuskyLensInterpreter ocupa a camada de "percepção simbólica" na taxonomia
de Nilsson (1998): converte dados sensórios brutos (pixels, coordenadas de
bounding box) em representações simbólicas manipuláveis pelo planejador
(LinePosition, ObjectLabel, VictimType). Esta conversão é o passo crítico
que separa a camada reativa (Pi Zero, valores numéricos) da camada deliberativa
(Pi5, raciocínio sobre entidades).

Operação em dois modos
-----------------------
A HuskyLens opera em modos mutuamente exclusivos, configurados via
``set_algorithm()`` (Fase 3, HuskyLensDriver). O interpretador mantém-se
agnóstico ao modo atual e interpreta os dados conforme o contexto:

  ALGORITHM_LINE_TRACKING  (modo 1):
    Blocos reportam a POSIÇÃO DA LINHA no frame. O ID do bloco é sempre 1
    (primeira linha aprendida). A coordenada x_center representa a posição
    horizontal da linha, de 0 (extrema esquerda) a 320 (extrema direita).
    Normalização: pos = (x_center / 160.0) − 1.0 ∈ [−1.0, +1.0].

  ALGORITHM_OBJECT_TRACKING / RECOGNITION (modos 2, 3):
    Blocos reportam OBJETOS DETECTADOS. O ID identifica a classe do objeto
    (configurável via treinamento na câmera). IDs padrão do projeto:
      1 → vítima viva (bola prateada)
      2 → vítima morta (bola preta)
      3 → obstáculo genérico

Referências:
  Nilsson, N.J. (1998). Artificial Intelligence: A New Synthesis.
  Morgan Kaufmann, cap. 2 (Reactive Machines).
  DFROBOT, HUSKYLENS Communication Protocol v1.0.1, §3.2 (Block Format).
"""

from dataclasses import dataclass
from typing import Any


# Dimensões do frame HuskyLens (constante de hardware)
_FRAME_WIDTH  = 320
_FRAME_HEIGHT = 240
_FRAME_CENTER_X = _FRAME_WIDTH  // 2


@dataclass(frozen=True, slots=True)
class LineObservation:
    """Observação semântica da posição da linha no frame HuskyLens."""
    position: float          # [-1.0, +1.0], 0.0 = linha centrada
    width_px: int            # largura do bloco em pixels (indica grossura da linha)
    confidence: float        # [0.0, 1.0] — baseada no tamanho do bloco
    raw_block: HuskyLensBlock


@dataclass(frozen=True, slots=True)
class ObjectObservation:
    """Observação semântica de um objeto detectado no frame."""
    object_id: int           # ID aprendido na câmera
    label: str               # rótulo semântico (ex.: "victim_live")
    x_center: int            # posição horizontal em pixels
    y_center: int            # posição vertical em pixels
    width_px: int
    height_px: int
    area_px2: int            # área do bounding box (proxy de distância)
    raw_block: HuskyLensBlock


class HuskyLensInterpreter:
    """
    Converte lista de HuskyLensBlock em observações semânticas estruturadas.

    Stateless por design: pode ser chamado de forma funcional sem instância
    persistente, facilitando testes unitários puros.
    """

    # Limiar mínimo de área de bloco para considerar detecção válida
    # (elimina detecções espúrias de reflexos/ruído)
    MIN_BLOCK_AREA_PX2: int = 100

    def interpret_line(
        self,
        blocks: list[HuskyLensBlock],
        line_block_id: int = 1,
    ) -> LineObservation | None:
        """
        Interpreta dados em modo LINE_TRACKING: extrai posição da linha.

        Seleciona o bloco com maior área (mais próximo / mais visível)
        como representativo da linha principal. Em uma arena bem iluminada,
        a HuskyLens retorna normalmente 1 bloco por linha detectada.

        Args:
            blocks:        Lista de HuskyLensBlock do frame atual.
            line_block_id: ID do bloco correspondente à linha (default=1,
                           conforme primeiro ID aprendido na câmera).

        Returns:
            LineObservation com posição normalizada, ou None se não detectada.
        """
        # Filtra blocos com o ID de linha e área mínima
        line_blocks = [
            b for b in blocks
            if b.block_id == line_block_id
            and b.width * b.height >= self.MIN_BLOCK_AREA_PX2
        ]

        if not line_blocks:
            return None

        # Seleciona bloco primário: maior área (heurística de "objeto mais visível")
        primary = max(line_blocks, key=lambda b: b.width * b.height)

        # Normalização: mapeia x_center ∈ [0, 320] → posição ∈ [−1.0, +1.0]
        # x_center = 0   → pos = −1.0 (linha à esquerda)
        # x_center = 160 → pos =  0.0 (linha centrada)
        # x_center = 320 → pos = +1.0 (linha à direita)
        position = clamp(
            (primary.x_center / _FRAME_CENTER_X) - 1.0,
            -1.0, 1.0,
        )

        # Confiança proporcional à razão área_bloco / área_frame
        area = primary.width * primary.height
        confidence = clamp(area / (_FRAME_WIDTH * _FRAME_HEIGHT), 0.0, 1.0)

        return LineObservation(
            position=position,
            width_px=primary.width,
            confidence=confidence,
            raw_block=primary,
        )

    def interpret_objects(
        self,
        blocks: list[HuskyLensBlock],
        id_labels: dict[int, str] | None = None,
    ) -> list[ObjectObservation]:
        """
        Interpreta dados em modo OBJECT_TRACKING/RECOGNITION: extrai objetos.

        Args:
            blocks:    Lista de HuskyLensBlock do frame atual.
            id_labels: Mapeamento ID → rótulo (de camera.yaml).
                       Ex.: {1: "victim_live", 2: "victim_dead", 3: "obstacle"}

        Returns:
            Lista de ObjectObservation, possivelmente vazia.
        """
        labels = id_labels or {}
        observations = []

        for block in blocks:
            area = block.width * block.height
            if area < self.MIN_BLOCK_AREA_PX2:
                continue

            label = labels.get(block.block_id, f"unknown_id_{block.block_id}")
            observations.append(ObjectObservation(
                object_id=block.block_id,
                label=label,
                x_center=block.x_center,
                y_center=block.y_center,
                width_px=block.width,
                height_px=block.height,
                area_px2=area,
                raw_block=block,
            ))

        # Ordena por área decrescente: objetos maiores (mais próximos) primeiro
        observations.sort(key=lambda o: o.area_px2, reverse=True)
        return observations

    def estimate_relative_distance(self, observation: ObjectObservation) -> float:
        """
        Estima distância relativa ao objeto a partir da altura do bounding box.

        Fundamento: modelo de câmera pinhole — altura projetada ∝ 1/distância.
        Sem calibração de câmera, retorna estimativa normalizada [0, 1]:
          0.0 = objeto muito distante (altura pequena)
          1.0 = objeto muito próximo (altura ocupa o frame inteiro)

        Para estimativa absoluta em mm, aplicar calibração de câmera (Fase 4
        vision/calibration/) com alvos de tamanho conhecido.
        """
        return clamp(observation.height_px / _FRAME_HEIGHT, 0.0, 1.0)



# ============================================================================
# ORIGEM: software/vision/huskylens/block_classifier.py
# ============================================================================
"""
BlockClassifier — classificador de blocos HuskyLens por ID semântico.

Padrão: Strategy + Registry
------------------------------
O BlockClassifier implementa o padrão Registry (Fowler, 2002): mantém um
dicionário {block_id → semantic_label} carregado de config/camera.yaml,
permitindo que o mapeamento de IDs seja alterado sem modificar o código.
Isso é essencial para a fase de calibração em competição: o operador pode
re-treinar a HuskyLens (novos IDs aprendidos) e atualizar apenas o YAML.
"""



class BlockClassifier:
    """
    Classifica HuskyLensBlock por ID aprendido em rótulo semântico.

    Configuração default (camera.yaml):
      1 → "victim_live"    (bola prateada)
      2 → "victim_dead"    (bola preta)
      3 → "obstacle"       (bloco de obstáculo)
      0 → "line"           (linha-guia em modo LINE_TRACKING)
    """

    _DEFAULT_LABELS: dict[int, str] = {
        0: "line",
        1: "victim_live",
        2: "victim_dead",
        3: "obstacle",
    }

    def __init__(self, id_labels: dict[int, str] | None = None) -> None:
        self._labels = id_labels if id_labels is not None else dict(self._DEFAULT_LABELS)

    def classify(self, block: HuskyLensBlock) -> str:
        """Retorna o rótulo semântico de um bloco. 'unknown' se ID não mapeado."""
        return self._labels.get(block.block_id, "unknown")

    def is_victim(self, block: HuskyLensBlock) -> bool:
        return self.classify(block) in ("victim_live", "victim_dead")

    def is_obstacle(self, block: HuskyLensBlock) -> bool:
        return self.classify(block) == "obstacle"

    def is_line(self, block: HuskyLensBlock) -> bool:
        return self.classify(block) == "line"

    def update_mapping(self, block_id: int, label: str) -> None:
        """Atualiza o mapeamento em tempo de execução (calibração de campo)."""
        self._labels[block_id] = label



# ============================================================================
# ORIGEM: software/vision/line_tracking/line_feature_detector.py
# ============================================================================
"""
software.vision.line_tracking — detecção de características da linha-guia.

Definição formal de estado de linha (LineState)
-------------------------------------------------
Um "estado de linha" é uma abstração simbólica da configuração geométrica
da trajetória observada pelo sistema de visão. Formalmente, é análogo ao
conceito de "modo de operação" em sistemas híbridos (van der Schaft &
Schumacher, 2000): cada estado possui dinâmica contínua interna (seguimento
de linha via PID) e transições discretas disparadas por eventos perceptivos.

A taxonomia adotada segue o regulamento OBR Nível 2:
  NOMINAL      — linha reta ou curvatura suave < limiar
  CURVE_LEFT   — curvatura pronunciada para a esquerda
  CURVE_RIGHT  — curvatura pronunciada para a direita
  GAP          — ausência de linha (passagem sobre lacuna)
  INTERSECTION — marcação verde / cruzamento de linhas
  DEAD_END     — beco sem saída (linha termina)
  RAMP         — detecção de transição altimétrica
  BUMP         — lombada (perturbação altimétrica pontual)
  SILVER_LINE  — faixa prateada (entrada da sala de resgate)
  RED_LINE     — faixa vermelha (término do percurso)
  LOST         — linha perdida por N ciclos consecutivos (estado de falha)

LineFeatureDetector — análise temporal por janela deslizante
-------------------------------------------------------------
A detecção de curvas usa regressão linear simples sobre a janela de
posições recentes: o coeficiente de inclinação (slope) da reta ajustada
aos últimos N valores indica a TENDÊNCIA de deslocamento da linha.

  Regressão Linear por Mínimos Quadrados (OLS):
    Dado o vetor de posições {y_0, y_1, ..., y_{N-1}} com índices de tempo
    {0, 1, ..., N-1}:

    β̂_1 = [Σ(i × y_i) − N × x̄ × ȳ] / [Σ(i²) − N × x̄²]

    onde x̄ = (N−1)/2 (média dos índices de tempo).

  Critério de curva: |β̂_1| > SLOPE_THRESHOLD
    β̂_1 < 0 → linha movendo-se para esquerda → CURVE_LEFT
    β̂_1 > 0 → linha movendo-se para direita  → CURVE_RIGHT

  A detecção de GAP usa um contador de frames consecutivos sem leitura
  válida. A detecção de INTERSECTION usa a largura (width_px) do bloco
  HuskyLens: linha muito larga → cruzamento/marcação verde.

  A abordagem de regressão linear (em vez de simples diferença de posições)
  é robusta a ruído de quantização: um único frame espúrio não altera a
  estimativa de tendência, enquanto seria suficiente para inverter o sinal
  de uma diferença simples.

Referências:
  van der Schaft, A. & Schumacher, H. (2000). An Introduction to Hybrid
  Dynamical Systems. Springer, cap. 1.
  Montgomery, D.C. et al. (2015). Introduction to Linear Regression Analysis.
  Wiley, 5ª ed., §2.2 (Simple Linear Regression).
"""

from collections import deque
from enum import Enum, auto


class LineState(Enum):
    """Estado semântico da linha-guia, derivado da análise perceptiva."""
    NOMINAL      = auto()
    CURVE_LEFT   = auto()
    CURVE_RIGHT  = auto()
    GAP          = auto()
    INTERSECTION = auto()
    DEAD_END     = auto()
    RAMP         = auto()
    BUMP         = auto()
    SILVER_LINE  = auto()
    RED_LINE     = auto()
    LOST         = auto()


class LineFeatureDetector:
    """
    Detecta características geométricas da linha-guia por análise temporal.

    Parâmetros de sintonia
    -----------------------
    slope_threshold:
      Inclinação mínima (unidades de posição/frame) para detectar curva.
      Para α = 0.1/frame e janela N=8: uma curva de 30° à 100 Hz produz
      slope ≈ 0.015/frame. Recomendado: 0.01 – 0.05.

    gap_threshold_frames:
      Frames consecutivos sem leitura antes de declarar GAP.
      A 100 Hz: 5 frames = 50 ms (tolerante a oclusões breves).

    intersection_width_px:
      Largura mínima do bloco HuskyLens (pixels) para detectar interseção.
      Faixa verde OBR: ~40 mm / distância de câmera ≈ 80–120 px.
    """

    __slots__ = (
        "_window", "_gap_counter", "_current_state",
        "_slope_threshold", "_gap_threshold",
        "_intersection_width_px", "_dead_end_slope_reversal",
    )

    def __init__(
        self,
        window_size: int = 8,
        slope_threshold: float = 0.02,
        gap_threshold_frames: int = 5,
        intersection_width_px: int = 100,
    ) -> None:
        self._window: deque[float] = deque(maxlen=window_size)
        self._gap_counter: int = 0
        self._current_state: LineState = LineState.NOMINAL
        self._slope_threshold = slope_threshold
        self._gap_threshold = gap_threshold_frames
        self._intersection_width_px = intersection_width_px

    # ------------------------------------------------------------------
    # API principal
    # ------------------------------------------------------------------

    def update(
        self,
        position: float | None,
        width_px: int | None = None,
    ) -> LineState:
        """
        Processa uma nova observação de posição e retorna o estado atualizado.

        Args:
            position: Posição normalizada da linha ∈ [−1.0, +1.0], ou None
                      se não detectada neste frame.
            width_px: Largura do bloco HuskyLens em pixels (para detecção
                      de interseção). None se não disponível.

        Returns:
            LineState atualizado com base na análise da janela temporal.
        """
        # --- GAP: ausência de linha ---
        if position is None:
            self._gap_counter += 1
            if self._gap_counter >= self._gap_threshold:
                self._current_state = LineState.GAP
            # Mantém estado anterior durante os primeiros frames de ausência
            return self._current_state

        # Linha detectada: zera contador de gap
        self._gap_counter = 0
        self._window.append(position)

        # --- INTERSECTION: linha larga ---
        if width_px is not None and width_px >= self._intersection_width_px:
            self._current_state = LineState.INTERSECTION
            return self._current_state

        # Janela insuficiente para análise de tendência
        if len(self._window) < 3:
            self._current_state = LineState.NOMINAL
            return self._current_state

        # --- CURVE: análise de slope via OLS ---
        slope = self._compute_ols_slope()

        if slope < -self._slope_threshold:
            self._current_state = LineState.CURVE_LEFT
        elif slope > self._slope_threshold:
            self._current_state = LineState.CURVE_RIGHT
        else:
            self._current_state = LineState.NOMINAL

        return self._current_state

    def force_state(self, state: LineState) -> None:
        """
        Força um estado específico (usado pela máquina de estados superior
        quando sensores externos — TCS34725 — detectam marcações coloridas).
        """
        self._current_state = state

    def reset(self) -> None:
        """Reinicia o detector após recovery ou mudança de contexto."""
        self._window.clear()
        self._gap_counter = 0
        self._current_state = LineState.NOMINAL

    @property
    def current_state(self) -> LineState:
        return self._current_state

    @property
    def gap_counter(self) -> int:
        """Frames consecutivos sem leitura válida."""
        return self._gap_counter

    # ------------------------------------------------------------------
    # Regressão linear OLS (mínimos quadrados ordinários)
    # ------------------------------------------------------------------

    def _compute_ols_slope(self) -> float:
        """
        Calcula o coeficiente angular β̂_1 da regressão linear simples
        sobre os valores da janela deslizante.

        Formulação matricial equivalente:
          X = [1 0; 1 1; ...; 1 N-1]  (design matrix)
          β̂ = (X^T X)^{-1} X^T y

        Versão escalar (mais eficiente para N pequeno):
          β̂_1 = [Σ(i·y_i) - N·x̄·ȳ] / [Σ(i²) - N·x̄²]
        """
        y = list(self._window)
        n = len(y)
        x_mean = (n - 1) / 2.0
        y_mean = sum(y) / n

        numerator   = sum(i * y[i] for i in range(n)) - n * x_mean * y_mean
        denominator = sum(i * i    for i in range(n)) - n * x_mean ** 2

        if abs(denominator) < 1e-10:
            return 0.0

        return numerator / denominator



# ============================================================================
# ORIGEM: software/vision/obstacle_detection/obstacle_classifier.py
# ============================================================================
"""
ObstacleClassifier — classificação multissensorial de obstáculos.

Fusão de evidências para classificação
-----------------------------------------
A classificação de obstáculos combina duas fontes de informação com
semântica complementar:

  VL53L0X (distância): detecta PRESENÇA e PROXIMIDADE do obstáculo
    → preciso em distância, cego a geometria

  HuskyLens (visão): detecta FORMA e TAMANHO do obstáculo
    → sensível a geometria, menos preciso em distância

A lógica de decisão segue uma árvore de decisão determinística
(Quinlan, 1986 — ID3) com os seguintes critérios de divisão:

  Nó raiz: distance_mm > NO_OBSTACLE_THRESHOLD?
    SIM → ObstacleType.NONE
    NÃO → bloco_visible?
      SIM → block_width > WALL_WIDTH?
        SIM → ObstacleType.WALL
        NÃO → distance_mm < RAMP_EDGE_DIST?
          SIM → ObstacleType.RAMP_EDGE
          NÃO → ObstacleType.BLOCK
      NÃO → ObstacleType.BLOCK (obstáculo transparente/não-aprendido)

Referência: Quinlan, J.R. (1986). Induction of Decision Trees.
Machine Learning, 1(1), 81–106.
"""



class ObstacleClassifier:
    """Classifica obstáculos combinando leitura ToF com dados visuais."""

    __slots__ = ("_no_obstacle_mm", "_wall_width_px", "_ramp_edge_mm")

    def __init__(
        self,
        no_obstacle_distance_mm: float = 200.0,
        wall_width_px: int = 200,
        ramp_edge_distance_mm: float = 40.0,
    ) -> None:
        self._no_obstacle_mm = no_obstacle_distance_mm
        self._wall_width_px  = wall_width_px
        self._ramp_edge_mm   = ramp_edge_distance_mm

    def classify(
        self,
        distance_mm: float,
        block_width_px: int | None = None,
    ) -> ObstacleType:
        """
        Classifica o obstáculo.

        Args:
            distance_mm:   Leitura do VL53L0X em milímetros.
            block_width_px: Largura do bloco HuskyLens associado ao obstáculo
                           (None se HuskyLens não detectou nada correspondente).

        Returns:
            ObstacleType classificado.
        """
        if distance_mm >= self._no_obstacle_mm:
            return ObstacleType.NONE

        if block_width_px is not None:
            if block_width_px >= self._wall_width_px:
                return ObstacleType.WALL

        if distance_mm <= self._ramp_edge_mm:
            return ObstacleType.RAMP_EDGE

        return ObstacleType.BLOCK

    def is_imminent(self, distance_mm: float, threshold_mm: float = 80.0) -> bool:
        """True se o obstáculo está a menos de ``threshold_mm`` (iminente)."""
        return distance_mm < threshold_mm



# ============================================================================
# ORIGEM: software/vision/victim_classification/victim_classifier.py
# ============================================================================
"""
VictimClassifier — classificação bimodal de vítimas (viva/morta).

Abordagem multimodal de classificação
----------------------------------------
A classificação é robusta quando suportada por múltiplas modalidades
sensoriais independentes. Para este projeto:

  Modalidade 1 — Visual (HuskyLens, block_id):
    Vantagem: rápida (15 Hz), identifica vítima à distância.
    Desvantagem: depende de treinamento bem feito e iluminação constante.

  Modalidade 2 — Colorimétrica (TCS34725, RGBC):
    Vantagem: direta (lê reflexão da superfície), não depende de treinamento.
    Desvantagem: requer proximidade física (< 5 cm), slower (10 Hz).

  Estratégia de fusão: AND-gating sequencial (confirmação)
    A confirmação via TCS34725 é exigida antes da captura física:
      1. HuskyLens detecta vítima candidata (modalidade 1)
      2. Robô se aproxima
      3. TCS34725 confirma o tipo (modalidade 2)
      4. Captura autorizada

    Esta sequência segue o paradigma detect-then-verify amplamente
    adotado em sistemas de visão de robôs industriais (Siegwart et al., 2011).
"""


_VICTIM_LIVE_ID = 1
_VICTIM_DEAD_ID = 2

# Limiares TCS34725 (configuráveis via calibração — vision_calibrator.py)
_SILVER_MIN_CLEAR   = 10_000
_BLACK_MAX_CLEAR    = 3_000
_NEUTRAL_MAX_RATIO  = 0.05    # máxima diferença r_ratio - g_ratio para "neutro/prateado"


class VictimClassifier:
    """
    Classifica o tipo de vítima por ID de bloco HuskyLens ou leitura TCS34725.
    """

    __slots__ = ("_silver_min_clear", "_black_max_clear", "_neutral_max_ratio")

    def __init__(
        self,
        silver_min_clear: int   = _SILVER_MIN_CLEAR,
        black_max_clear: int    = _BLACK_MAX_CLEAR,
        neutral_max_ratio: float= _NEUTRAL_MAX_RATIO,
    ) -> None:
        self._silver_min_clear  = silver_min_clear
        self._black_max_clear   = black_max_clear
        self._neutral_max_ratio = neutral_max_ratio

    def classify_by_block_id(self, block_id: int) -> VictimType:
        """
        Classifica pelo ID aprendido na HuskyLens.

        Raises:
            ValueError: Se o block_id não corresponde a nenhuma vítima conhecida.
        """
        if block_id == _VICTIM_LIVE_ID:
            return VictimType.LIVE
        if block_id == _VICTIM_DEAD_ID:
            return VictimType.DEAD
        raise ValueError(
            f"Block ID {block_id} não corresponde a vítima conhecida "
            f"(IDs esperados: {_VICTIM_LIVE_ID}=LIVE, {_VICTIM_DEAD_ID}=DEAD)"
        )

    def classify_by_color(self, reading: ColorReading) -> VictimType | None:
        """
        Classifica pelo espectro de refletância medido pelo TCS34725.

        Algoritmo:
          1. Clear baixo (< black_max_clear) → superfície escura → DEAD
          2. Clear alto + R ≈ G (diferença de razões < neutral_max_ratio)
             → superfície especular neutra → LIVE
          3. Caso ambíguo → None (requer nova amostragem ou avançar para IA)

        Returns:
            VictimType se classificação for segura, None se ambígua.
        """
        c = reading.clear
        if c == 0:
            return None

        if c < self._black_max_clear:
            return VictimType.DEAD

        r_ratio = reading.red   / c
        g_ratio = reading.green / c

        if c >= self._silver_min_clear and abs(r_ratio - g_ratio) < self._neutral_max_ratio:
            return VictimType.LIVE

        return None  # Classificação ambígua

    def classify_by_marker(self, marker: LineColorMarker) -> VictimType | None:
        """Classifica por marcação de cor detectada pelo TCS34725 Driver."""
        if marker == LineColorMarker.SILVER:
            return VictimType.LIVE
        if marker == LineColorMarker.BLACK:
            return VictimType.DEAD
        return None



# ============================================================================
# ORIGEM: software/vision/victim_detection/victim_detector.py
# ============================================================================
"""
software.vision.victim_detection — localização e identificação de vítimas.

Contexto regulamentar (OBR Resgate Nível 2)
---------------------------------------------
O regulamento OBR define dois tipos de vítima que o robô deve resgatar:
  - Vítimas vivas:  objetos prateados (esferas ou blocos de superfície especular)
  - Vítimas mortas: objetos pretos   (mesmo tamanho, superfície mate)

O sistema de detecção opera em DOIS estágios (Thrun et al., 2005):

  Estágio 1 — Detecção (VictimDetector):
    HuskyLens em modo OBJECT_RECOGNITION detecta vítimas por aparência
    visual. O detector produz candidatos com posição estimada no frame.
    Similaridade Jaccard (IoU) entre frames consecutivos é usada para
    suprimir detecções duplicadas da mesma vítima.

  Estágio 2 — Classificação (VictimClassifier):
    A classificação pode ser feita por:
      (a) ID do bloco HuskyLens (ID aprendido por cor/textura): confiável
          mas depende do treinamento prévio da câmera.
      (b) TCS34725: silver (Clear alto, R≈G≈B) → viva; black (Clear baixo)
          → morta. Mais robusto a variações de treinamento.

    A abordagem (b) via TCS34725 é preferida como "árbitro final" antes
    da captura, pois o sensor RGB lê a superfície da vítima diretamente
    sem depender do modelo visual aprendido.

Referência: Thrun, S., Burgard, W. & Fox, D. (2005). Probabilistic
Robotics. MIT Press, cap. 4 (robot perception).
"""

from typing import TYPE_CHECKING

# Import direto (não via TYPE_CHECKING): VictimClassifier é instanciada no __init__

# IDs de bloco HuskyLens para vítimas (configurados em camera.yaml)
_VICTIM_LIVE_ID = 1
_VICTIM_DEAD_ID = 2


class VictimDetector:
    """
    Detecta vítimas a partir de blocos HuskyLens no modo de reconhecimento.

    A supressão de duplicatas usa limiar de proximidade: dois blocos do
    mesmo ID com centros a menos de ``dedup_radius_px`` pixels são
    tratados como a mesma vítima.
    """

    __slots__ = ("_classifier", "_dedup_radius_px")

    def __init__(
        self,
        dedup_radius_px: int = 30,
    ) -> None:
        self._classifier = VictimClassifier()
        self._dedup_radius_px = dedup_radius_px

    def detect(self, blocks: list[HuskyLensBlock]) -> list[VictimRecord]:
        """
        Identifica blocos de vítimas e cria VictimRecord para cada uma.

        Args:
            blocks: Lista de HuskyLensBlock do frame atual.

        Returns:
            Lista de VictimRecord com status DETECTED.
        """
        victim_blocks = [
            b for b in blocks
            if b.block_id in (_VICTIM_LIVE_ID, _VICTIM_DEAD_ID)
        ]

        # Supressão de duplicatas por proximidade espacial
        unique_blocks = self._suppress_duplicates(victim_blocks)

        records: list[VictimRecord] = []
        ts = monotonic_timestamp_ms()
        for block in unique_blocks:
            victim_type = self._classifier.classify_by_block_id(block.block_id)
            records.append(VictimRecord(
                victim_id=generate_id("vt"),
                victim_type=victim_type,
                status=VictimStatus.DETECTED,
                detected_at_ms=ts,
            ))

        return records

    def _suppress_duplicates(self, blocks: list[HuskyLensBlock]) -> list[HuskyLensBlock]:
        """Remove blocos próximos do mesmo ID (mesma vítima vista duplamente)."""
        unique: list[HuskyLensBlock] = []
        for block in blocks:
            is_duplicate = any(
                b.block_id == block.block_id
                and abs(b.x_center - block.x_center) < self._dedup_radius_px
                and abs(b.y_center - block.y_center) < self._dedup_radius_px
                for b in unique
            )
            if not is_duplicate:
                unique.append(block)
        return unique



# ============================================================================
# ORIGEM: software/vision/rescue_room/room_detector.py
# ============================================================================
"""
RoomDetector — detecção de marcações de transição de percurso.

Semiótica das marcações da arena OBR (Resgate Nível 2)
-------------------------------------------------------
O regulamento OBR codifica eventos de transição de percurso em faixas
coloridas detectáveis pelo TCS34725. O mapeamento é biunívoco:

  Faixa prateada (SILVER) → Entrada da sala de resgate
    Ação: ativar modo de resgate (MAP_ROOM → FIND_VICTIMS)
    Sensor primário: TCS34725 (cor) + VL53L0X (confirmação de parada)

  Faixa preta (BLACK) → Saída da sala de resgate após depósito de vítimas
    Ação: retornar ao percurso principal (FOLLOW_EXIT)

  Faixa vermelha (RED) → Término do percurso (FINISH)
    Ação: parar o robô (STOP)

  Marcação verde (GREEN) → Interseção / cruzamento de linha
    Ação: decidir direção (configurável por mapa ou regra)

O RoomDetector fornece predicados booleanos independentes para cada
marcação. A decisão de qual ação tomar é responsabilidade da máquina
de estados (Fase 5) e do Decision Engine (Fase 8) — o RoomDetector
é puramente perceptivo (sem efeitos colaterais).

Princípio de Separação de Interesses (SoC):
  "Percepção decide O QUÊ está no campo visual; planejamento decide
  O QUE FAZER com isso." (Russell & Norvig, 2020, §2.3)

Referência: Russell, S. & Norvig, P. (2020). Artificial Intelligence:
A Modern Approach. 4ª ed., Pearson, cap. 2 (Intelligent Agents).
"""



class RoomDetector:
    """
    Detecta transições de percurso a partir de marcações coloridas.

    Stateless: todos os métodos são predicados puros sobre o argumento
    recebido — sem estado interno, sem efeitos colaterais.
    """

    __slots__ = ()

    def is_rescue_room_entry(self, marker: LineColorMarker) -> bool:
        """True se a faixa prateada indica entrada da sala de resgate."""
        return marker == LineColorMarker.SILVER

    def is_rescue_room_exit(self, marker: LineColorMarker) -> bool:
        """True se a faixa preta indica saída da sala de resgate."""
        return marker == LineColorMarker.BLACK

    def is_course_finish(self, marker: LineColorMarker) -> bool:
        """True se a faixa vermelha indica fim do percurso completo."""
        return marker == LineColorMarker.RED

    def is_intersection(self, marker: LineColorMarker) -> bool:
        """True se a marcação verde indica cruzamento ou bifurcação."""
        return marker == LineColorMarker.GREEN

    def classify_transition(self, marker: LineColorMarker) -> str:
        """
        Retorna string descritiva da transição detectada.

        Retorna:
            'rescue_entry', 'rescue_exit', 'finish', 'intersection', ou 'none'.
        """
        if marker == LineColorMarker.SILVER: return "rescue_entry"
        if marker == LineColorMarker.BLACK:  return "rescue_exit"
        if marker == LineColorMarker.RED:    return "finish"
        if marker == LineColorMarker.GREEN:  return "intersection"
        return "none"



# ============================================================================
# ORIGEM: software/vision/calibration/vision_calibrator.py
# ============================================================================
"""
VisionCalibrator — utilitários de calibração da camada de visão.

Calibração como processo de identificação paramétrica
-------------------------------------------------------
A calibração de visão é um problema de identificação paramétrica (Ljung,
1999): determinar os parâmetros do modelo {θ} que minimizam o erro entre
as saídas previstas e as saídas observadas em condições de referência.

No contexto deste projeto:
  θ_camera = {x_offset, scale_factor}  → calibração do centro óptico
  θ_color  = {silver_min_clear, black_max_clear, ...} → thresholds TCS34725
  θ_qtr8a  = {cal_min[8], cal_max[8]}  → calibração do array óptico

A calibração deve ser executada em ambiente de competição (mesmo piso,
mesma iluminação) e os parâmetros persistidos em config/*.yaml para
carregamento automático no boot seguinte.

Referência: Ljung, L. (1999). System Identification: Theory for the User.
Prentice-Hall, 2ª ed., cap. 4 (Parametric estimation).
"""



class VisionCalibrator:
    """Coleta amostras e computa parâmetros de calibração para a visão."""

    def calibrate_huskylens_offset(
        self,
        centered_blocks: list[HuskyLensBlock],
    ) -> float:
        """
        Calcula o desvio horizontal da câmera quando o robô está centrado na linha.

        O robô deve estar manualmente centralizado na linha. O offset retornado
        deve ser subtraído de ``x_center`` em todas as leituras subsequentes.

        Returns:
            Offset em pixels (x_center - 160 em média sobre as amostras).
        """
        if not centered_blocks:
            return 0.0
        offsets = [b.x_center - 160 for b in centered_blocks]
        return sum(offsets) / len(offsets)

    def calibrate_color_thresholds(
        self,
        silver_samples: list[ColorReading],
        black_samples: list[ColorReading],
    ) -> dict[str, float]:
        """
        Computa limiares ótimos para classificação de cor a partir de amostras.

        Usa o critério de máxima separação (análogo ao Linear Discriminant
        Analysis 1D): o limiar é colocado no ponto médio entre as médias
        das duas classes.

        Returns:
            Dicionário com chaves 'silver_min_clear' e 'black_max_clear'.
        """
        silver_clears = [s.clear for s in silver_samples] or [15_000]
        black_clears  = [s.clear for s in black_samples]  or [1_000]

        mean_silver = sum(silver_clears) / len(silver_clears)
        mean_black  = sum(black_clears)  / len(black_clears)
        midpoint    = (mean_silver + mean_black) / 2.0

        return {
            "silver_min_clear": midpoint * 1.1,   # 10% acima do ponto médio
            "black_max_clear":  midpoint * 0.9,   # 10% abaixo do ponto médio
        }



# ============================================================================
# ORIGEM: software/line_following/qtr8a/qtr_processor.py
# ============================================================================
"""
QTRProcessor — filtragem Kalman de posições QTR-8A recebidas via telemetria no Pi5.

Papel na hierarquia de controle
---------------------------------
O Pi Zero estima a posição da linha a partir do centroide ponderado dos
8 canais calibrados do QTR-8A (Fase 3). O resultado é transmitido ao Pi5
como TelemetryRecord(module='pid', metric='line_position', value=pos).

No Pi5, o QTRProcessor aplica um segundo estágio de filtragem — Kalman1D
— sobre essa série temporal recebida. A motivação é dupla:

  1. Ruído de transmissão UART: o overhead de serialização/deserialização
     JSON (Fase 1) introduz latência variável, tornando amostras consecutivas
     temporalmente irregulares. O Kalman1D é robusto a essa irregularidade
     pois opera em espaço de estados sem hipótese de Δt constante.

  2. Contexto deliberativo: o Pi5 acumula amostras em janela temporal mais
     longa que o Pi Zero (deliberativo a 20 Hz vs. reativo a 100 Hz), o que
     permite identificar deriva sistemática (bias) na estimativa — não
     detectável em janelas curtas.

Parâmetros de projeto (sintonia)
----------------------------------
  Q = 0.005: ruído de processo — taxa de variação da posição da linha.
    A linha se move a ~1 mm/frame × (velocidade_robô / velocidade_linha_px).
    Para v=300mm/s e escala 10px/mm: Δpos/ciclo ≈ 0.015 → Q ≈ 0.015² ≈ 0.0002.
    Usamos Q=0.005 (ordem de grandeza acima) para permitir tracking de curvas.

  R = 0.05: ruído de medição — variância da estimativa do Pi Zero.
    O QTR-8A tem resolução teórica de 1/(3500×2) ≈ 0.00014 em posição
    normalizada, mas a cadeia SPI-Pi Zero-UART-Pi5 adiciona ~±0.02 de jitter.
    Logo R ≈ 0.02² × 2 ≈ 0.001 seria ideal; usamos 0.05 (conservador) para
    maior suavização sem sacrificar responsividade em curvas.

Para ajuste fino: usar o tool/pid_tuner disponível em tools/ na Fase 9.
"""


class QTRProcessor:
    """
    Aplica Kalman1D escalar sobre a posição QTR-8A recebida do Pi Zero via telemetria.

    Ciclo de atualização: acionado a cada TelemetryRecord de linha_position
    recebido no Pi5 (~100 Hz máx, limitado pela largura de banda UART).
    """

    __slots__ = ("_kalman", "_last_value", "_update_count")

    def __init__(
        self,
        process_noise: float = 0.005,
        measurement_noise: float = 0.05,
        initial_estimate: float = 0.0,
    ) -> None:
        self._kalman = Kalman1D(
            process_noise=process_noise,
            measurement_noise=measurement_noise,
            initial_estimate=initial_estimate,
        )
        self._last_value: float | None = None
        self._update_count: int = 0

    def process(self, raw_position: float) -> float:
        """
        Filtra a posição raw recebida e retorna estimativa suavizada.

        Args:
            raw_position: Posição estimada pelo Pi Zero ∈ [-1.0, +1.0].

        Returns:
            Posição Kalman-filtrada, clampeada em [-1.0, +1.0].
        """
        filtered = clamp(self._kalman.update(raw_position), -1.0, 1.0)
        self._last_value = filtered
        self._update_count += 1
        return filtered

    def reset(self, value: float = 0.0) -> None:
        self._kalman.reset(value)
        self._last_value = None
        self._update_count = 0

    @property
    def estimate(self) -> float | None:
        return self._last_value

    @property
    def covariance(self) -> float:
        """Covariância Kalman atual — proxy de incerteza da estimativa."""
        return self._kalman.covariance

    @property
    def update_count(self) -> int:
        return self._update_count



# ============================================================================
# ORIGEM: software/line_following/fusion/sensor_fusion.py
# ============================================================================
"""
software.line_following.fusion.sensor_fusion
=============================================
Orquestração da fusão multissensorial no Pi5 para seguimento de linha.

Fundamentação: Teoria da Fusão de Informação (Hall & Llinas, 1997)
-------------------------------------------------------------------
A fusão sensorial tem como objetivo combinar informações de múltiplas
fontes para produzir uma representação do ambiente mais precisa, completa
e confiável do que qualquer fonte individual poderia oferecer. O modelo
JDL (Joint Directors of Laboratories) para fusão de dados — adotado como
padrão pelo Department of Defense americano — define quatro níveis:

  Nível 0 — Sub-objeto:    processamento de sinal bruto (Pi Zero, Fase 3)
  Nível 1 — Objeto:        estimativa de estado de entidades (este módulo)
  Nível 2 — Situação:      relações entre entidades (Decision Engine, Fase 8)
  Nível 3 — Impacto:       projeção de consequências (Mission Manager, Fase 8)

Este módulo implementa o Nível 1 do modelo JDL: combina as estimativas
de posição da linha de múltiplos sensores em uma única estimativa de
estado do robô em relação à linha-guia.

Arquitetura de fusão adotada: Filtro Complementar em cascata com Kalman
-------------------------------------------------------------------------
A sequência de processamento é:

  1. QTRProcessor (Kalman1D) suaviza posição QTR-8A:
       x̂_qtr = Kalman(z_qtr; Q=0.005, R=0.05)

  2. ComplementaryFilter funde x̂_qtr com HuskyLens:
       x̂_fused = α × x̂_qtr + (1-α) × z_hl   [α=0.85]

  3. FusedPerception agrega distância, marcação de cor e meta-informação:
       perception = FusedPerception(x̂_fused, distance_mm, marker, ...)

Esta sequência em cascata é equivalente a um Filtro de Kalman de
observação múltipla com covariâncias desiguais (Anderson & Moore, 1979,
§6.4), sem requerer a complexidade matricial do Kalman multi-dimensional.

Referências:
  Hall, D.L. & Llinas, J. (1997). An Introduction to Multisensor Data
  Fusion. Proc. IEEE, 85(1), 6–23.
  Anderson, B.D.O. & Moore, J.B. (1979). Optimal Filtering. Prentice-Hall.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING


@dataclass(frozen=True, slots=True)
class FusedPerception:
    """
    Saída consolidada do fusionador multissensorial para o Decision Engine.

    Invariante de uso: todos os consumidores do Decision Engine devem
    operar exclusivamente sobre FusedPerception — nunca sobre leituras
    sensoriais brutas. Esta invariante garante que a camada deliberativa
    (Fase 8) seja agnóstica à topologia de sensores do robô.
    """

    # --- Posição da linha ---
    line_position: float | None   # [-1.0, +1.0] normalizado; None se perdida
    line_confidence: float         # [0.0, 1.0] — certeza da estimativa
    fusion_source: str             # "fused" | "qtr_only" | "hl_only" | "lost"

    # --- Obstáculo ---
    obstacle_distance_mm: float    # leitura VL53L0X filtrada [mm]
    obstacle_imminent: bool        # distância < limiar de emergência

    # --- Marcação de cor ---
    color_marker: str              # "none"|"silver"|"black"|"red"|"green"

    # --- Meta-informação ---
    timestamp_ms: int = field(default_factory=monotonic_timestamp_ms)


class SensorFusionController:
    """
    Orquestra a fusão multissensorial Nível-1 (JDL) no Pi5 para linha.

    Parâmetros configuráveis:
        alpha (ComplementaryFilter): confiança no QTR-8A vs. HuskyLens.
        obstacle_threshold_mm:      distância abaixo da qual o obstáculo
                                    é considerado iminente para a FSM.
    """

    __slots__ = (
        "_qtr_proc", "_comp_filter",
        "_obstacle_threshold_mm", "_logger",
    )

    def __init__(
        self,
        qtr_processor: QTRProcessor | None = None,
        comp_filter: ComplementaryFilter | None = None,
        obstacle_threshold_mm: float = 80.0,
        logger: "ILogger | None" = None,
    ) -> None:
        # Criação com defaults se não injetados (facilita instanciação rápida)
        self._qtr_proc = qtr_processor or QTRProcessor()
        self._comp_filter = comp_filter or ComplementaryFilter(alpha=0.85)
        self._obstacle_threshold_mm = obstacle_threshold_mm
        self._logger = logger

    def fuse(
        self,
        qtr8a_position: float | None,
        huskylens_position: float | None,
        obstacle_distance_mm: float = 9999.0,
        color_marker: str = "none",
    ) -> FusedPerception:
        """
        Produz uma FusedPerception consolidada a partir das leituras sensoriais.

        Argumentos recebem os valores já normalizados e validados
        (conforme contratos dos drivers da Fase 3):
            qtr8a_position:    [-1.0, +1.0] ou None (linha perdida).
            huskylens_position:[-1.0, +1.0] ou None (sem detecção).
            obstacle_distance_mm: mm; 9999.0 = sem obstáculo.
            color_marker:      nome de LineColorMarker (ex: "silver").

        Returns:
            FusedPerception imutável para consumo pelo Decision Engine.
        """
        line_pos: float | None = None
        confidence: float = 0.0
        source: str = "lost"

        if qtr8a_position is not None:
            # Estágio 1: suavização Kalman da leitura QTR-8A
            filtered_qtr = self._qtr_proc.process(qtr8a_position)

            if huskylens_position is not None:
                # Estágio 2: fusão complementar com HuskyLens
                line_pos   = self._comp_filter.update(filtered_qtr, huskylens_position)
                source     = "fused"
                confidence = 1.0
            else:
                # Apenas QTR-8A disponível
                line_pos   = self._comp_filter.update(filtered_qtr, None)
                source     = "qtr_only"
                confidence = 0.85

        elif huskylens_position is not None:
            # Apenas HuskyLens disponível (QTR-8A falhou ou sem sinal)
            line_pos   = huskylens_position
            source     = "hl_only"
            confidence = 0.60

        return FusedPerception(
            line_position=line_pos,
            line_confidence=confidence,
            fusion_source=source,
            obstacle_distance_mm=obstacle_distance_mm,
            obstacle_imminent=(obstacle_distance_mm < self._obstacle_threshold_mm),
            color_marker=color_marker,
        )

    def reset(self) -> None:
        """Reinicia todos os filtros internos (ex.: após perda e reencontro de linha)."""
        self._qtr_proc.reset()
        self._comp_filter.reset()



# ============================================================================
# ORIGEM: software/line_following/pid/pid_tuner.py
# ============================================================================
"""
PIDTuner — gestão e ajuste adaptativo de ganhos PID do Pi Zero a partir do Pi5.

Controle Hierárquico de Ganhos (Mesarovic, Macko & Takahara, 1970)
-------------------------------------------------------------------
Na arquitetura de três camadas do projeto, a camada executiva (Pi5) tem
autoridade sobre os parâmetros da camada reativa (Pi Zero). O PIDTuner
materializa essa hierarquia: o Pi5 pode ajustar os ganhos Kp, Ki, Kd do
PIDController do Pi Zero sem interromper o laço de controle de 100 Hz.

O mecanismo é denominado "ajuste sem bump" (bumpless transfer), pois:
  1. O novo ganho é calculado no Pi5;
  2. Uma mensagem SET_PID_GAINS é enviada ao Pi Zero via UART;
  3. O PIDController do Pi Zero aplica os novos ganhos no próximo ciclo,
     sem resetar o integrador — evitando o "bump" de saída que ocorreria
     se os estados fossem zerados.

Presets de ganho por contexto de operação
------------------------------------------
  "nominal":  Kp=0.45, Ki=0.02, Kd=0.08 — seguimento de linha reta/curva suave
  "curva":    Kp=0.30, Ki=0.01, Kd=0.12 — curva acentuada: menos P, mais D
  "rampa":    Kp=0.55, Ki=0.03, Kd=0.05 — rampa: maior P para corrigir inclinação
  "recovery": Kp=0.60, Ki=0.00, Kd=0.00 — busca de linha: puramente proporcional

Referência: Mesarovic, M.D., Macko, D. & Takahara, Y. (1970). Theory of
Hierarchical Multilevel Systems. Academic Press.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

@dataclass(frozen=True, slots=True)
class PIDGains:
    """
    Conjunto imutável de ganhos PID.

    O uso de dataclass frozen=True garante que um preset registrado não
    possa ser acidentalmente mutado — importante para a auditabilidade
    do histórico de ajustes durante análise pós-competição.
    """
    kp: float
    ki: float
    kd: float

    def __post_init__(self) -> None:
        if any(v < 0.0 for v in (self.kp, self.ki, self.kd)):
            raise ValueError(
                f"Ganhos PID devem ser não-negativos: kp={self.kp}, ki={self.ki}, kd={self.kd}"
            )


class PIDTuner:
    """
    Gerencia presets de ganhos PID e fornece a interface de ajuste para o Pi5.

    Uso típico (Decision Engine, Fase 8):
        tuner = PIDTuner(PIDGains(0.45, 0.02, 0.08))
        tuner.add_preset("curva", PIDGains(0.30, 0.01, 0.12))
        # Ao entrar em CURVE_LEFT/RIGHT:
        gains = tuner.apply_preset("curva")
        bridge.send(build_pid_message(gains))
    """

    __slots__ = ("_current", "_presets", "_history", "_logger")

    # Presets padrão conforme os valores iniciais de config/pid.yaml
    DEFAULT_PRESETS: dict[str, PIDGains] = {
        "nominal":  PIDGains(kp=0.45, ki=0.02, kd=0.08),
        "curva":    PIDGains(kp=0.30, ki=0.01, kd=0.12),
        "rampa":    PIDGains(kp=0.55, ki=0.03, kd=0.05),
        "recovery": PIDGains(kp=0.60, ki=0.00, kd=0.00),
    }

    def __init__(
        self,
        default_gains: PIDGains | None = None,
        logger: "ILogger | None" = None,
    ) -> None:
        self._current = default_gains or self.DEFAULT_PRESETS["nominal"]
        self._presets: dict[str, PIDGains] = dict(self.DEFAULT_PRESETS)
        if default_gains:
            self._presets["default"] = default_gains
        self._history: list[tuple[str, PIDGains]] = []
        self._logger = logger

    def add_preset(self, name: str, gains: PIDGains) -> None:
        """Registra um preset nomeado. Sobrescreve se já existir."""
        self._presets[name] = gains

    def apply_preset(self, name: str) -> PIDGains:
        """
        Ativa o preset especificado como ganhos correntes.

        Returns:
            PIDGains ativos — pronto para serialização e envio ao Pi Zero.

        Raises:
            KeyError: Se o preset não for encontrado.
        """
        if name not in self._presets:
            raise KeyError(
                f"Preset PID '{name}' inexistente. Disponíveis: {sorted(self._presets)}"
            )
        gains = self._presets[name]
        self._history.append((name, self._current))  # audit trail
        self._current = gains
        if self._logger:
            self._logger.info(
                "Preset PID aplicado",
                preset=name,
                kp=gains.kp, ki=gains.ki, kd=gains.kd,
            )
        return gains

    def tune(self, kp: float, ki: float, kd: float) -> PIDGains:
        """Ajuste manual direto — salvo como preset 'manual' para rastreabilidade."""
        gains = PIDGains(kp=kp, ki=ki, kd=kd)
        self._history.append(("manual", self._current))
        self._presets["manual"] = gains
        self._current = gains
        return gains

    @property
    def current_gains(self) -> PIDGains:
        return self._current

    @property
    def presets(self) -> dict[str, PIDGains]:
        return dict(self._presets)

    @property
    def adjustment_history(self) -> list[tuple[str, PIDGains]]:
        """Histórico de ajustes para auditoria pós-competição."""
        return list(self._history)



# ============================================================================
# ORIGEM: software/line_following/recovery/recovery_strategy.py
# ============================================================================
"""
software.line_following.recovery.recovery_strategy
====================================================
Estratégia de recuperação quando a linha-guia é perdida.

Fundamentação: Busca Heurística em Espaço de Estados
------------------------------------------------------
A recuperação de linha é um problema de busca em espaço de estados onde:
  Estado:  posição/orientação do robô relativa à linha perdida (desconhecida)
  Ação:    RecoveryAction (SLOW_FORWARD, ROTATE_LEFT, ROTATE_RIGHT, SEARCH_SPIRAL)
  Objetivo:reencontrar a linha com o mínimo de tempo e distância percorrida

A estratégia adotada é uma busca heurística de Greedy Best-First Search
(GBFS) com heurística baseada na MEMÓRIA DE POSIÇÃO:

  h(estado) = distância estimada até a linha = |last_valid_position|

A heurística é admissível (nunca superestima) pois a distância real até
a linha é proporcional ao desvio lateral que estava sendo medido antes
da perda. Isso garante que a busca encontrará a linha no menor número
esperado de ciclos para o caso nominal.

Taxonomia de cenários de perda de linha
------------------------------------------
  Cenário A — GAP curto (lost_cycles ≤ max_gap_cycles):
    A linha foi interrompida por um gap físico (ranhura no piso, elevação
    leve). Ação: avançar lentamente mantendo direção (SLOW_FORWARD).
    Fundamentação: a dinâmica do robô irá cruzar o gap se este for < v×t.

  Cenário B — Desvio lateral (last_pos significativo + lost_cycles médio):
    O robô saiu lateralmente da linha. Ação: girar na direção da última
    posição conhecida (ROTATE_LEFT se last_pos < −threshold).
    Fundamentação: campo potencial artificial (Khatib, 1986) — o robô
    é atraído pela posição memorizada da linha.

  Cenário C — Perda severa (lost_cycles muito alto ou last_pos desconhecido):
    O robô não tem informação suficiente para dirigir a busca.
    Ação: SEARCH_SPIRAL — padrão de cobertura em espiral (LaValle, 2006).

  Cenário D — Tentativas esgotadas (attempts > max_attempts):
    A recuperação autônoma falhou. Ação: ABORT — sinalizar ao Decision
    Engine (FSM, Fase 5) que intervenção em nível superior é necessária.

Referências:
  Khatib, O. (1986). Real-Time Obstacle Avoidance for Manipulators and
  Mobile Robots. Int. J. Robotics Research, 5(1), 90–98.
  LaValle, S.M. (2006). Planning Algorithms. Cambridge University Press,
  cap. 7 (Coverage). Disponível: planning.cs.uiuc.edu.
  Russell, S. & Norvig, P. (2020). Artificial Intelligence: A Modern
  Approach, 4ª ed., Pearson, cap. 3 (Solving Problems by Searching).
"""

from enum import Enum, auto
from typing import TYPE_CHECKING

class RecoveryAction(Enum):
    """
    Ação de recuperação determinada pela estratégia.

    Cada ação é executada pelo ControlLoop do Pi Zero por um período
    configurável antes de uma nova avaliação da RecoveryStrategy.
    """
    SLOW_FORWARD  = auto()   # Cenário A: gap físico — avança devagar
    ROTATE_LEFT   = auto()   # Cenário B: linha à esquerda — gira esquerda
    ROTATE_RIGHT  = auto()   # Cenário B: linha à direita  — gira direita
    SEARCH_SPIRAL = auto()   # Cenário C: busca em espiral de cobertura
    ABORT         = auto()   # Cenário D: tentativas esgotadas


class RecoveryStrategy:
    """
    Determina a ação de recuperação ótima com base em memória de posição
    e contagem de ciclos consecutivos sem leitura de linha.

    Parâmetros de sintonia:
        max_gap_cycles:      Limiar A/B — ciclos toleráveis como "gap transponível".
                             A 100 Hz: 5 ciclos = 50 ms.
                             Distância máxima do gap ≈ v × 50ms = 300mm/s × 0.05s = 15 mm.
        max_attempts:        Tentativas máximas antes de ABORT. Cada tentativa
                             corresponde a um ciclo completo de busca sem sucesso.
        position_threshold:  Desvio mínimo |last_pos| para usar ROTATE vs. SLOW_FORWARD.
    """

    __slots__ = (
        "_max_gap_cycles", "_max_attempts",
        "_position_threshold", "_attempts",
        "_logger",
    )

    def __init__(
        self,
        max_gap_cycles: int = 5,
        max_attempts: int = 3,
        position_threshold: float = 0.30,
        logger: "ILogger | None" = None,
    ) -> None:
        self._max_gap_cycles     = max_gap_cycles
        self._max_attempts       = max_attempts
        self._position_threshold = position_threshold
        self._logger             = logger
        self._attempts: int      = 0

    def compute(
        self,
        last_position: float | None,
        lost_cycles: int,
    ) -> RecoveryAction:
        """
        Determina a ação de recuperação ótima segundo a heurística GBFS.

        Args:
            last_position: Última posição válida da linha ∈ [-1.0, +1.0],
                           ou None se nunca detectada ou estado desconhecido.
            lost_cycles:   Ciclos consecutivos sem leitura válida de linha.

        Returns:
            RecoveryAction que o ControlLoop deve executar.
        """
        # Cenário D: tentativas esgotadas → ABORT imediato
        if self._attempts >= self._max_attempts:
            if self._logger:
                self._logger.error(
                    "RecoveryStrategy: tentativas esgotadas → ABORT",
                    attempts=self._attempts, max=self._max_attempts,
                )
            return RecoveryAction.ABORT

        # Cenário C: perda severa (posição desconhecida ou perda muito prolongada)
        severe_loss = (last_position is None or lost_cycles > self._max_gap_cycles * 6)
        if severe_loss:
            self._attempts += 1
            if self._logger:
                self._logger.warning(
                    "RecoveryStrategy: perda severa → SEARCH_SPIRAL",
                    lost_cycles=lost_cycles, attempt=self._attempts,
                )
            return RecoveryAction.SEARCH_SPIRAL

        # Cenário A: gap curto → avançar lentamente sem girar
        if lost_cycles <= self._max_gap_cycles:
            return RecoveryAction.SLOW_FORWARD

        # Cenário B: perda moderada com posição conhecida → girar na direção da linha
        self._attempts += 1
        if self._logger:
            self._logger.info(
                "RecoveryStrategy: desvio lateral → rotação",
                last_position=round(last_position, 3),
                lost_cycles=lost_cycles, attempt=self._attempts,
            )

        if last_position < -self._position_threshold:
            return RecoveryAction.ROTATE_LEFT
        elif last_position > self._position_threshold:
            return RecoveryAction.ROTATE_RIGHT
        else:
            # Posição estava próxima do centro — pequena perda, avança devagar
            return RecoveryAction.SLOW_FORWARD

    def notify_line_found(self) -> None:
        """
        Informa que a linha foi reencontrada — reinicia contagem de tentativas.

        Deve ser chamado pela FSM (Fase 5) ao sair do estado de recovery,
        garantindo que a próxima perda tenha o número completo de tentativas.
        """
        if self._attempts > 0 and self._logger:
            self._logger.info(
                "RecoveryStrategy: linha reencontrada — tentativas reiniciadas",
                attempts_used=self._attempts,
            )
        self._attempts = 0

    @property
    def attempt_count(self) -> int:
        """Número de tentativas de recuperação no ciclo atual de perda."""
        return self._attempts

    @property
    def is_exhausted(self) -> bool:
        """True se todas as tentativas foram esgotadas (próximo compute → ABORT)."""
        return self._attempts >= self._max_attempts



# ============================================================================
# ORIGEM: software/state_machine/state_base.py
# ============================================================================
"""
software.state_machine.state_base
===================================
Contrato base para todos os estados da HFSM do robô.

Padrão de projeto: State (GoF, 1994) + Template Method (GoF, 1994)
--------------------------------------------------------------------
O padrão **State** encapsula o comportamento dependente de estado em
objetos de estado separados, eliminando a necessidade de condicionais
gigantes (switch/if-elif) no objeto contexto. Cada estado concreto sabe:
  - O que fazer ao ser **ativado** (on_enter): configurar hardware, publicar
    eventos de início de fase, ajustar parâmetros do PID.
  - Como **reagir a eventos** (on_event): inspecionar o evento e decidir
    se ocorre uma transição e para qual estado.
  - O que fazer ao ser **desativado** (on_exit): limpar recursos, publicar
    eventos de fim de fase, persistir diagnósticos.

O padrão **Template Method** é aplicado em ``on_enter()`` e ``on_exit()``:
  1. A implementação base (`AbstractState`) executa ações comuns (logging,
     telemetria, publicação de evento de mudança);
  2. O método ``_do_enter()`` / ``_do_exit()`` é um hook que subclasses
     sobrescrevem para adicionar comportamento específico do estado.

StateContext — Injeção de Dependências via Value Object
---------------------------------------------------------
``StateContext`` é um Value Object (Evans, 2003) que agrupa as dependências
compartilhadas por todos os estados: barramento, logger e telemetria.
A passagem de StateContext em vez de dependências individuais:
  1. Reduz a aridade dos construtores de estado (evita telescoping constructor);
  2. Permite adicionar novas dependências sem alterar as assinaturas de todos
     os estados existentes (Open/Closed Principle — SOLID);
  3. Facilita a criação de StateContext duplos em testes (real vs. stub).

Modelo Moore-Mealy Híbrido
----------------------------
A HFSM adotada é híbrida (Harel, 1987):
  - **Moore**: saídas são associadas aos estados (on_enter/on_exit executam
    ações independentes do evento que causou a transição);
  - **Mealy**: o método on_event recebe o evento disparador, permitindo que
    a ação de transição dependa tanto do estado quanto do evento.

Esta escolha reduz o número de estados necessários: em vez de criar
"FOLLOW_LINE_RECEIVED_SILVER" e "FOLLOW_LINE_RECEIVED_GREEN" como estados
separados, um único estado FOLLOW_LINE tem comportamento diferente conforme
o evento recebido (Mealy), mas a configuração de hardware ao entrar no
estado é sempre a mesma (Moore).

Referências:
  Gamma, E. et al. (1994). Design Patterns. Addison-Wesley, p. 305 (State).
  Harel, D. (1987). Statecharts: A Visual Formalism. Science of Computer
  Programming, 8(3), 231–274.
  Evans, E. (2003). Domain-Driven Design. Addison-Wesley, cap. 5 (Value Objects).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, TYPE_CHECKING


@dataclass(frozen=True)
class StateContext:
    """
    Value Object de contexto de execução compartilhado por todos os estados.

    Congelado (frozen=True) por design: estados não devem substituir as
    referências às dependências — apenas usá-las. Mutações nas dependências
    (ex.: trocar o logger) devem ser feitas externamente antes de criar o contexto.
    """
    bus:       "IMessageBus"
    logger:    "ILogger"
    telemetry: "TelemetryRecorder"


class AbstractState(ABC):
    """
    Classe base abstrata para todos os estados da Hierarchical State Machine.

    Ciclo de vida de um estado
    ---------------------------
    Ativo → on_enter() → [aguarda eventos] → on_event() → on_exit() → Inativo

    Invariante: ``on_event()`` nunca é chamado antes de ``on_enter()``
    nem após ``on_exit()``. O HSM garante esta invariante.
    """

    # ------------------------------------------------------------------
    # Interface obrigatória
    # ------------------------------------------------------------------

    @property
    @abstractmethod
    def state_id(self) -> RobotState:
        """Identificador único deste estado na HFSM global."""

    @abstractmethod
    def on_event(self, context: StateContext, event: Any) -> RobotState | None:
        """
        Reage a um evento do barramento.

        Args:
            context: Contexto de execução com bus, logger e telemetria.
            event:   Objeto de evento publicado no barramento (qualquer tipo).

        Returns:
            RobotState alvo se uma transição deve ocorrer; None para permanecer
            no estado atual (evento absorbido ou ignorado).
        """

    # ------------------------------------------------------------------
    # Hooks com implementação default (Template Method)
    # ------------------------------------------------------------------

    def on_enter(self, context: StateContext, previous: RobotState | None = None) -> None:
        """
        Ação de entrada: registra log, telemetria e invoca _do_enter().

        Subclasses devem sobrescrever ``_do_enter()``, não este método,
        para garantir que o logging de entrada sempre ocorra.
        """
        context.logger.info(
            f"→ {self.state_id.name}",
            previous_state=previous.name if previous else "None",
        )
        context.telemetry.record("hsm", "active_state", float(self.state_id.value))
        self._do_enter(context, previous)

    def on_exit(self, context: StateContext, next_state: RobotState) -> None:
        """
        Ação de saída: registra log e invoca _do_exit().
        """
        context.logger.debug(
            f"← {self.state_id.name}",
            next_state=next_state.name,
        )
        self._do_exit(context, next_state)

    # ------------------------------------------------------------------
    # Hooks para subclasses (Template Method hooks)
    # ------------------------------------------------------------------

    def _do_enter(self, context: StateContext, previous: RobotState | None) -> None:
        """Override para comportamento específico de entrada. Default: no-op."""

    def _do_exit(self, context: StateContext, next_state: RobotState) -> None:
        """Override para comportamento específico de saída. Default: no-op."""

    # ------------------------------------------------------------------
    # Utilitários compartilhados
    # ------------------------------------------------------------------

    def _publish_state_changed(
        self,
        context: StateContext,
        previous: RobotState | None,
    ) -> None:
        """Publica StateChangedEvent no barramento (chamado em on_enter)."""

        if previous is None:
            return
        event = StateChangedEvent(
            source=f"hsm.{self.state_id.name.lower()}",
            previous_state=previous,
            new_state=self.state_id,
        )
        context.bus.publish(Topics.STATE_CHANGE, event)



# ============================================================================
# ORIGEM: software/state_machine/state_machine_events.py
# ============================================================================
"""
Eventos específicos da máquina de estados hierárquica.

Distinção em relação aos eventos da Fase 0
--------------------------------------------
Os eventos da Fase 0 (software/shared/events/) modelam PERCEPÇÕES do mundo
físico (LineLostEvent, VictimDetectedEvent) ou condições de sistema
(WatchdogTriggeredEvent). Os eventos deste módulo modelam TRANSIÇÕES DE
MISSÃO — intenções operacionais que causam mudanças no ciclo de vida do
robô independentemente de percepções sensoriais:

  MissionStartEvent     → operador pressiona o botão START (ou Pi5 envia START)
  InitCompleteEvent     → rotina de inicialização de hardware finalizada com êxito
  SelfTestResultEvent   → resultado do SelfTest (Fase 2) disponível
  RescueCompleteEvent   → todos os resgate da sala foram concluídos

Fundamentação: Command Pattern (GoF, 1994)
-------------------------------------------
Os eventos de missão são análogos ao padrão Command: encapsulam uma
requisição (iniciar missão, concluir resgate) como objeto, permitindo:
  1. Enfileiramento no EventDispatcher (serialização via queue);
  2. Log de auditoria do histórico de decisões operacionais;
  3. Desacoplamento entre o emissor (botão físico, Pi5 via UART) e o
     receptor (máquina de estados), seguindo o princípio de Inversão de
     Dependência.
"""

from dataclasses import dataclass, field



@dataclass(frozen=True, slots=True)
class MissionStartEvent(Event):
    """Dispara a transição WAIT_START_BUTTON → FOLLOW_LINE."""
    source: str = "button_gpio"


@dataclass(frozen=True, slots=True)
class InitCompleteEvent(Event):
    """Dispara INITIALIZATION → SELF_TEST após inicialização de hardware."""
    source: str = "initialization"
    success: bool = True


@dataclass(frozen=True, slots=True)
class SelfTestResultEvent(Event):
    """Carrega o relatório do SelfTest para tomada de decisão de transição."""
    source: str = "self_test"
    all_passed: bool = True
    fail_count: int = 0
    failed_checks: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class RescueCompleteEvent(Event):
    """Dispara EXIT_ROOM → FOLLOW_EXIT após conclusão do resgate."""
    source: str = "rescue_manager"
    victims_rescued: int = 0
    victims_live: int = 0
    victims_dead: int = 0


@dataclass(frozen=True, slots=True)
class StopCommandEvent(Event):
    """Comando explícito de parada (FINISH → STOP)."""
    source: str = "mission_manager"
    reason: str = "missão concluída"


@dataclass(frozen=True, slots=True)
class VictimCapturedEvent(Event):
    """Garra concluiu a captura física de uma vítima."""
    source: str = "grabber_controller"
    victim_type: str = "live"


@dataclass(frozen=True, slots=True)
class DepositCompleteEvent(Event):
    """Vítima depositada com sucesso na área de resgate do percurso."""
    source: str = "rescue_manager"
    total_deposited: int = 0


@dataclass(frozen=True, slots=True)
class RoomMappedEvent(Event):
    """Mapeamento inicial da sala de resgate concluído."""
    source: str = "rescue_manager"
    area_m2: float = 0.0



# ============================================================================
# ORIGEM: software/state_machine/event_dispatcher.py
# ============================================================================
"""
EventDispatcher — despachador de eventos thread-safe para a HFSM.

Modelo de Ator aplicado à máquina de estados
----------------------------------------------
A máquina de estados é, por definição, um objeto **stateful** e
**não thread-safe** em sua forma mais simples: duas threads publicando
eventos simultaneamente poderiam corromper a variável ``_current_state``
ou executar dois ``on_enter()`` concorrentes, violando a invariante de
exclusividade de estado ativo.

A solução adotada é o **modelo de ator** (Hewitt, 1973): o EventDispatcher
age como uma "caixa de mensagens" do ator HSM. A regra fundamental é:

  → Qualquer thread pode PUBLICAR (enfileirar) um evento.
  → Apenas UMA thread (a thread interna do despachador) CONSOME e
    processa eventos, um de cada vez.

Esta serialização garante que os eventos sejam processados na ordem FIFO
de chegada sem necessidade de locks no HSM — o HSM é efetivamente
single-threaded do ponto de vista de eventos.

Backpressure e overrun
-----------------------
A fila tem capacidade configurável (default 256). Se a taxa de produção
de eventos exceder a capacidade de processamento:
  - ``put(event, block=False)`` levanta ``queue.Full`` → logged e descartado;
  - Isto previne bloqueio indefinido da thread publicadora (ex.: thread do
    ControlLoop a 100 Hz não pode ser bloqueada por um HSM lento).

O threshold de 256 é conservador: a taxa de eventos relevantes ao HSM
(mudanças de estado de linha, marcadores de cor, watchdog) é <<10 Hz,
enquanto a taxa de processamento do despachador é >>100 Hz.

Latência de processamento
--------------------------
O tempo entre enfileiramento e processamento é O(1) amortizado, dominado
pelo custo de context-switch da thread interna. Em Linux/ARM com SCHED_OTHER:
latência típica ≈ 0.5–2 ms, suficiente para a camada executiva do Pi5
(Decision Engine opera a 20 Hz, período = 50 ms).

Referências:
  Hewitt, C. (1973). A Universal Modular ACTOR Formalism for AI.
  IJCAI-73, pp. 235–245.
  Agha, G. (1986). Actors: A Model of Concurrent Computation in
  Distributed Systems. MIT Press.
"""

import queue
import threading
from typing import Any, TYPE_CHECKING

_SENTINEL = object()   # objeto sentinela para sinalizar shutdown


class EventDispatcher:
    """
    Fila de eventos com thread de processamento dedicada — modelo de ator.

    Ciclo de vida:
        dispatcher = EventDispatcher(hsm, logger, capacity=256)
        dispatcher.start()
        dispatcher.enqueue(some_event)   # pode ser chamado de qualquer thread
        dispatcher.stop()                # aguarda fila esvaziar e encerra thread
    """

    __slots__ = (
        "_hsm", "_logger", "_queue", "_thread",
        "_stop_event", "_processed", "_dropped",
    )

    def __init__(
        self,
        hsm: "RobotHSM",
        logger: "ILogger",
        capacity: int = 256,
    ) -> None:
        self._hsm     = hsm
        self._logger  = logger
        self._queue: queue.Queue[Any] = queue.Queue(maxsize=capacity)
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._processed: int = 0
        self._dropped:   int = 0

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Inicia a thread interna de processamento. Idempotente."""
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            daemon=True,
            name="HSM-EventDispatcher",
        )
        self._thread.start()
        self._logger.info("EventDispatcher iniciado", capacity=self._queue.maxsize)

    def stop(self, drain_timeout_s: float = 2.0) -> None:
        """
        Encerra o despachador de forma ordenada.

        Aguarda o esvaziamento da fila por ``drain_timeout_s`` antes de forçar
        o encerramento — garante que eventos já enfileirados sejam processados
        antes do shutdown.
        """
        self._queue.put(_SENTINEL)   # acordar a thread se estiver bloqueada
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=drain_timeout_s)
            self._thread = None
        self._logger.info(
            "EventDispatcher encerrado",
            processados=self._processed,
            descartados=self._dropped,
        )

    # ------------------------------------------------------------------
    # API de publicação (thread-safe)
    # ------------------------------------------------------------------

    def enqueue(self, event: Any) -> bool:
        """
        Enfileira um evento para processamento assíncrono.

        Thread-safe: pode ser chamado de qualquer thread.

        Args:
            event: Qualquer objeto de evento.

        Returns:
            True se enfileirado com sucesso; False se descartado por overrun.
        """
        try:
            self._queue.put_nowait(event)
            return True
        except queue.Full:
            self._dropped += 1
            self._logger.warning(
                "EventDispatcher: fila cheia — evento descartado",
                event_type=type(event).__name__,
                dropped_total=self._dropped,
            )
            return False

    # ------------------------------------------------------------------
    # Propriedades de diagnóstico
    # ------------------------------------------------------------------

    @property
    def processed_count(self) -> int:
        return self._processed

    @property
    def dropped_count(self) -> int:
        return self._dropped

    @property
    def queue_size(self) -> int:
        return self._queue.qsize()

    # ------------------------------------------------------------------
    # Thread interna
    # ------------------------------------------------------------------

    def _run(self) -> None:
        """Loop de processamento: extrai eventos da fila e despacha ao HSM."""
        while not self._stop_event.is_set():
            try:
                event = self._queue.get(timeout=0.05)
                if event is _SENTINEL:
                    break
                try:
                    self._hsm.handle_event(event)
                    self._processed += 1
                except Exception as exc:
                    self._logger.error(
                        "Exceção ao processar evento no HSM",
                        event_type=type(event).__name__,
                        erro=str(exc),
                    )
                finally:
                    self._queue.task_done()
            except queue.Empty:
                pass



# ============================================================================
# ORIGEM: software/state_machine/states/boot_state.py
# ============================================================================
"""Boot, InitializationState, SelfTestState, CalibrationState e WaitStartState."""
from typing import Any



class BootState(AbstractState):
    """
    Estado BOOT — primeiro estado após energização do sistema.

    Comportamento: ao ser ativado, verifica condições mínimas de boot e
    publica InitCompleteEvent automaticamente (o BOOT não requer interação
    externa — qualquer falha nesta fase é detectada pela inicialização
    de hardware no próximo estado).
    """

    @property
    def state_id(self) -> RobotState:
        return RobotState.BOOT

    def _do_enter(self, ctx: StateContext, previous: RobotState | None) -> None:
        ctx.logger.info("Sistema iniciado — aguardando inicialização")
        # Boot → Initialization é automático (nenhum evento externo necessário)
        # O HSM trata InitCompleteEvent publicado aqui como autoTransition
        ctx.bus.publish("hsm.internal", InitCompleteEvent(source="boot"))

    def on_event(self, ctx: StateContext, event: Any) -> RobotState | None:
        if isinstance(event, InitCompleteEvent):
            return RobotState.INITIALIZATION
        if isinstance(event, WatchdogTriggeredEvent):
            return RobotState.EMERGENCY_STOP
        return None


class InitializationState(AbstractState):
    """
    Estado INITIALIZATION — inicialização de todos os subsistemas.

    Aguarda InitCompleteEvent com success=True para avançar para SELF_TEST,
    ou WatchdogTriggeredEvent para escalar para EMERGENCY_STOP.
    """

    @property
    def state_id(self) -> RobotState:
        return RobotState.INITIALIZATION

    def _do_enter(self, ctx: StateContext, previous: RobotState | None) -> None:
        ctx.logger.info("Inicializando subsistemas (drivers, comunicação, watchdog)")

    def on_event(self, ctx: StateContext, event: Any) -> RobotState | None:
        if isinstance(event, InitCompleteEvent):
            if event.success:
                return RobotState.SELF_TEST
            else:
                ctx.logger.error("Falha na inicialização — abortando")
                return RobotState.EMERGENCY_STOP
        if isinstance(event, WatchdogTriggeredEvent):
            return RobotState.EMERGENCY_STOP
        return None


class SelfTestState(AbstractState):
    """
    Estado SELF_TEST — executa SelfTestOrchestrator (Fase 2) e avalia resultado.

    A transição é guardada pelo campo ``all_passed`` do SelfTestResultEvent:
      all_passed=True  → CALIBRATION
      all_passed=False → EMERGENCY_STOP (falha irrecuperável em software)
    """

    @property
    def state_id(self) -> RobotState:
        return RobotState.SELF_TEST

    def _do_enter(self, ctx: StateContext, previous: RobotState | None) -> None:
        ctx.logger.info("Self-test iniciado — aguardando resultado")
        self._publish_state_changed(ctx, previous)

    def on_event(self, ctx: StateContext, event: Any) -> RobotState | None:
        if isinstance(event, SelfTestResultEvent):
            if event.all_passed:
                ctx.logger.info("Self-test aprovado — avançando para CALIBRATION")
                return RobotState.CALIBRATION
            else:
                ctx.logger.critical(
                    "Self-test reprovado — EMERGENCY_STOP",
                    falhas=event.failed_checks, total=event.fail_count,
                )
                return RobotState.EMERGENCY_STOP
        if isinstance(event, WatchdogTriggeredEvent):
            return RobotState.EMERGENCY_STOP
        return None


class CalibrationState(AbstractState):
    """
    Estado CALIBRATION — executa calibração dos sensores físicos.

    Aguarda CalibrationCompletedEvent (Fase 2) com success=True.
    Em caso de falha, retorna a SELF_TEST para nova tentativa (até N vezes,
    controlado externamente pelo operador via re-energização).
    """

    @property
    def state_id(self) -> RobotState:
        return RobotState.CALIBRATION

    def _do_enter(self, ctx: StateContext, previous: RobotState | None) -> None:
        ctx.logger.info("Calibração de sensores iniciada (QTR-8A, TCS34725, HuskyLens)")
        self._publish_state_changed(ctx, previous)

    def on_event(self, ctx: StateContext, event: Any) -> RobotState | None:
        if isinstance(event, CalibrationCompletedEvent):
            if event.success:
                ctx.logger.info(f"Calibração de '{event.module}' concluída")
                return RobotState.WAIT_START_BUTTON
            else:
                ctx.logger.error(f"Falha na calibração de '{event.module}'")
                return RobotState.EMERGENCY_STOP
        if isinstance(event, WatchdogTriggeredEvent):
            return RobotState.EMERGENCY_STOP
        return None


class WaitStartButtonState(AbstractState):
    """
    Estado WAIT_START_BUTTON — robô calibrado aguarda sinal de início.

    Conforme o regulamento OBR: o robô deve permanecer parado após a
    calibração até que o operador pressione o botão físico de start.
    Implementado como receptor de MissionStartEvent (pode vir do GPIO
    ou de comando do Pi5 via UART — abstração via eventos).
    """

    @property
    def state_id(self) -> RobotState:
        return RobotState.WAIT_START_BUTTON

    def _do_enter(self, ctx: StateContext, previous: RobotState | None) -> None:
        ctx.logger.info(
            "Sistema calibrado e pronto — aguardando botão START",
            instrucao="Pressione o botão físico ou envie MissionStartEvent",
        )
        self._publish_state_changed(ctx, previous)

    def on_event(self, ctx: StateContext, event: Any) -> RobotState | None:
        if isinstance(event, MissionStartEvent):
            ctx.logger.info("Missão iniciada!", fonte=event.source)
            return RobotState.FOLLOW_LINE
        if isinstance(event, WatchdogTriggeredEvent):
            return RobotState.EMERGENCY_STOP
        return None



# ============================================================================
# ORIGEM: software/state_machine/states/follow_line_state.py
# ============================================================================
"""
FollowLineState — estado composto hierárquico para seguimento de linha.

Estado Composto na Semântica de Harel (1987)
----------------------------------------------
No formalismo de Statecharts (Harel, 1987), um **estado composto** (também
denominado estado OR) contém uma sub-máquina de estados que determina em
qual sub-estado o sistema está enquanto o estado pai está ativo. A hierarquia
provê dois benefícios fundamentais:

  1. **Abstração de transição**: qualquer transição que sai de FOLLOW_LINE
     (ex.: SILVER_LINE → ENTER_RESCUE) se aplica a TODOS os sub-estados
     automaticamente, sem precisar replicar a transição em cada sub-estado.
     Isso é o princípio de **herança comportamental** em statecharts.

  2. **Encapsulamento de sub-comportamento**: o Decision Engine (Fase 8)
     não precisa saber se o robô está em CURVE_LEFT ou GAP dentro de
     FOLLOW_LINE — só precisa saber que está em FOLLOW_LINE. Os sub-estados
     são detalhes de implementação da camada executiva.

Diagrama de sub-estados do FollowLineState
-------------------------------------------

                    ┌──────────── FOLLOW_LINE ────────────────┐
                    │                                          │
                    │  ┌─────────┐    CURVE_EVENT             │
                    │  │ NOMINAL │──────────────────┐         │
                    │  └────┬────┘                  ▼         │
                    │       │                 ┌─────────────┐ │
                    │       │   NOMINAL_EVENT │ CURVE_L/R   │ │
                    │       │◄───────────────-└─────────────┘ │
                    │       │                                  │──SILVER→ ENTER_RESCUE
                    │       │   GAP_EVENT    ┌─────────┐      │──RED   → FINISH
                    │       ├───────────────►│   GAP   │      │──WDOG  → EMERGENCY
                    │       │   NOMINAL_EVENT└────┬────┘      │
                    │       │◄───────────────────-│           │
                    │       │  INTERSECT_EVENT     │           │
                    │       ├──────────────►┌──────────────┐  │
                    │       │               │ INTERSECTION  │  │
                    │       │◄──────────────└──────────────┘  │
                    │       │  OBSTACLE_EVENT                   │
                    │       ├──────────────►┌──────────┐       │
                    │                       │ OBSTACLE  │       │
                    │                       └──────────┘       │
                    └──────────────────────────────────────────┘

Prioridade de eventos
----------------------
A ordem de verificação dos eventos segue prioridade de segurança:
  1. WatchdogTriggeredEvent  → EMERGENCY_STOP (máxima prioridade)
  2. ColorMarkerDetectedEvent:
     - SILVER → ENTER_RESCUE
     - RED    → FINISH
     - GREEN  → sub-estado INTERSECTION
  3. ObstacleDetectedEvent  → sub-estado OBSTACLE
  4. LineLostEvent          → sub-estado GAP
  5. StateChangedEvent com LineState → atualização de sub-estado

Esta ordem implementa o conceito de **preempção de evento** em statecharts:
eventos de maior prioridade interrompem o processamento normal da sub-FSM.
"""

from typing import Any



# Mapeamento: LineState → FollowLineSubState
_LINE_STATE_TO_SUB: dict[LineState, FollowLineSubState] = {
    LineState.NOMINAL:      FollowLineSubState.NOMINAL,
    LineState.CURVE_LEFT:   FollowLineSubState.CURVE,
    LineState.CURVE_RIGHT:  FollowLineSubState.CURVE,
    LineState.GAP:          FollowLineSubState.GAP,
    LineState.RAMP:         FollowLineSubState.RAMP,
    LineState.BUMP:         FollowLineSubState.BUMP,
    LineState.INTERSECTION: FollowLineSubState.INTERSECTION,
    LineState.DEAD_END:     FollowLineSubState.DEAD_END,
}


class FollowLineState(AbstractState):
    """
    Estado composto FOLLOW_LINE com sub-FSM interna.

    Responsabilidades:
      1. Atualizar o sub-estado ativo conforme eventos de percepção.
      2. Detectar e disparar transições de escape para o nível superior
         (ENTER_RESCUE, FINISH, EMERGENCY_STOP).
      3. Publicar sub-estado no barramento para consumo pelo Decision Engine.
    """

    __slots__ = ("_sub_state",)

    def __init__(self) -> None:
        self._sub_state: FollowLineSubState = FollowLineSubState.NOMINAL

    @property
    def state_id(self) -> RobotState:
        return RobotState.FOLLOW_LINE

    @property
    def sub_state(self) -> FollowLineSubState:
        return self._sub_state

    def _do_enter(self, ctx: StateContext, previous: RobotState | None) -> None:
        self._sub_state = FollowLineSubState.NOMINAL
        self._publish_state_changed(ctx, previous)
        ctx.logger.info("Seguimento de linha ativo", sub_estado=self._sub_state.name)
        ctx.telemetry.record("hsm", "follow_line_sub_state", float(self._sub_state.value))

    def _do_exit(self, ctx: StateContext, next_state: RobotState) -> None:
        ctx.logger.info(
            "Saindo de FOLLOW_LINE",
            sub_estado_final=self._sub_state.name,
            proximo=next_state.name,
        )

    def on_event(self, ctx: StateContext, event: Any) -> RobotState | None:
        # --- Prioridade 1: Segurança — watchdog suprime tudo ---
        if isinstance(event, WatchdogTriggeredEvent):
            ctx.logger.critical("FOLLOW_LINE: watchdog → EMERGENCY_STOP")
            return RobotState.EMERGENCY_STOP

        # --- Prioridade 2: Transições de escape do nível superior ---
        if isinstance(event, ColorMarkerDetectedEvent):
            return self._handle_color_marker(ctx, event)

        # --- Prioridade 3: Obstáculo iminente ---
        if isinstance(event, ObstacleDetectedEvent):
            self._set_sub(ctx, FollowLineSubState.OBSTACLE)
            return None

        # --- Prioridade 4: Perda de linha ---
        if isinstance(event, LineLostEvent):
            self._set_sub(ctx, FollowLineSubState.GAP)
            return None

        # --- Prioridade 5: Atualização de sub-estado por LineState ---
        if hasattr(event, "line_state") and isinstance(event.line_state, LineState):
            new_sub = _LINE_STATE_TO_SUB.get(event.line_state)
            if new_sub and new_sub != self._sub_state:
                self._set_sub(ctx, new_sub)
            return None

        return None

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _handle_color_marker(
        self,
        ctx: StateContext,
        event: ColorMarkerDetectedEvent,
    ) -> RobotState | None:
        """Despacha marcações de cor para as transições de escape corretas."""
        m = event.marker
        if m == LineColorMarker.SILVER:
            ctx.logger.info("Faixa PRATEADA detectada → ENTER_RESCUE")
            self._set_sub(ctx, FollowLineSubState.SILVER_LINE)
            return RobotState.ENTER_RESCUE

        if m == LineColorMarker.RED:
            ctx.logger.info("Faixa VERMELHA detectada → FINISH")
            self._set_sub(ctx, FollowLineSubState.RED_LINE)
            return RobotState.FINISH

        if m == LineColorMarker.GREEN:
            self._set_sub(ctx, FollowLineSubState.INTERSECTION)

        return None

    def _set_sub(self, ctx: StateContext, new_sub: FollowLineSubState) -> None:
        """Atualiza o sub-estado com logging e telemetria."""
        if new_sub == self._sub_state:
            return
        ctx.logger.debug(
            "Sub-estado FOLLOW_LINE",
            de=self._sub_state.name, para=new_sub.name,
        )
        self._sub_state = new_sub
        ctx.telemetry.record("hsm", "follow_line_sub_state", float(new_sub.value))
        ctx.bus.publish(Topics.STATE_CHANGE, {
            "type": "sub_state_change",
            "parent": "FOLLOW_LINE",
            "sub_state": new_sub.name,
        })



# ============================================================================
# ORIGEM: software/state_machine/states/enter_rescue_state.py
# ============================================================================
"""
EnterRescueState — estado composto hierárquico para a missão de resgate.

Sequência de resgate (RescueSubState como sub-FSM)
---------------------------------------------------
A missão de resgate é modelada como uma **sub-máquina de estados sequencial
AND-decomposed** (Harel, 1987, §3.3): cada sub-estado deve ser completado em
ordem, sem paralelismo. A sequência canônica é:

  MAP_ROOM  → mapeamento inicial da geometria da sala (navegação exploratória)
     ↓ (RoomMappedEvent)
  FIND_VICTIMS → varredura visual com HuskyLens em modo OBJECT_RECOGNITION
     ↓ (VictimDetectedEvent)
  PICK_VICTIM → aproximação, alinhamento e captura física (GrabberController)
     ↓ (VictimCapturedEvent)
  STORE_VICTIM → armazenamento no compartimento correto (vivo/morto)
     ↓ (automático após armazenamento)
  FIND_NEXT → verifica se há mais vítimas no mapa
     ↓ (VictimDetectedEvent → PICK_VICTIM)
     ↓ (sem vítimas → DEPOSIT)
  DEPOSIT → leva vítimas armazenadas à área de depósito e as libera
     ↓ (DepositCompleteEvent)
  EXIT_ROOM → navega até a faixa preta de saída da sala
     ↓ (ColorMarkerDetectedEvent.BLACK → RescueCompleteEvent → FOLLOW_EXIT)

Tratamento de invariante de capacidade de armazenamento
--------------------------------------------------------
O robô possui dois compartimentos de capacidade limitada (Phase 0:
robot.yaml, storage_compartments.*.capacity). O FIND_NEXT verifica:
  - Se compartimentos estão cheios → forçar transição para DEPOSIT
  - Se há mais vítimas e há espaço → continuar para PICK_VICTIM
Esta lógica é implementada em software/rescue/ (Fase 7) e comunicada
via eventos ao HSM, mantendo o HFSM agnóstico à lógica de negócio.

Escapamento de emergência
--------------------------
WatchdogTriggeredEvent causa transição imediata para EMERGENCY_STOP a
partir de QUALQUER sub-estado — o mecanismo de preempção hierárquica
garante que a segurança nunca seja comprometida, independente do ponto
da sequência de resgate em que o robô se encontre.

Referências:
  Harel, D. (1987). Statecharts: A Visual Formalism for Complex Systems.
  Science of Computer Programming, 8(3), 231–274. §3.3 (AND-decomposition).
  Thrun, S., Burgard, W. & Fox, D. (2005). Probabilistic Robotics.
  MIT Press, cap. 4 (Robot Perception in Rescue).
"""

from typing import Any



class EnterRescueState(AbstractState):
    """
    Estado composto ENTER_RESCUE — sequência completa de missão de resgate.

    Mantém contadores de vítimas detectadas, capturadas e depositadas
    para geração de relatório de missão ao sair (on_exit).
    """

    __slots__ = (
        "_sub_state", "_victims_detected",
        "_victims_captured", "_victims_deposited",
    )

    def __init__(self) -> None:
        self._sub_state:        RescueSubState = RescueSubState.MAP_ROOM
        self._victims_detected: int = 0
        self._victims_captured: int = 0
        self._victims_deposited: int = 0

    @property
    def state_id(self) -> RobotState:
        return RobotState.ENTER_RESCUE

    @property
    def sub_state(self) -> RescueSubState:
        return self._sub_state

    def _do_enter(self, ctx: StateContext, previous: RobotState | None) -> None:
        # Reinicia contadores a cada entrada na sala de resgate
        self._sub_state        = RescueSubState.MAP_ROOM
        self._victims_detected = 0
        self._victims_captured = 0
        self._victims_deposited = 0
        self._publish_state_changed(ctx, previous)
        ctx.logger.info(
            "Sala de resgate ativada — iniciando MAP_ROOM",
            sub_estado=self._sub_state.name,
        )
        self._publish_sub_state(ctx)

    def _do_exit(self, ctx: StateContext, next_state: RobotState) -> None:
        ctx.logger.info(
            "Saindo de ENTER_RESCUE",
            sub_estado_final=self._sub_state.name,
            vítimas_detectadas=self._victims_detected,
            vítimas_capturadas=self._victims_captured,
            vítimas_depositadas=self._victims_deposited,
            próximo=next_state.name,
        )
        ctx.telemetry.record("rescue", "victims_detected",  float(self._victims_detected))
        ctx.telemetry.record("rescue", "victims_captured",  float(self._victims_captured))
        ctx.telemetry.record("rescue", "victims_deposited", float(self._victims_deposited))

    def on_event(self, ctx: StateContext, event: Any) -> RobotState | None:
        # --- Prioridade 1: Segurança absoluta ---
        if isinstance(event, WatchdogTriggeredEvent):
            ctx.logger.critical("ENTER_RESCUE: watchdog → EMERGENCY_STOP")
            return RobotState.EMERGENCY_STOP

        # --- Prioridade 2: Conclusão do resgate → escapamento ---
        if isinstance(event, RescueCompleteEvent):
            ctx.logger.info(
                "Resgate concluído",
                resgatadas=event.victims_rescued,
                vivas=event.victims_live,
                mortas=event.victims_dead,
            )
            return RobotState.FOLLOW_EXIT

        # --- Prioridade 3: Faixa preta de saída detectada ---
        if isinstance(event, ColorMarkerDetectedEvent):
            if event.marker == LineColorMarker.BLACK:
                if self._sub_state == RescueSubState.EXIT_ROOM:
                    ctx.logger.info("Faixa preta de saída confirmada")
                    return RobotState.FOLLOW_EXIT

        # --- Prioridade 4: Eventos sequenciais da missão ---
        return self._dispatch_sequence(ctx, event)

    # ------------------------------------------------------------------
    # Sub-FSM sequencial
    # ------------------------------------------------------------------

    def _dispatch_sequence(self, ctx: StateContext, event: Any) -> RobotState | None:
        """Avança a sub-FSM conforme os eventos de missão."""

        if self._sub_state == RescueSubState.MAP_ROOM:
            if isinstance(event, RoomMappedEvent):
                self._set_sub(ctx, RescueSubState.FIND_VICTIMS)

        elif self._sub_state == RescueSubState.FIND_VICTIMS:
            if isinstance(event, VictimDetectedEvent):
                self._victims_detected += 1
                ctx.logger.info(
                    "Vítima detectada",
                    tipo=event.victim_type.name,
                    total=self._victims_detected,
                )
                self._set_sub(ctx, RescueSubState.PICK_VICTIM)

        elif self._sub_state == RescueSubState.PICK_VICTIM:
            if isinstance(event, VictimCapturedEvent):
                self._victims_captured += 1
                ctx.logger.info(
                    "Vítima capturada",
                    tipo=event.victim_type,
                    total=self._victims_captured,
                )
                self._set_sub(ctx, RescueSubState.STORE_VICTIM)

        elif self._sub_state == RescueSubState.STORE_VICTIM:
            # Após armazenamento: decisão de continuar ou depositar
            # Aqui o Decision Engine (Fase 8) injetará a lógica de capacidade.
            # Placeholder: sempre busca mais vítimas após armazenar.
            self._set_sub(ctx, RescueSubState.FIND_NEXT)

        elif self._sub_state == RescueSubState.FIND_NEXT:
            if isinstance(event, VictimDetectedEvent):
                self._victims_detected += 1
                self._set_sub(ctx, RescueSubState.PICK_VICTIM)
            elif isinstance(event, DepositCompleteEvent):
                # Comando de depósito recebido (sem mais vítimas ou capacidade cheia)
                self._set_sub(ctx, RescueSubState.DEPOSIT)

        elif self._sub_state == RescueSubState.DEPOSIT:
            if isinstance(event, DepositCompleteEvent):
                self._victims_deposited += event.total_deposited
                self._set_sub(ctx, RescueSubState.EXIT_ROOM)

        return None  # Nenhuma transição de nível superior

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _set_sub(self, ctx: StateContext, new_sub: RescueSubState) -> None:
        """Atualiza sub-estado com log, telemetria e publicação no barramento."""
        if new_sub == self._sub_state:
            return
        ctx.logger.info(
            "Sub-estado ENTER_RESCUE",
            de=self._sub_state.name, para=new_sub.name,
        )
        self._sub_state = new_sub
        ctx.telemetry.record("rescue", "rescue_sub_state", float(new_sub.value))
        self._publish_sub_state(ctx)

    def _publish_sub_state(self, ctx: StateContext) -> None:
        ctx.bus.publish(Topics.STATE_CHANGE, {
            "type": "sub_state_change",
            "parent": "ENTER_RESCUE",
            "sub_state": self._sub_state.name,
        })



# ============================================================================
# ORIGEM: software/state_machine/states/terminal_states.py
# ============================================================================
"""
Estados terminais e de saída: FollowExit, Finish, Stop e EmergencyStop.

Classificação de estados terminais
-------------------------------------
Na teoria de autômatos (Hopcroft, Motwani & Ullman, 2006), estados terminais
(também denominados estados de aceitação) são estados dos quais nenhuma
transição é esperada em condição normal de operação. Na HFSM do robô, há dois
tipos de estado terminal:

  1. **Estado terminal normal** (STOP): atingido após conclusão bem-sucedida
     da missão. O sistema permanece em STOP indefinidamente até
     re-energização ou reinicialização.

  2. **Estado terminal de falha** (EMERGENCY_STOP): atingido por qualquer
     condição de segurança não satisfeita. Diferente de STOP, o sistema
     executa ativamente ações de fail-safe (parar motores, publicar eventos
     de emergência) ao entrar neste estado.

Semântica de saída dos estados
--------------------------------
  FOLLOW_EXIT: estado transitório — retorno ao percurso principal após
    o resgate. A linha preta de saída da sala já foi cruzada; o robô está
    agora no percurso principal, seguindo em direção ao FINISH.

  FINISH: estado transitório — percurso completo. O robô aguarda o sinal
    de parada definitiva (StopCommandEvent ou timeout configúravel).

  STOP: estado absorvente — motores parados, missão encerrada.

  EMERGENCY_STOP: estado absorvente de segurança — motores parados,
    watchdog desarmado, razão de falha registrada permanentemente.

Referências:
  Hopcroft, J.E., Motwani, R. & Ullman, J.D. (2006). Introduction to
  Automata Theory, Languages, and Computation. 3ª ed. Pearson, cap. 2.
  Laprie, J.C. (1992). Dependability: Basic Concepts and Terminology.
  Springer. (estados de falha e recuperação em sistemas dependáveis).
"""

from typing import Any



class FollowExitState(AbstractState):
    """
    Estado FOLLOW_EXIT — retorno ao percurso principal após o resgate.

    O robô re-ingressa na linha-guia principal e navega até o
    sinal de término (faixa vermelha). Comportamento operacionalmente
    idêntico ao FOLLOW_LINE, porém semanticamente distintos: a máquina
    de estados de nível superior sabe que o resgate foi concluído e o
    Decision Engine pode tomar decisões diferentes (ex.: ignorar faixa
    prateada de uma segunda sala de resgate, se houver).
    """

    @property
    def state_id(self) -> RobotState:
        return RobotState.FOLLOW_EXIT

    def _do_enter(self, ctx: StateContext, previous: RobotState | None) -> None:
        self._publish_state_changed(ctx, previous)
        ctx.logger.info("FOLLOW_EXIT: retornando ao percurso principal")

    def on_event(self, ctx: StateContext, event: Any) -> RobotState | None:
        if isinstance(event, WatchdogTriggeredEvent):
            return RobotState.EMERGENCY_STOP

        if isinstance(event, ColorMarkerDetectedEvent):
            if event.marker == LineColorMarker.RED:
                ctx.logger.info("Faixa vermelha detectada em FOLLOW_EXIT → FINISH")
                return RobotState.FINISH

        return None


class FinishState(AbstractState):
    """
    Estado FINISH — missão concluída, aguardando parada definitiva.

    Publica relatório final de missão (telemetria) e aguarda StopCommandEvent.
    O Decision Engine (Fase 8) é responsável por emitir o StopCommandEvent
    após registrar os dados finais de telemetria.
    """

    @property
    def state_id(self) -> RobotState:
        return RobotState.FINISH

    def _do_enter(self, ctx: StateContext, previous: RobotState | None) -> None:
        self._publish_state_changed(ctx, previous)
        ctx.logger.info("FINISH: missão concluída — aguardando STOP")
        # Publica evento de conclusão de missão para o Decision Engine
        ctx.bus.publish(Topics.MISSION_START, {
            "type": "mission_complete",
            "state": "FINISH",
        })

    def on_event(self, ctx: StateContext, event: Any) -> RobotState | None:
        if isinstance(event, WatchdogTriggeredEvent):
            return RobotState.EMERGENCY_STOP

        if isinstance(event, StopCommandEvent):
            ctx.logger.info(f"FINISH: parando → {event.reason}")
            return RobotState.STOP

        return None


class StopState(AbstractState):
    """
    Estado STOP — estado absorvente de encerramento normal da missão.

    Estado final: nenhuma transição de saída é definida.
    O sistema permanece em STOP até re-energização.
    """

    @property
    def state_id(self) -> RobotState:
        return RobotState.STOP

    def _do_enter(self, ctx: StateContext, previous: RobotState | None) -> None:
        self._publish_state_changed(ctx, previous)
        ctx.logger.info("STOP: sistema parado — missão encerrada com sucesso")
        ctx.bus.publish(Topics.EMERGENCY_STOP, {
            "type": "normal_stop",
            "reason": "missão concluída",
        })

    def on_event(self, ctx: StateContext, event: Any) -> RobotState | None:
        # Estado absorvente: nenhuma transição de saída
        return None


class EmergencyStopState(AbstractState):
    """
    Estado EMERGENCY_STOP — estado absorvente de falha crítica (fail-safe).

    Implementa a semântica de **fail-safe state** (Laprie, 1992): ao entrar
    neste estado, o sistema executa imediatamente as ações de segurança
    mínimas (parar motores, publicar emergência) e permanece nele
    indefinidamente até intervenção física (re-energização).

    Distinção de STOP:
      STOP         = encerramento planejado, missão completa
      EMERGENCY_STOP = encerramento não planejado, causa raiz registrada

    A separação é importante para análise pós-competição: o log_viewer
    pode filtrar por estado terminal para identificar tentativas abortadas.
    """

    __slots__ = ("_triggered_count",)

    def __init__(self) -> None:
        self._triggered_count: int = 0

    @property
    def state_id(self) -> RobotState:
        return RobotState.EMERGENCY_STOP

    def _do_enter(self, ctx: StateContext, previous: RobotState | None) -> None:
        self._triggered_count += 1
        self._publish_state_changed(ctx, previous)
        ctx.logger.critical(
            "EMERGENCY_STOP ativado",
            estado_anterior=previous.name if previous else "None",
            ativacoes_total=self._triggered_count,
        )
        # Publica em Topics.EMERGENCY_STOP para que MotorStopService reaja
        ctx.bus.publish(Topics.EMERGENCY_STOP, {
            "type": "emergency_stop",
            "previous_state": previous.name if previous else "None",
            "count": self._triggered_count,
        })
        ctx.telemetry.record("hsm", "emergency_stop_count", float(self._triggered_count))

    def on_event(self, ctx: StateContext, event: Any) -> RobotState | None:
        # Estado absorvente de segurança — nenhuma transição automática de saída
        # (apenas operador pode reiniciar via re-energização)
        ctx.logger.warning(
            "Evento recebido em EMERGENCY_STOP — ignorado",
            tipo=type(event).__name__,
        )
        return None

    @property
    def triggered_count(self) -> int:
        """Número de vezes que EMERGENCY_STOP foi ativado nesta sessão."""
        return self._triggered_count



# ============================================================================
# ORIGEM: software/state_machine/robot_hsm.py
# ============================================================================
"""
RobotHSM — Hierarchical State Machine principal do robô OBR Rescue 2026.

Fundamentação: Statecharts de Harel (1987) e Padrão State (GoF, 1994)
-----------------------------------------------------------------------
A RobotHSM é o **contexto** do padrão State (Gamma et al., 1994, p. 305):
mantém uma referência para o objeto de estado ativo e delega o processamento
de eventos a ele. O padrão State elimina grandes estruturas condicionais
(if/elif/switch) ao encapsular comportamento dependente de estado em objetos
distintos — o HSM não sabe *o que* o estado faz; apenas sabe *qual* estado
está ativo e como *transitar* entre estados.

A hierarquia dos Statecharts de Harel (1987) adiciona três propriedades:
  1. **Abstração de transição**: transições saindo de um estado composto
     (FOLLOW_LINE) aplicam-se automaticamente a todos os seus sub-estados;
  2. **Encapsulamento**: sub-estados de FOLLOW_LINE são invisíveis ao
     Decision Engine, que só enxerga o estado de nível superior;
  3. **Comportamento padrão (default)**: ao entrar em FOLLOW_LINE, o
     sub-estado inicial é NOMINAL (memória de estado).

Semântica de transição (Moore-Mealy híbrida)
---------------------------------------------
A sequência de execução de uma transição s₁ → s₂ disparada por evento e é:

  1. s₁.on_exit(ctx, target=s₂)         [Moore: ação de saída]
  2. _current_state_id = s₂              [atualização atômica]
  3. s₂.on_enter(ctx, previous=s₁)      [Moore: ação de entrada]
  4. Registrar TransitionRecord          [auditoria]

A ação dependente do evento (Mealy) é implementada em on_event() de cada
estado: o evento é inspecionado para selecionar o target e pode executar
ações adicionais antes de retornar o target.

Thread-safety via threading.RLock
-----------------------------------
O lock é **reentrant** (RLock) e não Lock simples por uma razão crítica:
on_enter() de alguns estados publica eventos no barramento **de forma
síncrona** (ex.: BootState publica InitCompleteEvent em "hsm.internal").
Se o barramento despachar sincronamente, a mesma thread que chamou
handle_event() voltaria a chamar handle_event() enquanto o RLock ainda
está adquirido. Com threading.Lock simples → DEADLOCK; com RLock → reentrada
segura na mesma thread, comportamento correto.

Em modo de produção com EventDispatcher (actor model), a thread interna do
dispatcher é a única thread que chama handle_event(), eliminando a
necessidade de reentrada. O RLock é mantido por robustez defensiva.

Mecanismo de preempção global de EMERGENCY_STOP
-------------------------------------------------
WatchdogTriggeredEvent tem tratamento especial ANTES de delegar ao estado
corrente: independentemente do estado ativo, a transição para
EMERGENCY_STOP é executada diretamente pelo HSM. Isso implementa o
conceito de **evento global** nos Statecharts de Harel (1987, §3.6):
um evento que pode disparar transições em qualquer estado da hierarquia.

Referências:
  Gamma, E. et al. (1994). Design Patterns. Addison-Wesley, pp. 305–313.
  Harel, D. (1987). Statecharts. Sci. Comput. Program., 8(3), 231–274.
  Miro Samek (2002). Practical Statecharts in C/C++. CMP Books, cap. 2.
"""

import threading
from dataclasses import dataclass
from typing import Any, TYPE_CHECKING


# ---------------------------------------------------------------------------
# Value Object de auditoria de transição
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class TransitionRecord:
    """Registro imutável de uma transição de estado — trilha de auditoria."""
    timestamp_ms: int
    from_state:   RobotState
    to_state:     RobotState
    trigger:      str              # tipo do evento disparador (nome da classe)


# ---------------------------------------------------------------------------
# HSM principal
# ---------------------------------------------------------------------------

# Tópicos de barramento que o HSM monitora
_SUBSCRIBED_TOPICS = (
    Topics.WATCHDOG_TRIGGERED,
    Topics.COLOR_MARKER_DETECTED,
    Topics.LINE_LOST,
    Topics.OBSTACLE_DETECTED,
    Topics.VICTIM_DETECTED,
    Topics.DIAGNOSTICS,
    Topics.CALIBRATION,
    Topics.EMERGENCY_STOP,
    Topics.MISSION_START,     # MissionStartEvent (botão físico) e comandos de missão
    Topics.MISSION_ABORT,     # StopCommandEvent emitido por timeout (Fase 8, MissionManager)
    "hsm.internal",       # transições internas auto-disparadas pelos estados
)


class RobotHSM:
    """
    Contexto da HFSM: mantém o estado ativo, executa transições e
    despacha eventos aos estados concretos.

    Ciclo de vida recomendado:
        ctx  = StateContext(bus=bus, logger=logger, telemetry=telemetry)
        hsm  = RobotHSM(ctx)
        hsm.start()          # ativa BOOT e entra no laço de missão
        # Eventos chegam via bus.publish() ou handle_event() diretamente
        hsm.stop()           # cancela subscrições no barramento
    """

    __slots__ = (
        "_context", "_states", "_current_state_id",
        "_history", "_lock", "_started",
    )

    def __init__(self, context: StateContext) -> None:
        self._context   = context
        self._states: dict[RobotState, AbstractState] = {}
        self._current_state_id: RobotState = RobotState.BOOT
        self._history:  list[TransitionRecord] = []
        self._lock      = threading.RLock()   # reentrant: on_enter pode publicar eventos
        self._started   = False
        self._build_registry()

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def start(self) -> None:
        """
        Ativa o HSM: subscreve ao barramento e entra no estado inicial BOOT.

        Deve ser chamado UMA única vez após a construção. Idempotente.
        """
        if self._started:
            return
        self._started = True
        self._subscribe_to_bus()

        boot = self._states.get(RobotState.BOOT)
        if boot:
            boot.on_enter(self._context, None)
            self._context.logger.info(
                "RobotHSM iniciado",
                estados_registrados=len(self._states),
                estado_inicial=RobotState.BOOT.name,
            )

    def stop(self) -> None:
        """Cancela todas as subscrições do barramento. Idempotente."""
        for topic in _SUBSCRIBED_TOPICS:
            self._context.bus.unsubscribe(topic, self.handle_event)
        self._context.logger.info(
            "RobotHSM parado",
            transicoes_total=len(self._history),
        )

    # ------------------------------------------------------------------
    # Despacho de eventos (interface principal)
    # ------------------------------------------------------------------

    def handle_event(self, event: Any) -> None:
        """
        Processa um evento no estado corrente.

        Thread-safe via RLock reentrant. Pode ser chamado:
          - Pela thread do EventDispatcher (modo produção)
          - Diretamente no thread do chamador (modo teste / single-thread)
          - Re-entrante: on_enter() pode publicar eventos que voltam aqui

        Args:
            event: Qualquer objeto de evento compatível com o barramento.
        """
        with self._lock:
            # --- Preempção global: EMERGENCY_STOP supera qualquer estado ---
            if isinstance(event, WatchdogTriggeredEvent):
                if self._current_state_id not in (
                    RobotState.EMERGENCY_STOP, RobotState.STOP
                ):
                    self._context.logger.critical(
                        "HSM: preempção global — EMERGENCY_STOP",
                        origem=event.source,
                        motivo=event.reason,
                    )
                    self._transition_to(RobotState.EMERGENCY_STOP, event)
                return

            # --- Despacho normal ao estado corrente ---
            current = self._states.get(self._current_state_id)
            if current is None:
                self._context.logger.error(
                    "Estado não registrado na HFSM",
                    estado=self._current_state_id.name,
                )
                return

            next_id = current.on_event(self._context, event)
            if next_id is not None:
                self._transition_to(next_id, event)

    # ------------------------------------------------------------------
    # Consulta de estado (implementa IStateMachine da Fase 0)
    # ------------------------------------------------------------------

    @property
    def current_state(self) -> RobotState:
        with self._lock:
            return self._current_state_id

    def can_transition_to(self, target: RobotState) -> bool:
        """
        Verifica heuristicamente se a transição para ``target`` é possível
        a partir do estado atual, sem executá-la.

        Nota: não simula guards — apenas verifica se o target é
        um estado registrado e acessível do estado corrente.
        """
        with self._lock:
            return target in self._states and target != self._current_state_id

    @property
    def history(self) -> list[TransitionRecord]:
        """Cópia imutável do histórico de transições para análise."""
        with self._lock:
            return list(self._history)

    @property
    def transition_count(self) -> int:
        with self._lock:
            return len(self._history)

    def get_state_object(self, state_id: RobotState) -> AbstractState | None:
        """Acessa o objeto de estado para inspeção (ex.: sub-estado de FollowLine)."""
        return self._states.get(state_id)

    # ------------------------------------------------------------------
    # Transição
    # ------------------------------------------------------------------

    def _transition_to(self, target: RobotState, triggering_event: Any = None) -> None:
        """
        Executa a sequência formal de transição:
          on_exit(prev, target) → atualizar _current → on_enter(target, prev)

        Chamado DENTRO do RLock — não re-adquire o lock.
        """
        prev_id = self._current_state_id

        # 1) Ação de saída do estado atual
        prev_obj = self._states.get(prev_id)
        if prev_obj:
            prev_obj.on_exit(self._context, target)

        # 2) Atualização atômica do estado corrente
        self._current_state_id = target

        # 3) Ação de entrada do novo estado
        next_obj = self._states.get(target)
        if next_obj:
            next_obj.on_enter(self._context, prev_id)

        # 4) Registro no histórico de auditoria
        trigger_name = type(triggering_event).__name__ if triggering_event else "manual"
        self._history.append(TransitionRecord(
            timestamp_ms=monotonic_timestamp_ms(),
            from_state=prev_id,
            to_state=target,
            trigger=trigger_name,
        ))
        self._context.logger.info(
            "Transição HSM",
            de=prev_id.name,
            para=target.name,
            gatilho=trigger_name,
            historico_n=len(self._history),
        )
        self._context.telemetry.record(
            "hsm", "transition_count", float(len(self._history))
        )

    # ------------------------------------------------------------------
    # Construção do registro de estados
    # ------------------------------------------------------------------

    def _build_registry(self) -> None:
        """Instancia e registra todos os estados concretos da HFSM."""
        all_states: list[AbstractState] = [
            BootState(),
            InitializationState(),
            SelfTestState(),
            CalibrationState(),
            WaitStartButtonState(),
            FollowLineState(),
            EnterRescueState(),
            FollowExitState(),
            FinishState(),
            StopState(),
            EmergencyStopState(),
        ]
        for state in all_states:
            self._states[state.state_id] = state

        expected = set(RobotState)
        registered = set(self._states.keys())
        missing = expected - registered
        if missing:
            self._context.logger.warning(
                "Estados não registrados na HFSM",
                faltando=[s.name for s in missing],
            )

    # ------------------------------------------------------------------
    # Subscrições no barramento de mensagens
    # ------------------------------------------------------------------

    def _subscribe_to_bus(self) -> None:
        """
        Registra handle_event como callback para todos os tópicos relevantes.

        Usa uma única função de callback em vez de callbacks específicos por
        tipo de evento: o despacho por tipo ocorre DENTRO do handle_event()
        (pattern dispatch-on-type), mantendo o barramento agnóstico ao
        esquema de eventos da FSM.
        """
        for topic in _SUBSCRIBED_TOPICS:
            self._context.bus.subscribe(topic, self.handle_event)
        self._context.logger.debug(
            "HSM subscrito ao barramento",
            topicos=list(_SUBSCRIBED_TOPICS),
        )



# ============================================================================
# ORIGEM: software/navigation/localization/odometry_estimator.py
# ============================================================================
"""
OdometryEstimator — estimativa de pose por integração de odometria diferencial.

Modelo cinemático: odometria diferencial (dead reckoning)
------------------------------------------------------------
A pose (x, y, θ) do robô é estimada integrando as velocidades de roda
medidas ao longo do tempo — método de **dead reckoning** clássico em
robótica móvel (Borenstein et al., 1996). Para acionamento diferencial:

  v = (v_R + v_L) / 2              (velocidade linear do centro)
  ω = (v_R − v_L) / d              (velocidade angular; d = bitola)

  Δθ = ω × Δt
  Δx = v × cos(θ + Δθ/2) × Δt      (integração no ponto médio — melhora
  Δy = v × sin(θ + Δθ/2) × Δt       a precisão em relação ao Euler simples)

  x[k+1] = x[k] + Δx
  y[k+1] = y[k] + Δy
  θ[k+1] = normalize(θ[k] + Δθ)

O uso do ponto médio (θ + Δθ/2) em vez de θ puro é a integração de
**Runge-Kutta de 2ª ordem simplificada**, que reduz o erro de discretização
de O(Δt) para O(Δt²) sem custo computacional adicional relevante — crítico
porque o Pi5 recebe atualizações de odometria a ~20 Hz (Δt=50ms).

Limitação fundamental: deriva não-observável (drift)
--------------------------------------------------------
Odometria pura acumula erro sem limite ao longo do tempo — cada medição
de velocidade carrega um pequeno erro (deslizamento de esteira, quantização
de sensor) que se integra ciclo a ciclo. Este é o problema clássico de
**dead reckoning drift** (Borenstein & Feng, 1996). Sem correção externa,
o erro de posição cresce aproximadamente linear com a distância percorrida.

Mitigação no projeto: cada marcação de cor detectada (silver/black/red)
ou checkpoint conhecido (Fase 6, checkpoint/) permite RESETAR a pose
para uma referência absoluta conhecida, limitando o acúmulo de deriva
a apenas o trecho entre marcações — análogo ao "loop closure" simplificado
usado em SLAM (Thrun et al., 2005, cap. 10), mas sem otimização de grafo.

Referências:
  Borenstein, J., Everett, H.R. & Feng, L. (1996). Navigating Mobile
  Robots: Systems and Techniques. A.K. Peters, cap. 5-6.
  Thrun, S., Burgard, W. & Fox, D. (2005). Probabilistic Robotics.
  MIT Press, cap. 5 (Robot Motion) e cap. 10 (SLAM).
"""

from dataclasses import dataclass, field



@dataclass(slots=True)
class OdometryStats:
    """Estatísticas acumuladas de odometria — usadas para estimar incerteza."""
    total_distance_mm: float = 0.0
    total_rotation_rad: float = 0.0
    update_count: int = 0
    last_update_ms: int = field(default_factory=monotonic_timestamp_ms)


class OdometryEstimator:
    """
    Estima a pose 2D do robô por integração incremental de velocidades de roda.

    Uso típico (no Pi5, alimentado por telemetria vinda do Pi Zero):
        odo = OdometryEstimator(track_gauge_mm=150.0)
        # A cada TelemetryRecord de motor_left_speed / motor_right_speed:
        pose = odo.update(v_left_mm_s=280.0, v_right_mm_s=310.0, dt_s=0.05)
    """

    __slots__ = ("_track_gauge_mm", "_pose", "_stats")

    def __init__(
        self,
        track_gauge_mm: float,
        initial_pose: Pose2D | None = None,
    ) -> None:
        self._track_gauge_mm = track_gauge_mm
        self._pose = initial_pose or Pose2D(x_mm=0.0, y_mm=0.0, theta_rad=0.0)
        self._stats = OdometryStats()

    def update(
        self,
        v_left_mm_s: float,
        v_right_mm_s: float,
        dt_s: float,
    ) -> Pose2D:
        """
        Integra um novo par de velocidades de roda e atualiza a pose estimada.

        Args:
            v_left_mm_s:  Velocidade linear da esteira esquerda [mm/s].
            v_right_mm_s: Velocidade linear da esteira direita [mm/s].
            dt_s:         Intervalo de tempo desde a última atualização [s].

        Returns:
            Pose2D atualizada (x, y em mm; theta em radianos).
        """
        dt_s = clamp(dt_s, 0.0, 0.5)   # proteção contra Δt anômalo (gap de comunicação)

        v = (v_right_mm_s + v_left_mm_s) / 2.0
        omega = (v_right_mm_s - v_left_mm_s) / self._track_gauge_mm

        d_theta = omega * dt_s
        theta_mid = self._pose.theta_rad + d_theta / 2.0   # ponto médio (RK2 simplificado)

        import math
        dx = v * math.cos(theta_mid) * dt_s
        dy = v * math.sin(theta_mid) * dt_s

        new_pose = Pose2D(
            x_mm=self._pose.x_mm + dx,
            y_mm=self._pose.y_mm + dy,
            theta_rad=normalize_angle_rad(self._pose.theta_rad + d_theta),
        )
        self._pose = new_pose

        # Estatísticas de deriva acumulada
        self._stats.total_distance_mm += abs(v) * dt_s
        self._stats.total_rotation_rad += abs(d_theta)
        self._stats.update_count += 1
        self._stats.last_update_ms = monotonic_timestamp_ms()

        return new_pose

    def reset_pose(self, pose: Pose2D) -> None:
        """
        Reinicia a pose para uma referência absoluta conhecida.

        Chamado ao detectar um checkpoint ou marcação de cor conhecida
        (Fase 6, checkpoint/) — limita a deriva acumulada ao trecho
        percorrido desde a última correção (análogo a loop closure).
        """
        self._pose = pose

    @property
    def pose(self) -> Pose2D:
        return self._pose

    @property
    def stats(self) -> OdometryStats:
        return self._stats

    def estimated_uncertainty_mm(self) -> float:
        """
        Estimativa heurística de incerteza de posição acumulada.

        Modelo simplificado: erro cresce proporcionalmente à distância
        percorrida (coeficiente empírico de 2% — ajustável por calibração
        de campo comparando odometria com posição real medida).
        """
        DRIFT_COEFFICIENT = 0.02   # 2% da distância percorrida
        return self._stats.total_distance_mm * DRIFT_COEFFICIENT



# ============================================================================
# ORIGEM: software/navigation/mapping/occupancy_grid.py
# ============================================================================
"""
OccupancyGrid — mapa de ocupação discreto para a sala de resgate.

Modelo: Occupancy Grid Mapping (Moravec & Elfes, 1985)
----------------------------------------------------------
A arena da OBR Resgate Nível 2 tem geometria não estruturada dentro da
sala de resgate (ao contrário do percurso de linha), exigindo um modelo
espacial explícito. O Occupancy Grid discretiza o espaço contínuo em
células de tamanho fixo, cada uma com um valor de ocupação:

  0.0        → célula livre (confirmada)
  0.5        → célula desconhecida (não observada)
  1.0        → célula ocupada (obstáculo/parede confirmado)
  (0,1)      → probabilidade de ocupação (não usado nesta versão discreta)

Esta implementação usa um modelo TERNÁRIO simplificado (livre/ocupado/
desconhecido) em vez do modelo probabilístico contínuo de Moravec-Elfes
completo — decisão justificada pela limitação de RAM do Pi5 embarcado
e pela natureza de curto alcance da missão (sala pequena, ~1-2 m²,
poucos ciclos de atualização antes da decisão de captura).

Dimensionamento
------------------
Para uma sala de resgate de até 1000×1000mm com células de 50mm:
  grid_size = 1000/50 = 20 → grade 20×20 = 400 células
  Memória: 400 bytes (1 byte/célula) — trivial para o Pi5.

Atualização por raycasting (Bresenham)
------------------------------------------
Ao registrar uma leitura do VL53L0X, o raio entre a posição do robô e o
ponto detectado é traçado usando o algoritmo de Bresenham (1965) adaptado
para grids: todas as células no caminho são marcadas como LIVRES (o laser
passou por elas sem obstrução) e a célula final é marcada OCUPADA (onde
o laser refletiu). Esta é a técnica padrão de "ray tracing update" em
occupancy grids (Thrun et al., 2005, cap. 9).

Referências:
  Moravec, H. & Elfes, A. (1985). High Resolution Maps from Wide Angle
  Sonar. IEEE ICRA, pp. 116–121.
  Bresenham, J.E. (1965). Algorithm for computer control of a digital
  plotter. IBM Systems Journal, 4(1), 25–30.
  Thrun, S., Burgard, W. & Fox, D. (2005). Probabilistic Robotics.
  MIT Press, cap. 9 (Occupancy Grid Mapping).
"""

from enum import IntEnum



class CellState(IntEnum):
    """Estado discreto de uma célula do grid."""
    UNKNOWN  = 0
    FREE     = 1
    OCCUPIED = 2


class OccupancyGrid:
    """
    Grid de ocupação 2D para mapeamento da sala de resgate.

    Sistema de coordenadas: origem (0,0) no canto inferior-esquerdo da
    grade, alinhado com a origem da odometria do robô ao entrar na sala
    (reset feito pelo checkpoint de entrada — Fase 6, checkpoint/).
    """

    __slots__ = ("_cell_size_mm", "_width_cells", "_height_cells", "_grid")

    def __init__(
        self,
        width_mm: float = 1000.0,
        height_mm: float = 1000.0,
        cell_size_mm: float = 50.0,
    ) -> None:
        """
        Args:
            width_mm, height_mm: Dimensões físicas da área a mapear.
            cell_size_mm:        Resolução do grid (tamanho de cada célula).
        """
        self._cell_size_mm = cell_size_mm
        self._width_cells  = max(1, int(width_mm  / cell_size_mm))
        self._height_cells = max(1, int(height_mm / cell_size_mm))
        self._grid: list[list[CellState]] = [
            [CellState.UNKNOWN for _ in range(self._width_cells)]
            for _ in range(self._height_cells)
        ]

    # ------------------------------------------------------------------
    # Conversão de coordenadas
    # ------------------------------------------------------------------

    def world_to_cell(self, x_mm: float, y_mm: float) -> tuple[int, int]:
        """Converte coordenadas do mundo real [mm] para índices de célula."""
        cx = int(x_mm / self._cell_size_mm)
        cy = int(y_mm / self._cell_size_mm)
        cx = max(0, min(cx, self._width_cells - 1))
        cy = max(0, min(cy, self._height_cells - 1))
        return cx, cy

    def cell_to_world(self, cx: int, cy: int) -> tuple[float, float]:
        """Converte índices de célula para coordenadas do centro da célula [mm]."""
        x_mm = (cx + 0.5) * self._cell_size_mm
        y_mm = (cy + 0.5) * self._cell_size_mm
        return x_mm, y_mm

    # ------------------------------------------------------------------
    # Consulta e atualização
    # ------------------------------------------------------------------

    def get_cell(self, x_mm: float, y_mm: float) -> CellState:
        """Retorna o estado da célula correspondente à posição do mundo."""
        cx, cy = self.world_to_cell(x_mm, y_mm)
        return self._grid[cy][cx]

    def set_cell(self, x_mm: float, y_mm: float, state: CellState) -> None:
        """Define o estado de uma célula pela posição do mundo real."""
        cx, cy = self.world_to_cell(x_mm, y_mm)
        self._grid[cy][cx] = state

    def mark_obstacle(self, x_mm: float, y_mm: float) -> None:
        """Marca uma célula como ocupada (obstáculo detectado)."""
        self.set_cell(x_mm, y_mm, CellState.OCCUPIED)

    def mark_free(self, x_mm: float, y_mm: float) -> None:
        """Marca uma célula como livre (espaço navegável confirmado)."""
        self.set_cell(x_mm, y_mm, CellState.FREE)

    def update_from_range_reading(
        self,
        robot_pose: Pose2D,
        distance_mm: float,
        max_range_mm: float = 1000.0,
    ) -> None:
        """
        Atualiza o grid a partir de uma leitura de distância (VL53L0X).

        Traça um raio da posição do robô até o ponto detectado usando
        Bresenham: todas as células no caminho são marcadas LIVRES; a
        célula final é marcada OCUPADA (se distance_mm < max_range_mm,
        indicando reflexão real e não "sem obstáculo no alcance").

        Args:
            robot_pose:   Pose atual do robô (odometria).
            distance_mm:  Distância medida pelo sensor.
            max_range_mm: Distância máxima confiável do sensor.
        """
        import math

        # Ponto final do raio: projeção da distância medida na direção do robô
        end_x = robot_pose.x_mm + distance_mm * math.cos(robot_pose.theta_rad)
        end_y = robot_pose.y_mm + distance_mm * math.sin(robot_pose.theta_rad)

        start_cell = self.world_to_cell(robot_pose.x_mm, robot_pose.y_mm)
        end_cell   = self.world_to_cell(end_x, end_y)

        path_cells = self._bresenham_line(start_cell, end_cell)

        # Todas as células no caminho, exceto a última, são LIVRES
        for cx, cy in path_cells[:-1]:
            self._grid[cy][cx] = CellState.FREE

        # Última célula: OCCUPIED se dentro do alcance confiável, senão FREE
        if path_cells:
            last_cx, last_cy = path_cells[-1]
            if distance_mm < max_range_mm:
                self._grid[last_cy][last_cx] = CellState.OCCUPIED
            else:
                self._grid[last_cy][last_cx] = CellState.FREE

    def _bresenham_line(
        self,
        start: tuple[int, int],
        end: tuple[int, int],
    ) -> list[tuple[int, int]]:
        """
        Algoritmo de Bresenham para traçado de linha discreta entre duas células.

        Complexidade O(max(|dx|,|dy|)) — determinístico, sem operações
        de ponto flutuante no laço principal (apenas inteiros).
        """
        x0, y0 = start
        x1, y1 = end
        cells: list[tuple[int, int]] = []

        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy

        x, y = x0, y0
        while True:
            cells.append((x, y))
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

        return cells

    # ------------------------------------------------------------------
    # Estatísticas do mapa
    # ------------------------------------------------------------------

    def free_cell_count(self) -> int:
        return sum(row.count(CellState.FREE) for row in self._grid)

    def occupied_cell_count(self) -> int:
        return sum(row.count(CellState.OCCUPIED) for row in self._grid)

    def unknown_cell_count(self) -> int:
        return sum(row.count(CellState.UNKNOWN) for row in self._grid)

    def exploration_ratio(self) -> float:
        """Fração do grid já mapeada (não-UNKNOWN) — critério de fim de mapeamento."""
        total = self._width_cells * self._height_cells
        known = total - self.unknown_cell_count()
        return known / total if total > 0 else 0.0

    @property
    def dimensions_cells(self) -> tuple[int, int]:
        return (self._width_cells, self._height_cells)

    @property
    def cell_size_mm(self) -> float:
        return self._cell_size_mm



# ============================================================================
# ORIGEM: software/navigation/path_planning/astar_planner.py
# ============================================================================
"""
AStarPlanner — planejamento de rota por busca A* sobre o OccupancyGrid.

Fundamentação: A* Search (Hart, Nilsson & Raphael, 1968)
------------------------------------------------------------
A* é o algoritmo canônico de busca de menor custo em grafos com heurística
admissível, garantindo otimalidade da solução quando a heurística nunca
superestima o custo real restante (h(n) ≤ h*(n)):

  f(n) = g(n) + h(n)

  g(n) = custo real acumulado do início até n
  h(n) = estimativa heurística do custo restante de n até o objetivo
  f(n) = estimativa total do custo do caminho passando por n

Heurística adotada: distância euclidiana
-------------------------------------------
Para movimento em grid 8-conectado (permite diagonais), a heurística
euclidiana é admissível pois nunca superestima a distância real mínima:

  h(n) = √((x_goal − x_n)² + (y_goal − y_n)²)

Alternativa considerada e descartada: distância de Manhattan (|Δx|+|Δy|)
é admissível apenas para movimento 4-conectado; superestimaria em grids
8-conectados, violando a garantia de otimalidade do A*.

Custo de aresta com 8-conectividade
--------------------------------------
  Movimento ortogonal (N,S,E,W):     custo = 1.0 × cell_size
  Movimento diagonal (NE,NW,SE,SW):  custo = √2 × cell_size

Esta distinção reflete a distância euclidiana real percorrida, evitando
o viés de zigue-zague que ocorreria se diagonais custassem o mesmo que
movimentos ortogonais.

Tratamento de células desconhecidas
--------------------------------------
Células UNKNOWN são tratadas como transponíveis com um multiplicador de
penalidade (não como obstáculos, pois isso impediria qualquer planejamento
antes do mapeamento completo — inviável dado o tempo limitado de missão).
Células OCCUPIED são estritamente intransponíveis (custo infinito).

Complexidade
-------------
O(b^d) no pior caso (b = fator de ramificação = 8, d = profundidade),
mas na prática O(E log V) com a fila de prioridade (heapq), típica de
implementações eficientes de Dijkstra/A* (Cormen et al., 2009, cap. 24).

Referências:
  Hart, P.E., Nilsson, N.J. & Raphael, B. (1968). A Formal Basis for the
  Heuristic Determination of Minimum Cost Paths. IEEE Trans. Systems
  Science and Cybernetics, 4(2), 100–107.
  Cormen, T.H. et al. (2009). Introduction to Algorithms. MIT Press, 3ª ed.
"""

import heapq
import math
from dataclasses import dataclass, field


# Penalidade multiplicativa para atravessar células não mapeadas
_UNKNOWN_PENALTY = 1.5

# Vetores de movimento 8-conectados: (dx, dy, custo_base)
_MOVES: list[tuple[int, int, float]] = [
    (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
    (1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)),
    (-1, 1, math.sqrt(2)), (-1, -1, math.sqrt(2)),
]


@dataclass(order=True)
class _PriorityNode:
    """Nó da fila de prioridade — ordenado por f_score."""
    f_score: float
    cell: tuple[int, int] = field(compare=False)


class AStarPlanner:
    """
    Planeja rotas de menor custo sobre um OccupancyGrid usando A*.

    Uso típico:
        planner = AStarPlanner(grid)
        path = planner.plan(start_pose, goal_pose)
        if path is None:
            # Sem rota viável — todas as opções bloqueadas por OCCUPIED
            ...
    """

    __slots__ = ("_grid", "_unknown_penalty")

    def __init__(
        self,
        grid: OccupancyGrid,
        unknown_penalty: float = _UNKNOWN_PENALTY,
    ) -> None:
        self._grid = grid
        self._unknown_penalty = unknown_penalty

    def plan(
        self,
        start: Pose2D,
        goal: Pose2D,
    ) -> list[Waypoint] | None:
        """
        Planeja uma rota de ``start`` até ``goal`` sobre o grid.

        Args:
            start: Pose inicial (posição atual do robô).
            goal:  Pose objetivo (ex.: posição estimada de uma vítima).

        Returns:
            Lista ordenada de Waypoints da rota, ou None se não houver
            caminho viável (objetivo isolado por obstáculos).
        """
        start_cell = self._grid.world_to_cell(start.x_mm, start.y_mm)
        goal_cell  = self._grid.world_to_cell(goal.x_mm,  goal.y_mm)

        if self._is_occupied(goal_cell):
            return None   # Objetivo está sobre um obstáculo — inviável

        came_from: dict[tuple[int, int], tuple[int, int]] = {}
        g_score: dict[tuple[int, int], float] = {start_cell: 0.0}

        open_heap: list[_PriorityNode] = []
        heapq.heappush(open_heap, _PriorityNode(
            f_score=self._heuristic(start_cell, goal_cell), cell=start_cell
        ))
        open_set = {start_cell}
        closed_set: set[tuple[int, int]] = set()

        while open_heap:
            current = heapq.heappop(open_heap).cell
            open_set.discard(current)

            if current == goal_cell:
                return self._reconstruct_path(came_from, current)

            if current in closed_set:
                continue
            closed_set.add(current)

            for dx, dy, base_cost in _MOVES:
                neighbor = (current[0] + dx, current[1] + dy)

                if not self._in_bounds(neighbor) or self._is_occupied(neighbor):
                    continue
                if neighbor in closed_set:
                    continue

                move_cost = base_cost * self._cell_cost_multiplier(neighbor)
                tentative_g = g_score[current] + move_cost

                if tentative_g < g_score.get(neighbor, math.inf):
                    came_from[neighbor] = current
                    g_score[neighbor] = tentative_g
                    f = tentative_g + self._heuristic(neighbor, goal_cell)
                    heapq.heappush(open_heap, _PriorityNode(f_score=f, cell=neighbor))
                    open_set.add(neighbor)

        return None   # Fila esgotada sem alcançar o objetivo — sem rota viável

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _heuristic(self, a: tuple[int, int], b: tuple[int, int]) -> float:
        """Distância euclidiana — heurística admissível para grid 8-conectado."""
        return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)

    def _in_bounds(self, cell: tuple[int, int]) -> bool:
        w, h = self._grid.dimensions_cells
        return 0 <= cell[0] < w and 0 <= cell[1] < h

    def _is_occupied(self, cell: tuple[int, int]) -> bool:
        x_mm, y_mm = self._grid.cell_to_world(*cell)
        return self._grid.get_cell(x_mm, y_mm) == CellState.OCCUPIED

    def _cell_cost_multiplier(self, cell: tuple[int, int]) -> float:
        """Penaliza células desconhecidas para preferir rotas já mapeadas."""
        x_mm, y_mm = self._grid.cell_to_world(*cell)
        state = self._grid.get_cell(x_mm, y_mm)
        return self._unknown_penalty if state == CellState.UNKNOWN else 1.0

    def _reconstruct_path(
        self,
        came_from: dict[tuple[int, int], tuple[int, int]],
        current: tuple[int, int],
    ) -> list[Waypoint]:
        """Reconstrói o caminho do objetivo até o início, invertendo a ordem."""
        path_cells = [current]
        while current in came_from:
            current = came_from[current]
            path_cells.append(current)
        path_cells.reverse()

        waypoints = []
        for cx, cy in path_cells:
            x_mm, y_mm = self._grid.cell_to_world(cx, cy)
            waypoints.append(Waypoint(
                pose=Pose2D(x_mm=x_mm, y_mm=y_mm, theta_rad=0.0),
                label=f"cell_{cx}_{cy}",
            ))
        return waypoints



# ============================================================================
# ORIGEM: software/navigation/trajectory/trajectory_follower.py
# ============================================================================
"""
TrajectoryFollower — controlador Pure Pursuit para seguimento de trajetória.

Fundamentação: algoritmo Pure Pursuit (Coulter, 1992)
----------------------------------------------------------
O Pure Pursuit é um algoritmo geométrico de seguimento de caminho amplamente
usado em robótica móvel por sua simplicidade e robustez. A ideia central:
o robô "persegue" um ponto alvo (lookahead point) situado a uma distância
fixa à frente sobre o caminho planejado, calculando a curvatura necessária
para alcançá-lo.

Geometria do algoritmo
-------------------------
Dado o ponto de lookahead (x_l, y_l) em coordenadas relativas ao robô
(robô na origem, orientado ao longo do eixo x):

  curvatura: κ = 2 × y_l / L²

  onde L = distância euclidiana até o ponto de lookahead (lookahead distance)

A velocidade angular resultante: ω = v × κ = v × (2 × y_l / L²)

Escolha da distância de lookahead
-------------------------------------
A distância de lookahead L é o parâmetro de sintonia mais crítico:
  L pequeno  → seguimento preciso mas oscilatório em curvas fechadas
  L grande   → suavização excessiva, corta curvas ("cutting corners")

Para a sala de resgate da OBR (dimensões ~1m², movimentos de baixa
velocidade ~150mm/s), adotamos L_lookahead = 150mm como valor base,
com escala adaptativa pela velocidade: L = L_base + k_v × v (lookahead
dinâmico, técnica descrita por Coulter, 1992, §4 — reduz oscilação em
baixa velocidade e aumenta antecipação em alta velocidade).

Seleção do ponto de lookahead sobre o caminho
--------------------------------------------------
O ponto de lookahead é obtido por interseção do círculo de raio L
(centrado na posição atual do robô) com o segmento de caminho mais
próximo à frente — implementado por busca incremental ao longo dos
waypoints, técnica padrão em implementações Pure Pursuit (Ollero &
Heredia, 1995).

Referências:
  Coulter, R.C. (1992). Implementation of the Pure Pursuit Path Tracking
  Algorithm. CMU-RI-TR-92-01, Carnegie Mellon University.
  Ollero, A. & Heredia, G. (1995). Stability Analysis of Mobile Robot Path
  Tracking. IEEE/RSJ IROS, pp. 461–466.
"""

import math
from dataclasses import dataclass



@dataclass(frozen=True, slots=True)
class PursuitCommand:
    """Comando de velocidade resultante do Pure Pursuit para um ciclo de controle."""
    linear_velocity_mm_s: float
    angular_velocity_rad_s: float
    lookahead_point: tuple[float, float]
    distance_to_goal_mm: float
    reached_goal: bool


class TrajectoryFollower:
    """
    Controlador Pure Pursuit para seguimento de uma sequência de Waypoints.

    Uso típico (dentro do ciclo deliberativo do Pi5, ~20 Hz):
        follower = TrajectoryFollower(path, lookahead_base_mm=150.0)
        cmd = follower.compute(current_pose, forward_speed_mm_s=200.0)
        # cmd.linear_velocity_mm_s, cmd.angular_velocity_rad_s → enviar ao Pi Zero
    """

    __slots__ = (
        "_path", "_lookahead_base_mm", "_lookahead_gain",
        "_goal_tolerance_mm", "_current_index",
    )

    def __init__(
        self,
        path: list[Waypoint],
        lookahead_base_mm: float = 150.0,
        lookahead_gain: float = 0.3,
        goal_tolerance_mm: float = 30.0,
    ) -> None:
        """
        Args:
            path:               Sequência de Waypoints da rota planejada (Fase 6, A*).
            lookahead_base_mm:  Distância mínima de lookahead.
            lookahead_gain:     Fator de escala do lookahead pela velocidade (L += k_v × v).
            goal_tolerance_mm:  Raio de tolerância para considerar o objetivo alcançado.
        """
        self._path = path
        self._lookahead_base_mm = lookahead_base_mm
        self._lookahead_gain = lookahead_gain
        self._goal_tolerance_mm = goal_tolerance_mm
        self._current_index = 0   # índice do waypoint mais próximo já ultrapassado

    def compute(
        self,
        current_pose: Pose2D,
        forward_speed_mm_s: float = 150.0,
    ) -> PursuitCommand:
        """
        Calcula o comando de velocidade (v, ω) para seguir a trajetória.

        Args:
            current_pose:        Pose atual do robô (odometria/localização).
            forward_speed_mm_s:  Velocidade linear nominal desejada.

        Returns:
            PursuitCommand com velocidades e metadados de progresso.
        """
        if not self._path:
            return PursuitCommand(0.0, 0.0, (current_pose.x_mm, current_pose.y_mm), 0.0, True)

        goal = self._path[-1].pose
        dist_to_goal = self._distance(current_pose, goal)

        if dist_to_goal <= self._goal_tolerance_mm:
            return PursuitCommand(0.0, 0.0, (goal.x_mm, goal.y_mm), dist_to_goal, True)

        lookahead_dist = self._lookahead_base_mm + self._lookahead_gain * forward_speed_mm_s
        lookahead_point = self._find_lookahead_point(current_pose, lookahead_dist)

        # Transforma o ponto de lookahead para o referencial do robô
        dx = lookahead_point[0] - current_pose.x_mm
        dy = lookahead_point[1] - current_pose.y_mm
        local_x =  dx * math.cos(-current_pose.theta_rad) - dy * math.sin(-current_pose.theta_rad)
        local_y =  dx * math.sin(-current_pose.theta_rad) + dy * math.cos(-current_pose.theta_rad)

        L = math.sqrt(local_x ** 2 + local_y ** 2)
        if L < 1e-6:
            curvature = 0.0
        else:
            curvature = (2.0 * local_y) / (L ** 2)

        omega = forward_speed_mm_s * curvature / 1000.0  # normaliza para rad/s coerente

        return PursuitCommand(
            linear_velocity_mm_s=forward_speed_mm_s,
            angular_velocity_rad_s=clamp(omega, -4.5, 4.5),
            lookahead_point=lookahead_point,
            distance_to_goal_mm=dist_to_goal,
            reached_goal=False,
        )

    def reset(self) -> None:
        """Reinicia o índice de progresso — usar ao trocar de rota."""
        self._current_index = 0

    def set_path(self, path: list[Waypoint]) -> None:
        """Substitui a rota corrente e reinicia o progresso."""
        self._path = path
        self._current_index = 0

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _distance(self, pose: Pose2D, target: Pose2D) -> float:
        return math.sqrt((target.x_mm - pose.x_mm) ** 2 + (target.y_mm - pose.y_mm) ** 2)

    def _find_lookahead_point(
        self,
        current_pose: Pose2D,
        lookahead_dist: float,
    ) -> tuple[float, float]:
        """
        Encontra o ponto no caminho à distância ``lookahead_dist`` do robô.

        Avança o índice corrente conforme o robô progride ao longo do
        caminho (evita retroceder para waypoints já ultrapassados).
        Se nenhum ponto suficientemente distante for encontrado, retorna
        o último waypoint da rota (fallback de fim de caminho).
        """
        # Avança o índice enquanto o waypoint estiver muito próximo
        while (
            self._current_index < len(self._path) - 1
            and self._distance(current_pose, self._path[self._current_index].pose) < lookahead_dist
        ):
            self._current_index += 1

        target = self._path[self._current_index].pose
        return (target.x_mm, target.y_mm)



# ============================================================================
# ORIGEM: software/navigation/obstacle_avoidance/local_obstacle_avoidance.py
# ============================================================================
"""
LocalObstacleAvoidance — desvio de obstáculos com retorno garantido à linha.

Requisito explícito do README do projeto
--------------------------------------------
"desviar obstáculos retornando corretamente à linha" — este é um requisito
funcional explícito da OBR Resgate Nível 2. A estratégia adotada combina
dois mecanismos complementares:

  1. Desvio local reativo (este módulo): decide a direção imediata de
     desvio ao detectar um obstáculo, baseado no Vector Field Histogram
     simplificado (Borenstein & Koren, 1991) usando somente o VL53L0X.

  2. Retorno por odometria (via OdometryEstimator + checkpoint): a posição
     memorizada no início do desvio serve de alvo de retorno, garantindo
     que o robô realinha com a linha original ao invés de continuar
     divergindo lateralmente.

Vector Field Histogram simplificado (VFH-lite)
--------------------------------------------------
O VFH original (Borenstein & Koren, 1991) constrói um histograma polar de
densidade de obstáculos a partir de múltiplos sensores de distância
dispostos radialmente. Como o projeto possui um único VL53L0X frontal
(sem array de sensores), esta implementação é uma simplificação (VFH-lite)
que usa apenas a leitura frontal para decidir entre três ações:

  distance > threshold_safe        → SEGUIR RETO (sem obstáculo relevante)
  threshold_avoid < d ≤ threshold_safe → DESVIAR (ainda há margem de manobra)
  d ≤ threshold_avoid               → PARAR e girar (obstáculo iminente)

A direção do desvio (esquerda vs. direita) é escolhida por HISTERESE:
o sistema mantém a última direção de desvio bem-sucedida, evitando
oscilação (chattering) entre esquerda/direita em obstáculos ambíguos —
técnica descrita como "steering angle persistence" em Borenstein & Koren
(1991, §IV).

Máquina de estados do desvio
--------------------------------
  MONITORING → obstáculo detectado → AVOIDING
  AVOIDING → obstáculo livre por N ciclos → RETURNING
  RETURNING → posição original realinhada (heading ≈ original) → MONITORING

Referências:
  Borenstein, J. & Koren, Y. (1991). The Vector Field Histogram — Fast
  Obstacle Avoidance for Mobile Robots. IEEE Trans. Robotics and
  Automation, 7(3), 278–288.
"""

from enum import Enum, auto



class AvoidanceState(Enum):
    """Estado interno da sub-FSM de desvio."""
    MONITORING = auto()   # operação normal, monitorando obstáculos
    AVOIDING   = auto()   # desviando ativamente de um obstáculo
    RETURNING  = auto()   # retornando ao heading original pós-desvio


class AvoidanceDirection(Enum):
    LEFT  = auto()
    RIGHT = auto()


class LocalObstacleAvoidance:
    """
    Estratégia reativa de desvio de obstáculos com retorno garantido à linha.

    Uso típico (dentro do laço deliberativo, alimentado por FusedPerception
    da Fase 4):
        avoider = LocalObstacleAvoidance()
        result = avoider.update(distance_mm=60.0, current_pose=pose)
        if result.action == AvoidanceState.AVOIDING:
            # aplica omega de desvio na direção result.direction
            ...
    """

    __slots__ = (
        "_threshold_safe_mm", "_threshold_avoid_mm",
        "_state", "_last_direction",
        "_saved_heading_rad", "_clear_cycles",
        "_clear_cycles_required",
    )

    def __init__(
        self,
        threshold_safe_mm: float = 150.0,
        threshold_avoid_mm: float = 60.0,
        clear_cycles_required: int = 5,
    ) -> None:
        """
        Args:
            threshold_safe_mm:  Distância acima da qual não há obstáculo relevante.
            threshold_avoid_mm: Distância abaixo da qual o desvio é urgente (girar).
            clear_cycles_required: Ciclos consecutivos livres antes de considerar
                                   o obstáculo superado (evita oscilação).
        """
        self._threshold_safe_mm  = threshold_safe_mm
        self._threshold_avoid_mm = threshold_avoid_mm
        self._state = AvoidanceState.MONITORING
        self._last_direction: AvoidanceDirection = AvoidanceDirection.LEFT
        self._saved_heading_rad: float = 0.0
        self._clear_cycles = 0
        self._clear_cycles_required = clear_cycles_required

    def update(
        self,
        distance_mm: float,
        current_pose: Pose2D,
    ) -> "AvoidanceResult":
        """
        Atualiza a sub-FSM de desvio com uma nova leitura de distância.

        Args:
            distance_mm:   Leitura atual do VL53L0X frontal.
            current_pose:  Pose atual do robô (para memorizar heading original).

        Returns:
            AvoidanceResult com o estado e ação recomendada.
        """
        if self._state == AvoidanceState.MONITORING:
            if distance_mm <= self._threshold_safe_mm:
                self._saved_heading_rad = current_pose.theta_rad
                self._state = AvoidanceState.AVOIDING
                self._clear_cycles = 0
                # Histerese: mantém a última direção bem-sucedida se ainda válida
                direction = self._last_direction
                return AvoidanceResult(self._state, direction, distance_mm, urgent=(
                    distance_mm <= self._threshold_avoid_mm
                ))
            return AvoidanceResult(self._state, None, distance_mm, urgent=False)

        elif self._state == AvoidanceState.AVOIDING:
            if distance_mm > self._threshold_safe_mm:
                self._clear_cycles += 1
                if self._clear_cycles >= self._clear_cycles_required:
                    self._state = AvoidanceState.RETURNING
                    return AvoidanceResult(self._state, None, distance_mm, urgent=False)
            else:
                self._clear_cycles = 0

            urgent = distance_mm <= self._threshold_avoid_mm
            return AvoidanceResult(self._state, self._last_direction, distance_mm, urgent=urgent)

        elif self._state == AvoidanceState.RETURNING:
            heading_error = abs(normalize_angle_rad(
                current_pose.theta_rad - self._saved_heading_rad
            ))
            if heading_error < 0.05:   # ~3 graus de tolerância
                self._state = AvoidanceState.MONITORING
                return AvoidanceResult(self._state, None, distance_mm, urgent=False)

            # Direção de retorno: oposta à direção de desvio original
            return_direction = (
                AvoidanceDirection.RIGHT if self._last_direction == AvoidanceDirection.LEFT
                else AvoidanceDirection.LEFT
            )
            return AvoidanceResult(self._state, return_direction, distance_mm, urgent=False)

        return AvoidanceResult(self._state, None, distance_mm, urgent=False)

    def set_preferred_direction(self, direction: AvoidanceDirection) -> None:
        """
        Define a direção preferencial de desvio (ex.: com base no mapa
        conhecido de um obstáculo lateral detectado por HuskyLens).
        """
        self._last_direction = direction

    def reset(self) -> None:
        """Reinicia a sub-FSM — usar ao trocar de contexto (ex.: nova sub-missão)."""
        self._state = AvoidanceState.MONITORING
        self._clear_cycles = 0

    @property
    def state(self) -> AvoidanceState:
        return self._state


from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AvoidanceResult:
    """Resultado de uma atualização da sub-FSM de desvio."""
    action: AvoidanceState
    direction: AvoidanceDirection | None
    distance_mm: float
    urgent: bool   # True se a distância está abaixo do limiar de urgência



# ============================================================================
# ORIGEM: software/navigation/checkpoint/checkpoint_manager.py
# ============================================================================
"""
CheckpointManager — pontos de controle para correção de deriva de odometria.

Papel no sistema: mitigação de dead reckoning drift
--------------------------------------------------------
Conforme documentado em OdometryEstimator (localization/), a odometria pura
acumula erro sem limite ao longo da distância percorrida. O CheckpointManager
implementa a estratégia de mitigação: sempre que uma referência espacial
ABSOLUTA e conhecida é detectada (marcação de cor, entrada/saída de sala),
a pose estimada é "ancorada" a essa referência, zerando o erro acumulado
desde o checkpoint anterior.

Esta técnica é uma versão simplificada de "loop closure" em SLAM (Thrun
et al., 2005, cap. 11): não há otimização de grafo de pose completa, apenas
reset direto — adequado para o escopo de curto alcance e única passagem
por sala de resgate da OBR (não há revisita ao mesmo local que exigiria
otimização retroativa).

Tipos de checkpoint no contexto do projeto
------------------------------------------
  ENTRY_MARKER: entrada da sala de resgate (faixa prateada) — reset da
    pose para origem (0,0,0) do sistema de coordenadas local da sala.

  EXIT_MARKER: saída da sala de resgate (faixa preta) — não reseta pose,
    mas registra a posição final para relatório de missão.

  INTERSECTION: cruzamento conhecido no percurso principal — pode ser
    usado para validar progresso ao longo do percurso (fase futura).

  MANUAL: checkpoint definido programaticamente (ex.: início da missão).

Modelo de dados: histórico de checkpoints
--------------------------------------------
Mantém um histórico de todos os checkpoints atravessados, permitindo:
  1. Reconstruir a trajetória segmentada por trechos de confiança conhecida;
  2. Calcular a incerteza acumulada desde o último checkpoint (delegado a
     OdometryEstimator.estimated_uncertainty_mm(), resetado a cada anchor).
"""

from dataclasses import dataclass, field
from enum import Enum, auto



class CheckpointType(Enum):
    ENTRY_MARKER = auto()
    EXIT_MARKER  = auto()
    INTERSECTION = auto()
    MANUAL       = auto()


@dataclass(frozen=True, slots=True)
class Checkpoint:
    """Registro imutável de um ponto de controle atravessado."""
    checkpoint_type: CheckpointType
    reference_pose: Pose2D            # pose "verdadeira" atribuída neste ponto
    odometry_pose_before: Pose2D      # pose estimada pela odometria antes do reset
    timestamp_ms: int = field(default_factory=monotonic_timestamp_ms)
    label: str = ""

    @property
    def correction_magnitude_mm(self) -> float:
        """Magnitude do erro corrigido neste checkpoint (deriva detectada)."""
        import math
        dx = self.reference_pose.x_mm - self.odometry_pose_before.x_mm
        dy = self.reference_pose.y_mm - self.odometry_pose_before.y_mm
        return math.sqrt(dx ** 2 + dy ** 2)


class CheckpointManager:
    """
    Gerencia o histórico de checkpoints e coordena o reset de odometria.

    Uso típico (integrado com OdometryEstimator, Fase 6/localization):
        manager = CheckpointManager(odometry_estimator)
        # Ao detectar faixa prateada (entrada da sala):
        manager.register_checkpoint(
            CheckpointType.ENTRY_MARKER,
            reference_pose=Pose2D(0.0, 0.0, 0.0),   # origem da sala
            label="entrada_sala_resgate",
        )
    """

    __slots__ = ("_odometry", "_history")

    def __init__(self, odometry_estimator) -> None:
        """
        Args:
            odometry_estimator: Instância de OdometryEstimator (Fase 6,
                                localization/) cuja pose será corrigida.
        """
        self._odometry = odometry_estimator
        self._history: list[Checkpoint] = []

    def register_checkpoint(
        self,
        checkpoint_type: CheckpointType,
        reference_pose: Pose2D,
        label: str = "",
    ) -> Checkpoint:
        """
        Registra um checkpoint e ancora a pose da odometria à referência.

        Args:
            checkpoint_type: Tipo semântico do checkpoint.
            reference_pose:  Pose de referência absoluta conhecida.
            label:           Rótulo descritivo para diagnóstico.

        Returns:
            Checkpoint criado, incluindo a magnitude do erro corrigido.
        """
        pose_before = self._odometry.pose

        checkpoint = Checkpoint(
            checkpoint_type=checkpoint_type,
            reference_pose=reference_pose,
            odometry_pose_before=pose_before,
            label=label,
        )
        self._history.append(checkpoint)

        # Ancora a odometria à referência conhecida (correção de deriva)
        self._odometry.reset_pose(reference_pose)

        return checkpoint

    @property
    def history(self) -> list[Checkpoint]:
        """Cópia do histórico completo de checkpoints atravessados."""
        return list(self._history)

    @property
    def last_checkpoint(self) -> Checkpoint | None:
        return self._history[-1] if self._history else None

    def total_drift_corrected_mm(self) -> float:
        """Soma da magnitude de correção de todos os checkpoints — métrica de qualidade."""
        return sum(cp.correction_magnitude_mm for cp in self._history)

    def checkpoints_of_type(self, checkpoint_type: CheckpointType) -> list[Checkpoint]:
        """Filtra o histórico por tipo de checkpoint."""
        return [cp for cp in self._history if cp.checkpoint_type == checkpoint_type]



# ============================================================================
# ORIGEM: software/rescue/victim_manager/victim_manager.py
# ============================================================================
"""
VictimManager — registro central e priorização de vítimas detectadas.

Papel na arquitetura de resgate
-----------------------------------
O VictimManager é o **Repository** (Evans, 2003, cap. 6) das entidades
VictimRecord ao longo de toda a missão de resgate. Centraliza:

  1. Registro de novas detecções (deduplicação por proximidade espacial);
  2. Consulta de vítimas pendentes, ordenadas por prioridade de captura;
  3. Transição de status ao longo do ciclo de vida (DETECTED → CONFIRMED
     → CAPTURED → STORED → DEPOSITED);
  4. Fonte única de verdade para o RescueStrategy (Fase 7) decidir a
     próxima ação.

Esta centralização evita que múltiplos módulos (VictimDetector, HSM,
GrabberController) mantenham cópias divergentes do estado de cada vítima
— um antipadrão comum em sistemas distribuídos sem fonte única de verdade
(Fowler, 2002, "Single Source of Truth").

Política de deduplicação
----------------------------
Duas detecções são consideradas a MESMA vítima se suas posições estimadas
estão a menos de ``DEDUP_RADIUS_MM`` uma da outra. Isso evita registrar
a mesma vítima múltiplas vezes conforme o robô se move pela sala e a
re-detecta em ângulos/distâncias diferentes.

Política de priorização
----------------------------
A ordem de captura afeta diretamente a pontuação da missão (tempo é o
recurso mais escasso). A heurística de priorização (delegada ao
RescueStrategy via callback) tipicamente considera:
  - Distância da vítima à posição atual do robô (minimizar deslocamento)
  - Tipo de vítima (se o regulamento pontuar tipos diferentemente)
  - Confiança da detecção (evitar perseguir falsos positivos)

Referências:
  Evans, E. (2003). Domain-Driven Design. Addison-Wesley, cap. 6 (Repository).
  Fowler, M. (2002). Patterns of Enterprise Application Architecture.
  Addison-Wesley.
"""

import math
from typing import Callable


# Raio de deduplicação: detecções dentro deste raio são a mesma vítima
_DEDUP_RADIUS_MM = 150.0

# Assinatura da função de prioridade: (vítima, pose_atual_robô) -> score (menor = mais prioritário)
PriorityFn = Callable[[VictimRecord, Pose2D], float]


def _default_priority(victim: VictimRecord, robot_pose: Pose2D) -> float:
    """
    Função de prioridade padrão: distância euclidiana até a vítima.

    Vítimas mais próximas são priorizadas — minimiza distância total
    percorrida durante a fase FIND_VICTIMS/PICK_VICTIM, análogo à
    heurística "nearest neighbor" do Problema do Caixeiro Viajante (TSP)
    aplicada de forma gulosa (greedy), sem otimização global.
    """
    if victim.position is None:
        return math.inf   # posição desconhecida → menor prioridade possível
    dx = victim.position.x_mm - robot_pose.x_mm
    dy = victim.position.y_mm - robot_pose.y_mm
    return math.sqrt(dx ** 2 + dy ** 2)


class VictimManager:
    """
    Repository central de VictimRecord ao longo da missão de resgate.

    Uso típico:
        manager = VictimManager()
        manager.register(victim_type=VictimType.LIVE, position=pose)
        next_victim = manager.get_next_priority(robot_pose=current_pose)
        manager.advance_status(next_victim.victim_id, VictimStatus.CAPTURED)
    """

    __slots__ = ("_victims", "_priority_fn", "_dedup_radius_mm")

    def __init__(
        self,
        priority_fn: PriorityFn | None = None,
        dedup_radius_mm: float = _DEDUP_RADIUS_MM,
    ) -> None:
        """
        Args:
            priority_fn:      Função de priorização customizável
                              (default: distância euclidiana ao robô).
            dedup_radius_mm:  Raio de deduplicação espacial.
        """
        self._victims: dict[str, VictimRecord] = {}
        self._priority_fn = priority_fn or _default_priority
        self._dedup_radius_mm = dedup_radius_mm

    # ------------------------------------------------------------------
    # Registro
    # ------------------------------------------------------------------

    def register(
        self,
        victim_type: VictimType,
        position: Pose2D | None = None,
    ) -> VictimRecord | None:
        """
        Registra uma nova detecção de vítima, com deduplicação espacial.

        Args:
            victim_type: Tipo classificado (LIVE ou DEAD).
            position:    Posição estimada (odometria + observação relativa).
                        None se a posição ainda não pôde ser calculada.

        Returns:
            VictimRecord recém-criado, ou None se foi identificada como
            duplicata de uma vítima já registrada (nenhum novo registro criado).
        """
        if position is not None:
            duplicate = self._find_duplicate(position, victim_type)
            if duplicate is not None:
                return None   # já registrada — ignora nova detecção

        record = VictimRecord(
            victim_id=generate_id("vt"),
            victim_type=victim_type,
            status=VictimStatus.DETECTED,
            detected_at_ms=monotonic_timestamp_ms(),
            position=position,
        )
        self._victims[record.victim_id] = record
        return record

    def _find_duplicate(
        self,
        position: Pose2D,
        victim_type: VictimType,
    ) -> VictimRecord | None:
        """
        Busca uma vítima já registrada do MESMO TIPO dentro do raio de deduplicação.

        A comparação é restrita ao mesmo victim_type: duas vítimas de tipos
        diferentes (uma viva/prateada, outra morta/preta) nunca são a mesma
        entidade física, mesmo que suas posições estimadas coincidam por
        erro de localização — a distinção de cor (TCS34725) é mais confiável
        que a proximidade espacial nesse caso específico.
        """
        for victim in self._victims.values():
            if victim.victim_type != victim_type:
                continue
            if victim.position is None:
                continue
            dx = victim.position.x_mm - position.x_mm
            dy = victim.position.y_mm - position.y_mm
            if math.sqrt(dx ** 2 + dy ** 2) <= self._dedup_radius_mm:
                return victim
        return None

    # ------------------------------------------------------------------
    # Consulta e priorização
    # ------------------------------------------------------------------

    def get_pending(self) -> list[VictimRecord]:
        """Retorna todas as vítimas ainda não capturadas (status DETECTED/CONFIRMED)."""
        return [
            v for v in self._victims.values()
            if v.status in (VictimStatus.DETECTED, VictimStatus.CONFIRMED)
        ]

    def get_next_priority(self, robot_pose: Pose2D) -> VictimRecord | None:
        """
        Retorna a vítima pendente de maior prioridade (menor score).

        Args:
            robot_pose: Pose atual do robô, usada pela função de prioridade.

        Returns:
            VictimRecord de maior prioridade, ou None se não há pendentes.
        """
        pending = self.get_pending()
        if not pending:
            return None
        return min(pending, key=lambda v: self._priority_fn(v, robot_pose))

    def get_by_id(self, victim_id: str) -> VictimRecord | None:
        return self._victims.get(victim_id)

    def get_by_status(self, status: VictimStatus) -> list[VictimRecord]:
        return [v for v in self._victims.values() if v.status == status]

    def get_stored(self) -> list[VictimRecord]:
        """Vítimas atualmente armazenadas nos compartimentos (aguardando depósito)."""
        return self.get_by_status(VictimStatus.STORED)

    # ------------------------------------------------------------------
    # Transição de ciclo de vida
    # ------------------------------------------------------------------

    def advance_status(self, victim_id: str, new_status: VictimStatus) -> VictimRecord:
        """
        Avança o status de uma vítima, preservando o histórico de transições.

        Raises:
            KeyError: Se victim_id não corresponde a nenhum registro.
        """
        victim = self._victims.get(victim_id)
        if victim is None:
            raise KeyError(f"Vítima '{victim_id}' não encontrada no VictimManager")
        victim.advance_status(new_status)
        return victim

    # ------------------------------------------------------------------
    # Estatísticas de missão
    # ------------------------------------------------------------------

    @property
    def total_detected(self) -> int:
        return len(self._victims)

    @property
    def total_captured(self) -> int:
        return len(self.get_by_status(VictimStatus.CAPTURED)) + \
               len(self.get_by_status(VictimStatus.STORED)) + \
               len(self.get_by_status(VictimStatus.DEPOSITED))

    @property
    def total_deposited(self) -> int:
        return len(self.get_by_status(VictimStatus.DEPOSITED))

    def summary(self) -> dict:
        """Resumo de missão para relatório final (telemetria, logs)."""
        return {
            "total_detected":   self.total_detected,
            "total_captured":   self.total_captured,
            "total_deposited":  self.total_deposited,
            "live_count":  sum(1 for v in self._victims.values() if v.victim_type == VictimType.LIVE),
            "dead_count":  sum(1 for v in self._victims.values() if v.victim_type == VictimType.DEAD),
        }



# ============================================================================
# ORIGEM: software/rescue/storage/compartment_manager.py
# ============================================================================
"""
CompartmentManager — gestão dos compartimentos físicos de armazenamento.

Requisito regulamentar (README do projeto)
----------------------------------------------
"O robô possui dois compartimentos independentes: compartimento para
vítimas vivas (prateadas) e compartimento para vítimas mortas (pretas).
O armazenamento interno permite o transporte simultâneo de múltiplas
vítimas antes da etapa de deposição."

Modelo: recurso com capacidade finita (Bin Packing simplificado)
----------------------------------------------------------------------
Cada compartimento é modelado como um **contêiner de capacidade finita**
(config/robot.yaml define a capacidade de cada um). A alocação de uma
vítima capturada ao compartimento correto é trivial (tipo determina
compartimento diretamente — não há problema de otimização de empacotamento
real, pois não há restrição de tamanho/peso entre vítimas do projeto).

A decisão de negócio relevante é: **quando os compartimentos estão cheios,
o robô deve interromper a busca por novas vítimas e ir depositar** — essa
decisão é consultada pelo RescueStrategy (Fase 7) através do predicado
``is_full()`` e ``has_capacity_for()``.

Invariante de consistência
-------------------------------
O número de vítimas em um compartimento nunca pode exceder sua capacidade
configurada. Qualquer tentativa de `store()` além da capacidade levanta
uma exceção — esta invariante é verificada em toda operação de escrita,
seguindo o princípio de "fail fast" (Shore & Warden, 2007) para detectar
bugs de lógica de negócio o mais cedo possível (ex.: RescueStrategy
tentando armazenar sem verificar capacidade antes).

Referência: Shore, J. & Warden, S. (2007). The Art of Agile Development.
O'Reilly, cap. 15 (Fail Fast).
"""

from dataclasses import dataclass, field



class CompartmentFullException(RobotException):
    """Levantada ao tentar armazenar uma vítima em compartimento sem capacidade."""


@dataclass(slots=True)
class Compartment:
    """Estado mutável de um compartimento físico de armazenamento."""
    victim_type: VictimType
    capacity: int
    stored: list[VictimRecord] = field(default_factory=list)

    @property
    def occupied_count(self) -> int:
        return len(self.stored)

    @property
    def available_slots(self) -> int:
        return self.capacity - self.occupied_count

    @property
    def is_full(self) -> bool:
        return self.occupied_count >= self.capacity

    @property
    def is_empty(self) -> bool:
        return self.occupied_count == 0


class CompartmentManager:
    """
    Gerencia os dois compartimentos físicos (vivas/prateadas e mortas/pretas).

    Uso típico:
        manager = CompartmentManager(live_capacity=3, dead_capacity=3)
        manager.store(victim_record)               # após captura confirmada
        if manager.is_full(VictimType.LIVE):
            # decisão de ir depositar (RescueStrategy)
            ...
        deposited = manager.release_all(VictimType.LIVE)  # ao depositar
    """

    __slots__ = ("_compartments",)

    def __init__(
        self,
        live_capacity: int = 3,
        dead_capacity: int = 3,
    ) -> None:
        self._compartments: dict[VictimType, Compartment] = {
            VictimType.LIVE: Compartment(victim_type=VictimType.LIVE, capacity=live_capacity),
            VictimType.DEAD: Compartment(victim_type=VictimType.DEAD, capacity=dead_capacity),
        }

    # ------------------------------------------------------------------
    # Operações de armazenamento
    # ------------------------------------------------------------------

    def store(self, victim: VictimRecord) -> None:
        """
        Armazena uma vítima capturada no compartimento correspondente ao seu tipo.

        Raises:
            CompartmentFullException: Se o compartimento já está no limite.
        """
        compartment = self._compartments[victim.victim_type]
        if compartment.is_full:
            raise CompartmentFullException(
                f"Compartimento '{victim.victim_type.name}' está cheio "
                f"({compartment.occupied_count}/{compartment.capacity})",
                context={
                    "victim_id": victim.victim_id,
                    "capacity": compartment.capacity,
                },
            )
        compartment.stored.append(victim)

    def release_all(self, victim_type: VictimType) -> list[VictimRecord]:
        """
        Remove e retorna todas as vítimas armazenadas de um tipo (ao depositar).

        Args:
            victim_type: Tipo do compartimento a esvaziar.

        Returns:
            Lista das vítimas removidas (para atualização de status via
            VictimManager.advance_status para DEPOSITED).
        """
        compartment = self._compartments[victim_type]
        released = list(compartment.stored)
        compartment.stored.clear()
        return released

    def release_all_both(self) -> dict[VictimType, list[VictimRecord]]:
        """Esvazia ambos os compartimentos de uma vez (depósito completo)."""
        return {
            VictimType.LIVE: self.release_all(VictimType.LIVE),
            VictimType.DEAD: self.release_all(VictimType.DEAD),
        }

    # ------------------------------------------------------------------
    # Consulta de capacidade
    # ------------------------------------------------------------------

    def is_full(self, victim_type: VictimType) -> bool:
        return self._compartments[victim_type].is_full

    def has_capacity_for(self, victim_type: VictimType, count: int = 1) -> bool:
        """True se há espaço para armazenar ``count`` vítimas adicionais deste tipo."""
        return self._compartments[victim_type].available_slots >= count

    def any_full(self) -> bool:
        """True se QUALQUER compartimento está cheio."""
        return any(c.is_full for c in self._compartments.values())

    def all_full(self) -> bool:
        """True se AMBOS os compartimentos estão cheios."""
        return all(c.is_full for c in self._compartments.values())

    def all_empty(self) -> bool:
        """True se AMBOS os compartimentos estão vazios."""
        return all(c.is_empty for c in self._compartments.values())

    def total_stored(self) -> int:
        """Total de vítimas atualmente armazenadas (ambos compartimentos)."""
        return sum(c.occupied_count for c in self._compartments.values())

    def get_compartment(self, victim_type: VictimType) -> Compartment:
        """Acesso somente-leitura ao estado de um compartimento (para diagnóstico)."""
        return self._compartments[victim_type]

    def summary(self) -> dict:
        """Resumo do estado de ambos os compartimentos."""
        return {
            vt.name: {
                "occupied": c.occupied_count,
                "capacity": c.capacity,
                "available": c.available_slots,
            }
            for vt, c in self._compartments.items()
        }



# ============================================================================
# ORIGEM: software/rescue/grabber/grabber_orchestrator.py
# ============================================================================
"""
GrabberOrchestrator — coordenação da captura física no nível deliberativo (Pi5).

Distinção arquitetural: GrabberController (Pi Zero) vs. GrabberOrchestrator (Pi5)
------------------------------------------------------------------------------------
A Fase 3 implementou o `GrabberController` no Pi Zero: uma sub-FSM temporal
que executa a coreografia física da garra (OPENING → LOWERING → GRASPING →
ELEVATING → TRANSPORTING → RELEASING → RETURNING) por acionamento direto
de servos, sem qualquer decisão de alto nível.

O `GrabberOrchestrator` (Fase 7, Pi5) opera em uma camada acima: decide
QUANDO disparar a captura, ENVIA o comando via Pi5Bridge/UART, e aguarda
a CONFIRMAÇÃO de conclusão antes de notificar a máquina de estados (Fase 5).
Esta separação reflete a arquitetura de três camadas (Gat, 1998): a
camada reativa executa; a camada executiva decide e monitora.

Fluxo de mensagens (Pi5 → Pi Zero → Pi5)
--------------------------------------------
  1. Pi5: GrabberOrchestrator.request_capture(victim_type)
       → monta Message(command=GRABBER_OPEN, payload={...})
       → Pi5Bridge.send_to_pi5() [na verdade envia PARA o Pi Zero]
  2. Pi Zero: Pi5Bridge recebe → despacha em Topics.GRABBER_COMMAND
       → GrabberController.start_pick() inicia a sequência assíncrona
  3. Pi Zero: ao concluir, publica REQUEST_STATUS com resultado
       → Pi5Bridge.send_to_pi5() retorna ao Pi5
  4. Pi5: GrabberOrchestrator recebe confirmação → publica VictimCapturedEvent
       → HSM (Fase 5) avança PICK_VICTIM → STORE_VICTIM

Timeout de segurança
------------------------
Como a sequência física da garra tem duração determinística conhecida
(~4.5s, ver GrabberController da Fase 3), o Orchestrator aplica um timeout
de segurança: se a confirmação não chegar dentro de ``timeout_s``, a
captura é considerada FALHA (não trava a missão indefinidamente aguardando
uma mensagem que pode ter sido perdida por falha de comunicação).

Referência: Gat, E. (1998). On Three-Layer Architectures. AI and Mobile
Robots, AAAI Press, pp. 195-210.
"""

import threading
from dataclasses import dataclass
from enum import Enum, auto
from typing import Callable, TYPE_CHECKING


class CaptureResult(Enum):
    """Resultado de uma tentativa de captura reportado ao chamador."""
    SUCCESS = auto()
    TIMEOUT = auto()
    ABORTED = auto()


@dataclass(frozen=True, slots=True)
class CaptureReport:
    """Relatório imutável do desfecho de uma tentativa de captura."""
    result: CaptureResult
    victim_type: VictimType
    elapsed_ms: int


class GrabberOrchestrator:
    """
    Coordena o ciclo de captura física a partir do Pi5, comunicando-se com
    o GrabberController do Pi Zero via mensagens (Fase 1/3).

    Uso típico (dentro de EnterRescueState.PICK_VICTIM, Fase 5/8):
        orchestrator = GrabberOrchestrator(bus, logger, send_fn=bridge.send_to_pi5)
        orchestrator.request_capture(
            victim_type=VictimType.LIVE,
            on_complete=lambda report: hsm.handle_event(VictimCapturedEvent(...)),
        )
    """

    __slots__ = (
        "_bus", "_logger", "_send_fn",
        "_timeout_s", "_pending", "_lock",
    )

    def __init__(
        self,
        bus: "IMessageBus",
        logger: "ILogger",
        send_fn: Callable[[Message], None],
        timeout_s: float = 8.0,
    ) -> None:
        """
        Args:
            bus:      Barramento local do Pi5 para receber confirmações.
            logger:   Logger estruturado.
            send_fn:  Callable que envia uma Message ao Pi Zero
                     (tipicamente Pi5Bridge.send_to_pi5).
            timeout_s: Tempo máximo de espera pela confirmação de captura.
                      Deve exceder a duração da sequência física (~4.5s,
                      Fase 3) com margem de segurança.
        """
        self._bus = bus
        self._logger = logger
        self._send_fn = send_fn
        self._timeout_s = timeout_s
        self._pending: bool = False
        self._lock = threading.Lock()

    def request_capture(
        self,
        victim_type: VictimType,
        on_complete: Callable[[CaptureReport], None],
    ) -> None:
        """
        Dispara uma captura assíncrona e aguarda confirmação em thread dedicada.

        Args:
            victim_type: Tipo da vítima a ser capturada (determina compartimento).
            on_complete: Callback invocado com o CaptureReport ao final
                        (sucesso, timeout ou aborto).

        Raises:
            RuntimeError: Se já houver uma captura em andamento.
        """
        with self._lock:
            if self._pending:
                raise RuntimeError(
                    "GrabberOrchestrator: captura já em andamento — "
                    "aguarde conclusão antes de solicitar nova captura"
                )
            self._pending = True

        start_ms = monotonic_timestamp_ms()

        cmd = GrabberCommand(action=GrabberState.OPENING)
        msg = Message(
            origin=MessageOrigin.PI5,
            destination=MessageOrigin.PI_ZERO,
            command=CommandType.GRABBER_OPEN,
            payload={"victim_type": victim_type.value},
            priority=MessagePriority.HIGH,
        )

        self._logger.info("Solicitando captura ao Pi Zero", tipo=victim_type.name)
        self._send_fn(msg)

        # Thread dedicada de espera com timeout — não bloqueia o chamador
        wait_thread = threading.Thread(
            target=self._wait_for_confirmation,
            args=(victim_type, start_ms, on_complete),
            daemon=True,
            name="GrabberOrchestrator-Wait",
        )
        wait_thread.start()

    @property
    def is_pending(self) -> bool:
        with self._lock:
            return self._pending

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _wait_for_confirmation(
        self,
        victim_type: VictimType,
        start_ms: int,
        on_complete: Callable[[CaptureReport], None],
    ) -> None:
        """
        Aguarda confirmação via evento de barramento com timeout.

        Usa threading.Event como mecanismo de sincronização entre a
        thread de espera e o callback do barramento que sinaliza chegada
        da confirmação — padrão clássico de "future/promise" simplificado.
        """
        confirmation_event = threading.Event()
        result_holder: dict = {"result": CaptureResult.TIMEOUT}

        def on_status_message(msg: Message) -> None:
            if msg.command == CommandType.REQUEST_STATUS:
                payload_state = msg.payload.get("grabber_state")
                if payload_state == GrabberState.IDLE.name:
                    result_holder["result"] = CaptureResult.SUCCESS
                    confirmation_event.set()

        self._bus.subscribe(Topics.DIAGNOSTICS, on_status_message)

        confirmed = confirmation_event.wait(timeout=self._timeout_s)
        self._bus.unsubscribe(Topics.DIAGNOSTICS, on_status_message)

        elapsed = monotonic_timestamp_ms() - start_ms
        result = result_holder["result"] if confirmed else CaptureResult.TIMEOUT

        if result == CaptureResult.TIMEOUT:
            self._logger.error(
                "Timeout aguardando confirmação de captura",
                tipo=victim_type.name, timeout_s=self._timeout_s,
            )
        else:
            self._logger.info(
                "Captura confirmada", tipo=victim_type.name, elapsed_ms=elapsed,
            )

        with self._lock:
            self._pending = False

        report = CaptureReport(result=result, victim_type=victim_type, elapsed_ms=elapsed)
        try:
            on_complete(report)
        except Exception as exc:
            self._logger.error("Exceção no callback on_complete", erro=str(exc))



# ============================================================================
# ORIGEM: software/rescue/deposit/deposit_coordinator.py
# ============================================================================
"""
DepositCoordinator — coordenação da fase de depósito de vítimas.

Papel no ciclo de resgate
-----------------------------
Ao decidir que é hora de depositar (compartimentos cheios ou todas as
vítimas conhecidas já capturadas), o DepositCoordinator:

  1. Consulta a posição da área de depósito (conhecida a priori ou
     descoberta durante o MAP_ROOM — Fase 6/mapping);
  2. Utiliza o TrajectoryFollower (Fase 6) para navegar até lá;
  3. Aciona a garra (via GrabberOrchestrator) em modo RELEASE para cada
     vítima armazenada, sequencialmente;
  4. Libera os compartimentos (CompartmentManager.release_all) e atualiza
     o VictimManager para status DEPOSITED.

Estratégia de depósito sequencial vs. simultâneo
------------------------------------------------------
A garra física (Fase 3, GrabberController) processa UMA vítima por vez —
não há mecanismo de liberação simultânea de múltiplas vítimas armazenadas.
O DepositCoordinator, portanto, implementa uma fila de depósito sequencial:
cada vítima armazenada é liberada em uma chamada independente ao
GrabberOrchestrator, aguardando confirmação antes de prosseguir à próxima.

Esta abordagem sequencial (Command Queue pattern) garante que uma falha
em uma liberação individual (ex.: timeout de confirmação) não corrompa
o estado das demais vítimas ainda armazenadas — cada depósito é atômico
do ponto de vista do VictimManager.

Máquina de estados do processo de depósito
------------------------------------------------
  NAVIGATING → robô se desloca até a área de depósito (TrajectoryFollower)
  DEPOSITING → sequência de liberação de cada vítima armazenada
  COMPLETE   → todos os compartimentos vazios, pronto para retomar busca
                ou sair da sala (dependendo da estratégia, Fase 7/rescue_strategy)
"""

from enum import Enum, auto
from typing import Callable, TYPE_CHECKING


class DepositPhase(Enum):
    """Fase corrente do processo de depósito."""
    IDLE        = auto()
    NAVIGATING  = auto()
    DEPOSITING  = auto()
    COMPLETE    = auto()


class DepositCoordinator:
    """
    Orquestra a navegação até a área de depósito e a liberação sequencial
    de todas as vítimas armazenadas.

    Uso típico (dentro de EnterRescueState.DEPOSIT, Fase 5/8):
        coordinator = DepositCoordinator(
            compartment_mgr, victim_mgr, grabber_orchestrator, logger,
        )
        coordinator.start_deposit(
            deposit_area_pose=known_deposit_pose,
            on_complete=lambda n: hsm.handle_event(DepositCompleteEvent(total_deposited=n)),
        )
    """

    __slots__ = (
        "_compartments", "_victims", "_grabber", "_logger",
        "_phase", "_deposit_queue", "_deposited_count", "_on_complete",
    )

    def __init__(
        self,
        compartment_manager: "CompartmentManager",
        victim_manager: "VictimManager",
        grabber_orchestrator: "GrabberOrchestrator",
        logger: "ILogger",
    ) -> None:
        self._compartments = compartment_manager
        self._victims = victim_manager
        self._grabber = grabber_orchestrator
        self._logger = logger
        self._phase = DepositPhase.IDLE
        self._deposit_queue: list = []
        self._deposited_count = 0
        self._on_complete: Callable[[int], None] | None = None

    def start_deposit(self, on_complete: Callable[[int], None]) -> None:
        """
        Inicia a sequência de depósito de todas as vítimas armazenadas.

        Pré-condição: o robô já deve estar posicionado na área de depósito
        (navegação até lá é responsabilidade do Decision Engine/RescueStrategy,
        que usa TrajectoryFollower antes de chamar este método).

        Args:
            on_complete: Callback invocado com o total de vítimas depositadas
                        ao final de toda a sequência.
        """
        if self._phase != DepositPhase.IDLE and self._phase != DepositPhase.COMPLETE:
            self._logger.warning("DepositCoordinator: depósito já em andamento — ignorado")
            return

        released = self._compartments.release_all_both()
        self._deposit_queue = released[VictimType.LIVE] + released[VictimType.DEAD]
        self._deposited_count = 0
        self._on_complete = on_complete
        self._phase = DepositPhase.DEPOSITING

        self._logger.info(
            "Iniciando depósito de vítimas",
            total_na_fila=len(self._deposit_queue),
        )

        if not self._deposit_queue:
            self._finish()
            return

        self._deposit_next()

    @property
    def phase(self) -> DepositPhase:
        return self._phase

    @property
    def remaining_in_queue(self) -> int:
        return len(self._deposit_queue)

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _deposit_next(self) -> None:
        """Aciona a liberação da próxima vítima na fila."""
        if not self._deposit_queue:
            self._finish()
            return

        victim = self._deposit_queue[0]
        self._logger.info(
            "Liberando vítima",
            victim_id=victim.victim_id, tipo=victim.victim_type.name,
            restantes=len(self._deposit_queue),
        )
        self._grabber.request_capture(
            victim_type=victim.victim_type,   # reutiliza canal de comando (RELEASE, não OPEN)
            on_complete=self._on_release_complete,
        )

    def _on_release_complete(self, report: "CaptureReport") -> None:
        """Callback chamado ao confirmar a liberação de uma vítima."""

        if not self._deposit_queue:
            return   # proteção defensiva contra chamada duplicada

        victim = self._deposit_queue.pop(0)

        if report.result == CaptureResult.SUCCESS:
            self._victims.advance_status(victim.victim_id, VictimStatus.DEPOSITED)
            self._deposited_count += 1
            self._logger.info("Vítima depositada com sucesso", victim_id=victim.victim_id)
        else:
            self._logger.error(
                "Falha ao depositar vítima",
                victim_id=victim.victim_id, resultado=report.result.name,
            )

        self._deposit_next()

    def _finish(self) -> None:
        """Marca conclusão do processo e invoca o callback final."""
        self._phase = DepositPhase.COMPLETE
        self._logger.info(
            "Depósito concluído", total_depositado=self._deposited_count,
        )
        if self._on_complete:
            self._on_complete(self._deposited_count)
        self._phase = DepositPhase.IDLE



# ============================================================================
# ORIGEM: software/rescue/rescue_strategy/rescue_strategy.py
# ============================================================================
"""
RescueStrategy — orquestrador de decisões de alto nível da missão de resgate.

Papel na arquitetura: Strategy + Facade sobre os subsistemas de resgate
----------------------------------------------------------------------------
O RescueStrategy é o único ponto de decisão "o que fazer agora" durante
a fase ENTER_RESCUE. Ele NÃO executa ações diretamente — delega a:
  VictimManager        → quem é a próxima vítima prioritária
  CompartmentManager    → há espaço para capturar mais uma?
  GrabberOrchestrator    → executar captura/liberação física
  DepositCoordinator     → processo de depósito quando necessário

Esta centralização de decisão (sem centralização de execução) segue o
padrão Facade (Gamma et al., 1994, p. 185): simplifica a interação da
máquina de estados (Fase 5) com o subsistema de resgate complexo,
expondo uma interface mínima: ``decide_next_action()``.

Heurística de decisão: capacidade limitada (Knapsack simplificado)
------------------------------------------------------------------------
O problema de decidir "continuar capturando vs. ir depositar agora" é
uma instância simplificada do Problema da Mochila (Knapsack Problem,
Dantzig, 1957): compartimentos com capacidade fixa, vítimas com "peso"
unitário (1 slot cada), sem otimização de valor (todas as vítimas têm
o mesmo valor de pontuação dentro do escopo desta implementação).

A política adotada é gulosa (greedy) e não uma solução ótima de Knapsack
completa — justificada por:
  1. Tempo de decisão deve ser O(1) (sem otimização combinatória em tempo real);
  2. Não há informação completa sobre TODAS as vítimas da sala antes do
     mapeamento estar completo — decisão online, não offline;
  3. O regulamento OBR não diferencia pontuação por tipo de vítima dentro
     da mesma categoria, eliminando a necessidade de otimizar "valor".

Árvore de decisão de RescueStrategy.decide_next_action()
------------------------------------------------------------
  compartimentos cheios?
    SIM → DEPOSIT
    NÃO → há vítima pendente conhecida?
      SIM → distância à vítima < distância à área de depósito × margem?
        SIM → PICK (buscar a vítima mais próxima)
        NÃO → DEPOSIT (mais eficiente depositar agora)
      NÃO → mapeamento está completo?
        SIM → DEPOSIT (não há mais nada a buscar)
        NÃO → CONTINUE_SEARCHING (continuar varredura do FIND_VICTIMS)

A comparação de distâncias (à vítima vs. à área de depósito) implementa
uma forma simplificada de "insertion heuristic" do TSP com capacidade
(Capacitated Vehicle Routing Problem — Toth & Vigo, 2002): minimizar
deslocamento total evitando ziguezague entre captura e depósito.

Referências:
  Gamma, E. et al. (1994). Design Patterns. Addison-Wesley, p. 185 (Facade).
  Dantzig, G.B. (1957). Discrete-Variable Extremum Problems. Operations
  Research, 5(2), 266–277.
  Toth, P. & Vigo, D. (2002). The Vehicle Routing Problem. SIAM.
"""

import math
from enum import Enum, auto
from typing import TYPE_CHECKING


class RescueAction(Enum):
    """Próxima ação recomendada pela estratégia de resgate."""
    PICK                = auto()   # ir capturar a próxima vítima prioritária
    DEPOSIT             = auto()   # ir depositar vítimas armazenadas
    CONTINUE_SEARCHING  = auto()   # continuar varredura visual (nenhuma vítima pendente conhecida)
    MISSION_COMPLETE    = auto()   # nada mais a fazer — sair da sala


class RescueStrategy:
    """
    Decide a próxima ação da missão de resgate combinando estado dos
    compartimentos, vítimas pendentes e progresso de mapeamento.

    Uso típico (dentro de EnterRescueState/Decision Engine, Fase 5/8):
        strategy = RescueStrategy(victim_manager, compartment_manager, logger)
        action = strategy.decide_next_action(
            robot_pose=current_pose,
            deposit_area_pose=known_deposit_pose,
            mapping_complete=grid.exploration_ratio() > 0.8,
        )
        if action == RescueAction.PICK:
            target = strategy.select_target_victim(robot_pose)
            ...
    """

    __slots__ = ("_victims", "_compartments", "_logger", "_distance_margin")

    def __init__(
        self,
        victim_manager: "VictimManager",
        compartment_manager: "CompartmentManager",
        logger: "ILogger",
        distance_margin: float = 1.3,
    ) -> None:
        """
        Args:
            victim_manager:      Repository de vítimas (Fase 7).
            compartment_manager: Gestor de capacidade física (Fase 7).
            logger:              Logger estruturado.
            distance_margin:     Fator de tolerância na comparação
                                distância-à-vítima vs. distância-ao-depósito
                                (>1.0 favorece captura antes de depositar).
        """
        self._victims = victim_manager
        self._compartments = compartment_manager
        self._logger = logger
        self._distance_margin = distance_margin

    def decide_next_action(
        self,
        robot_pose: Pose2D,
        deposit_area_pose: Pose2D,
        mapping_complete: bool,
    ) -> RescueAction:
        """
        Árvore de decisão principal da estratégia de resgate.

        Args:
            robot_pose:         Pose atual do robô (odometria, Fase 6).
            deposit_area_pose:  Pose conhecida ou estimada da área de depósito.
            mapping_complete:   True se a varredura da sala foi concluída
                               (ex.: OccupancyGrid.exploration_ratio() alto).

        Returns:
            RescueAction recomendada.
        """
        # --- Regra 1: compartimentos cheios força depósito imediato ---
        if self._compartments.all_full():
            self._logger.info("RescueStrategy: compartimentos cheios → DEPOSIT")
            return RescueAction.DEPOSIT

        next_victim = self._victims.get_next_priority(robot_pose)

        # --- Regra 2: há vítima pendente conhecida ---
        if next_victim is not None:
            victim_type = next_victim.victim_type
            if not self._compartments.has_capacity_for(victim_type):
                # Compartimento específico do tipo desta vítima está cheio,
                # mas outro tipo pode ter espaço — verifica se há QUALQUER
                # vítima pendente cujo compartimento tenha vaga.
                alternative = self._find_victim_with_capacity(robot_pose)
                if alternative is None:
                    self._logger.info(
                        "RescueStrategy: sem capacidade para vítimas pendentes → DEPOSIT"
                    )
                    return RescueAction.DEPOSIT
                next_victim = alternative

            dist_to_victim  = self._distance(robot_pose, next_victim.position) \
                if next_victim.position else math.inf
            dist_to_deposit = self._distance(robot_pose, deposit_area_pose)

            if dist_to_victim <= dist_to_deposit * self._distance_margin:
                self._logger.info(
                    "RescueStrategy: vítima próxima → PICK",
                    victim_id=next_victim.victim_id,
                    dist_vitima=round(dist_to_victim, 1),
                    dist_deposito=round(dist_to_deposit, 1),
                )
                return RescueAction.PICK
            else:
                self._logger.info(
                    "RescueStrategy: depósito mais eficiente que buscar vítima distante → DEPOSIT"
                )
                return RescueAction.DEPOSIT

        # --- Regra 3: nenhuma vítima pendente conhecida ---
        if self._compartments.total_stored() > 0:
            if mapping_complete:
                self._logger.info(
                    "RescueStrategy: mapeamento completo, vítimas armazenadas → DEPOSIT"
                )
                return RescueAction.DEPOSIT
            # Ainda há área não mapeada — vale a pena continuar procurando
            return RescueAction.CONTINUE_SEARCHING

        # --- Regra 4: nada armazenado, nada pendente ---
        if mapping_complete:
            self._logger.info("RescueStrategy: missão de resgate concluída")
            return RescueAction.MISSION_COMPLETE

        return RescueAction.CONTINUE_SEARCHING

    def select_target_victim(self, robot_pose: Pose2D) -> VictimRecord | None:
        """
        Seleciona a vítima-alvo para a próxima captura (delega ao VictimManager).

        Exposto separadamente de decide_next_action() para permitir que o
        chamador obtenha o VictimRecord completo (posição, tipo) após
        receber RescueAction.PICK.
        """
        return self._victims.get_next_priority(robot_pose)

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _find_victim_with_capacity(self, robot_pose: Pose2D) -> VictimRecord | None:
        """
        Busca a vítima pendente de maior prioridade cujo tipo ainda tem
        espaço disponível no compartimento correspondente.
        """
        pending = sorted(
            self._victims.get_pending(),
            key=lambda v: self._distance(robot_pose, v.position) if v.position else math.inf,
        )
        for victim in pending:
            if self._compartments.has_capacity_for(victim.victim_type):
                return victim
        return None

    def _distance(self, a: Pose2D, b: Pose2D) -> float:
        return math.sqrt((b.x_mm - a.x_mm) ** 2 + (b.y_mm - a.y_mm) ** 2)



# ============================================================================
# ORIGEM: software/decision_engine/mission_manager.py
# ============================================================================
"""
MissionManager — controle temporal e agregação de estatísticas da missão.

Papel na arquitetura lógica (ver Arquitetura_Lógica do projeto)
--------------------------------------------------------------------
No diagrama de arquitetura, o Decision Engine se ramifica em três filhos:
Navigation, Rescue Manager e Mission Manager. Este último é o único que
não interage diretamente com sensores/atuadores — sua responsabilidade
é temporal e administrativa:

  1. Cronometrar a tentativa (time budget da competição);
  2. Agregar estatísticas de missão (vítimas, transições de estado);
  3. Decidir QUANDO encerrar a tentativa, seja por conclusão normal
     (percurso completo) ou por esgotamento do tempo disponível.

Modelo de "orçamento de tempo" (time-budgeted execution)
--------------------------------------------------------------
Competições de robótica operam sob um orçamento de tempo fixo por
tentativa. O MissionManager implementa um monitor de tempo que, ao
aproximar-se do limite, pode alterar o comportamento do RescueStrategy
(Fase 7) — por exemplo, forçar depósito antecipado mesmo com vítimas
pendentes, pois "vítimas capturadas e não depositadas" tipicamente
pontuam menos que "vítimas depositadas com sucesso" na maioria dos
regulamentos de robótica de resgate.

O valor exato do limite de tempo (`mission_time_limit_s`) é um parâmetro
de configuração (não codificado como constante), pois varia entre edições
do regulamento — deve ser ajustado em ``config/robot.yaml`` conforme a
edição vigente da competição em que o robô for inscrito.

Zona de alerta (time pressure zone)
--------------------------------------
Análogo ao conceito de "anytime algorithm" (Zilberstein, 1996): conforme
o tempo se esgota, a estratégia deve degradar graciosamente para garantir
que ao menos o trabalho já realizado seja "salvo" (vítimas depositadas)
em vez de arriscar perder tudo tentando uma última captura ambiciosa.
O MissionManager expõe ``is_in_pressure_zone()`` para que o RescueCoordinator
(Fase 8) consulte essa condição antes de decidir buscar uma vítima distante.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING


@dataclass(slots=True)
class MissionReport:
    """Relatório final consolidado de uma tentativa — para telemetria/logs."""
    elapsed_s: float
    victims_detected: int
    victims_captured: int
    victims_deposited: int
    live_count: int
    dead_count: int
    timed_out: bool


class MissionManager:
    """
    Cronometra a missão e decide quando encerrá-la.

    Uso típico (dentro do DecisionEngine, Fase 8):
        manager = MissionManager(victim_manager, bus, logger,
                                 time_limit_s=480.0, pressure_zone_s=60.0)
        manager.start()
        # A cada ciclo deliberativo:
        if manager.check_timeout():
            # StopCommandEvent já foi publicado internamente
            ...
    """

    __slots__ = (
        "_victims", "_bus", "_logger",
        "_time_limit_s", "_pressure_zone_s",
        "_start_ms", "_stopped",
    )

    def __init__(
        self,
        victim_manager: "VictimManager",
        bus: "IMessageBus",
        logger: "ILogger",
        time_limit_s: float = 480.0,
        pressure_zone_s: float = 60.0,
    ) -> None:
        """
        Args:
            victim_manager:   Repository de vítimas (Fase 7) para agregação.
            bus:               Barramento para publicar StopCommandEvent.
            logger:            Logger estruturado.
            time_limit_s:      Orçamento de tempo total da tentativa [s].
                              AJUSTAR conforme edição vigente do regulamento.
            pressure_zone_s:   Janela final antes do limite em que a missão
                              entra em "modo conservador" (priorizar depósito).
        """
        self._victims = victim_manager
        self._bus = bus
        self._logger = logger
        self._time_limit_s = time_limit_s
        self._pressure_zone_s = pressure_zone_s
        self._start_ms: int | None = None
        self._stopped = False

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Inicia o cronômetro da missão. Idempotente (não reinicia se já ativo)."""
        if self._start_ms is not None:
            return
        self._start_ms = monotonic_timestamp_ms()
        self._stopped = False
        self._logger.info(
            "Missão iniciada — cronômetro ativo",
            limite_s=self._time_limit_s,
        )

    def reset(self) -> None:
        """Reinicia completamente o estado do gerenciador — usar entre tentativas."""
        self._start_ms = None
        self._stopped = False

    # ------------------------------------------------------------------
    # Consulta de tempo
    # ------------------------------------------------------------------

    @property
    def elapsed_s(self) -> float:
        """Tempo decorrido desde start(), em segundos. 0.0 se não iniciada."""
        if self._start_ms is None:
            return 0.0
        return (monotonic_timestamp_ms() - self._start_ms) / 1000.0

    @property
    def remaining_s(self) -> float:
        """Tempo restante até o limite configurado, em segundos (pode ser negativo)."""
        return self._time_limit_s - self.elapsed_s

    def is_in_pressure_zone(self) -> bool:
        """
        True se o tempo restante está dentro da zona de pressão final.

        Usado pelo RescueCoordinator/RescueStrategy para decidir se vale a
        pena perseguir uma vítima distante ou priorizar depósito imediato
        do que já foi capturado.
        """
        return 0.0 < self.remaining_s <= self._pressure_zone_s

    def check_timeout(self) -> bool:
        """
        Verifica se o tempo limite foi excedido e, em caso positivo,
        publica StopCommandEvent automaticamente (side-effect intencional).

        Returns:
            True se o timeout foi atingido (StopCommandEvent publicado
            nesta chamada ou em chamada anterior); False caso contrário.
        """
        if self._stopped:
            return True

        if self._start_ms is not None and self.elapsed_s >= self._time_limit_s:
            self._stopped = True
            self._logger.warning(
                "Limite de tempo da missão atingido — StopCommandEvent emitido",
                elapsed_s=round(self.elapsed_s, 1),
                limite_s=self._time_limit_s,
            )
            self._bus.publish(Topics.MISSION_ABORT, StopCommandEvent(
                source="mission_manager",
                reason=f"tempo limite de {self._time_limit_s}s excedido",
            ))
            return True
        return False

    # ------------------------------------------------------------------
    # Relatório final
    # ------------------------------------------------------------------

    def generate_report(self) -> MissionReport:
        """Gera o relatório consolidado final da tentativa."""
        summary = self._victims.summary()
        return MissionReport(
            elapsed_s=round(self.elapsed_s, 2),
            victims_detected=summary["total_detected"],
            victims_captured=summary["total_captured"],
            victims_deposited=summary["total_deposited"],
            live_count=summary["live_count"],
            dead_count=summary["dead_count"],
            timed_out=self._stopped,
        )



# ============================================================================
# ORIGEM: software/decision_engine/obstacle_manager.py
# ============================================================================
"""
ObstacleManager — tradução de decisões de desvio em comandos de movimento.

Papel na arquitetura lógica
------------------------------
No diagrama de arquitetura do projeto, "Obstacle Manager" aparece como
filho direto de "Navigation" (ver Arquitetura_Lógica). Sua responsabilidade
é ESTREITA e bem definida: consumir a saída da sub-FSM de desvio
(``LocalObstacleAvoidance``, Fase 6) e traduzi-la em comandos concretos
de movimento (MoveCommand) a serem enviados ao Pi Zero — sem tomar
nenhuma decisão de navegação global (isso é responsabilidade do
NavigationCoordinator/RescueStrategy).

Esta separação de responsabilidades (SoC) mantém o ObstacleManager
testável isoladamente: dada uma leitura de distância e uma pose, ele
sempre produz o mesmo comando, independente do estado da missão.

Mapeamento AvoidanceState → comando de movimento
------------------------------------------------------
  MONITORING → nenhum comando emitido (PID do Pi Zero opera normalmente)
  AVOIDING (urgent=True)  → parada + rotação acentuada na direção de desvio
  AVOIDING (urgent=False) → curva suave mantendo velocidade de avanço reduzida
  RETURNING               → rotação de retorno ao heading original

A conversão de AvoidanceDirection em velocidade angular usa sinais
consistentes com a convenção do projeto (positivo = anti-horário,
visto de cima — mesma convenção do DifferentialController, Fase 3):
  LEFT  → ω > 0 (gira à esquerda)
  RIGHT → ω < 0 (gira à direita)
"""

from dataclasses import asdict
from typing import Callable, TYPE_CHECKING


# Velocidades de manobra (mm/s e rad/s) — conservadoras por segurança
_AVOID_ANGULAR_URGENT_RAD_S = 2.0
_AVOID_ANGULAR_SOFT_RAD_S   = 1.0
_AVOID_FORWARD_SOFT_MM_S    = 80.0
_RETURN_ANGULAR_RAD_S       = 1.2


class ObstacleManager:
    """
    Traduz o estado do LocalObstacleAvoidance em comandos MOVE para o Pi Zero.

    Uso típico (dentro do DecisionEngine, tick a cada leitura de VL53L0X):
        manager = ObstacleManager(avoider, send_fn=bridge.send_to_pi5, logger=logger)
        manager.update(distance_mm=60.0, current_pose=pose)
    """

    __slots__ = ("_avoider", "_send_fn", "_logger")

    def __init__(
        self,
        avoider: LocalObstacleAvoidance,
        send_fn: Callable[[Message], None],
        logger: "ILogger",
    ) -> None:
        self._avoider = avoider
        self._send_fn = send_fn
        self._logger = logger

    def update(self, distance_mm: float, current_pose: Pose2D) -> AvoidanceResult:
        """
        Processa uma nova leitura de distância e emite o comando apropriado.

        Args:
            distance_mm:   Leitura atual do VL53L0X.
            current_pose:  Pose atual do robô (odometria).

        Returns:
            AvoidanceResult retornado pela sub-FSM interna (para diagnóstico).
        """
        result = self._avoider.update(distance_mm, current_pose)

        if result.action == AvoidanceState.MONITORING:
            return result   # Sem obstáculo relevante — nenhum comando necessário

        if result.action == AvoidanceState.AVOIDING:
            omega = self._direction_to_omega(
                result.direction,
                magnitude=_AVOID_ANGULAR_URGENT_RAD_S if result.urgent
                          else _AVOID_ANGULAR_SOFT_RAD_S,
            )
            forward = 0.0 if result.urgent else _AVOID_FORWARD_SOFT_MM_S
            self._send_move(forward, omega)
            self._logger.info(
                "Desviando de obstáculo",
                distancia_mm=round(distance_mm, 1),
                direcao=result.direction.name if result.direction else "N/A",
                urgente=result.urgent,
            )

        elif result.action == AvoidanceState.RETURNING:
            omega = self._direction_to_omega(result.direction, _RETURN_ANGULAR_RAD_S)
            self._send_move(0.0, omega)
            self._logger.info("Retornando ao heading original após desvio")

        return result

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _direction_to_omega(
        self,
        direction: AvoidanceDirection | None,
        magnitude: float,
    ) -> float:
        if direction == AvoidanceDirection.LEFT:
            return magnitude
        if direction == AvoidanceDirection.RIGHT:
            return -magnitude
        return 0.0

    def _send_move(self, linear_mm_s: float, angular_rad_s: float) -> None:
        cmd = MoveCommand(
            linear_velocity_mm_s=linear_mm_s,
            angular_velocity_rad_s=angular_rad_s,
        )
        msg = Message(
            origin=MessageOrigin.PI5,
            destination=MessageOrigin.PI_ZERO,
            command=CommandType.MOVE,
            payload=asdict(cmd),
            priority=MessagePriority.HIGH,
        )
        self._send_fn(msg)



# ============================================================================
# ORIGEM: software/decision_engine/navigation_coordinator.py
# ============================================================================
"""
NavigationCoordinator — orquestração da camada de navegação de linha (Pi5).

Papel na arquitetura lógica
------------------------------
Corresponde ao nó "Navigation" do diagrama de arquitetura, consumindo
"Vision Fusion" (SensorFusionController, Fase 4) e alimentando decisões
de volta ao "State Machine" e ao Pi Zero. Este é o componente que:

  1. Detecta features da linha (LineFeatureDetector, Fase 4) a partir da
     posição fundida (FusedPerception);
  2. Ajusta os ganhos de PID do Pi Zero em tempo real conforme o contexto
     detectado (PIDTuner, Fase 4) — reta vs. curva vs. rampa;
  3. Aciona a estratégia de recuperação (RecoveryStrategy, Fase 4) quando
     a linha é perdida, traduzindo a ação recomendada em um MoveCommand
     concreto enviado ao Pi Zero.

Fluxo de decisão por ciclo
------------------------------
  1. Recebe FusedPerception (posição, confiança, fonte) do ciclo atual;
  2. Atualiza o LineFeatureDetector com a posição (ou None se perdida);
  3. Se LineState mudou desde o último ciclo, aplica o preset PID
     correspondente (nominal/curva/rampa) — evita reenvio redundante
     de SET_PID_GAINS a cada ciclo quando o contexto não mudou;
  4. Se a linha está perdida (LineState.GAP prolongado ou posição None),
     consulta RecoveryStrategy e traduz a RecoveryAction em MoveCommand;
  5. Caso contrário, não envia comando de movimento — o PIDController do
     Pi Zero já está operando localmente com os ganhos configurados
     (o Pi5 apenas ajusta parâmetros, não substitui o controle de 100 Hz).

Esta divisão de trabalho é a materialização do controle hierárquico de
Mesarovic et al. (1970) já documentado em Fase 4/pid_tuner.py: a camada
executiva (Pi5) parametriza; a camada reativa (Pi Zero) executa.
"""

from dataclasses import asdict
from typing import Callable, TYPE_CHECKING


# Mapeamento LineState → nome do preset PID (Fase 4, PIDTuner.DEFAULT_PRESETS)
_STATE_TO_PRESET: dict[LineState, str] = {
    LineState.NOMINAL:      "nominal",
    LineState.CURVE_LEFT:   "curva",
    LineState.CURVE_RIGHT:  "curva",
    LineState.RAMP:         "rampa",
    LineState.BUMP:         "rampa",
}

# Velocidades usadas nas manobras de recuperação (mm/s, rad/s)
_RECOVERY_FORWARD_MM_S  = 60.0
_RECOVERY_ROTATE_RAD_S  = 1.5
_RECOVERY_SPIRAL_RAD_S  = 2.0


class NavigationCoordinator:
    """
    Integra fusão sensorial, detecção de estado de linha, sintonia de PID
    e recuperação de linha perdida em um único ponto de decisão.

    Uso típico (dentro do DecisionEngine, a cada ciclo deliberativo ~20Hz):
        coord = NavigationCoordinator(fusion, detector, tuner, recovery,
                                      send_fn=bridge.send_to_pi5, logger=logger)
        coord.tick(qtr8a_pos, huskylens_pos, obstacle_mm, color_marker_name)
    """

    __slots__ = (
        "_fusion", "_detector", "_tuner", "_recovery",
        "_send_fn", "_logger", "_last_preset", "_last_line_state",
        "_last_known_position",
    )

    def __init__(
        self,
        fusion: SensorFusionController,
        detector: LineFeatureDetector,
        tuner: PIDTuner,
        recovery: RecoveryStrategy,
        send_fn: Callable[[Message], None],
        logger: "ILogger",
    ) -> None:
        self._fusion = fusion
        self._detector = detector
        self._tuner = tuner
        self._recovery = recovery
        self._send_fn = send_fn
        self._logger = logger
        self._last_preset: str = "nominal"
        self._last_line_state: LineState | None = None
        self._last_known_position: float | None = None

    def tick(
        self,
        qtr8a_position: float | None,
        huskylens_position: float | None,
        obstacle_distance_mm: float = 9999.0,
        color_marker_name: str = "none",
    ) -> FusedPerception:
        """
        Executa um ciclo completo de decisão de navegação.

        Args:
            qtr8a_position:      Posição do QTR-8A recebida via telemetria do Pi Zero.
            huskylens_position:  Posição da HuskyLens recebida via telemetria.
            obstacle_distance_mm: Última leitura de distância conhecida.
            color_marker_name:   Nome da última marcação de cor detectada.

        Returns:
            FusedPerception resultante do ciclo (para uso por outros coordenadores,
            ex.: RescueCoordinator usa a mesma fusão para localização relativa).
        """
        perception = self._fusion.fuse(
            qtr8a_position, huskylens_position, obstacle_distance_mm, color_marker_name,
        )

        line_width = None   # largura de bloco não modelada nesta assinatura simplificada
        line_state = self._detector.update(perception.line_position, line_width)

        self._maybe_apply_pid_preset(line_state)

        if perception.line_position is None:
            self._handle_line_lost()
        else:
            self._recovery.notify_line_found()
            self._last_known_position = perception.line_position

        self._last_line_state = line_state
        return perception

    @property
    def current_line_state(self) -> LineState:
        return self._detector.current_state

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _maybe_apply_pid_preset(self, line_state: LineState) -> None:
        """Envia SET_PID_GAINS somente quando o preset apropriado muda."""
        preset_name = _STATE_TO_PRESET.get(line_state, "nominal")
        if preset_name == self._last_preset:
            return   # evita reenvio redundante — reduz tráfego UART

        gains = self._tuner.apply_preset(preset_name)
        self._send_pid_gains(gains)
        self._last_preset = preset_name
        self._logger.debug(
            "Preset PID atualizado", estado_linha=line_state.name, preset=preset_name,
        )

    def _handle_line_lost(self) -> None:
        """Consulta RecoveryStrategy e traduz a ação em MoveCommand."""
        action = self._recovery.compute(
            last_position=self._last_known_position,
            lost_cycles=self._detector.gap_counter,
        )

        if action == RecoveryAction.SLOW_FORWARD:
            self._send_move(_RECOVERY_FORWARD_MM_S, 0.0)
        elif action == RecoveryAction.ROTATE_LEFT:
            self._send_move(0.0, _RECOVERY_ROTATE_RAD_S)
        elif action == RecoveryAction.ROTATE_RIGHT:
            self._send_move(0.0, -_RECOVERY_ROTATE_RAD_S)
        elif action == RecoveryAction.SEARCH_SPIRAL:
            self._send_move(_RECOVERY_FORWARD_MM_S * 0.5, _RECOVERY_SPIRAL_RAD_S)
        elif action == RecoveryAction.ABORT:
            self._send_move(0.0, 0.0)
            self._logger.error(
                "NavigationCoordinator: recuperação de linha esgotada — "
                "intervenção de nível superior necessária (ver RescueStrategy/HSM)"
            )

    def _send_pid_gains(self, gains) -> None:
        msg = Message(
            origin=MessageOrigin.PI5,
            destination=MessageOrigin.PI_ZERO,
            command=CommandType.SET_PID_GAINS,
            payload=asdict(PidGainsCommand(kp=gains.kp, ki=gains.ki, kd=gains.kd)),
            priority=MessagePriority.NORMAL,
        )
        self._send_fn(msg)

    def _send_move(self, linear_mm_s: float, angular_rad_s: float) -> None:
        cmd = MoveCommand(linear_velocity_mm_s=linear_mm_s, angular_velocity_rad_s=angular_rad_s)
        msg = Message(
            origin=MessageOrigin.PI5,
            destination=MessageOrigin.PI_ZERO,
            command=CommandType.MOVE,
            payload=asdict(cmd),
            priority=MessagePriority.HIGH,
        )
        self._send_fn(msg)



# ============================================================================
# ORIGEM: software/decision_engine/rescue_coordinator.py
# ============================================================================
"""
RescueCoordinator — orquestração da missão de resgate dentro de ENTER_RESCUE.

Papel na arquitetura lógica
------------------------------
Corresponde ao nó "Rescue Manager" do diagrama de arquitetura, o
componente que efetivamente executa as decisões do RescueStrategy
(Fase 7), coordenando três subsistemas em sequência:

  RescueStrategy.decide_next_action()  → "o que fazer" (PICK/DEPOSIT/...)
  TrajectoryFollower (Fase 6)          → "como chegar lá" (Pure Pursuit)
  GrabberOrchestrator (Fase 7)         → "como capturar" (comando físico)
  DepositCoordinator (Fase 7)          → "como depositar" (liberação sequencial)

Máquina de estados interna (mini-FSM operacional)
------------------------------------------------------
O RescueCoordinator implementa sua própria mini-FSM operacional, distinta
(mas coordenada) com o sub-estado RescueSubState da HFSM (Fase 5):

  IDLE          → aguardando próxima decisão do RescueStrategy
  NAVIGATING    → TrajectoryFollower ativo, guiando até o alvo (vítima ou depósito)
  CAPTURING     → GrabberOrchestrator aguardando confirmação de captura
  DEPOSITING    → DepositCoordinator processando fila de liberação

Esta mini-FSM é necessária porque as operações de navegação, captura e
depósito são todas ASSÍNCRONAS (a navegação leva múltiplos ciclos até
atingir o alvo; a captura e o depósito aguardam confirmação via UART).
O RescueCoordinator garante que apenas UMA operação estteja em andamento
por vez, evitando que o tick() dispare uma nova decisão enquanto uma
operação anterior ainda não confirmou conclusão.

Interface com a HFSM (Fase 5)
----------------------------------
Ao concluir uma captura, o RescueCoordinator publica VictimCapturedEvent
no barramento (tópico VICTIM_DETECTED reaproveitado para simplicidade de
roteamento — o HSM já está subscrito nele); ao concluir um depósito,
publica DepositCompleteEvent; ao decidir MISSION_COMPLETE, publica
RescueCompleteEvent. Estes eventos avançam a sub-FSM RescueSubState
dentro de EnterRescueState (Fase 5).
"""

from enum import Enum, auto
from typing import Callable, TYPE_CHECKING


class RescueOperationalState(Enum):
    """Estado operacional interno do RescueCoordinator (distinto de RescueSubState)."""
    IDLE       = auto()
    NAVIGATING = auto()
    CAPTURING  = auto()
    DEPOSITING = auto()


class RescueCoordinator:
    """
    Orquestra a execução da missão de resgate combinando estratégia,
    navegação, captura e depósito em uma sequência assíncrona coerente.

    Uso típico (dentro do DecisionEngine, ativo somente quando
    RobotHSM.current_state == RobotState.ENTER_RESCUE):
        coord = RescueCoordinator(strategy, victims, compartments,
                                  grabber, deposit, grid, bus, logger)
        coord.set_deposit_area(deposit_pose)
        # A cada ciclo:
        coord.tick(current_pose, mapping_complete=grid.exploration_ratio() > 0.8)
    """

    __slots__ = (
        "_strategy", "_victims", "_compartments",
        "_grabber", "_deposit", "_grid",
        "_bus", "_logger",
        "_state", "_follower", "_deposit_area_pose",
        "_capture_target_id", "_arrival_tolerance_mm",
    )

    def __init__(
        self,
        strategy: "RescueStrategy",
        victim_manager: "VictimManager",
        compartment_manager: "CompartmentManager",
        grabber_orchestrator: "GrabberOrchestrator",
        deposit_coordinator: "DepositCoordinator",
        grid: "OccupancyGrid",
        bus: "IMessageBus",
        logger: "ILogger",
        arrival_tolerance_mm: float = 50.0,
    ) -> None:
        self._strategy = strategy
        self._victims = victim_manager
        self._compartments = compartment_manager
        self._grabber = grabber_orchestrator
        self._deposit = deposit_coordinator
        self._grid = grid
        self._bus = bus
        self._logger = logger
        self._state = RescueOperationalState.IDLE
        self._follower: "TrajectoryFollower | None" = None
        self._deposit_area_pose: Pose2D | None = None
        self._capture_target_id: str | None = None
        self._arrival_tolerance_mm = arrival_tolerance_mm

    def set_deposit_area(self, pose: Pose2D) -> None:
        """Define a posição conhecida/estimada da área de depósito."""
        self._deposit_area_pose = pose

    @property
    def state(self) -> RescueOperationalState:
        return self._state

    def tick(self, current_pose: Pose2D, mapping_complete: bool) -> None:
        """
        Executa um ciclo de decisão/execução da missão de resgate.

        Args:
            current_pose:     Pose atual do robô (odometria, Fase 6).
            mapping_complete: True se a varredura da sala está completa
                              (consultado via OccupancyGrid.exploration_ratio()).
        """
        if self._deposit_area_pose is None:
            self._logger.warning(
                "RescueCoordinator: área de depósito ainda não definida — "
                "chame set_deposit_area() antes de operar"
            )
            return

        if self._state == RescueOperationalState.IDLE:
            self._decide_and_start(current_pose, mapping_complete)
        elif self._state == RescueOperationalState.NAVIGATING:
            self._continue_navigation(current_pose)
        # CAPTURING e DEPOSITING avançam via callbacks assíncronos,
        # não requerem ação no tick() — apenas aguardam confirmação.

    # ------------------------------------------------------------------
    # Decisão inicial
    # ------------------------------------------------------------------

    def _decide_and_start(self, current_pose: Pose2D, mapping_complete: bool) -> None:
        action = self._strategy.decide_next_action(
            robot_pose=current_pose,
            deposit_area_pose=self._deposit_area_pose,
            mapping_complete=mapping_complete,
        )

        if action == RescueAction.PICK:
            self._start_navigation_to_victim(current_pose)
        elif action == RescueAction.DEPOSIT:
            self._start_navigation_to_deposit(current_pose)
        elif action == RescueAction.MISSION_COMPLETE:
            self._publish_rescue_complete()
        # CONTINUE_SEARCHING: nenhuma ação — aguarda próxima detecção de vítima

    def _start_navigation_to_victim(self, current_pose: Pose2D) -> None:
        target = self._strategy.select_target_victim(current_pose)
        if target is None or target.position is None:
            self._logger.warning("RescueCoordinator: PICK decidido mas sem alvo válido")
            return

        planner = AStarPlanner(self._grid)
        path = planner.plan(current_pose, target.position)
        if path is None:
            self._logger.error(
                "RescueCoordinator: sem rota viável até a vítima",
                victim_id=target.victim_id,
            )
            return

        self._follower = TrajectoryFollower(path)
        self._capture_target_id = target.victim_id
        self._state = RescueOperationalState.NAVIGATING
        self._logger.info(
            "RescueCoordinator: navegando até vítima",
            victim_id=target.victim_id, waypoints=len(path),
        )

    def _start_navigation_to_deposit(self, current_pose: Pose2D) -> None:

        planner = AStarPlanner(self._grid)
        path = planner.plan(current_pose, self._deposit_area_pose)
        if path is None:
            self._logger.error("RescueCoordinator: sem rota viável até a área de depósito")
            return

        self._follower = TrajectoryFollower(path)
        self._capture_target_id = None   # sinaliza que o destino é o depósito, não uma vítima
        self._state = RescueOperationalState.NAVIGATING
        self._logger.info("RescueCoordinator: navegando até área de depósito")

    # ------------------------------------------------------------------
    # Navegação em progresso
    # ------------------------------------------------------------------

    def _continue_navigation(self, current_pose: Pose2D) -> None:
        """
        Verifica se o alvo de navegação foi alcançado.

        Nota de integração: o comando de velocidade real (v, ω) calculado
        pelo TrajectoryFollower.compute() deve ser enviado ao Pi Zero pelo
        DecisionEngine (que possui a referência a send_fn) — o
        RescueCoordinator apenas decide QUANDO a navegação termina,
        delegando o envio de comandos ao chamador via compute_pursuit_command().
        """
        if self._follower is None:
            self._state = RescueOperationalState.IDLE
            return

        cmd = self._follower.compute(current_pose)
        if cmd.reached_goal:
            if self._capture_target_id is not None:
                self._begin_capture()
            else:
                self._begin_deposit()

    def compute_pursuit_command(self, current_pose: Pose2D):
        """
        Expõe o comando de velocidade atual do TrajectoryFollower para que
        o DecisionEngine o envie ao Pi Zero — mantém o RescueCoordinator
        livre de dependência direta do transporte de mensagens.

        Returns:
            PursuitCommand se há navegação ativa; None caso contrário.
        """
        if self._state != RescueOperationalState.NAVIGATING or self._follower is None:
            return None
        return self._follower.compute(current_pose)

    # ------------------------------------------------------------------
    # Captura
    # ------------------------------------------------------------------

    def _begin_capture(self) -> None:
        target = self._victims.get_by_id(self._capture_target_id)
        if target is None:
            self._logger.error("RescueCoordinator: alvo de captura não encontrado")
            self._state = RescueOperationalState.IDLE
            return

        self._state = RescueOperationalState.CAPTURING
        self._grabber.request_capture(
            victim_type=target.victim_type,
            on_complete=self._on_capture_complete,
        )

    def _on_capture_complete(self, report: "CaptureReport") -> None:

        victim_id = self._capture_target_id
        if report.result == CaptureResult.SUCCESS and victim_id is not None:
            victim = self._victims.get_by_id(victim_id)
            if victim is not None:
                self._victims.advance_status(victim_id, VictimStatus.CAPTURED)
                self._compartments.store(victim)
                self._victims.advance_status(victim_id, VictimStatus.STORED)
                self._publish_victim_captured(victim.victim_type)
                self._logger.info("Vítima capturada e armazenada", victim_id=victim_id)
        else:
            self._logger.error(
                "Falha na captura da vítima", victim_id=victim_id, resultado=report.result.name,
            )

        self._capture_target_id = None
        self._follower = None
        self._state = RescueOperationalState.IDLE

    # ------------------------------------------------------------------
    # Depósito
    # ------------------------------------------------------------------

    def _begin_deposit(self) -> None:
        self._state = RescueOperationalState.DEPOSITING
        self._deposit.start_deposit(on_complete=self._on_deposit_complete)

    def _on_deposit_complete(self, total_deposited: int) -> None:
        self._logger.info("RescueCoordinator: depósito concluído", total=total_deposited)
        self._publish_deposit_complete(total_deposited)
        self._follower = None
        self._state = RescueOperationalState.IDLE

    # ------------------------------------------------------------------
    # Publicação de eventos para a HFSM
    # ------------------------------------------------------------------

    def _publish_victim_captured(self, victim_type: VictimType) -> None:
        self._bus.publish("hsm.internal", VictimCapturedEvent(
            source="rescue_coordinator",
            victim_type=victim_type.name.lower(),
        ))

    def _publish_deposit_complete(self, total: int) -> None:
        self._bus.publish("hsm.internal", DepositCompleteEvent(
            source="rescue_coordinator",
            total_deposited=total,
        ))

    def _publish_rescue_complete(self) -> None:

        summary = self._victims.summary()
        self._bus.publish("hsm.internal", RescueCompleteEvent(
            source="rescue_coordinator",
            victims_rescued=summary["total_deposited"],
            victims_live=summary["live_count"],
            victims_dead=summary["dead_count"],
        ))



# ============================================================================
# ORIGEM: software/decision_engine/decision_engine.py
# ============================================================================
"""
DecisionEngine — fachada de topo da arquitetura lógica do robô.

Posição no diagrama de arquitetura
------------------------------------
                        DECISION ENGINE
                               |
        +----------------------+----------------------+
        |                      |                      |
        v                      v                      v
 Navigation              Rescue Manager        Mission Manager

O DecisionEngine é o único componente que conhece TODOS os subsistemas
das Fases 0-7 simultaneamente. Sua responsabilidade é estritamente de
ORQUESTRAÇÃO — decidir QUAL coordenador deve agir a cada ciclo, com
base no estado corrente da HFSM (Fase 5) — sem conter lógica de negócio
própria (essa está delegada a NavigationCoordinator, RescueCoordinator,
MissionManager, ObstacleManager).

Este é o padrão Facade (Gamma et al., 1994, p. 185) aplicado ao nível
mais alto do sistema: o `main.py` do Pi5 (Fase 9) interage apenas com
`DecisionEngine.start()`, `.tick()` e `.stop()`, sem precisar conhecer
a existência de RescueStrategy, TrajectoryFollower ou PIDTuner.

Roteamento de tick por estado da HFSM
------------------------------------------
  FOLLOW_LINE / FOLLOW_EXIT → NavigationCoordinator.tick() + ObstacleManager.update()
  ENTER_RESCUE              → RescueCoordinator.tick() (+ navegação PICK/DEPOSIT
                              usa o mesmo ObstacleManager para segurança)
  Demais estados            → nenhuma ação de navegação/resgate (BOOT, SELF_TEST,
                              CALIBRATION, WAIT_START_BUTTON, FINISH, STOP,
                              EMERGENCY_STOP são geridos exclusivamente pela HFSM)

Este roteamento condicional evita que o RescueCoordinator envie comandos
de movimento enquanto o robô ainda segue a linha principal, e vice-versa
— apenas um "piloto automático" está ativo por vez, propriedade essencial
de segurança em sistemas de controle supervisionado (Åström & Wittenmark,
1997, cap. 1, "Supervisory Control").

Frequência de ciclo
----------------------
O DecisionEngine opera a ~20 Hz (DECISION_LOOP_FREQUENCY_HZ, Fase 0),
mais lento que o ControlLoop do Pi Zero (100 Hz) — consistente com a
divisão de responsabilidade da arquitetura de três camadas (Gat, 1998):
a camada executiva não precisa da mesma taxa de atualização da camada
reativa, pois opera sobre abstrações de mais alto nível (posição fundida,
estado de linha) que mudam mais lentamente que o sinal bruto do sensor.
"""

from typing import Callable, TYPE_CHECKING


# Estados em que a navegação de linha principal está ativa
_NAVIGATION_ACTIVE_STATES = (RobotState.FOLLOW_LINE, RobotState.FOLLOW_EXIT)


class DecisionEngine:
    """
    Fachada de topo que integra HSM, navegação, resgate e controle de missão.

    Uso típico (main.py do Pi5, Fase 9):
        engine = DecisionEngine(
            hsm=hsm, dispatcher=dispatcher, odometry=odometry,
            mission=mission_manager, navigation=nav_coordinator,
            rescue=rescue_coordinator, obstacle=obstacle_manager,
            send_fn=bridge.send_to_pi5, logger=logger,
        )
        engine.start()
        while running:
            engine.tick(
                qtr8a_position=..., huskylens_position=...,
                obstacle_distance_mm=..., color_marker_name=...,
            )
            time.sleep(1.0 / 20)   # ~20 Hz
        engine.stop()
    """

    __slots__ = (
        "_hsm", "_dispatcher", "_odometry",
        "_mission", "_navigation", "_rescue", "_obstacle",
        "_send_fn", "_logger", "_started",
    )

    def __init__(
        self,
        hsm: "RobotHSM",
        dispatcher: "EventDispatcher",
        odometry: "OdometryEstimator",
        mission: "MissionManager",
        navigation: "NavigationCoordinator",
        rescue: "RescueCoordinator",
        obstacle: "ObstacleManager",
        send_fn: Callable[["Message"], None],
        logger: "ILogger",
    ) -> None:
        self._hsm = hsm
        self._dispatcher = dispatcher
        self._odometry = odometry
        self._mission = mission
        self._navigation = navigation
        self._rescue = rescue
        self._obstacle = obstacle
        self._send_fn = send_fn
        self._logger = logger
        self._started = False

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Ativa HSM, dispatcher de eventos e cronômetro de missão. Idempotente."""
        if self._started:
            return
        self._hsm.start()
        self._dispatcher.start()
        self._started = True
        self._logger.info("DecisionEngine iniciado", estado_inicial=self._hsm.current_state.name)

    def stop(self) -> None:
        """Encerra HSM e dispatcher de forma ordenada."""
        self._dispatcher.stop()
        self._hsm.stop()
        self._started = False
        report = self._mission.generate_report()
        self._logger.info(
            "DecisionEngine encerrado",
            tempo_decorrido_s=report.elapsed_s,
            vitimas_depositadas=report.victims_deposited,
        )

    def arm_mission(self) -> None:
        """
        Inicia o cronômetro de missão (chamado ao receber MissionStartEvent
        via callback externo, tipicamente acoplado ao botão físico de START).
        """
        self._mission.start()

    # ------------------------------------------------------------------
    # Ciclo de decisão principal
    # ------------------------------------------------------------------

    def tick(
        self,
        qtr8a_position: float | None = None,
        huskylens_position: float | None = None,
        obstacle_distance_mm: float = 9999.0,
        color_marker_name: str = "none",
        odometry_left_speed_mm_s: float = 0.0,
        odometry_right_speed_mm_s: float = 0.0,
        dt_s: float = 0.05,
    ) -> None:
        """
        Executa um ciclo completo de decisão deliberativa (~20 Hz).

        Args:
            qtr8a_position:      Última posição QTR-8A recebida via telemetria.
            huskylens_position:  Última posição HuskyLens recebida via telemetria.
            obstacle_distance_mm: Última leitura de distância do VL53L0X.
            color_marker_name:   Última marcação de cor classificada.
            odometry_left/right_speed_mm_s: Velocidades de roda para integração
                                            de odometria (Fase 6).
            dt_s:                Intervalo de tempo desde o ciclo anterior.
        """
        if not self._started:
            return

        # --- Verificação de timeout de missão (prioridade máxima) ---
        if self._mission.check_timeout():
            return   # StopCommandEvent já publicado — HSM tratará a transição

        # --- Atualiza odometria (base para navegação e resgate) ---
        current_pose = self._odometry.update(
            v_left_mm_s=odometry_left_speed_mm_s,
            v_right_mm_s=odometry_right_speed_mm_s,
            dt_s=dt_s,
        )

        current_state = self._hsm.current_state

        # --- Roteamento condicional por estado da HFSM ---
        if current_state in _NAVIGATION_ACTIVE_STATES:
            self._navigation.tick(
                qtr8a_position, huskylens_position,
                obstacle_distance_mm, color_marker_name,
            )
            self._obstacle.update(obstacle_distance_mm, current_pose)

        elif current_state == RobotState.ENTER_RESCUE:
            mapping_complete = self._check_mapping_complete()
            self._rescue.tick(current_pose, mapping_complete)
            self._obstacle.update(obstacle_distance_mm, current_pose)

            # Envia comando de movimento se há navegação de resgate ativa
            pursuit_cmd = self._rescue.compute_pursuit_command(current_pose)
            if pursuit_cmd is not None and not pursuit_cmd.reached_goal:
                self._send_pursuit_command(pursuit_cmd)

        # Demais estados (BOOT, SELF_TEST, CALIBRATION, WAIT_START_BUTTON,
        # FINISH, STOP, EMERGENCY_STOP): nenhuma ação de navegação/resgate.

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _check_mapping_complete(self) -> bool:
        """
        Consulta o progresso de mapeamento via RescueCoordinator's grid.

        Placeholder simplificado: delega ao critério de exploration_ratio
        do OccupancyGrid injetado no RescueCoordinator. Implementações
        futuras podem tornar o limiar configurável via robot.yaml.
        """
        grid = getattr(self._rescue, "_grid", None)
        if grid is None:
            return False
        return grid.exploration_ratio() >= 0.75

    def _send_pursuit_command(self, cmd) -> None:
        from dataclasses import asdict

        move = MoveCommand(
            linear_velocity_mm_s=cmd.linear_velocity_mm_s,
            angular_velocity_rad_s=cmd.angular_velocity_rad_s,
        )
        msg = Message(
            origin=MessageOrigin.PI5,
            destination=MessageOrigin.PI_ZERO,
            command=CommandType.MOVE,
            payload=asdict(move),
            priority=MessagePriority.HIGH,
        )
        self._send_fn(msg)



# ============================================================================
# ORIGEM: firmware/raspberry_pi5/main.py
# ============================================================================
"""
main.py — entry point da camada deliberativa do Raspberry Pi 5.

Simetria com firmware/raspberry_pi_zero/main.py
--------------------------------------------------
Este script espelha a estrutura do main.py do Pi Zero (Fase 3): mesma
sequência de inicialização (logging → watchdog → bridge → self-test →
componentes → laço principal → shutdown ordenado), mas compondo os
subsistemas deliberativos das Fases 4-8 em vez dos drivers reativos.

Fluxo de dados em produção (Pi Zero → UART → Pi5)
-----------------------------------------------------
  ControlLoop (Pi Zero, 100 Hz)
    → a cada 5 ciclos (20 Hz), monta Message(SENSOR_TELEMETRY)
    → Pi5Bridge.send_to_pi5() [Pi Zero] → UART → Pi5Bridge [Pi5]
    → despachado em Topics.SENSOR_TELEMETRY
    → _on_sensor_telemetry() (este arquivo) extrai payload
    → DecisionEngine.tick(qtr8a_position=..., huskylens_position=..., ...)

Este é o canal que fecha o laço Sense (Pi Zero) → Plan (Pi5) → Act
(comandos MOVE/SET_PID_GAINS/GRABBER_* enviados de volta ao Pi Zero
pelos coordenadores do DecisionEngine).

Watchdog simétrico
---------------------
Assim como o Pi Zero, o Pi5 arma seu próprio Watchdog (Fase 2) e monitora
o heartbeat do Pi Zero (Fase 1, corrigido para atravessar o UART). Se o
Pi Zero parar de responder, o Watchdog do Pi5 aciona EMERGENCY_STOP na
HFSM local — o Pi5 não pode parar fisicamente os motores (isso é
responsabilidade exclusiva do MotorStopService no Pi Zero), mas pode
e deve parar de enviar comandos de movimento e registrar a falha.

Modo de uso:
  python3 firmware/raspberry_pi5/main.py [--config PATH] [--mock]

  --config PATH  : caminho para o diretório config/ (default: ./config)
  --mock         : usa LoopbackTransport (bancada sem par UART real)
"""

import argparse
import signal
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Camada deliberativa — Raspberry Pi 5")
    parser.add_argument("--config", default=str(ROOT / "config"),
                        help="Diretório de configuração YAML")
    parser.add_argument("--mock", action="store_true",
                        help="Usa LoopbackTransport (bancada sem Pi Zero real)")
    return parser.parse_args()


def main(config_dir: Path, use_mock: bool = False, max_ticks: int | None = None) -> int:
    """
    Ponto de entrada principal do Pi5.

    Args:
        config_dir: Diretório de configuração YAML.
        use_mock:   Usa LoopbackTransport em vez de UART real.
        max_ticks:  Se fornecido, encerra o laço principal após N ticks —
                   usado exclusivamente por testes de integração para
                   validar o wiring completo sem depender de sinais do SO.
                   None (default) preserva o comportamento de produção
                   (laço executa indefinidamente até SIGINT/SIGTERM).

    Returns:
        Código de saída (0 = normal, 1 = erro de inicialização).
    """
    import yaml

    # ---------------------------------------------------------------
    # 1. Infraestrutura de Fase 0-2
    # ---------------------------------------------------------------

    log_config = config_dir / "logging.yaml"
    if log_config.exists():
        log_manager = LogManager.from_config(log_config)
    else:
        log_manager = LogManager.with_defaults(log_dir=str(ROOT / "logs"), level="DEBUG")

    logger    = log_manager.get_logger("main")
    bus       = InMemoryMessageBus()
    telemetry = TelemetryRecorder(bus=bus, logger=log_manager.get_logger("telemetry"))

    logger.info("=" * 55)
    logger.info("OBR Rescue Robot 2026 — Camada Deliberativa Pi5")
    logger.info("=" * 55)

    # ---------------------------------------------------------------
    # 2. Watchdog (Pi5 não para motores diretamente — apenas registra
    #    a falha e interrompe o envio de comandos de movimento)
    # ---------------------------------------------------------------
    watchdog = Watchdog(bus=bus, logger=log_manager.get_logger("watchdog"))
    watchdog.register_handler(LoggingSafeStateHandler(logger))
    watchdog.arm()

    # ---------------------------------------------------------------
    # 3. Pi5Bridge + Heartbeat (simétrico ao Pi Zero)
    # ---------------------------------------------------------------

    if use_mock:
        transport = LoopbackTransport()
    else:
        transport = UARTTransport(port=UART_PORT_PI5, baud_rate=UART_BAUD_RATE)

    # Reutiliza a classe Pi5Bridge (Fase 3) — apesar do nome, é simétrica:
    # o parâmetro que importa é o ITransport injetado, não o nó em que roda.
    bridge = Pi5Bridge(transport=transport, bus=bus,
                       logger=log_manager.get_logger("pi5_bridge"))
    bridge.start()

    hb_monitor = HeartbeatMonitor(bus=bus, timeout_ms=500)
    hb_monitor.start()

    hb_emitter = HeartbeatEmitter(
        bus=bus, origin=MessageOrigin.PI5, interval_ms=100,
        send_fn=bridge.send_to_pi5,
    )
    hb_emitter.start()

    # ---------------------------------------------------------------
    # 4. SelfTest
    # ---------------------------------------------------------------
    self_test = SelfTest(bus=bus, logger=log_manager.get_logger("self_test"))
    self_test.register_many(
        MessageBusHealthCheck(bus),
        FilesystemHealthCheck(ROOT / "logs"),
        CommunicationLoopbackHealthCheck(),
        TimingHealthCheck(),
    )
    report = self_test.run_all(check_timeout_ms=3000)
    reporter = DiagnosticsReporter(logger)
    reporter.log_report(report)
    logger.info(report.to_text_summary())

    if not report.all_passed:
        logger.critical("SelfTest falhou — Pi5 entrando em estado de erro")
        watchdog.trigger("SelfTest reprovado no Pi5")
        return 1

    # ---------------------------------------------------------------
    # 5. Máquina de estados (Fase 5)
    # ---------------------------------------------------------------

    ctx = StateContext(bus=bus, logger=log_manager.get_logger("hsm"), telemetry=telemetry)
    hsm = RobotHSM(ctx)
    dispatcher = EventDispatcher(hsm, log_manager.get_logger("dispatcher"), capacity=512)

    # ---------------------------------------------------------------
    # 6. Navegação (Fase 6) + Percepção (Fase 4)
    # ---------------------------------------------------------------
    with (config_dir / "robot.yaml").open() as fh:
        robot_cfg = yaml.safe_load(fh)
    with (config_dir / "arena.yaml").open() as fh:
        arena_cfg = yaml.safe_load(fh)


    odometry = OdometryEstimator(track_gauge_mm=robot_cfg["geometry"]["track_gauge_mm"])
    grid = OccupancyGrid(
        width_mm=arena_cfg.get("rescue_room", {}).get("width_mm", 1000.0),
        height_mm=arena_cfg.get("rescue_room", {}).get("height_mm", 1000.0),
        cell_size_mm=50.0,
    )

    fusion   = SensorFusionController()
    detector = LineFeatureDetector()
    tuner    = PIDTuner()
    recovery = RecoveryStrategy()

    # ---------------------------------------------------------------
    # 7. Resgate (Fase 7)
    # ---------------------------------------------------------------

    storage_cfg = robot_cfg.get("storage_compartments", {})
    victims = VictimManager()
    compartments = CompartmentManager(
        live_capacity=storage_cfg.get("live_victims", {}).get("capacity", 3),
        dead_capacity=storage_cfg.get("dead_victims", {}).get("capacity", 3),
    )
    rescue_strategy = RescueStrategy(victims, compartments, log_manager.get_logger("rescue_strategy"))
    grabber = GrabberOrchestrator(
        bus=bus, logger=log_manager.get_logger("grabber_orchestrator"),
        send_fn=bridge.send_to_pi5, timeout_s=8.0,
    )
    deposit = DepositCoordinator(compartments, victims, grabber, log_manager.get_logger("deposit"))

    # ---------------------------------------------------------------
    # 8. Decision Engine (Fase 8) — fachada de topo
    # ---------------------------------------------------------------

    mission_time_limit_s = robot_cfg.get("mission", {}).get("time_limit_s", 480.0)
    mission = MissionManager(
        victims, bus, log_manager.get_logger("mission_manager"),
        time_limit_s=mission_time_limit_s,
    )

    navigation = NavigationCoordinator(
        fusion, detector, tuner, recovery,
        send_fn=bridge.send_to_pi5, logger=log_manager.get_logger("navigation"),
    )

    rescue_coordinator = RescueCoordinator(
        rescue_strategy, victims, compartments, grabber, deposit, grid,
        bus, log_manager.get_logger("rescue_coordinator"),
    )
    deposit_pose_cfg = arena_cfg.get("rescue_room", {}).get("deposit_area", {"x_mm": 900.0, "y_mm": 900.0})
    rescue_coordinator.set_deposit_area(
        Pose2D(x_mm=deposit_pose_cfg["x_mm"], y_mm=deposit_pose_cfg["y_mm"], theta_rad=0.0)
    )

    avoider = LocalObstacleAvoidance()
    obstacle_manager = ObstacleManager(
        avoider, send_fn=bridge.send_to_pi5, logger=log_manager.get_logger("obstacle_manager"),
    )

    engine = DecisionEngine(
        hsm=hsm, dispatcher=dispatcher, odometry=odometry,
        mission=mission, navigation=navigation, rescue=rescue_coordinator,
        obstacle=obstacle_manager, send_fn=bridge.send_to_pi5, logger=logger,
    )

    # ---------------------------------------------------------------
    # 9. Canal de telemetria: Pi Zero → Pi5 → DecisionEngine.tick()
    # ---------------------------------------------------------------

    _latest_sensor_state: dict = {
        "qtr8a_position": None, "huskylens_position": None,
        "distance_mm": 9999.0, "color_marker": "none",
        "wheel_left_mm_s": 0.0, "wheel_right_mm_s": 0.0,
    }

    def _on_sensor_telemetry(msg) -> None:
        """
        Callback do barramento: atualiza o último estado de sensor conhecido
        a partir de Message(command=SENSOR_TELEMETRY) recebido via UART.

        Não invoca engine.tick() diretamente aqui — o tick é disparado pelo
        laço principal a uma taxa fixa (~20 Hz), consumindo o estado mais
        recente já armazenado, para desacoplar a frequência de chegada de
        mensagens da frequência de decisão (evita ticks em rajada se o
        UART entregar múltiplas mensagens de uma vez após um bloqueio).
        """
        try:
            payload = msg.payload
            _latest_sensor_state.update(payload)
        except Exception as exc:
            logger.warning("Falha ao processar SENSOR_TELEMETRY", erro=str(exc))

    bus.subscribe(Topics.SENSOR_TELEMETRY, _on_sensor_telemetry)

    # ---------------------------------------------------------------
    # 10. Laço principal (~20 Hz) + shutdown ordenado
    # ---------------------------------------------------------------
    engine.start()

    running = {"flag": True}

    def _shutdown(*_):
        logger.info("Sinal de shutdown recebido — encerrando Pi5")
        running["flag"] = False

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT,  _shutdown)

    logger.info("DecisionEngine ativo — aguardando MissionStartEvent do botão físico")

    TICK_PERIOD_S = 1.0 / 20.0   # DECISION_LOOP_FREQUENCY_HZ, Fase 0
    tick_count = 0
    try:
        while running["flag"]:
            t0 = time.perf_counter()

            engine.tick(
                qtr8a_position=_latest_sensor_state["qtr8a_position"],
                huskylens_position=_latest_sensor_state["huskylens_position"],
                obstacle_distance_mm=_latest_sensor_state["distance_mm"],
                color_marker_name=_latest_sensor_state["color_marker"],
                odometry_left_speed_mm_s=_latest_sensor_state["wheel_left_mm_s"],
                odometry_right_speed_mm_s=_latest_sensor_state["wheel_right_mm_s"],
                dt_s=TICK_PERIOD_S,
            )
            tick_count += 1

            if max_ticks is not None and tick_count >= max_ticks:
                logger.info("max_ticks atingido — encerrando (modo teste)", ticks=tick_count)
                break

            elapsed = time.perf_counter() - t0
            sleep_s = TICK_PERIOD_S - elapsed
            if sleep_s > 0:
                time.sleep(sleep_s)
    finally:
        engine.stop()
        bridge.stop()
        hb_emitter.stop()
        hb_monitor.stop()
        watchdog.disarm()
        log_manager.close_all()

    return 0


if __name__ == "__main__":
    args = _parse_args()
    sys.exit(main(Path(args.config), use_mock=args.mock))
